# tools/ – report and demo-video builders (not part of the pipeline)

These scripts produced the progress-report .docx files and the Report #3 demo video. They are kept
so that the next report can be built the same way. Paths inside them are absolute paths of the
environment they ran in (`/home/claude/...`); adjust `SRC`, `OUT`, `REPO`, `FIG` at the top before reuse.

| File | What it does |
|---|---|
| `report/fill_report1.py` | Report #1 from the official template |
| `report/fill_report2.py` | Report #2, cumulatively on top of the submitted Report #1 .docx |
| `report/fill_report3.py` | Report #3, cumulatively on top of the submitted Report #2 .docx (reads metrics from `evidence/`) |
| `report/charts.py`, `report/arch.dot`, `report/fig*.png` | Report #3 figures (matplotlib, Graphviz) |
| `video/rec.py` | Runs a command and records its output lines with timestamps (`c_*.json`) |
| `video/render.py` | Renders the 1920x1080 demo video (Pillow + ffmpeg) from the recordings and evidence logs |

Pattern of the cumulative reports: every narrative box gets a "Cycle N update" block on top of the
previous report's text; new table rows are marked `[CN]`; corrections `[Correction]`; values the
student must confirm are highlighted yellow. Template table indices: T0 cover, T2 checklist, T3 identity,
T4 version history, T5 at a glance, T6 milestones, T7 workstreams, T8 progress summary, T9–T12
objectives/scope/change control, T13–T15 work/tasks/decisions, T16–T17 system/tools, T18/T20/T22/T26
figure slots, T19/T21/T23 figure descriptions, T24 tests, T25 results, T27 risks, T28 next cycle,
T29 demo, T30 supervisor feedback, T31 feedback summary, T32 confirmation/signature, T33 references,
T34 appendix index, T38 commit list (Appendix E).
