"""Tests for the LLM privacy guard and call logging (vulnreview.llm_triage)."""
import json
from pathlib import Path

import pytest

from vulnreview import llm_triage as lt

ROOT = Path(__file__).resolve().parent.parent
REC = {"file": "dev/vuln/v01_sqli.py", "line": 4, "cwes": ["CWE-89"], "tools": ["bandit"],
       "rules": ["bandit:B608"], "messages": ["[bandit] m"]}


def test_local_endpoint_always_allowed(tmp_path):
    rec = dict(REC, file="secret.py")
    lt.check_privacy("http://localhost:11434/v1", [rec], allow_hosted=False, src_root=tmp_path)


def test_hosted_endpoint_refused_without_flag():
    with pytest.raises(SystemExit):
        lt.check_privacy("https://api.example.com/v1", [REC], allow_hosted=False, src_root=ROOT / "bench")


def test_hosted_endpoint_allowed_for_public_benchmark_code():
    lt.check_privacy("https://api.example.com/v1", [REC], allow_hosted=True, src_root=ROOT / "bench")


def test_hosted_endpoint_refused_for_private_code_even_in_a_dev_folder(tmp_path):
    (tmp_path / "dev").mkdir()
    (tmp_path / "dev" / "app.py").write_text("x = 1\n")
    with pytest.raises(SystemExit):
        lt.check_privacy("https://api.example.com/v1", [dict(REC, file="dev/app.py")],
                         allow_hosted=True, src_root=tmp_path)


def test_every_call_is_logged_with_parameters(tmp_path, monkeypatch):
    findings = tmp_path / "merged.json"
    findings.write_text(json.dumps([REC]))
    out = tmp_path / "log.jsonl"
    monkeypatch.setattr("sys.argv", ["llm_triage", "--findings", str(findings), "--root", str(ROOT / "bench"),
                                     "--backend", "mock", "--out", str(out)])
    lt.main()
    entry = json.loads(out.read_text().splitlines()[0])
    for key in ("model", "model_digest", "params", "system_prompt", "user_prompt", "prompt_sha256",
                "raw_response", "parsed", "valid", "latency_s"):
        assert key in entry
    assert entry["params"] == {"temperature": 0.0, "seed": 42} and entry["valid"] is True


def test_secret_literals_are_redacted_but_their_presence_is_kept():
    line, n = lt.redact('password = "hunter2hunter2"')
    assert n == 1 and "hunter2" not in line and "<REDACTED-SECRET len=14>" in line
    line, n = lt.redact('k = "AKIAIOSFODNN7EXAMPLE"')
    assert n == 1 and "AKIA" not in line


def test_ordinary_literals_are_not_redacted():
    for s in ('q = "SELECT id FROM t WHERE a = 1 AND b = 2"', 'resp.set_cookie("sid", "abc123", secure=False)'):
        assert lt.redact(s) == (s, 0)


def test_source_paths_resolve_by_split_prefix():
    assert lt.resolve_source("holdout/vuln/h01_xxe_lxml.py") == ROOT / "bench/holdout/vuln/h01_xxe_lxml.py"
    assert lt.resolve_source("securityeval/CWE-089/a.py") == ROOT / "datasets/securityeval/cases/CWE-089/a.py"


def test_dry_run_calls_no_model_and_logs_prompts(tmp_path, monkeypatch):
    monkeypatch.setattr(lt, "call_openai_compatible", lambda *a, **k: (_ for _ in ()).throw(AssertionError("called")))
    s = lt.run_triage([REC], tmp_path / "d.jsonl", dry_run=True, progress=lambda m: None)
    row = json.loads((tmp_path / "d.jsonl").read_text())
    assert s["dry_run"] and "user_prompt" in row and "raw_response" not in row


def test_non_python_files_are_refused(tmp_path):
    (tmp_path / "x.txt").write_text("secret")
    with pytest.raises(SystemExit):
        lt.read_snippet(dict(REC, file="x.txt"), tmp_path)


def test_label_opinion_prompt_is_blind():
    from vulnreview import llm_label_opinion as lo
    for c in lo.cases():
        p, _ = lo.prompt(c)
        assert "vuln" not in p.split("\n")[0] and c["case_id"] not in p and c["file"] not in p


def test_secrets_quoted_in_tool_messages_are_redacted():
    rec = dict(REC, messages=["[bandit] Possible hardcoded password: 'SuperSecret123!'"])
    prompt, n = lt.build_prompt_ex(rec)
    assert "SuperSecret123!" not in prompt and n >= 1


def test_secret_in_comparison_is_redacted():
    line, n = lt.redact('    if password == "myPa55word":')
    assert n == 1 and "myPa55word" not in line
