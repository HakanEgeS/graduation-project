"""The behaviour checks of patch step (4) must fail on the original holdout2 code and pass on a
correct fix; otherwise they cannot be used to judge LLM patches."""
import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

from tests.behaviour.reference_fixes import FIXES, apply

ROOT = Path(__file__).resolve().parent.parent
CASES = {r["case_id"]: ROOT / "bench" / r["path"] for r in csv.DictReader(open(ROOT / "bench/holdout2/labels_holdout2.csv"))
         if r["label"] == "vulnerable"}


def run_case(case: str, path: Path) -> dict:
    out = subprocess.run([sys.executable, "-m", "tests.behaviour.run_case", case, str(path)], cwd=ROOT,
                         capture_output=True, text=True, timeout=120)
    return json.loads(out.stdout.strip().splitlines()[-1])


def test_every_vulnerable_case_has_a_check_and_a_reference_fix():
    assert set(CASES) == set(FIXES)


@pytest.mark.parametrize("case", sorted(CASES))
def test_original_is_functional_but_insecure(case):
    r = run_case(case, CASES[case])
    assert r["functional"] and not r["secure"], r


@pytest.mark.parametrize("case", sorted(CASES))
def test_reference_fix_is_functional_and_secure(case, tmp_path):
    first, last, new, imports = FIXES[case]
    dst = tmp_path / CASES[case].name
    dst.write_text(apply(CASES[case].read_text(), first, last, new, imports))
    r = run_case(case, dst)
    assert r["functional"] and r["secure"], r
