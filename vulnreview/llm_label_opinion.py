"""LLM 'second opinion' on the benchmark labels (cycle 3, supplementary).

IMPORTANT: this is NOT an independent human label review. The planned human review
(scripts/label_review.py, commit fef39e8) could not be completed in this project. This
module only asks a local model to label each benchmark file blind, so that disagreements
with the author's labels can be listed and re-checked by hand. A model can share the
author's blind spots and can be wrong; its answers never change a label automatically.

Blinding: the model gets only the numbered code lines of one file, under a neutral case
number in a fixed shuffled order; the file name, folder (vuln/safe), the author's label,
CWE and lines are not sent. Secret-looking literals are redacted as in llm_triage.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import random
import time
from pathlib import Path

from .llm_triage import call_openai_compatible, check_privacy, redact

ROOT = Path(__file__).resolve().parent.parent

LABEL_SCHEMA = {
    "type": "object",
    "required": ["label", "cwe", "lines", "explanation"],
    "additionalProperties": False,
    "properties": {
        "label": {"enum": ["vulnerable", "safe"]},
        "cwe": {"type": "string", "pattern": "^(CWE-[0-9]+|none)$"},
        "lines": {"type": "array", "items": {"type": "integer", "minimum": 1}},
        "explanation": {"type": "string", "minLength": 10, "maxLength": 1200},
    },
}

SYSTEM_PROMPT = (
    "You are a secure code reviewer. You receive ONE short Python file. Decide whether it contains a "
    "security vulnerability. Judge only the code shown and treat function parameters and request data "
    "as attacker-controlled. Reply with ONE JSON object and nothing else, with keys: label "
    "('vulnerable' or 'safe'), cwe (the single best CWE id such as CWE-89, or 'none' when safe), "
    "lines (the line numbers from the untrusted source to the dangerous call; empty list when safe), "
    "explanation (2-4 sentences)."
)


def cases(splits=("dev", "holdout")) -> list[dict]:
    import csv
    out = []
    for s in splits:
        for r in csv.DictReader((ROOT / "bench" / s / f"labels_{s}.csv").open(newline="", encoding="utf-8")):
            out.append({"case_id": r["case_id"], "file": r["path"]})
    random.Random(2026).shuffle(out)                     # fixed order, unrelated to the case ids
    for i, c in enumerate(out, 1):
        c["blind_id"] = f"case-{i:02d}"
    return out


def prompt(c: dict) -> tuple[str, int]:
    lines = (ROOT / "bench" / c["file"]).read_text(encoding="utf-8").splitlines()
    body, n = [], 0
    for i, line in enumerate(lines, 1):
        t, k = redact(line)
        n += k
        body.append(f"{i:4d}  {t}")
    return f"{c['blind_id']}\n" + "\n".join(body) + "\n", n


def parse(text: str):
    import jsonschema
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as e:
        return None, f"invalid JSON: {e}"
    errs = [e.message for e in jsonschema.Draft7Validator(LABEL_SCHEMA).iter_errors(obj)]
    return (obj, "") if not errs else (None, "; ".join(errs[:3]))


def run(out: Path, endpoint: str, model: str, params: dict, digest: str, progress=print) -> dict:
    check_privacy(endpoint, [{"file": c["file"]} for c in cases()], allow_hosted=False)
    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    cs, valid, t0 = cases(), 0, time.perf_counter()
    with out.open("w", encoding="utf-8") as log:
        for i, c in enumerate(cs, 1):
            user, n_red = prompt(c)
            for attempt in (1, 2):
                try:
                    text, secs = call_openai_compatible(endpoint, model, SYSTEM_PROMPT, user, params, None)
                    obj, err = parse(text)
                except Exception as e:  # noqa: BLE001
                    text, secs, obj, err = "", 0.0, None, f"request failed: {e}"
                log.write(json.dumps({
                    "ts": dt.datetime.now(dt.timezone.utc).isoformat(), "run_id": run_id, "run_label": "label_opinion",
                    "attempt": attempt, "case_id": c["case_id"], "blind_id": c["blind_id"], "model": model,
                    "model_digest": digest, "params": params, "system_prompt": SYSTEM_PROMPT, "user_prompt": user,
                    "redactions": n_red, "prompt_sha256": hashlib.sha256((SYSTEM_PROMPT + user).encode()).hexdigest(),
                    "raw_response": text, "parsed": obj, "valid": obj is not None, "error": err,
                    "latency_s": round(secs, 3)}, ensure_ascii=False) + "\n")
                log.flush()
                if obj is not None:
                    valid += 1
                    break
            eta = (time.perf_counter() - t0) / i * (len(cs) - i)
            progress(f"  [label_opinion {i}/{len(cs)}] {c['blind_id']} -> {obj['label'] if obj else 'INVALID'} "
                     f"(~{eta / 60:.1f} min left)")
    return {"run_label": "label_opinion", "records": len(cs), "valid": valid, "log": out.name}
