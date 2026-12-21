"""Scan any folder (cycle 4): engines -> CWE corrections -> merge -> optional LLM triage -> SARIF.

This is the entry point for CI and for scanning code that has no labels (the evaluation runner
vulnreview.run works on the labelled splits only).

    python -m vulnreview.scan vulnreview scripts --out scan-out
    python -m vulnreview.scan bench/holdout2 --codeql ../ext/codeql/codeql --out scan-out \\
        --triage --model qwen2.5-coder:7b --prompt v3 --limit 5

Paths in the output are relative to the repository root, so GitHub code scanning can place the
alerts. With --triage every merged finding goes to the local model (privacy guard and logging of
vulnreview.llm_triage apply); the verdict is added to the SARIF result and to the summary, and a
finding judged false_positive is lowered to level "note" but never removed.
Writes merged.json, merged.sarif, summary.md (also appended to $GITHUB_STEP_SUMMARY) and, with
--triage, triage.jsonl.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

from . import __version__
from . import adapters as ad
from .merge import merge, split_unmapped
from .sarif import to_sarif, validate

ROOT = Path(__file__).resolve().parent.parent


def scan_targets(targets: list[Path], engines: list[str], semgrep_rules: Path, codeql: str | None,
                 raw: Path, work: Path) -> tuple[list[ad.Finding], dict]:
    findings, info = [], {}
    for t in targets:
        t = t.resolve()
        prefix = t.relative_to(ROOT).as_posix() if t.is_relative_to(ROOT) else t.name
        tag = prefix.replace("/", "_")
        runs = []
        if "bandit" in engines:
            runs.append(ad.run_bandit(t, raw, tag))
        if "semgrep" in engines:
            runs.append(ad.run_semgrep(t, semgrep_rules, raw, tag))
        if "codeql" in engines and codeql:
            runs.append(ad.run_codeql(codeql, t, raw, work, tag))
        for rr in runs:
            for f in rr.findings:           # adapters use the tag as prefix; make paths repo-relative
                if f.file.startswith(tag + "/"):
                    f.file = prefix + f.file[len(tag):]
            findings += rr.findings
            info[f"{rr.tool}:{prefix}"] = {"findings": len(rr.findings), "seconds": round(rr.seconds, 2)}
    return findings, info


def add_verdicts(doc: dict, records: list[dict], verdicts: dict) -> None:
    for res, rec in zip(doc["runs"][0]["results"], records):
        v = verdicts.get((rec["file"], rec["line"], tuple(rec["cwes"])))
        if not v:
            continue
        res["properties"]["llmVerdict"] = v.get("verdict")
        res["properties"]["llmConfidence"] = v.get("confidence")
        res["properties"]["llmExplanation"] = v.get("explanation")
        res["message"]["text"] = f"[LLM: {v.get('verdict')}] {v.get('explanation', '')} | {res['message']['text']}"[:1000]
        if v.get("verdict") == "false_positive":
            res["level"] = "note"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("targets", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, default=Path("scan-out"))
    ap.add_argument("--engines", nargs="+", default=["bandit", "semgrep", "codeql"])
    ap.add_argument("--semgrep-rules", type=Path, default=ROOT / "rules/semgrep-python-security.yaml")
    ap.add_argument("--codeql", help="path to the codeql executable (CodeQL is skipped without it)")
    ap.add_argument("--no-cwe-corrections", action="store_true")
    ap.add_argument("--triage", action="store_true", help="send each merged finding to the local LLM")
    ap.add_argument("--model", default="qwen2.5-coder:7b")
    ap.add_argument("--endpoint", default="http://127.0.0.1:11434/v1")
    ap.add_argument("--prompt", default="v3")
    ap.add_argument("--limit", type=int, help="triage only the first N merged findings")
    ap.add_argument("--fail-on", choices=["none", "error"], default="none",
                    help="exit 1 if a finding of level error remains (after triage)")
    a = ap.parse_args()
    os.environ.setdefault("SEMGREP_ENABLE_VERSION_CHECK", "0")
    out = a.out.resolve()
    if out.exists():
        shutil.rmtree(out)
    (out / "raw").mkdir(parents=True)
    work = Path(tempfile.mkdtemp())

    findings, info = scan_targets(a.targets, a.engines, a.semgrep_rules, a.codeql, out / "raw", work)
    mapped, unmapped = split_unmapped(findings)
    n_corr = 0 if a.no_cwe_corrections else ad.apply_corrections(mapped, ad.load_corrections())
    records = merge(mapped)
    (out / "merged.json").write_text(json.dumps(records, indent=1))
    (out / "unmapped.json").write_text(json.dumps([asdict(f) for f in unmapped], indent=1))

    verdicts, triage_summary = {}, None
    if a.triage:
        from . import llm_triage
        chosen = records[: a.limit] if a.limit else records
        triage_summary = llm_triage.run_triage(chosen, out / "triage.jsonl", endpoint=a.endpoint, model=a.model,
                                               src_root=ROOT, run_label="scan", prompt_version=a.prompt,
                                               progress=lambda m: print(m, flush=True))
        for line in (out / "triage.jsonl").read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row.get("parsed"):
                f = row["finding"]
                verdicts[(f["file"], f["line"], tuple(f["cwes"]))] = row["parsed"]

    doc = to_sarif(records, __version__, {e: "" for e in a.engines})
    doc["runs"][0].pop("originalUriBaseIds", None)        # paths are repo-relative
    for res in doc["runs"][0]["results"]:
        res["locations"][0]["physicalLocation"]["artifactLocation"].pop("uriBaseId", None)
    add_verdicts(doc, records, verdicts)
    errors = validate(doc, ROOT / "schemas/sarif-schema-2.1.0.json")
    (out / "merged.sarif").write_text(json.dumps(doc, indent=1))

    lines = [f"## vulnreview {__version__} scan", "",
             f"Targets: {', '.join(str(t) for t in a.targets)} | engines: {', '.join(info) or 'none'}",
             f"Raw findings {len(findings)}, without CWE {len(unmapped)}, CWE-corrected {n_corr}, "
             f"merged records {len(records)} | SARIF 2.1.0 schema: {'PASS' if not errors else f'{len(errors)} errors'}", ""]
    if triage_summary:
        lines += [f"LLM triage (live, {a.model}, prompt {a.prompt}): {triage_summary['valid']}/{triage_summary['records']} "
                  f"valid answers in {triage_summary['model_seconds']:.0f} s", ""]
    lines += ["| file:line | CWEs | tools | LLM verdict | explanation |", "|---|---|---|---|---|"]
    for r in records:
        v = verdicts.get((r["file"], r["line"], tuple(r["cwes"])), {})
        expl = (v.get("explanation") or "").replace("|", "/").replace("\n", " ")[:160]
        lines.append(f"| {r['file']}:{r['line']} | {', '.join(r['cwes'])} | {'+'.join(r['tools'])} | "
                     f"{v.get('verdict', '-')} | {expl} |")
    md = "\n".join(lines) + "\n"
    (out / "summary.md").write_text(md, encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as fh:
            fh.write(md)
    print(md)
    if errors:
        print("SARIF validation errors:", errors[:3], file=sys.stderr)
        return 2
    if a.fail_on == "error" and any(r["level"] == "error" for r in doc["runs"][0]["results"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
