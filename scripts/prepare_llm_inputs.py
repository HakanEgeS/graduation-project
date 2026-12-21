"""Copy the merged SAST findings of one evidence run into experiments/llm_inputs/ and write
MANIFEST.sha256 (LF-normalised SHA-256 of every file the LLM experiment reads), so the
Windows run can prove it used exactly these inputs.

  python scripts/prepare_llm_inputs.py evidence/<run-id>                      # cycle 3 inputs
  python scripts/prepare_llm_inputs.py evidence/<run-id> --cycle4             # cycle 4 (prompt v3, holdout2)
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "experiments" / "llm_inputs"
SPLITS = ("dev", "holdout", "holdout_renamed", "securityeval")
SPLITS_C4 = ("dev", "holdout", "holdout2", "securityeval")


def h(p: Path) -> str:
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def main() -> None:
    ev = Path(sys.argv[1]).resolve()
    c4 = "--cycle4" in sys.argv
    out = ROOT / "experiments" / "llm_inputs_c4" if c4 else OUT
    out.mkdir(parents=True, exist_ok=True)
    files = []
    for s in (SPLITS_C4 if c4 else SPLITS):
        src = ev / "results" / f"merged-{s}.json"
        shutil.copy2(src, out / src.name)
        files.append(out / src.name)
        for rec in json.loads(src.read_text()):
            head, _, rest = rec["file"].partition("/")
            files.append(ROOT / "datasets/securityeval/cases" / rest if head == "securityeval" else ROOT / "bench" / rec["file"])
    for s in ("dev", "holdout"):                      # label opinion reads every benchmark file
        files += sorted((ROOT / "bench" / s).rglob("*.py")) + [ROOT / "bench" / s / f"labels_{s}.csv"]
    files += [ROOT / "vulnreview/llm_triage.py", ROOT / "vulnreview/llm_label_opinion.py"]
    if c4:   # prompt v3 builds its worked examples from the frozen cycle-3 dev inputs
        files += [OUT / "merged-dev.json"]
    files = sorted(set(files))
    (out / "MANIFEST.sha256").write_text("".join(f"{h(p)}  {p.relative_to(ROOT).as_posix()}\n" for p in files))
    (out / "SOURCE.txt").write_text(f"merged-*.json copied from evidence/{ev.name}/results/\n")
    print(f"{len(files)} files in manifest; inputs from {ev.name}")


if __name__ == "__main__":
    main()
