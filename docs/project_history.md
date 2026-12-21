# Project history and fine details (first conversation, 06.10–21.12.2026)

Companion to `HANDOFF.md` and `docs/course_requirements.md`. Everything a new assistant session needs
that is not visible from the code alone.

## 1. Timeline

| Date | Event |
|---|---|
| 06.10.2026 | Project assigned (SE 401-01, distribution list of 06.10.2026). |
| Oct 2026 | Cycle 1: tool comparison (6 SAST tools), Bandit + Semgrep baseline, 18-case labelled dev benchmark, four-layer architecture, first pipeline. |
| 27.10.2026, 17:00 EDT | Report #1 deadline (Blackboard deadlines are given in **EDT**, i.e. 7 hours behind Istanbul in that period). |
| 08.11.2026 | Report #1 evaluated: **94/100**, 22 required improvements (section 3). |
| Nov 2026 | GitHub repository set up by the student (`HakanEgeS/graduation-project`), Cycle 1 code imported; tag `report-1` (→ `32b5c47`) created by the student in the GitHub web UI because tag pushes were refused from the assistant environment; branch `report-1-baseline` at the same commit. |
| 10.11.2026 | Evidence runs `20261110T234538Z`, `20261110T235920Z`; holdout (26 cases) frozen in `3fefab1` before any scan; SecurityEval (121 cases, commit `6f4fb70`) added. |
| 11.11.2026 | Blind label-review kit committed (`fef39e8`); the student sent the supervisor a message (in Turkish, via Blackboard) asking whether a reviewer could be provided. No reviewer was found. |
| 17.11.2026 | Report #2 signed and submitted. |
| 04.12.2026 | Report #2 evaluated: **98/100**, 12 required improvements. Same day: flow labels, CWE corrections, evidence run `20261204T150256Z`, LLM run 1 (v1) and run 2 (v2) on the student's PC. The student decided to cancel the human label review ("yapamadık"). |
| 05.12.2026 | Privacy gap found and fixed (`f03b9ea`); demo video produced and uploaded by the student to Google Drive; explanation rating approved by the student. |
| 09.12.2026 | Report #3 deadline (submitted; signature date 09.12.2026). |
| 21.12.2026 | Report #3 evaluated: **97/100**, 6 items for Report #4. Handoff note written; cycle 4 continued in a new conversation (Report #4 due 23.12.2026). |
| 21.12.2026 | Cycle 4: holdout2 frozen, prompt v3 pre-registered, CI added, SAST run; the student ran v3 with 7B and 14B on his PC (LLM run 3). |
| 22.12.2026 | Live CI demo run 50907765834 and video; second AI opinion on 15 labels (Gemini, not human); Report #4 built and reviewed. |

## 2. Report-specific details

### Report #1
- Built with `tools/report/fill_report1.py` into the official template.
- **Submission problem noticed by the supervisor:** the file he reviewed was
  `SE401-Report1-220706031.HakanEge.Saricayir.pdf` (missing `#`, and a PDF). The student later uploaded the
  correctly named .docx. Since then: always `SE401-Report#N-220706031.HakanEge.Saricayir.docx`, .docx only.
- Runtime correction later carried into Report #2: Semgrep's version check hung behind the proxy, which
  inflated the Report #1 runtime to 118.88 s; the real value was 22.0 s (`evidence/report1-runtime-recheck`).

### Report #2
- Built on the submitted Report #1 .docx with `tools/report/fill_report2.py` (cycle-2 blocks above the
  "Cycle 1 baseline" text; `[C2]` rows; `[Correction]` marks). Signature date 17.11.2026.
- Content: CodeQL 2.27.4 (python-security-extended), SARIF 2.1.0 export validated against the OASIS schema,
  CWE hierarchy (cwe2 3.0.0, CWE v4.9, view 1000; exact / related / incorrect), merge by file + line +
  related CWE keeping all candidates, non-CWE findings kept and reviewed, curated Semgrep rules (260 rules
  from semgrep-rules `16b9e6d`), 95 % Wilson intervals, Cohen's kappa, holdout frozen, SecurityEval with
  origin bias (CodeQL 29/34 on codeql-origin samples vs 9/43 on author-written ones).

### Report #3
- Built on the submitted Report #2 .docx with `tools/report/fill_report3.py`; 49 pages; signature
  09.12.2026; cycle period 18.11.2026 – 09.12.2026.
- New figures: 1 architecture v0.3, 2 console log of LLM run 1, 3 v1 vs v2 answers for h04 line 1,
  4 record precision sink vs flow, 5 FP records left after triage. Report #2 figures moved to Appendix G;
  Appendix H = LLM runs table; Appendix I = CWE corrections + 8 label-opinion disagreements.
- New tests T16–T29 (T19 valid answers Fail, T20 O3 Fail, T26 patches Fail, T27 privacy Partial,
  T29 explanation rating Fail – mean 1.46/2 against 1.5).
- Supervisor-feedback table: 12 rows dated 04.12.2026; 11 done, 1 not done (label review).
- Demo video: see HANDOFF.md (produced by the assistant, disclosed in the video and the report).

## 3. Supervisor's Report #1 evaluation (08.11.2026) – what he asked for

Per criterion: cumulative 15/15, objectives 10/10, technical 18/20, evidence 14/15, testing 15/15,
risks 10/10, feedback 8/10, communication 4/5. Strengths he named: honest interpretation (file-level F1
0.917 reported next to CWE-exact recall 0.50), failed tests not hidden, SAST-first design, no automatic
patch commits without human approval. The 22 required improvements for Report #2 were: keep the baseline
and mark cycle-2 changes; record his evaluation in the feedback table; Git commit IDs; raw tool outputs and
logs; ≥ 40 benchmark cases; an independently labelled public dataset; independent review of part of the
labels; line- or finding-level evaluation; exact/related/incorrect CWE reported separately; keep all
candidate CWEs; better merge key; document non-CWE handling; SARIF 2.1.0; CodeQL within its licence;
repeated runtime with statistics; documented Semgrep curation; effect of curation on recall/CWE; separate
development and evaluation data; log LLM prompts/responses/models/parameters/seeds; no source code to hosted
services unless synthetic or public; define how explanations and patches are evaluated; correct file name
and .docx. All were addressed in Report #2 except the independent label review.

## 4. Supervisor's Report #2 evaluation (04.12.2026) – the 12 items

Listed with outcomes in `HANDOFF.md` ("Reports so far").

## 5. Technical decisions worth remembering

- SAST-first: the LLM only triages, explains and fixes findings of the engines; it does not search for bugs.
- Line-level (sink) scoring kept; flow-level scoring added in cycle 3 (rule in `docs/flow_labels.md`,
  written after cycle-2 results were seen – disclosed).
- CWE corrections on by default, original CWE kept, `--no-cwe-corrections` to switch off.
- Fail-safe triage: an invalid model answer keeps the finding.
- Pre-registration: prompt v2 (and v3 in cycle 4) committed with decision rules before running; the holdout
  is used once per prompt; both results are always reported.
- The non-LLM baseline (drop Bandit import warnings B401–B415) is what the LLM has to beat.
- Privacy: local model only; ±8 lines; .py files under 256 KB; secret redaction in code lines, tool messages
  and comparisons; dry-run.

## 6. Environment lessons (assistant side)

- The Semgrep registry is blocked: rules come from a clone of `semgrep/semgrep-rules` at `16b9e6d`;
  `SEMGREP_ENABLE_VERSION_CHECK=0` and `--disable-version-check` are required.
- `git stash -u` during a running evaluation destroyed in-progress evidence once – never do it.
- Tag pushes and releases are refused (HTTP 403); branch pushes work.
- Background processes started with `nohup … &` can die between turns; use a tracked background job.
- The container can be replaced between sessions: tools in `../ext`, the curated rules file and SecurityEval
  must then be rebuilt (HANDOFF.md, "Rebuilding the Linux environment").
- Windows evidence must stay byte-exact: `.gitattributes` has `evidence/llm-*/** -text`.
- Independent review agents were used before submissions to catch overclaims (e.g. "tested" without tests,
  imprecise numbers, unedited figure labels).

## 7. How the student works (communication)

- Writes short, informal Turkish messages; wants concrete step-by-step instructions (which window, which
  command, how long) and prefers that the assistant does as much as possible.
- Uses Windows Command Prompt; uploads files by attaching them in chat.
- Asked for: no AI co-author lines in commits; highlighted report fields to be filled sensibly; study guides
  in Turkish so he can explain the project.
- Once asked to present AI-filled scores as "checked by the author" without checking; this was refused and
  he then reviewed them. Keep reports truthful about who did what.

## 8. Other material made for the student (claude.ai documents, visible only to him)

| Title | Link |
|---|---|
| Bitirme Projesi Report #1 – Çalışma Kılavuzu (study guide, Turkish) | https://claude.ai/artifact/CEKaSkphyrfT8HE8RV8hQk |
| Bitirme Projesi – Kümülatif Çalışma Kılavuzu (Report #1 + #2) | https://claude.ai/artifact/2Y6YY5JW9B3XyNEF93x5Nd |
| Demo Video Script – Report #3 (not used for the final video) | https://claude.ai/artifact/HaGqhvM2LUfT9wpxJdSffc |

No study guide was made for Report #3 yet; the student may ask for one covering Reports #1–#3 (and #4).

## 9. Files the student uploaded in the first conversation

Reporting rules, report template, evaluation rubric, distribution list (06.10.2026), Cycle 1 code zip,
label-review packet (.docx) and form (.xlsx), the submitted Report #1 and #2 .docx files, the Report #1
evaluation text, and the two LLM evidence zips (both committed under `evidence/`).
