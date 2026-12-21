"""Real-world check (cycle 4): do the engines report known, fixed CVEs in open-source Python projects?

For each CVE the parent of the official fix commit is the vulnerable version. The label is objective:
the lines of non-test .py files that the fix commit deletes or changes ("fix lines"). The folder that
holds the fixed file is scanned with Bandit, Semgrep (curated) and CodeQL through vulnreview.scan's
code; a CVE counts as detected when a merged record lies on a fix line. All other records in the
folder are counted too (alert volume in real code; they are not labelled).
Third-party code is fetched into a temporary folder and not stored; only the results are kept.

    python scripts/realworld_cve_scan.py --codeql ../ext/codeql/codeql
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from vulnreview import adapters as ad  # noqa: E402
from vulnreview.merge import merge, split_unmapped  # noqa: E402
from vulnreview.scan import scan_targets  # noqa: E402

CVES = [
    {"cve": "CVE-2022-22817", "project": "Pillow", "repo": "https://github.com/python-pillow/Pillow",
     "fix": "8531b01d6cdf0b70f256f93092caa2a5d91afc11", "cwe": "CWE-94",
     "summary": "ImageMath.eval evaluates arbitrary expressions with full builtins"},
    {"cve": "CVE-2022-0845", "project": "pytorch-lightning", "repo": "https://github.com/Lightning-AI/pytorch-lightning",
     "fix": "8b7a12c52e52a06408e9231647839ddb4665e8ae", "cwe": "CWE-94",
     "summary": "environment-variable defaults parsed with eval in the argparse utilities"},
    {"cve": "CVE-2023-0297", "project": "pyLoad", "repo": "https://github.com/pyload/pyload",
     "fix": "7d73ba7919e594d783b3411d7ddb87885aea782d", "cwe": "CWE-94",
     "summary": "pre-auth code injection: request parameter 'jk' passed to js2py eval_js (Click'n'Load)",
     # [Correction 22.12.2026] the fix adds js2py.disable_pyimport(); the only old lines it changes are two unrelated
     # imports (misc.py:4 and 9), so they cannot serve as label. The label is the vulnerable call and its caller.
     "sinks": {"src/pyload/core/utils/misc.py": [27], "src/pyload/core/threads/clicknload_thread.py": [159]}},
]


def git(*args, cwd: Path) -> str:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout


def fix_lines(work: Path, parent: str, fix: str) -> dict[str, set[int]]:
    """Old-side line numbers of non-test .py files that the fix deletes or changes."""
    diff = git("diff", "-U0", parent, fix, "--", "*.py", cwd=work)
    out, cur = {}, None
    for line in diff.splitlines():
        if line.startswith("--- "):
            cur = line[6:] if line.startswith("--- a/") else None
        elif line.startswith("@@") and cur and not re.search(r"(^|/)(tests?|Tests)/|test_", cur):
            m = re.match(r"@@ -(\d+)(?:,(\d+))? ", line)
            start, n = int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1)
            if n:
                out.setdefault(cur, set()).update(range(start, start + n))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--codeql")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = a.out or ROOT / "evidence" / f"realworld-{run_id}"
    (out / "raw").mkdir(parents=True, exist_ok=True)
    engines = ["bandit", "semgrep"] + (["codeql"] if a.codeql else [])
    table = ad.load_corrections()
    results = []
    for c in CVES:
        work = Path(tempfile.mkdtemp()) / c["project"]
        work.mkdir()
        git("init", "-q", cwd=work)
        git("fetch", "-q", "--depth", "2", c["repo"], c["fix"], cwd=work)
        parent = git("rev-parse", f"{c['fix']}^", cwd=work).strip()
        git("checkout", "-q", parent, cwd=work)
        changed = fix_lines(work, parent, c["fix"])
        labels = {k: set(v) for k, v in c["sinks"].items()} if "sinks" in c else changed
        folders = sorted({str(Path(f).parent) for f in labels})
        print(f"\n== {c['cve']} {c['project']} vulnerable={parent[:10]} fix lines={ {k: sorted(v) for k, v in labels.items()} }",
              flush=True)
        findings, info = scan_targets([work / d for d in folders], engines, ROOT / "rules/semgrep-python-security.yaml",
                                      a.codeql, out / "raw", Path(tempfile.mkdtemp()))
        mapped, unmapped = split_unmapped(findings)
        ad.apply_corrections(mapped, table)
        records = merge(mapped)
        by_name = {Path(d).name: d for d in folders}
        for r in records:     # scan_targets names files by the scanned folder's name; make them repository-relative
            head, _, rest = r["file"].partition("/")
            r["file"] = f"{by_name[head]}/{rest}" if head in by_name and by_name[head] != "." else rest or head
        hits = [r for r in records if r["line"] in labels.get(r["file"], set())]
        in_fixed_files = [r for r in records if r["file"] in labels]
        res = {**c, "vulnerable_commit": parent, "folders_scanned": folders,
               "py_files_scanned": sum(len(list((work / d).rglob("*.py"))) for d in folders),
               "fix_lines": {k: sorted(v) for k, v in changed.items()},
               "label_lines": {k: sorted(v) for k, v in labels.items()},
               "label_source": "vulnerable call (manual)" if "sinks" in c else "line changed by the fix",
               "detected": bool(hits), "hits": hits,
               "records_total": len(records), "records_in_fixed_files": len(in_fixed_files),
               "unmapped_findings": len(unmapped), "engine_runs": info}
        results.append(res)
        print(f"   detected={res['detected']} by {sorted({t for h in hits for t in h['tools']})}; "
              f"records in scanned folders {len(records)} ({len(in_fixed_files)} in the fixed file)", flush=True)
        for h in hits:
            print(f"   HIT {h['file']}:{h['line']} {h['rules']} {h['cwes']}", flush=True)
    (out / "results.json").write_text(json.dumps(results, indent=1))
    env = {"run_id": run_id, "engines": engines, "argv": " ".join(sys.argv),
           "repo_commit": subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True,
                                         text=True).stdout.strip()}
    (out / "env.json").write_text(json.dumps(env, indent=1))
    files = sorted(p for p in out.rglob("*") if p.is_file() and p.name != "SHA256SUMS")
    (out / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  "
                                            f"{p.relative_to(out).as_posix()}\n" for p in files))
    n = sum(r["detected"] for r in results)
    print(f"\nDetected {n} of {len(results)} CVEs at a label line. Evidence: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
