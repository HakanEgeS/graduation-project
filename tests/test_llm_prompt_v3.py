"""Tests for prompt v3 (cycle 4): schema, worked examples, constrained decoding and patch fields."""
import json
from pathlib import Path

from vulnreview import llm_triage as lt

ROOT = Path(__file__).resolve().parent.parent
REC = {"file": "dev/vuln/v01_sqli.py", "line": 4, "cwes": ["CWE-89"], "tools": ["bandit"],
       "rules": ["bandit:B608"], "messages": ["[bandit] m"]}
FP_ANSWER = {"flagged_line_role": "import_or_definition", "untrusted_input": "unknown", "safe_handling": "none",
             "attack_scenario": "none: an import cannot be attacked.", "verdict": "false_positive",
             "confidence": 0.9, "cwe": "CWE-502", "explanation": "Line 1 only imports a module; no harm.",
             "fix_description": "", "patched_lines": "", "new_imports": ""}


def test_false_positive_with_empty_fix_is_valid():
    """The v2 failure ("fix": "") cannot happen with the flat v3 fix fields."""
    obj, err = lt.parse(json.dumps(FP_ANSWER), lt.VERDICT_SCHEMA_V3)
    assert obj is not None, err


def test_missing_attack_scenario_is_invalid():
    bad = {k: v for k, v in FP_ANSWER.items() if k != "attack_scenario"}
    obj, _ = lt.parse(json.dumps(bad), lt.VERDICT_SCHEMA_V3)
    assert obj is None


def test_worked_examples_come_from_dev_only_and_are_valid():
    msgs = lt.few_shot_messages("v3")
    assert len(msgs) == 2 * len(lt.FEW_SHOT_V3) == 8
    assert all((f.startswith("dev/")) for (f, _), _ in lt.FEW_SHOT_V3)
    for m in msgs[1::2]:
        obj, err = lt.parse(m["content"], lt.VERDICT_SCHEMA_V3)
        assert obj is not None, err
    verdicts = [a["verdict"] for _, a in lt.FEW_SHOT_V3]
    assert verdicts.count("true_positive") == verdicts.count("false_positive") == 2
    assert lt.few_shot_messages("v2") == []


def test_v3_request_uses_examples_and_json_schema(monkeypatch):
    sent = {}

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({"choices": [{"message": {"content": json.dumps(FP_ANSWER)}}]}).encode()

    def fake_open(req, timeout):
        sent.update(json.loads(req.data))
        return Resp()

    monkeypatch.setattr(lt, "_open", fake_open)
    monkeypatch.setattr(lt.json, "load", lambda r: json.loads(r.read()))
    text, _ = lt.call_openai_compatible("http://127.0.0.1:11434/v1", "m", "sys", "user", {"temperature": 0},
                                        None, lt.few_shot_messages("v3"), lt.VERDICT_SCHEMA_V3)
    assert sent["response_format"]["type"] == "json_schema"
    assert sent["response_format"]["json_schema"]["schema"] == lt.VERDICT_SCHEMA_V3
    assert [m["role"] for m in sent["messages"]] == ["system"] + ["user", "assistant"] * 4 + ["user"]
    assert json.loads(text)["verdict"] == "false_positive"


def test_mock_run_v3_is_logged_as_constrained(tmp_path):
    out = tmp_path / "log.jsonl"
    s = lt.run_triage([REC], out, backend="mock", src_root=ROOT / "bench", prompt_version="v3")
    row = json.loads(out.read_text().splitlines()[0])
    assert s["valid"] == 1 and row["constrained_decoding"] and row["few_shot_sha256"]


def test_patch_of_reads_all_prompt_versions():
    assert lt.patch_of({"fix": {"description": "d", "patched_lines": "x = 1"}}) == ("x = 1", "")
    assert lt.patch_of({"fix": ""}) == ("", "")
    assert lt.patch_of({"patched_lines": "y()", "new_imports": "import os"}) == ("y()", "import os")
