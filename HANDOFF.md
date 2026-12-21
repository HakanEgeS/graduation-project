# Handoff note – state of the project on 21.12.2026

For a new assistant session: read this file first. It replaces a very long earlier conversation.

## Who and what

- **Student:** Hakan Ege Sarıçayır, school number 220706031, Maltepe University, Software Engineering,
  course SE 401-01 (graduation project, two semesters). GitHub: `HakanEgeS`.
- **Supervisor:** Prof. Dr. Asaf Varol.
- **Project:** AI-Powered Vulnerability Detection and Secure Code Review System (this repository).
- **Language:** the student writes in Turkish; reports, code, commits and docs are in English.

## Course rules and grading – read first

**`docs/project_history.md`** has the full timeline, report-by-report details, the supervisor's Report #1
feedback, decisions, environment lessons, how the student works and links to earlier study guides.
**`docs/course_requirements.md`** summarises the reporting rules, the template sections, the 100-point
rubric (8 criteria and weights) and the grades so far. The original course documents (reporting rules,
template, rubric, distribution list) and the supervisor's written evaluations are with the student: ask
him to upload them when exact wording matters. Key points: Blackboard only, .docx only, English only,
exact deadline (one minute late = not accepted), cumulative report in the official template, honest
reporting of failures, IEEE citations, and a demo video for the Blackboard video submission area.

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

## The student's own computer (needed for every LLM run)

- **Project folder on his PC:** `C:\Users\hakan\graduation-project` (a git clone of this repository).
  He works in the Windows **Command Prompt (cmd.exe)** – his prompt looks like
  `C:\Users\hakan\graduation-project>` – and runs Python as `python`. Give cmd commands (`move`, `mkdir`),
  not PowerShell-only syntax.
- **Backup folder:** `C:\Users\hakan\llm-yedek`. On 04.12.2026 he moved `evidence\llm-20261204T172620Z` and its
  `.zip` there so that `git pull` would work. `evidence\llm-20261204T175956Z-v2` and its `.zip` were **probably
  still in his local `evidence` folder** on 21.12.2026 – they must be moved to `llm-yedek` before the next
  `git pull`, otherwise git refuses ("untracked working tree files would be overwritten"). Same for any
  future `llm-<id>` folder he uploads and we commit.
- **Machine (from evidence/llm-20261204T172620Z/env.json):** Windows 11 (build 26300), Python 3.13.14, AMD Ryzen 9
  7900 (24 threads), 31.2 GB RAM, NVIDIA GeForce RTX 4060 8 GB, driver 621.14.
- **Installed for the project:** Git, Python, `pip install jsonschema` (only package the LLM runner needs; Bandit,
  Semgrep and CodeQL are **not** installed on his PC – scans run in the Linux environment). Ollama 0.40.21
  installed 04.12.2026; model `qwen2.5-coder:7b` (Q4_K_M, digest `dae161e2…4364`) pulled 04.12.2026.
  **As of 21.12.2026 22:00 he has NOT pulled `qwen2.5-coder:14b` and has NOT run any prompt-v3 experiment.**
- **Ollama tips that already came up:** a pull that slows down near the end – Ctrl+C and run the same
  `ollama pull` again, it resumes. Ollama unloads the model after 5 idle minutes (first call is then slow).
- **Earlier error to recognise:** `run_llm_experiments.py: error: unrecognized arguments: --prompt v2` meant his
  clone was out of date (the `git pull` had failed because of the untracked evidence folders above).
- **How the LLM runs went:** he ran the command, the runner printed `DONE … Send this file`, and he uploaded the zip
  in chat. Run 1 (v1) took 16 min, run 2 (v2) about 14 min on the 7B model. SHA256SUMS were verified on arrival.

## What happened in the first conversation (Oct–Dec 2026), in order

1. **Cycle 1 (Report #1, Oct 2026):** template filled with python-docx; repository created on GitHub by the
   student; first evidence runs. Feedback of 08.11.2026: 94/100, 22 items. The student created the tag
   `report-1` (→ `32b5c47`) in the GitHub web UI; branch `report-1-baseline` points to the same commit.
2. **Cycle 2 (Report #2, signed 17.11.2026):** CodeQL, SARIF, CWE logic, frozen holdout (`3fefab1`), SecurityEval.
   A blind label-review kit was prepared (`fef39e8`; the answer key was lost with an old container, its SHA-256
   is in that commit). On **11.11.2026 the student wrote to the supervisor** asking for a reviewer; nobody was
   found, and the review was later cancelled (reported honestly in Report #3).
3. **Cycle 3 (Report #3, signed and submitted by 09.12.2026):** flow labels, CWE corrections, root-cause
   analysis, LLM runs v1 and v2 on his PC (04.12.2026), privacy fix (05.12.2026).
   - **Demo video:** the student did not screen-record it. The assistant produced it on 05.12.2026 from real
     commands run in the Linux environment plus a replay of the console log from his PC; this is disclosed on
     the video's title card and in Report #3, Section 09. File `SE401-Report#3-Demo-220706031.HakanEge.Saricayir.mp4`,
     5 min 50 s, silent with English captions. Google Drive link (shared, view only):
     https://drive.google.com/file/d/1SCaHIdNVB7h7wBcE7LKmrfGWqO34Sh2t/view?usp=sharing
     The renderer is `tools/video/render.py`. A click-by-click recording script also exists as a Claude doc
     ("Demo Video Script – Report #3", https://claude.ai/artifact/HaGqhvM2LUfT9wpxJdSffc) but was not used.
   - **Explanation rating:** the assistant pre-filled the 26 scores with reasons; the student reviewed and
     approved them on 05.12.2026 ("very close to mine"); Report #3 therefore says "rated by the author (single
     rater)". File: `evidence/llm-20261204T175956Z-v2/analysis/explanation_rating_scored.xlsx`.
   - The student first asked to label unreviewed AI scores as "checked by the author"; this was refused and he
     then reviewed them. Keep to that: never write that he did something he did not do.
4. **21.12.2026:** this handoff note and `tools/` were written; a new conversation started cycle 4 (section above).

## Files the student keeps (not in the repository)

- Submitted reports: `SE401-Report#1/#2/#3-220706031.HakanEge.Saricayir.docx` (the next report is built on the
  previous submitted .docx – ask him to upload it).
- Official template, report rules, rubric and distribution list (uploaded in the first conversation).
- Original Windows evidence zips are also committed here (`evidence/llm-*.zip`).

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

### Update 22.12.2026 (after LLM run 3)
LLM run 3 `evidence/llm-20261221T193800Z-v3` (a273cae): 472/472 valid. holdout2 flow-level FP: 7B 19→12 (37 %),
14B 19→6 (68 %), import filter 19→15, recall loss 0 pp; SecurityEval loss 7B 1.6 pp, 14B 0.8 pp → **O3 met by 14B
only**. Patches (1)–(3): 7B 11/21, 14B 14/21; with behaviour step (4): 6/21, 7/21 → **O4 not met**. CI CPU verdicts
= PC verdicts on the 6 CI records. Report #4 built (`tools/report/fill_report4.py`, 62 pages); yellow items left for
the student: progress %, label-review reason, Report #5 date, .docx note, demo video link. The explanation rating of
v3 answers was NOT done (moved to Report #5). The demo video must be a screen recording of a live CI run (the
supervisor asked for live, not replayed results).
