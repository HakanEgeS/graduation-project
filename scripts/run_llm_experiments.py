"""Cycle-3 LLM experiment: ONE command that runs every planned LLM run and packs the evidence.

Run from the repository root, with Ollama running and the model pulled:

    ollama pull qwen2.5-coder:7b
    python scripts/run_llm_experiments.py            # full experiment (about 30-60 min on a 8 GB GPU)
    python scripts/run_llm_experiments.py --quick    # 2 findings per run, to check the set-up first
    python scripts/run_llm_experiments.py --prompt v2   # second, pre-registered prompt (about 10 min)
    ollama pull qwen2.5-coder:14b
    python scripts/run_llm_experiments.py --prompt v3   # cycle 4: pre-registered prompt v3, 7B then 14B

If it is interrupted, continue with:  python scripts/run_llm_experiments.py --resume evidence/llm-<id>

What it does
 1. Checks Python, jsonschema, the Ollama server, the model, the repository commit and the
    SHA-256 of every input (experiments/llm_inputs/MANIFEST.sha256); fetches SecurityEval at the
    pinned commit if it is missing.
 2. Records the environment: OS, CPU, GPU (nvidia-smi), Ollama version, model digest,
    quantisation and parameter count.
 3. Runs the plan below. Every model call is logged (prompt, response, parameters, latency).
 4. Writes SHA256SUMS and a zip of the evidence folder. Send the zip for analysis.

The SAST inputs (merged-*.json) were produced by vulnreview.run in the evidence run named in
experiments/llm_inputs/SOURCE.txt; the prompt wording was frozen in cycle 2 (llm_triage.SYSTEM_PROMPT)
and is not tuned on the holdout or SecurityEval splits.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import platform
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
INPUTS = ROOT / "experiments" / "llm_inputs"
INPUTS_C4 = ROOT / "experiments" / "llm_inputs_c4"     # cycle 4 (prompt v3): adds holdout2

#        name                     input split        temperature seed
PLAN = [("dev_t0_s42",             "dev",             0.0, 42),   # development split (reported separately)
        ("holdout_t0_s42",         "holdout",         0.0, 42),   # main result
        ("holdout_t0_s42_repeat",  "holdout",         0.0, 42),   # same settings again: determinism
        ("holdout_renamed_t0_s42", "holdout_renamed", 0.0, 42),   # identifiers renamed: robustness
        ("securityeval_t0_s42",    "securityeval",    0.0, 42),   # external public set
        ("holdout_t07_s1",         "holdout",         0.7, 1),    # sampled runs: explanation consistency
        ("holdout_t07_s2",         "holdout",         0.7, 2),
        ("holdout_t07_s3",         "holdout",         0.7, 3)]
# Prompt v2 (docs/llm_prompt_v2.md): one pass per split, same inputs and settings, no sampled runs.
PLAN_V2 = [("dev_v2_t0_s42",             "dev",             0.0, 42),
           ("holdout_v2_t0_s42",         "holdout",         0.0, 42),
           ("holdout_renamed_v2_t0_s42", "holdout_renamed", 0.0, 42),
           ("securityeval_v2_t0_s42",    "securityeval",    0.0, 42)]


def plan_v3(tag: str, first: bool) -> list[tuple[str, str, float, int]]:
    """Prompt v3 (docs/llm_prompt_v3.md). holdout2 is the main split; the repeat run (determinism)
    is done for the first model only."""
    plan = [(f"dev_v3_{tag}", "dev", 0.0, 42),                 # design check (few-shot examples come from dev)
            (f"holdout2_v3_{tag}", "holdout2", 0.0, 42),       # MAIN result
            (f"holdout_v3_{tag}", "holdout", 0.0, 42),         # secondary, not blind for v3
            (f"securityeval_v3_{tag}", "securityeval", 0.0, 42)]   # recall loss on public data
    if first:
        plan.insert(2, (f"holdout2_v3_{tag}_repeat", "holdout2", 0.0, 42))
    return plan


def model_tag(model: str) -> str:
    return model.split(":")[-1].replace(".", "_") if ":" in model else model.replace(".", "_")


def say(log, *parts):
    line = " ".join(str(p) for p in parts)
    print(line, flush=True)
    if log:
        log.write(line + "\n")
        log.flush()


def norm_hash(p: Path) -> str:
    """SHA-256 of the file with CRLF normalised to LF (Windows checkouts may convert line endings)."""
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def git(*args) -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception as e:  # noqa: BLE001
        return f"unavailable ({e})"


def fail(msg: str) -> None:
    print("\nSTOPPED: " + msg, flush=True)
    raise SystemExit(1)


def preflight(a, log) -> dict:
    if sys.version_info < (3, 10):
        fail(f"Python 3.10 or newer is needed (found {platform.python_version()}).")
    try:
        import jsonschema  # noqa: F401
    except ImportError:
        fail("Package 'jsonschema' is missing. Run:  python -m pip install jsonschema")
    base = a.endpoint.split("/v1")[0]
    try:
        from vulnreview.llm_triage import _get
        models = [m.get("name") for m in _get(f"{base}/api/tags", timeout=10).get("models", [])]
    except Exception as e:  # noqa: BLE001
        fail(f"Ollama is not reachable at {base} ({e}). Start the Ollama app (or run 'ollama serve') and retry.")
    for m in a.models:
        if m not in models and f"{m}:latest" not in models:
            fail(f"Model {m} is not installed in Ollama (installed: {models}). Run:  ollama pull {m}")
    say(log, f"OK  Ollama at {base}, model(s) {', '.join(a.models)} installed")

    if not (ROOT / "datasets/securityeval/cases").exists() and not a.skip_securityeval:
        say(log, "..  SecurityEval cases missing: fetching the pinned commit with git (one-off) ...")
        r = subprocess.run([sys.executable, str(ROOT / "scripts/fetch_securityeval.py"),
                            "--out", str(ROOT / "datasets/securityeval")], cwd=ROOT, capture_output=True, text=True)
        say(log, "   ", (r.stdout or r.stderr).strip()[-300:])
        if r.returncode != 0:
            fail("Could not fetch SecurityEval (is git installed?). Retry, or add --skip-securityeval.")

    bad, n = [], 0
    for line in (a.inputs / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines():
        h, rel = line.split("  ", 1)
        if a.skip_securityeval and rel.startswith("datasets/securityeval"):
            continue
        p = ROOT / rel
        n += 1
        if not p.exists() or norm_hash(p) != h:
            bad.append(rel)
    if bad:
        fail(f"{len(bad)} input file(s) differ from the manifest, e.g. {bad[:3]}. Run 'git pull' and "
             "make sure the repository is not modified.")
    say(log, f"OK  {n} input files match {a.inputs.relative_to(ROOT).as_posix()}/MANIFEST.sha256")

    from vulnreview.llm_triage import environment
    env = environment(a.endpoint, a.model)
    env.update({"repo_commit": git("rev-parse", "HEAD"),
                "repo_dirty": bool(git("status", "--porcelain", "--", "vulnreview", "scripts", "bench", "experiments")),
                "argv": " ".join(sys.argv), "started_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
                "cpu_count": __import__("os").cpu_count()})
    try:
        import ctypes  # total RAM on Windows

        class MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("a", ctypes.c_ulonglong * 6)]
        ms = MS()
        ms.dwLength = ctypes.sizeof(MS)
        if hasattr(ctypes, "windll") and ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)):
            env["ram_gb"] = round(ms.ullTotalPhys / 2**30, 1)
    except Exception:  # noqa: BLE001
        pass
    say(log, f"OK  GPU: {env.get('gpu')} | Ollama {env.get('ollama_version')} | digest {str(env.get('model_digest'))[:16]}")
    return env


def main() -> int:
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:  # noqa: BLE001
        pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="qwen2.5-coder:7b")
    ap.add_argument("--endpoint", default="http://127.0.0.1:11434/v1")
    ap.add_argument("--quick", action="store_true", help="2 findings per run, to test the set-up")
    ap.add_argument("--resume", type=Path, help="evidence/llm-<id> folder of an interrupted run")
    ap.add_argument("--skip-securityeval", action="store_true")
    ap.add_argument("--skip-label-opinion", action="store_true")
    ap.add_argument("--prompt", choices=["v1", "v2", "v3"], default="v1",
                    help="v2 = pre-registered second prompt (docs/llm_prompt_v2.md); runs PLAN_V2 only; "
                         "v3 = cycle-4 prompt (docs/llm_prompt_v3.md) on every model in --models")
    ap.add_argument("--models", nargs="+", help="prompt v3 only (default: qwen2.5-coder:7b qwen2.5-coder:14b)")
    a = ap.parse_args()
    if a.prompt == "v3":
        a.models = a.models or ["qwen2.5-coder:7b", "qwen2.5-coder:14b"]
        a.inputs = INPUTS_C4
        a.skip_label_opinion = True
    else:
        a.models = [a.model]
        a.inputs = INPUTS

    from vulnreview import llm_label_opinion, llm_triage

    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = (ROOT / a.resume).resolve() if a.resume else \
        ROOT / "evidence" / f"llm-{run_id}{'-' + a.prompt if a.prompt != 'v1' else ''}{'-quick' if a.quick else ''}"
    logs = out / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    console = (out / "console.log").open("a", encoding="utf-8")
    say(console, f"\n=== vulnreview LLM experiment {out.name}  ({dt.datetime.now().isoformat(timespec='seconds')})")
    a.model = a.models[0]
    env = preflight(a, console)
    env_file = out / ("env.json" if not a.resume else f"env-resume-{run_id}.json")
    env_file.write_text(json.dumps(env, indent=1, ensure_ascii=False), encoding="utf-8")

    summary_path = out / "summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {"runs": {}}
    if a.prompt == "v2":
        a.skip_label_opinion = True
    try:
        for mi, model in enumerate(a.models):
            if a.prompt == "v3":
                plan = plan_v3(model_tag(model), first=(mi == 0))
                tag_env = llm_triage.environment(a.endpoint, model)
                (out / f"env-{model_tag(model)}.json").write_text(json.dumps(tag_env, indent=1, ensure_ascii=False),
                                                                encoding="utf-8")
            else:
                plan = PLAN_V2 if a.prompt == "v2" else PLAN
            plan = [p for p in plan if not (a.skip_securityeval and p[1] == "securityeval")]
            if all((logs / f"{p[0]}.done").exists() for p in plan):
                say(console, f"--  {model}: all runs already done, skipped")
                continue
            say(console, f"..  warm-up call for {model} (loads the model into memory; not part of the results)")
            t = time.perf_counter()
            try:
                llm_triage.call_openai_compatible(a.endpoint, model, "Reply with {}", "{}", {"temperature": 0, "seed": 0}, None)
            except Exception as e:  # noqa: BLE001
                fail(f"warm-up call failed: {e}")
            say(console, f"OK  warm-up {time.perf_counter() - t:.1f}s")
            if a.prompt == "v3":    # schema-constrained decoding must be supported by this Ollama version
                rec0 = json.loads((a.inputs / "merged-dev.json").read_text(encoding="utf-8"))[0]
                try:
                    text, _ = llm_triage.call_openai_compatible(
                        a.endpoint, model, llm_triage.SYSTEM_PROMPT_V3, llm_triage.build_prompt(rec0),
                        {"temperature": 0, "seed": 0}, None, None, llm_triage.VERDICT_SCHEMA_V3)
                    obj, err = llm_triage.parse(text, llm_triage.VERDICT_SCHEMA_V3)
                except Exception as e:  # noqa: BLE001
                    obj, err = None, str(e)
                if obj is None:
                    fail(f"structured-output check failed for {model} ({err[:200]}). Update Ollama and retry.")
                say(console, "OK  structured output (json_schema) supported")
            for name, split, temp, seed in plan:
                if (logs / f"{name}.done").exists():
                    say(console, f"--  {name}: already done, skipped")
                    continue
                records = json.loads((a.inputs / f"merged-{split}.json").read_text(encoding="utf-8"))
                if a.quick:
                    records = records[:2]
                say(console, f"\n>>> {name}: {len(records)} findings, model {model}, temperature {temp}, seed {seed}")
                t = time.perf_counter()
                s = llm_triage.run_triage(records, logs / f"{name}.jsonl", endpoint=a.endpoint, model=model,
                                          params={"temperature": temp, "seed": seed}, run_label=name,
                                          progress=lambda m: say(console, m), prompt_version=a.prompt)
                s.update({"split": split, "model": model, "wall_seconds": round(time.perf_counter() - t, 1)})
                summary["runs"][name] = s
                summary_path.write_text(json.dumps(summary, indent=1), encoding="utf-8")
                (logs / f"{name}.done").write_text("ok\n")
                say(console, f"OK  {name}: {s['valid']}/{s['records']} valid in {s['wall_seconds'] / 60:.1f} min")
        if not a.skip_label_opinion and not (logs / "label_opinion.done").exists():
            say(console, "\n>>> label_opinion: blind model labels for the 44 benchmark files (supplementary)")
            t = time.perf_counter()
            s = llm_label_opinion.run(logs / "label_opinion.jsonl", a.endpoint, a.model,
                                      {"temperature": 0.0, "seed": 42}, env.get("model_digest", ""),
                                      progress=lambda m: say(console, m)) if not a.quick else {"skipped": "quick"}
            s["wall_seconds"] = round(time.perf_counter() - t, 1)
            summary["runs"]["label_opinion"] = s
            summary_path.write_text(json.dumps(summary, indent=1), encoding="utf-8")
            (logs / "label_opinion.done").write_text("ok\n")
    except KeyboardInterrupt:
        say(console, f"\nINTERRUPTED. Continue later with:\n  python scripts/run_llm_experiments.py --resume "
                     f"{out.relative_to(ROOT).as_posix()}")
        return 130

    summary["finished_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
    summary_path.write_text(json.dumps(summary, indent=1), encoding="utf-8")
    shutil.copy2(a.inputs / "MANIFEST.sha256", out / "inputs-MANIFEST.sha256")
    console.close()
    files = sorted(p for p in out.rglob("*") if p.is_file() and p.name != "SHA256SUMS")
    (out / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  "
                                            f"{p.relative_to(out).as_posix()}\n" for p in files), encoding="utf-8")
    zpath = out.with_suffix(".zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.rglob("*")):
            if p.is_file():
                z.write(p, f"{out.name}/{p.relative_to(out).as_posix()}")
    print(f"\nDONE. Send this file for analysis:\n  {zpath}\n({zpath.stat().st_size / 1e6:.1f} MB)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
