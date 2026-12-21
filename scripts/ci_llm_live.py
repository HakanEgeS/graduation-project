"""Live LLM triage inside GitHub Actions (cycle 4): the model runs on the runner's CPU through Ollama,
on findings produced by the scan job of the same workflow run. Writes the JSONL call log, the
environment (CPU, Ollama version, model digest) and a Markdown table to the run summary.

    python scripts/ci_llm_live.py scan-out/merged.json --model qwen2.5-coder:7b --limit 6 --out llm-live
"""
import argparse
import json
import os
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from vulnreview import llm_triage as lt  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("findings", type=Path)
    ap.add_argument("--model", default="qwen2.5-coder:7b")
    ap.add_argument("--endpoint", default="http://127.0.0.1:11434/v1")
    ap.add_argument("--limit", type=int, default=6)
    ap.add_argument("--prompt", default="v3")
    ap.add_argument("--out", type=Path, default=Path("llm-live"))
    ap.add_argument("--spread", action="store_true",
                    help="take --limit findings spread evenly over the list instead of the first ones")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    allrecs = json.loads(a.findings.read_text(encoding="utf-8"))
    if a.spread and len(allrecs) > a.limit:
        step = len(allrecs) / a.limit
        recs = [allrecs[int(i * step)] for i in range(a.limit)]
    else:
        recs = allrecs[: a.limit]
    env = lt.environment(a.endpoint, a.model)
    env.update({"runner": os.environ.get("RUNNER_NAME", "local"), "github_run_id": os.environ.get("GITHUB_RUN_ID"),
                "github_sha": os.environ.get("GITHUB_SHA"), "cpu_count": os.cpu_count(),
                "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    (a.out / "env.json").write_text(json.dumps(env, indent=1))
    print(f"LIVE triage of {len(recs)} findings with {a.model} on {platform.node()} ({os.cpu_count()} CPUs, no GPU)",
          flush=True)
    print(f"Ollama {env.get('ollama_version')}, model digest {str(env.get('model_digest'))[:19]}", flush=True)
    s = lt.run_triage(recs, a.out / "triage.jsonl", endpoint=a.endpoint, model=a.model, src_root=ROOT,
                      run_label="ci-live", prompt_version=a.prompt, progress=lambda m: print(m, flush=True))
    rows = [json.loads(l) for l in (a.out / "triage.jsonl").read_text(encoding="utf-8").splitlines()]
    final = {}
    for r in rows:
        final[(r["finding"]["file"], r["finding"]["line"], tuple(r["finding"]["cwes"]))] = r
    md = ["## Live LLM triage (GitHub-hosted runner, CPU only)", "",
          f"Model `{a.model}` (digest `{str(env.get('model_digest'))[:19]}`), Ollama {env.get('ollama_version')}, "
          f"prompt {a.prompt}, {s['valid']}/{s['records']} valid answers, {s['model_seconds']:.0f} s model time, "
          f"started {env['started_utc']}", "",
          "| finding | verdict | confidence | latency s | attack scenario | explanation |", "|---|---|---|---|---|---|"]
    for r in final.values():
        p = r["parsed"] or {}
        cell = lambda t: str(t or "").replace("|", "/").replace("\n", " ")[:180]  # noqa: E731
        md.append(f"| {r['finding']['file']}:{r['finding']['line']} | {p.get('verdict', 'INVALID')} | "
                  f"{p.get('confidence', '')} | {r['latency_s']} | {cell(p.get('attack_scenario'))} | "
                  f"{cell(p.get('explanation') or r['error'])} |")
    text = "\n".join(md) + "\n"
    (a.out / "summary.md").write_text(text, encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as fh:
            fh.write(text)
    print(text)
    return 0 if s["records"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
