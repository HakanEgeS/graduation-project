# Handoff note – state of the project on 21.12.2026

For a new assistant session: read this file first. It replaces a very long earlier conversation.

## Who and what

- **Student:** Hakan Ege Sarıçayır, school number 220706031, Maltepe University, Software Engineering,
  course SE 401-01 (graduation project, two semesters). GitHub: `HakanEgeS`.
- **Supervisor:** Prof. Dr. Asaf Varol.
- **Project:** AI-Powered Vulnerability Detection and Secure Code Review System (this repository).
- **Language:** the student writes in Turkish; reports, code, commits and docs are in English.

## Working rules agreed with the student

- **No AI attribution in commits:** never add `Co-Authored-By: Claude` or `Claude-Session` trailers.
- **Honesty conventions in reports:** negative results are reported as they are; post-hoc analyses are
  labelled "exploratory"; corrections are marked `[Correction]`; new rows `[CN]`; values the student
  must confirm are highlighted yellow. Never state that the student did or checked something he did not.
- **Report file name:** `SE401-Report#N-220706031.HakanEge.Saricayir.docx`. Only the .docx is uploaded
  to Blackboard; the demo video is linked (Google Drive) inside the report.
- **Reports are cumulative:** each one is built on the submitted previous .docx (see `tools/README.md`).
  The student must upload the previous submitted .docx in the new session.
- **LLM experiments run on the student's own PC** (Windows 11, Ryzen 9 7900, 32 GB, RTX 4060 8 GB,
  Ollama, `qwen2.5-coder:7b`) with one command (`docs/run_llm_on_windows.md`); he uploads the evidence
  zip; analysis runs in the Linux environment. Before `git pull` on his PC, local copies of evidence
  folders that were later committed must be moved aside, or the pull fails.

## Reports so far

| Report | Submitted | Grade | Notes |
|---|---|---|---|
| #1 | Oct 2026 | 94/100 | baseline pipeline (Bandit + Semgrep), 22 feedback items |
| #2 | 17.11.2026 | 98/100 (evaluated 04.12.2026) | CodeQL, SARIF, CWE logic, frozen holdout, SecurityEval; 12 items for #3 |
| #3 | 09.12.2026 | 97/100 (evaluated 21.12.2026) | 6 items for #4 (below) |
| #4 | due **23.12.2026** | – | cycle-4 state below |

Report #2 evaluation items for #3 and their outcome: (1) independent label review – **not done**
(no reviewer; blind model second opinion as a supplement, κ = 0.552); (2) real LLM experiments – done;
(3) O3 FP reduction ≥ 50 % with ≤ 5 pp recall loss – evaluated, **not met**; (4) LLM logging – done;
(5) explanation consistency/accuracy – done (author rating mean 1.46/2, single rater); (6) flow labels –
done; (7) FP/FN root causes – done; (8) CWE corrections – done; (9) privacy – done (a gap was found and
fixed on 05.12.2026, commit f03b9ea); (10) demo video – done; (11) GitHub evidence – done; (12) feedback
table – done.

## Key results (Report #3)

- SAST run `evidence/20261204T150256Z`: holdout union recall 0.882 (15/17), record precision 0.571 (sink)
  → 0.857 (flow); SecurityEval file-level recall 0.661 (80/121).
- LLM run 1 `evidence/llm-20261204T172620Z` (prompt v1, 388 calls): every finding judged true_positive,
  confidence 1.0 → 0 % FP reduction. Run 2 `evidence/llm-20261204T175956Z-v2` (pre-registered prompt v2,
  `docs/llm_prompt_v2.md`, 204 calls): 0 % under the pre-registered reading (its false_positive answers
  broke the schema with `"fix": ""`); exploratory lenient reading 4 → 2 FP records, equal to the non-LLM
  "drop Bandit import warnings" filter. Patches: v1 14/24, v2 18/24 pass compile + re-scan (target 80 %).
- Holdout has only 4 false-positive records at flow level – too small to measure O3 well.

## Plan for Report #4 (from Report #3, Section 09)

1. Second frozen holdout (`bench/holdout2`, ≥ 20 cases, ≥ 10 safe look-alikes), committed before any scan.
2. Triage v3, pre-registered: schema that allows an empty fix, few-shot examples from dev only, and a
   larger-model comparison (e.g. 14B with partial GPU offload); compare with the import-warning filter.
3. Patch check step (4): behaviour tests per patched case; O4 target ≥ 80 %.
4. GitHub Actions workflow running the scanners and uploading SARIF (carried over from Report #3).
5. Scan of 3 real open-source Python projects with known CVE fixes.

## Rebuilding the Linux environment

```bash
git clone https://github.com/HakanEgeS/graduation-project repo && cd repo
pip install -r requirements.txt            # bandit 1.9.4, semgrep 1.182.1, cwe2 3.0.0, jsonschema, pytest
git clone https://github.com/semgrep/semgrep-rules.git ../ext/semgrep-rules && git -C ../ext/semgrep-rules checkout 16b9e6d
python scripts/curate_semgrep_rules.py ../ext/semgrep-rules/python    # writes rules/semgrep-python-security.yaml (not committed)
python scripts/fetch_securityeval.py       # datasets/securityeval/cases (git-ignored; no licence)
# CodeQL CLI bundle 2.27.4 from github.com/github/codeql-action/releases into ../ext/codeql
export SEMGREP_ENABLE_VERSION_CHECK=0      # otherwise Semgrep hangs behind the proxy
python -m pytest -q                        # 26 tests
python -m vulnreview.run --splits dev holdout holdout_renamed securityeval --repeat 5 \
  --semgrep-rules rules/semgrep-python-security.yaml --semgrep-full ../ext/semgrep-rules/python --codeql ../ext/codeql/codeql
```

Notes: never `git stash` while a run is writing evidence; tag and release pushes were refused from the
assistant environment (branch pushes work; the student creates tags/releases in the web UI);
`evidence/llm-*` folders are stored byte-exact (`.gitattributes`), with the original zips beside them.

## Where things are

- Methods: `docs/` (evaluation protocol, flow labels, rule curation, non-CWE findings, root-cause
  analysis, LLM protocol, prompt v2 pre-registration, Windows LLM guide).
- LLM tooling: `vulnreview/llm_triage.py`, `vulnreview/llm_label_opinion.py`,
  `scripts/run_llm_experiments.py`, `scripts/analyse_llm_results.py`, inputs in `experiments/llm_inputs/`.
- Report and video builders: `tools/` (see `tools/README.md`).
- Demo video (Report #3): Google Drive link in Report #3, Section 09.

## Cycle 4 state (21.12.2026)

Report #3 evaluation items for #4: (1) FP reduction ≥ 50 %; (2) patches ≥ 80 %; (3) explanation accuracy;
(4) independent human label review – the student decided **not** to do it (reason to be confirmed by him);
(5) GitHub Actions + LLM running live (student chose: live on the CI runner CPU); (6) submit as .docx.

Done and pushed: holdout2 frozen `165ddc1` (30 cases, 19 FP records at flow level); prompt v3 pre-registered
`3052bd4` (`docs/llm_prompt_v3.md`); CI `.github/workflows/scan.yml` (tests, scan + SARIF upload, manual
llm-live job; first live run 50803915755: 6/6 valid on 6 holdout2 findings – disclosed); behaviour checks
`tests/behaviour/` (validated 28/28); scan CLI `vulnreview/scan.py`; evidence run `20261221T124014Z`; frozen inputs
`experiments/llm_inputs_c4/`; real-world check `evidence/realworld-20261221T130402Z` (1 of 3 CVEs).

Pending: (a) the student runs `python scripts/run_llm_experiments.py --prompt v3` on his PC and uploads the zip →
unzip into `evidence/`, `python scripts/analyse_llm_results.py evidence/llm-<id>-v3`; (b) Report #3 .docx from the
student → `SRC=r3.docx L3=llm-<id>-v3 CI_LOG=<gh run view 50803915755 --log> python tools/report/charts4.py` then
`python tools/report/fill_report4.py`; yellow items are for the student (progress %, label-review reason, Report #5
date, demo video link, .docx note). Fixed only: no AI trailers in commits; fake-server plumbing tests must never be committed.
