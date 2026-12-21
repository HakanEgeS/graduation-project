"""Exploratory (after the pre-registered analysis): patch step (3) re-scans with Bandit and Semgrep only, so a finding
that only CodeQL reported disappears by construction. This script re-scans every compiling holdout2 patch with CodeQL.

    python scripts/recheck_patches_codeql.py evidence/llm-<id>-v3 --codeql <path>/codeql
"""
import argparse, json, py_compile, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from analyse_llm_results import apply_patch  # noqa: E402
from vulnreview import adapters as ad  # noqa: E402
from vulnreview.llm_triage import patch_of, resolve_source  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("folder", type=Path)
ap.add_argument("--codeql", required=True)
a = ap.parse_args()
res = json.loads((a.folder / "analysis/llm_analysis.json").read_text(encoding="utf-8"))
out = {}
for run, p in res["patches_by_run"].items():
    calls = {}
    for line in (a.folder / f"logs/{run}.jsonl").read_text(encoding="utf-8").splitlines():
        c = json.loads(line)
        if c["parsed"] and c["parsed"]["verdict"] == "true_positive":
            calls.setdefault(f"{c['finding']['file']}:{c['finding']['line']}", []).append(c)
    work, rows, used = Path(tempfile.mkdtemp()) / "patched", [], {}
    work.mkdir()
    for r in p["rows"]:
        i = used.get(r["finding"], 0)
        used[r["finding"]] = i + 1
        c = calls[r["finding"]][i]
        rules = [x.split(":", 1)[1] for x in c["rules"] if x.startswith("codeql:")]
        row = {"finding": r["finding"], "rules": c["rules"], "codeql_only": all(x.startswith("codeql:") for x in c["rules"]),
               "passes_1_to_3": bool(r.get("passes_1_to_3")), "passes_1_to_4": bool(r.get("passes_1_to_4")), "codeql_rules": rules}
        fix, imp = patch_of(c["parsed"])
        if r.get("compiles"):
            row["file"] = f"p{len(rows):02d}.py"
            (work / row["file"]).write_text(apply_patch(resolve_source(c["finding"]["file"]), c["finding"]["line"], fix, imp))
            py_compile.compile(str(work / row["file"]), cfile=str(work.parent / "x.pyc"), doraise=True)
        rows.append(row)
    raw = Path(tempfile.mkdtemp())
    found = {}
    for f in ad.run_codeql(a.codeql, work, raw, Path(tempfile.mkdtemp()), "patched").findings:
        found.setdefault(Path(f.file).name, set()).add(f.rule_id)
    for row in rows:
        row["codeql_after"] = sorted(found.get(row.get("file"), []))
        row["codeql_finding_still_there"] = bool(set(row["codeql_rules"]) & set(row["codeql_after"]))
    ok3 = [x for x in rows if x["passes_1_to_3"]]
    out[run] = {"n": len(rows), "passes_1_to_3": len(ok3),
                "passes_1_to_3_incl_codeql": sum(not x["codeql_finding_still_there"] for x in ok3),
                "passes_1_to_4_incl_codeql": sum(x["passes_1_to_4"] and not x["codeql_finding_still_there"] for x in rows),
                "codeql_only_records": sum(x["codeql_only"] for x in rows), "rows": rows}
    print(run, {k: v for k, v in out[run].items() if k != "rows"})
    for x in rows:
        if x["codeql_finding_still_there"]:
            print("   still reported:", x["finding"], x["codeql_rules"], "| passed 1-3:", x["passes_1_to_3"], "1-4:", x["passes_1_to_4"])
(a.folder / "analysis/patches_codeql_recheck.json").write_text(json.dumps(out, indent=1))
