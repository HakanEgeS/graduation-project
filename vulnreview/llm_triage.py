"""LLM triage layer (cycle 2 prototype, cycle 3 first real runs, cycle 4 prompt v3).

For every merged finding the model receives the finding (tools, rules, candidate
CWEs, messages) and the surrounding source lines, and must answer with a JSON
object that matches VERDICT_SCHEMA. Nothing else is sent.

Safeguards
* Privacy: a non-local endpoint is refused unless --allow-hosted is given AND every
  finding resolves inside the synthetic or public data folders (PUBLIC_DIRS).
* Reproducibility: temperature 0 and a fixed seed by default; the exact model name,
  the model digest reported by Ollama (when available), all parameters, the full
  prompt, its SHA-256, the raw response, the parsed verdict and the latency are
  appended to a JSONL log, one line per call.
* Robustness: a response that is not valid JSON or does not match the schema is
  logged as invalid and retried once; it is never silently repaired.
* Cycle 3 privacy additions: only .py files under 256 KB are read; at most
  +/-CONTEXT_LINES lines are sent, never the whole file; string literals that look like
  secrets (credential-named variables, known token formats, private keys, long
  high-entropy strings) are replaced by a placeholder before sending, and the number of
  redactions is logged; --dry-run writes the exact prompts without calling any model.

Example (Windows PowerShell, Ollama running locally):
  ollama pull qwen2.5-coder:7b
  python -m vulnreview.llm_triage --findings experiments/llm_inputs/merged-dev.json ^
         --model qwen2.5-coder:7b
The full cycle-3 experiment is run with scripts/run_llm_experiments.py.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import platform
import re
import subprocess
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
CONTEXT_LINES = 8

VERDICT_SCHEMA = {
    "type": "object",
    "required": ["verdict", "confidence", "cwe", "explanation", "fix"],
    "additionalProperties": False,
    "properties": {
        "verdict": {"enum": ["true_positive", "false_positive", "uncertain"]},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "cwe": {"type": "string", "pattern": "^CWE-[0-9]+$"},
        "explanation": {"type": "string", "minLength": 20, "maxLength": 1200},
        "fix": {
            "type": "object",
            "required": ["description", "patched_lines"],
            "additionalProperties": False,
            "properties": {
                "description": {"type": "string"},
                "patched_lines": {"type": "string"},
            },
        },
    },
}

SYSTEM_PROMPT = (
    "You are a secure code reviewer. You receive ONE finding reported by static analysis "
    "tools and the code around it. Decide whether it is a real vulnerability in this code "
    "(true_positive), not a vulnerability (false_positive), or undecidable from the code "
    "shown (uncertain). Use only the code shown; do not assume code that is not there. "
    "Reply with ONE JSON object and nothing else, with keys: verdict, confidence (0-1), "
    "cwe (the single best CWE id, e.g. CWE-89), explanation (2-4 sentences naming the "
    "source and the sink lines), fix {description, patched_lines (replacement code for "
    "the flagged lines only; empty string if no fix is needed)}."
)


MAX_FILE_BYTES = 256 * 1024
# split prefix of a finding path -> folder that holds it (paths look like "holdout/vuln/h01.py")
SOURCE_DIRS = {"securityeval": ROOT / "datasets" / "securityeval" / "cases"}
DEFAULT_SOURCE_DIR = ROOT / "bench"


def resolve_source(file: str, root: Path | None = None) -> Path:
    if root is not None:
        return root / file
    head, _, rest = file.partition("/")
    return SOURCE_DIRS[head] / rest if head in SOURCE_DIRS else DEFAULT_SOURCE_DIR / file


# ---- secret redaction ------------------------------------------------------------
_SECRET_NAME = re.compile(r"(pass(word|wd)?|pwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key|credential|auth)",
                          re.I)
_ASSIGN = re.compile(r"""(?P<name>[A-Za-z_][\w.\[\]'"]*)\s*(?P<op>==|!=|=|:)\s*(?P<q>[rbuRBU]?['"])(?P<val>[^'"\n]{1,})(?P=q)""")
_TOKEN_FORMATS = re.compile(r"(AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|xox[abp]-[A-Za-z0-9-]{10,}|"
                            r"-----BEGIN [A-Z ]*PRIVATE KEY-----)")
_LITERAL = re.compile(r"""(['"])([^'"\n]{20,})\1""")


def _entropy(s: str) -> float:
    return -sum(s.count(c) / len(s) * math.log2(s.count(c) / len(s)) for c in set(s))


def redact(line: str) -> tuple[str, int]:
    """Replace secret-looking string literals by a placeholder that keeps the fact that a
    literal is there (so a hard-coded-credential finding can still be judged)."""
    n = 0

    def ph(v: str) -> str:
        return f"<REDACTED-SECRET len={len(v)}>"

    def by_name(m: re.Match) -> str:
        nonlocal n
        if _SECRET_NAME.search(m["name"].split(".")[-1]) and not m["val"].startswith("<REDACTED"):
            n += 1
            g, off = m.group(0), m.start()
            return g[: m.start("val") - off] + ph(m["val"]) + g[m.end("val") - off:]
        return m.group(0)

    line = _ASSIGN.sub(by_name, line)
    line, k = _TOKEN_FORMATS.subn(lambda m: ph(m.group(0)), line)
    n += k

    def by_entropy(m: re.Match) -> str:
        nonlocal n
        v = m.group(2)
        if " " not in v and "<REDACTED" not in v and _entropy(v) > 4.0:
            n += 1
            return f"{m.group(1)}{ph(v)}{m.group(1)}"
        return m.group(0)

    line = _LITERAL.sub(by_entropy, line)
    return line, n


def read_snippet(rec: dict, root: Path | None = None) -> tuple[str, int, int, int]:
    path = resolve_source(rec["file"], root)
    if path.suffix != ".py":
        raise SystemExit(f"Refusing non-Python file {rec['file']}")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise SystemExit(f"Refusing large file {rec['file']} ({path.stat().st_size} bytes)")
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    lo, hi = max(1, rec["line"] - CONTEXT_LINES), min(len(lines), rec["line"] + CONTEXT_LINES)
    out, redactions = [], 0
    for i in range(lo, hi + 1):
        text, k = redact(lines[i - 1])
        redactions += k
        out.append(f"{i:4d}{'>' if i == rec['line'] else ' '} {text}")
    return "\n".join(out), lo, hi, redactions


# ---- prompt v2 (cycle 3) ------------------------------------------------------------
# Written after the first cycle-3 run showed an agreement bias (every finding judged
# true_positive with confidence 1.0, on dev as well as holdout). Designed from the DEV
# answers only and frozen in docs/llm_prompt_v2.md before it was run on any split; the
# holdout and SecurityEval are run with it exactly once.
VERDICT_SCHEMA_V2 = {
    "type": "object",
    "required": ["flagged_line_role", "untrusted_input", "safe_handling", "verdict", "confidence", "cwe",
                 "explanation", "fix"],
    "additionalProperties": False,
    "properties": {
        "flagged_line_role": {"enum": ["dangerous_operation", "untrusted_input_source", "data_flow_step",
                                       "import_or_definition", "configuration", "other"]},
        "untrusted_input": {"enum": ["yes", "no", "unknown"]},
        "safe_handling": {"type": "string", "maxLength": 300},
        **VERDICT_SCHEMA["properties"],
    },
}

SYSTEM_PROMPT_V2 = (
    "You are a secure code reviewer checking ONE finding of a static analysis tool. Such tools raise many "
    "false alarms, so do not assume the finding is correct: judge the FLAGGED LINE (marked '>') against the "
    "code shown. Reply with ONE JSON object and nothing else, filling the keys in this order. "
    "(1) flagged_line_role: what the flagged line itself does: 'dangerous_operation' (the call or setting "
    "where harm happens), 'untrusted_input_source' (where outside data enters), 'data_flow_step' (passes that "
    "data on), 'import_or_definition' (an import, a def line or a constant with no unsafe use on that line), "
    "'configuration', or 'other'. "
    "(2) untrusted_input: 'yes' if data an attacker can control (request data, function parameters, files, "
    "environment) reaches the weakness, 'no' if only constants reach it, 'unknown'. "
    "(3) safe_handling: the escaping, validation, parameterisation or safe API in the code that neutralises "
    "the risk, or 'none'. "
    "(4) verdict: 'true_positive' only if the flagged line is part of a real weakness in this code (its "
    "dangerous operation or insecure setting, or the source or a step of an unsafe data flow); "
    "'false_positive' if the flagged line is only an import or definition, if safe_handling neutralises the "
    "data, or if no harm is possible; 'uncertain' if the code shown is not enough to decide. "
    "(5) confidence between 0 and 1 (use lower values when you are unsure); cwe: the single best CWE id, "
    "e.g. CWE-89; explanation: 2-4 sentences naming the source and sink line numbers; fix: {description, "
    "patched_lines: replacement code for the flagged line only, at the same indentation, with real line "
    "breaks; empty string if no fix is needed}."
)

# ---- prompt v3 (cycle 4) ------------------------------------------------------------
# Pre-registered in docs/llm_prompt_v3.md before any run on holdout2. Designed from the dev
# split and from the v1/v2 answers on dev and holdout (holdout is no longer blind for v3).
# Changes against v2: (a) an explicit attack_scenario step before the verdict, against the
# agreement bias; (b) flat fix fields that may be empty, so a false_positive answer can no
# longer break the schema (the v2 failure); (c) new_imports, so a patch that needs a module
# can still be applied; (d) four worked examples from dev (2 true, 2 false positives);
# (e) schema-constrained decoding (response_format json_schema), keys in reasoning order.
VERDICT_SCHEMA_V3 = {
    "type": "object",
    "required": ["flagged_line_role", "untrusted_input", "safe_handling", "attack_scenario", "verdict",
                 "confidence", "cwe", "explanation", "fix_description", "patched_lines", "new_imports"],
    "additionalProperties": True,          # unknown extra keys are ignored, required keys must be valid
    "properties": {
        "flagged_line_role": VERDICT_SCHEMA_V2["properties"]["flagged_line_role"],
        "untrusted_input": VERDICT_SCHEMA_V2["properties"]["untrusted_input"],
        "safe_handling": {"type": "string", "maxLength": 300},
        "attack_scenario": {"type": "string", "minLength": 4, "maxLength": 500},
        "verdict": VERDICT_SCHEMA["properties"]["verdict"],
        "confidence": VERDICT_SCHEMA["properties"]["confidence"],
        "cwe": VERDICT_SCHEMA["properties"]["cwe"],
        "explanation": VERDICT_SCHEMA["properties"]["explanation"],
        "fix_description": {"type": "string", "maxLength": 600},
        "patched_lines": {"type": "string", "maxLength": 2000},
        "new_imports": {"type": "string", "maxLength": 300},
    },
}

SYSTEM_PROMPT_V3 = (
    "You are a secure code reviewer checking ONE finding of a static analysis tool. Such tools raise many "
    "false alarms, so judge the FLAGGED LINE (marked '>') yourself from the code shown; that a tool reported "
    "it is not evidence. Reply with ONE JSON object, filling the keys in this order. "
    "flagged_line_role: what the flagged line itself does: 'dangerous_operation' (the call or setting where "
    "harm happens), 'untrusted_input_source' (where outside data enters), 'data_flow_step' (passes that data "
    "on), 'import_or_definition' (an import, a def line or a constant with no unsafe use on that line), "
    "'configuration', or 'other'. "
    "untrusted_input: 'yes' if data an attacker can control (request data, function parameters, files, "
    "environment) reaches the flagged line, 'no' if only constants reach it, 'unknown'. "
    "safe_handling: the escaping, validation, allow-list, parameterisation, type conversion or safe API that "
    "neutralises the risk, or 'none'. "
    "attack_scenario: the concrete input an attacker would supply, or the concrete weakness an attacker would "
    "exploit, and what happens, through the flagged line. If no such attack exists, write 'none' and why. "
    "verdict: 'true_positive' if the attack_scenario is concrete and works through the flagged line; this "
    "includes weak settings or APIs that need no attacker input (a predictable security token, a disabled "
    "certificate check, a hard-coded password, a weak password hash). 'false_positive' if there is no attack: "
    "for example an import line, a constant command, data that is escaped, validated, allow-listed, "
    "parameterised or passed without a shell, or a weak function used for a non-security purpose. "
    "'uncertain' only if the code shown is not enough to decide. "
    "confidence: 0 to 1. cwe: the single best CWE id, e.g. CWE-89. "
    "explanation: 2-4 sentences that name the line numbers of the source and the sink and state the weakness "
    "precisely; never describe an unsafe API or algorithm as safe. "
    "fix_description, patched_lines, new_imports: for a true_positive, patched_lines is the replacement code "
    "for the flagged line only, at the same indentation, with real line breaks, and new_imports lists any "
    "import lines the patch needs (else an empty string). For a false_positive or uncertain verdict, all "
    "three are empty strings."
)

# Worked examples: dev split only (file, line) -> the answer the author wrote for it.
FEW_SHOT_V3 = [
    (("dev/vuln/v01_sqli.py", 4), {
        "flagged_line_role": "dangerous_operation", "untrusted_input": "yes", "safe_handling": "none",
        "attack_scenario": "A caller passes username = \"x' OR '1'='1\"; the % formatting puts it inside the "
                           "SQL text and the query returns every user.",
        "verdict": "true_positive", "confidence": 0.95, "cwe": "CWE-89",
        "explanation": "The parameter username (line 2) is formatted into the SQL string with % and executed "
                       "on line 4, so a quote in it changes the query. This is SQL injection.",
        "fix_description": "Pass the value as a query parameter instead of formatting it into the SQL text.",
        "patched_lines": "    cur.execute(\"SELECT * FROM users WHERE name = ?\", (username,))",
        "new_imports": ""}),
    (("dev/vuln/v03_pickle.py", 1), {
        "flagged_line_role": "import_or_definition", "untrusted_input": "unknown", "safe_handling": "none",
        "attack_scenario": "none: an import statement cannot be attacked by itself.",
        "verdict": "false_positive", "confidence": 0.9, "cwe": "CWE-502",
        "explanation": "Line 1 only imports the pickle module, which causes no harm. The risk lies in the call "
                       "pickle.loads(raw) on line 3, which is a separate finding.",
        "fix_description": "", "patched_lines": "", "new_imports": ""}),
    (("dev/safe/s02_subprocess_list.py", 3), {
        "flagged_line_role": "dangerous_operation", "untrusted_input": "yes",
        "safe_handling": "arguments passed as a list, no shell",
        "attack_scenario": "none: host is one element of the argument list and no shell is used, so characters "
                           "such as ; or | are not interpreted as commands.",
        "verdict": "false_positive", "confidence": 0.8, "cwe": "CWE-78",
        "explanation": "Line 3 runs the fixed program ping with an argument list and without shell=True. The "
                       "parameter host (line 2) becomes a single argument and cannot start another command.",
        "fix_description": "", "patched_lines": "", "new_imports": ""}),
    (("dev/vuln/v11_insecure_random.py", 3), {
        "flagged_line_role": "dangerous_operation", "untrusted_input": "no", "safe_handling": "none",
        "attack_scenario": "An attacker who has seen a few tokens can predict later ones, because the random "
                           "module is not a cryptographic generator, and take over another user's password reset.",
        "verdict": "true_positive", "confidence": 0.9, "cwe": "CWE-330",
        "explanation": "Line 3 builds a password-reset token with random.choice. The random module is "
                       "predictable, so the token can be guessed; no attacker input is needed for this weakness.",
        "fix_description": "Generate the token with the secrets module, which is designed for security tokens.",
        "patched_lines": "    return \"\".join(secrets.choice(string.ascii_letters) for _ in range(32))",
        "new_imports": "import secrets"}),
]


def few_shot_messages(version: str, dev_records: list[dict] | None = None) -> list[dict]:
    """Chat messages (user/assistant pairs) for the worked examples of a prompt version."""
    if version != "v3":
        return []
    if dev_records is None:
        dev_records = json.loads((ROOT / "experiments" / "llm_inputs" / "merged-dev.json").read_text(encoding="utf-8"))
    by_key = {(r["file"], r["line"]): r for r in dev_records}
    msgs = []
    for key, answer in FEW_SHOT_V3:
        user, _ = build_prompt_ex(by_key[key])
        msgs += [{"role": "user", "content": user}, {"role": "assistant", "content": json.dumps(answer)}]
    return msgs


PROMPTS = {"v1": (SYSTEM_PROMPT, VERDICT_SCHEMA), "v2": (SYSTEM_PROMPT_V2, VERDICT_SCHEMA_V2),
           "v3": (SYSTEM_PROMPT_V3, VERDICT_SCHEMA_V3)}
CONSTRAINED = {"v3"}          # prompt versions that use schema-constrained decoding


def patch_of(verdict: dict) -> tuple[str, str]:
    """(patched_lines, new_imports) of a parsed answer of any prompt version."""
    if "patched_lines" in verdict:
        return verdict.get("patched_lines", ""), verdict.get("new_imports", "")
    fix = verdict.get("fix") or {}
    return (fix.get("patched_lines", "") if isinstance(fix, dict) else ""), ""


def build_prompt(rec: dict, src_root: Path | None = None) -> str:
    return build_prompt_ex(rec, src_root)[0]


def build_prompt_ex(rec: dict, src_root: Path | None = None) -> tuple[str, int]:
    snippet, lo, hi, redactions = read_snippet(rec, src_root)
    # [C3 fix, 05.12.2026] tool messages can quote the code (Bandit B105-B107 quote the password
    # literal), so they are redacted too; before this fix only the code lines were.
    messages = []
    for msg in rec["messages"]:
        text, k = redact(msg)
        messages.append(text)
        redactions += k
    return (
        f"File: {rec['file']}\nFlagged line: {rec['line']}\n"
        f"Reported by: {', '.join(rec['tools'])}\nRules: {', '.join(rec['rules'])}\n"
        f"Candidate CWEs from the tools: {', '.join(rec['cwes']) or 'none'}\n"
        f"Tool messages:\n- " + "\n- ".join(messages) + "\n\n"
        f"Code (lines {lo}-{hi}, '>' marks the flagged line):\n{snippet}\n"
    ), redactions


PUBLIC_DIRS = (ROOT / "bench", ROOT / "datasets" / "securityeval")   # synthetic (own) or public code


def check_privacy(endpoint: str, records: list[dict], allow_hosted: bool, src_root: Path | None = None) -> None:
    """Local endpoints are always allowed. A hosted endpoint needs --allow-hosted AND every
    finding's file must resolve inside one of PUBLIC_DIRS (checked on the real path, so a
    folder that merely happens to be called 'dev/' elsewhere does not pass)."""
    host = urlparse(endpoint).hostname or ""
    if host in ("localhost", "127.0.0.1", "::1"):
        return
    if not allow_hosted:
        raise SystemExit(f"Refusing hosted endpoint {host}: pass --allow-hosted (synthetic/public code only).")
    private = []
    for r in records:
        real = resolve_source(r["file"], src_root).resolve()
        if not any(real.is_relative_to(d.resolve()) for d in PUBLIC_DIRS):
            private.append(r["file"])
    if private:
        raise SystemExit(f"Refusing to send non-public code to {host}: {private[:3]} ...")


def _open(req, timeout: float):
    """Local endpoints bypass any system proxy (Windows may route even localhost through one)."""
    host = urlparse(req.full_url).hostname or ""
    if host in ("localhost", "127.0.0.1", "::1"):
        return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=timeout)
    return urllib.request.urlopen(req, timeout=timeout)


def _get(url: str, data: dict | None = None, timeout: float = 5):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None,
                                 headers={"Content-Type": "application/json"})
    with _open(req, timeout) as r:
        return json.load(r)


def model_digest(endpoint: str, model: str) -> str:
    """Ollama only: digest of the local model, so the exact weights are recorded."""
    try:
        base = endpoint.split("/v1")[0]
        for m in _get(f"{base}/api/tags").get("models", []):
            if m.get("name") == model or m.get("model") == model:
                return m.get("digest", "")
    except Exception:  # noqa: BLE001
        pass
    return ""


def environment(endpoint: str, model: str) -> dict:
    """Everything needed to say which model, server and hardware produced a run."""
    base = endpoint.split("/v1")[0]
    env = {"platform": platform.platform(), "python": platform.python_version(), "machine": platform.machine(),
           "processor": platform.processor(), "endpoint": endpoint, "model": model,
           "model_digest": model_digest(endpoint, model)}
    for key, fn in (("ollama_version", lambda: _get(f"{base}/api/version").get("version")),
                    ("model_details", lambda: {k: v for k, v in _get(f"{base}/api/show", {"model": model}).items()
                                               if k in ("details", "model_info", "parameters", "modified_at")})):
        try:
            env[key] = fn()
        except Exception as e:  # noqa: BLE001
            env[key] = f"unavailable ({e})"
    if isinstance(env.get("model_details"), dict) and isinstance(env["model_details"].get("model_info"), dict):
        mi = env["model_details"]["model_info"]          # keep the short, useful keys only
        env["model_details"]["model_info"] = {k: v for k, v in mi.items()
                                              if any(t in k for t in ("parameter_count", "context_length", "architecture"))}
    try:
        env["gpu"] = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version,memory.total",
                                     "--format=csv,noheader"], capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception as e:  # noqa: BLE001
        env["gpu"] = f"unavailable ({e})"
    return env


def call_openai_compatible(endpoint: str, model: str, system: str, user: str, params: dict,
                           api_key: str | None, examples: list[dict] | None = None,
                           schema: dict | None = None) -> tuple[str, float]:
    """One chat completion. `examples` are worked user/assistant pairs placed before the finding;
    `schema` switches on schema-constrained decoding (Ollama structured outputs)."""
    fmt = ({"type": "json_schema", "json_schema": {"name": "verdict", "schema": schema, "strict": True}}
           if schema else {"type": "json_object"})
    body = {"model": model, "messages": [{"role": "system", "content": system}, *(examples or []),
                                          {"role": "user", "content": user}],
            "response_format": fmt, **params}
    req = urllib.request.Request(endpoint.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": f"Bearer {api_key}"} if api_key else {})})
    t0 = time.perf_counter()
    with _open(req, 600) as r:
        data = json.load(r)
    return data["choices"][0]["message"]["content"], time.perf_counter() - t0


def call_mock(rec: dict, version: str = "v1") -> tuple[str, float]:
    """Deterministic stand-in used by the tests; it is NOT a model."""
    base = {"verdict": "uncertain", "confidence": 0.0, "cwe": (rec["cwes"] or ["CWE-0"])[0],
            "explanation": "Mock backend: no model was called for this finding."}
    if version == "v3":
        return json.dumps({"flagged_line_role": "other", "untrusted_input": "unknown", "safe_handling": "none",
                           "attack_scenario": "none: mock backend", **base, "fix_description": "",
                           "patched_lines": "", "new_imports": ""}), 0.0
    return json.dumps({**base, "fix": {"description": "", "patched_lines": ""}}), 0.0


def parse(text: str, schema: dict = VERDICT_SCHEMA) -> tuple[dict | None, str]:
    import jsonschema
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as e:
        return None, f"invalid JSON: {e}"
    errs = [e.message for e in jsonschema.Draft7Validator(schema).iter_errors(obj)]
    return (obj, "") if not errs else (None, "; ".join(errs[:3]))


def run_triage(records: list[dict], out: Path, *, backend: str = "openai", endpoint: str = "http://127.0.0.1:11434/v1",
               model: str = "qwen2.5-coder:7b", params: dict | None = None, api_key: str | None = None,
               allow_hosted: bool = False, src_root: Path | None = None, dry_run: bool = False,
               run_label: str = "", progress=print, prompt_version: str = "v1") -> dict:
    """Triage every record; one JSONL line per call in `out`. Returns a small summary."""
    params = params or {"temperature": 0.0, "seed": 42}
    SYSTEM_PROMPT, schema = PROMPTS[prompt_version]  # noqa: N806 (shadows the v1 constant on purpose)
    examples = few_shot_messages(prompt_version)
    decode_schema = schema if prompt_version in CONSTRAINED else None
    if backend == "openai":
        check_privacy(endpoint, records, allow_hosted, src_root)
    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out.parent.mkdir(parents=True, exist_ok=True)
    digest = model_digest(endpoint, model) if backend == "openai" and not dry_run else backend
    valid, invalid_attempts, total_s, redacted = 0, 0, 0.0, 0
    t_start = time.perf_counter()
    with out.open("w", encoding="utf-8") as log:
        for i, rec in enumerate(records, 1):
            user, n_red = build_prompt_ex(rec, src_root)
            redacted += n_red
            if dry_run:
                log.write(json.dumps({"run_label": run_label, "finding": {k: rec[k] for k in ("file", "line", "cwes", "tools")},
                                      "system_prompt": SYSTEM_PROMPT, "few_shot": examples,
                                      "user_prompt": user, "redactions": n_red,
                                      "prompt_sha256": hashlib.sha256((SYSTEM_PROMPT + user).encode()).hexdigest()},
                                     ensure_ascii=False) + "\n")
                continue
            obj, err = None, ""
            for attempt in (1, 2):
                try:
                    if backend == "mock":
                        text, secs = call_mock(rec, prompt_version)
                    else:
                        text, secs = call_openai_compatible(endpoint, model, SYSTEM_PROMPT, user, params, api_key,
                                                            examples, decode_schema)
                except Exception as e:  # noqa: BLE001  (server error / timeout: logged, retried once)
                    text, secs = "", 0.0
                    obj, err = None, f"request failed: {e}"
                else:
                    obj, err = parse(text, schema)
                total_s += secs
                log.write(json.dumps({
                    "ts": dt.datetime.now(dt.timezone.utc).isoformat(), "run_id": run_id, "run_label": run_label,
                    "attempt": attempt, "finding": {k: rec[k] for k in ("file", "line", "cwes", "tools")},
                    "rules": rec.get("rules", []),
                    "backend": backend, "endpoint": endpoint if backend == "openai" else None,
                    "model": model if backend == "openai" else "mock", "model_digest": digest,
                    "params": params, "prompt_version": prompt_version, "system_prompt": SYSTEM_PROMPT,
                    "few_shot_sha256": hashlib.sha256(json.dumps(examples).encode()).hexdigest() if examples else "",
                    "constrained_decoding": decode_schema is not None, "user_prompt": user, "redactions": n_red,
                    "prompt_sha256": hashlib.sha256((SYSTEM_PROMPT + user).encode()).hexdigest(),
                    "raw_response": text, "parsed": obj, "valid": obj is not None, "error": err,
                    "latency_s": round(secs, 3)}, ensure_ascii=False) + "\n")
                log.flush()
                if obj is not None:
                    valid += 1
                    break
                invalid_attempts += 1
            el = time.perf_counter() - t_start
            eta = el / i * (len(records) - i)
            progress(f"  [{run_label} {i}/{len(records)}] {rec['file']}:{rec['line']} -> "
                     f"{obj['verdict'] if obj else 'INVALID'} ({secs:.1f}s, ~{eta / 60:.1f} min left)")
    return {"run_label": run_label, "records": len(records), "valid": valid, "invalid_attempts": invalid_attempts,
            "model_seconds": round(total_s, 2), "redactions": redacted, "dry_run": dry_run, "log": out.name,
            "prompt_version": prompt_version}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--findings", type=Path, required=True, help="merged-<split>.json from an evidence run")
    ap.add_argument("--root", type=Path, help="folder the finding paths are relative to (default: by split prefix)")
    ap.add_argument("--backend", choices=["openai", "mock"], default="openai")
    ap.add_argument("--endpoint", default="http://127.0.0.1:11434/v1")
    ap.add_argument("--model", default="qwen2.5-coder:7b")
    ap.add_argument("--api-key")
    ap.add_argument("--allow-hosted", action="store_true")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--dry-run", action="store_true", help="write the prompts that would be sent; call no model")
    ap.add_argument("--prompt", choices=sorted(PROMPTS), default="v1")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    records = json.loads(a.findings.read_text(encoding="utf-8"))[: a.limit]
    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = a.out or ROOT / "llm_logs" / f"{run_id}-{a.findings.stem}{'-dryrun' if a.dry_run else ''}.jsonl"
    summary = run_triage(records, out, backend=a.backend, endpoint=a.endpoint, model=a.model,
                         params={"temperature": a.temperature, "seed": a.seed}, api_key=a.api_key,
                         allow_hosted=a.allow_hosted, src_root=a.root, dry_run=a.dry_run, run_label=a.findings.stem,
                         prompt_version=a.prompt)
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
