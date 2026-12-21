"""Build Report #2 cumulatively on top of the submitted Report #1 document.
Every narrative box gets a 'Cycle 2 update' block at the top; the Report #1 text follows
under 'Cycle 1 baseline (Report #1, unchanged)'. Corrections are marked [Correction]."""
import copy, json, re, subprocess
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_COLOR_INDEX
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

SRC = "/home/claude/gp/out/SE401-Report#1-220706031.HakanEge.Saricayir.docx"
OUT = "/home/claude/gp2/out/SE401-Report#2-220706031.HakanEge.Saricayir.docx"
REPO = "/home/claude/repo/graduation-project"
RUN = "20261110T235920Z"
d = docx.Document(SRC)
T = d.tables
INK = RGBColor(0x22, 0x22, 0x22)
NAVY = RGBColor(0x1F, 0x3B, 0x5C)
C2 = "Cycle 2 update (28.10.2026 – 17.11.2026)"
C1 = "Cycle 1 baseline (Report #1, unchanged)"


def _fmt(cell):
    p0 = cell.paragraphs[0]
    ppr = copy.deepcopy(p0._p.pPr) if p0._p.pPr is not None else None
    sz = next((r.font.size for p in cell.paragraphs for r in p.runs if r.font.size), None)
    return ppr, sz


def _mk(cell, ppr, sz, kind, text, highlight=False, color=None, size=None):
    p = cell.add_paragraph()
    if ppr is not None:
        p._p.insert(0, copy.deepcopy(ppr))
    if kind == "li":
        p.paragraph_format.left_indent = Inches(0.18)
        p.paragraph_format.first_line_indent = Inches(-0.14)
        text = "• " + text
    p.paragraph_format.space_after = Pt(4)
    for i, part in enumerate(re.split(r"\*\*", text)):
        if not part:
            continue
        r = p.add_run(part)
        r.font.color.rgb = color or INK
        if size or sz:
            r.font.size = size or sz
        if kind in ("h", "tag") or i % 2 == 1:
            r.bold = True
        if highlight:
            r.font.highlight_color = WD_COLOR_INDEX.YELLOW
    return p


def set_cell(cell, content, highlight=False, size=None):
    ppr, sz = _fmt(cell)
    for p in list(cell.paragraphs):
        p._p.getparent().remove(p._p)
    for it in (content if isinstance(content, list) else [content]):
        kind, text = it if isinstance(it, tuple) else ("p", it)
        _mk(cell, ppr, sz, kind, text, highlight, size=size)


def prepend(cell, items, keep_old=True):
    """Cycle 2 block on top, Report #1 text below under a label."""
    ppr, sz = _fmt(cell)
    old = list(cell.paragraphs)
    new = [_mk(cell, ppr, sz, "tag", C2, color=NAVY)]
    for it in items:
        kind, text = it if isinstance(it, tuple) else ("p", it)
        new.append(_mk(cell, ppr, sz, kind, text))
    if keep_old:
        new.append(_mk(cell, ppr, sz, "tag", C1, color=NAVY))
    anchor = old[0]._p
    for p in new:
        anchor.addprevious(p._p)
    if not keep_old:
        for p in old:
            p._p.getparent().remove(p._p)


def add_rows(t, n):
    for _ in range(n):
        t._tbl.append(copy.deepcopy(t.rows[-1]._tr))


def fill_rows(t, rows, start=1, highlight=False):
    need = start + len(rows) - len(t.rows)
    if need > 0:
        add_rows(t, need)
    for ri, vals in enumerate(rows):
        for ci, v in enumerate(vals):
            if v is not None:
                set_cell(t.rows[start + ri].cells[ci], v, highlight=highlight)


def put_image(cell, path, width_in):
    for p in list(cell.paragraphs)[1:]:
        p._p.getparent().remove(p._p)
    p = cell.paragraphs[0]
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    p.add_run().add_picture(path, width=Inches(width_in))


m = json.load(open(f"{REPO}/evidence/{RUN}/results/metrics.json"))
U = next(k for k in m["dev"] if k.startswith("union"))


def R(split, eng, key="recall"):
    v = m[split][eng][key]
    return f"{v[0]:.3f} [{v[1]:.2f}–{v[2]:.2f}]"


# keep Report #1 figures for the appendix before replacing the slots
old_imgs = {}
for idx in (18, 20, 22, 26):
    blip = T[idx]._tbl.xpath(".//a:blip")
    if blip:
        rid = blip[0].get(qn("r:embed"))
        old_imgs[idx] = d.part.related_parts[rid].blob

# ================================================================ cover / identity
fill_rows(T[0], [[None, "Report #2"], [None, "28.10.2026 – 17.11.2026 (cumulative since 06.10.2026)"]], start=5)
fill_rows(T[3], [
    [None, "Report #2 (cumulative; builds on Report #1)"],
    [None, "28.10.2026 – 17.11.2026 (project assigned 06.10.2026)"],
    [None, "SE401-Report#1-220706031.HakanEge.Saricayir.docx (submitted 27.10.2026; evaluated 08.11.2026, 94/100)"],
    [None, "SE401-Report#2-220706031.HakanEge.Saricayir.docx"],
], start=5)

# ================================================================ version history
fill_rows(T[4], [
    ["#2", "17.11.2026", "2.0",
     "Version control (GitHub) and evidence runs; benchmark grown to 44 own cases (dev 18 + frozen holdout 26) with "
     "sink-line labels plus the external SecurityEval set (121 cases); pipeline v0.2.0 (CodeQL, CWE-aware merge, "
     "line-level evaluation with 95 % intervals, SARIF 2.1.0 export, curated Semgrep rules); non-CWE review; LLM "
     "triage prototype with logging and privacy guard; three corrections to Report #1.",
     "Yes – all 22 required improvements of the 08.11.2026 evaluation (Section 10)"],
], start=2)
fill_rows(T[4], [["#3", "08.12.2026 (planned)", "–", "To be completed.", "–"],
                 ["#4", "29.12.2026 (planned)", "–", "To be completed.", "–"]], start=3)

# ================================================================ at a glance
fill_rows(T[5], [["25 %", "On track",
                  "Working prototype of detection and normalisation layers (v0.2.0); LLM layer at prototype stage",
                  "First evaluated LLM triage run – Report #3, 08.12.2026"]])

# ================================================================ milestones
fill_rows(T[6], [
    ["M1  Problem definition, objectives, literature and tool survey", "27.10.2026", "Complete", "100 %", "Report #1 Sec. 04–05", "Unchanged"],
    ["M2  Baseline SAST pipeline and labelled micro-benchmark", "27.10.2026", "Complete", "100 %", "Report #1; commit 32b5c47", "Placed under Git in cycle 2"],
    ["M3  SARIF 2.1.0 export, CWE normalisation, CodeQL adapter, benchmark ≥ 40 cases", "17.11.2026", "Complete", "100 %", "Fig. 2–5; run " + RUN, "CWE correction table moved to M4"],
    ["M4  LLM triage layer (true/false positive + explanation) – first experiment", "08.12.2026", "In progress", "20 %", "vulnreview/llm_triage.py; docs/llm_protocol.md", "Code, logging and protocol ready; no model run yet"],
    ["M5  Fix suggestion, GitHub Actions integration, comparative evaluation", "29.12.2026", "Not started", "0 %", "Report #4", ""],
    ["M6  Graduation Project I final report and demonstration video", "End of Fall semester (Blackboard date)", "Not started", "0 %", "Final report", ""],
])
fill_rows(T[7], [
    ["Research and requirements", "Complete (baseline)", "+2 sources (SecurityEval, CWE data); evaluation protocol written", "Complete"],
    ["Architecture and design", "Active", "v0.2 architecture (Fig. 1): CWE-aware merge, SARIF layer, evidence runner", "Active"],
    ["Implementation or prototyping", "Active", "vulnreview 0.2.0: 3 engines, merge, SARIF, LLM triage prototype; 11 unit tests", "Active"],
    ["Testing and validation", "Active", "3 data sets (44 own + 121 external), line-level metrics, 5× timing, T07–T15", "Active"],
    ["Documentation and presentation", "Active", "Report #2; docs/ (4 method documents); README", "Active"],
])

# ================================================================ progress summary
prepend(T[8].rows[0].cells[0], [
    "**Cumulative status.** About 25 % of the two-semester plan is complete and the project is on track. "
    "Milestones M1–M3 are complete; M4 (LLM triage) has started.",
    "**New in this cycle:**",
    ("li", "All work is now under version control at github.com/HakanEgeS/graduation-project (14 commits; list in Appendix E). "
           "Commit 32b5c47 holds the Report #1 code unchanged; its files have the same SHA-256 hashes as the Report #1 package of 25.10.2026."),
    ("li", "Benchmark: the 18 Report #1 cases became the development set with sink-line labels. A new 26-case held-out set "
           "(17 vulnerable, 9 safe look-alikes, 14 new CWE types) was committed before any tool was run on it (commit 3fefab1). "
           "The independently labelled SecurityEval data set (121 cases, 69 CWEs) [24] was added as external evaluation data."),
    ("li", "Pipeline v0.2.0: CodeQL as third engine; merge by file, line and related CWE with all candidate CWEs kept; "
           "line-level evaluation with 95 % Wilson intervals [27] and exact/related/incorrect CWE agreement; SARIF 2.1.0 "
           "export that passes the OASIS schema; curated Semgrep rule set; repeated timing; per-run evidence folders with SHA-256 hashes."),
    ("li", f"Main result (Fig. 4): on the held-out set the three engines together detect 15 of 17 vulnerabilities at the "
           f"labelled line (recall {R('holdout', U)}), 14 of them with the exact CWE. On SecurityEval the merged recall is "
           f"{R('securityeval', U)}, but CodeQL's recall depends strongly on where the sample came from (Fig. 5)."),
    ("li", "LLM triage prototype with a privacy guard and full prompt/response logging, and a written evaluation protocol. "
           "No model has been run yet; that is the main task of cycle 3."),
    "**[Correction] to Report #1.** (1) The 118.88 s Semgrep time was mostly waiting for a blocked online version check; "
    "the same scan takes 22.0 s without it. (2) The cause given for the v06 miss is confirmed for Bandit and Semgrep, and "
    "CodeQL now detects v06. (3) Report #1 counted any finding in a file as a detection; line-level results are lower "
    "on the held-out set and are now the main measure.",
])

# ================================================================ objectives / scope / change control
prepend(T[9].rows[0].cells[0], ["No change to the problem, users or intended value in this cycle."])
prepend(T[10].rows[0].cells[0], [
    "Status of each objective at the end of cycle 2 (still awaiting formal approval; see Section 10):",
    ("li", "**O1 Multi-engine detection – achieved:** Bandit, Semgrep and CodeQL integrated."),
    ("li", "**O2 Normalisation – largely achieved:** unified schema, CWE-aware merge keeping all candidates, SARIF 2.1.0 "
           "export validated. Open: a correction table for wrong tool CWE metadata."),
    ("li", "**O3 LLM triage – started:** prototype, logging and evaluation protocol ready. The baseline it must improve is "
           "known: 13 off-target records and 1 safe-file record out of 31 on the held-out set."),
    ("li", "**O4 Explanation and fix – protocol defined** (docs/llm_protocol.md); not started."),
    ("li", "**O5 Evaluation – stage 1 achieved:** 44 own cases (target ≥ 40 by Report #2) and 121 external cases; "
           "25 CWE types in own data (target ≥ 15)."),
    ("li", "**O6 Delivery – partial:** CLI with JSON and SARIF output; GitHub Actions planned for Report #4."),
])
prepend(T[11].rows[0].cells[0], [
    ("li", "**External data:** SecurityEval is used for evaluation only. It has no licence file, so its code is fetched "
           "from a pinned commit (6f4fb70) and not redistributed."),
    ("li", "**Licensing:** CodeQL is used under the academic-research clause of its terms [16]. Semgrep rule texts are "
           "not redistributed; only their IDs are listed in the repository."),
    ("li", "**Hosted LLMs:** now enforced in code: a non-local endpoint is refused unless the code is synthetic or public."),
])
fill_rows(T[12], [
    ["Main evaluation unit changed from file level to line level (sink line)", "Supervisor evaluation of 08.11.2026", "Lower but more honest scores; file level still reported", "Requested by supervisor"],
    ["External, independently labelled data set added (SecurityEval)", "Supervisor evaluation of 08.11.2026", "Results no longer rest only on own cases", "Requested by supervisor"],
    ["Semgrep runs the curated security rule set instead of the full Python folder", "Runtime and noise (decision D12)", "−77 % runtime; no change in recall or CWE agreement", "Pending (reported here)"],
], start=1)

# ================================================================ work completed
prepend(T[13].rows[0].cells[0], [
    "All tasks below were carried out by the student (individual project); commit IDs refer to the GitHub repository.",
    ("li", "**Version control and evidence (6813283 … 0e083ae):** repository created; every evaluation run writes "
           "evidence/<UTC time>/ with unedited raw outputs, the command log, the environment, results, SARIF and SHA256SUMS. "
           "Dependencies are pinned in requirements.txt and requirements-lock.txt."),
    ("li", "**Benchmark (6813283, 3fefab1):** sink-line labels for the 18 dev cases; 26 held-out cases written and frozen before scanning."),
    ("li", "**External data (dd3ed14):** scripts/fetch_securityeval.py prepares 121 SecurityEval cases and their labels."),
    ("li", "**Pipeline v0.2.0 (dd3ed14, 54b6649):** adapters for three engines, CWE hierarchy logic, merge, evaluation, SARIF, runner."),
    ("li", "**Rule curation (dd3ed14, 35f2813):** curated 260 security rules; a defect in the renaming step was found and fixed."),
    ("li", "**Testing:** 11 unit tests; two full evaluation runs; three defects found by the first run and fixed (54b6649)."),
    ("li", "**Analysis:** review of 36 findings without CWE; off-target and origin-bias analysis; re-check of the Report #1 runtime."),
    ("li", "**LLM layer (aff0052):** triage prototype, JSONL logging, privacy guard, evaluation protocol."),
    ("li", "**Independent label review (fef39e8):** 15-case anonymised kit; answer key withheld, its hash in the commit message."),
])
t14_new = [
    ["[C2] Version control, evidence runner, dependency lock", "H. E. Sarıçayır", "Commit IDs and raw evidence", "GitHub repo, 14 commits, 2 evidence runs", "Complete", "App. E"],
    ["[C2] Extend benchmark (planned in Report #1)", "H. E. Sarıçayır", "≥ 40 cases, ≥ 15 CWE types", "44 own cases, 25 CWE types + 121 external", "Complete", "Sec. 08; App. D"],
    ["[C2] SARIF 2.1.0 export and CWE normalisation (planned)", "H. E. Sarıçayır", "Valid SARIF; T06 ≥ 10 of 11", "SARIF PASS; dev 10 exact + 2 related; correction table open", "Partial", "Fig. 3; T07, T11"],
    ["[C2] Curated Semgrep rule set (planned)", "H. E. Sarıçayır", "< 20 s; recall ≥ 0.750", "4.84 s; recall 0.750; no change vs full set", "Complete", "T12; docs/"],
    ["[C2] CodeQL adapter (planned)", "H. E. Sarıçayır", "Runs and merges; v06 re-tested", "Integrated; v06 detected", "Complete", "T14"],
    ["[C2] Local LLM set-up and triage prototype (planned)", "H. E. Sarıçayır", "Valid JSON verdicts for 15 findings", "Code, schema and logging done; no model run yet", "Partial", "Sec. 06"],
    ["[C2] Independent label review", "H. E. Sarıçayır", "Reviewed sample", "Kit ready; reviewer not yet found", "In progress", "review/"],
]
fill_rows(T[14], t14_new, start=len(T[14].rows))
prepend(T[15].rows[0].cells[0], [
    ("li", "**D8 – Three data roles (dev / holdout / external).** Tuning only on dev; holdout frozen in Git before any scan; "
           "SecurityEval labelled by its authors [24]. Answers the risk that the author's own benchmark flatters the pipeline."),
    ("li", "**D9 – CodeQL added under its academic-research clause [16].** It is the only engine with inter-procedural "
           "taint tracking; on the held-out set it found all 10 cross-statement flows (Bandit 2, Semgrep 5)."),
    ("li", "**D10 – Merge key = file + line + related CWE; all candidate CWEs kept.** Replaces the Report #1 file+line key "
           "that could join two different weaknesses and kept only the first engine's CWE. 'Related' = within two ChildOf "
           "links or sharing a parent in CWE view 1000 (MITRE CWE v4.9) [26]."),
    ("li", "**D11 – Line-level scoring as the main measure, with Wilson intervals [27].** File-level numbers are still reported for comparison."),
    ("li", "**D12 – Curated Semgrep rules (category security, Python, has CWE; 260 of 378 rules).** Same recall and CWE agreement as the "
           "full folder on all three splits, 77 % less time (T12)."),
    ("li", "**D13 – Findings without CWE are kept and reviewed, not deleted** (revises D6). The review found 3 genuine findings among 36."),
    ("li", "**D14 – LLM safeguards first.** Logging, schema validation and the privacy guard were built before any model run, "
           "so the first results in cycle 3 are reproducible."),
])

# ================================================================ system development
prepend(T[16].rows[0].cells[0], [
    "The prototype is now the Python package **vulnreview 0.2.0** (Fig. 1):",
    ("li", "**adapters.py:** runs Bandit, Semgrep (curated or full rules) and CodeQL (python-security-extended suite [25]); "
           "saves every raw output unchanged."),
    ("li", "**cwe.py:** normalises CWE strings and decides exact / related / incorrect from the CWE hierarchy."),
    ("li", "**merge.py:** splits off findings without CWE; merges the rest by file, line and related CWE."),
    ("li", "**evaluate.py:** line- and file-level metrics, CWE agreement, per-pattern results, Wilson intervals."),
    ("li", "**sarif.py:** SARIF 2.1.0 export and validation against the OASIS schema [20]."),
    ("li", "**run.py:** the evidence runner (all splits, repeated timing, start-up measured separately, determinism check, hashes)."),
    ("li", "**llm_triage.py:** the LLM triage prototype (Sec. 05, D14)."),
])
prepend(T[17].rows[0].cells[0], [
    ("li", "CodeQL CLI 2.27.4 (bundle)"),
    ("li", "cwe2 3.0.0 (MITRE CWE list v4.9)"),
    ("li", "jsonschema 4.25.1"),
    ("li", "pytest 8.4.2"),
    ("li", "Git and GitHub"),
    ("li", "SecurityEval at commit 6f4fb70"),
    ("li", "Ollama with Qwen2.5-Coder 7B is still planned for the first model runs (cycle 3)"),
])
put_image(T[18].rows[0].cells[0], "/home/claude/gp2/fig/fig1_architecture_v02.png", 6.4)
prepend(T[19].rows[0].cells[0], [
    "Changes since Report #1 (Report #1 version in Appendix F):",
    ("li", "CodeQL, SARIF export and the non-CWE review path became implemented (green)."),
    ("li", "The evaluation harness now covers three data sets."),
    ("li", "The LLM triage box moved from planned to prototype (yellow): the code exists but has not been evaluated."),
    ("li", "The evidence runner sits between the input and the engines, so every run is recorded."),
], keep_old=False)

# ================================================================ evidence
put_image(T[20].rows[0].cells[0], "/home/claude/gp2/fig/fig2_run_console.png", 6.4)
prepend(T[21].rows[0].cells[0], [
    f"**Date:** 11.11.2026 (UTC 23:59 on 10.11). **Version:** vulnreview 0.2.0, repository commit 35f2813. **Evidence:** "
    f"evidence/{RUN}/ (216 files hashed). The figure is an image of the unedited console.log; the raw engine outputs "
    "are in raw/ and the exact commands with exit codes in commands.log.",
    "**Result:** the run covered 3 data sets, 4 engine configurations and 5 timed repetitions (CodeQL 3). All engines "
    "were deterministic, and all three SARIF files passed schema validation.",
    "**Supports:** milestone M3; objectives O1, O2 and O5; tests T07–T15.",
    "**[Correction] to the Report #1 evidence below:** the 118.88 s Semgrep time was caused by an online version check "
    "that the measurement environment blocks. Repeating the Report #1 command gave 118.3 s; with the check off it gave "
    "22.0 s, with identical findings (evidence/report1-runtime-recheck/).",
])
put_image(T[22].rows[0].cells[0], "/home/claude/gp2/fig/fig3_sarif_excerpt.png", 6.4)
prepend(T[23].rows[0].cells[0], [
    "Figure 3 shows the new output format on case h15 (SQL injection over three lines; sink on line 12).",
    ("li", "On line 12, CodeQL and two Semgrep rules agree on CWE-89 and are merged into one record that keeps all three rule IDs."),
    ("li", "On line 10 an upstream Semgrep SQL-injection rule reports CWE-704 (type conversion). Because CWE-704 is not related "
           "to CWE-89, D10 keeps it as a separate record instead of merging it."),
    "This shows that tool CWE metadata can be wrong, which motivates the CWE correction table (cycle 3). Supports O2 and tests T07 and T11.",
])

# ================================================================ testing
fill_rows(T[24], [
    ["T07", "SARIF export valid (O2)", "jsonschema vs OASIS schema", "3 merged SARIF files", "0 schema errors", "0 errors on dev, holdout, SecurityEval", "Pass"],
    ["T08", "Engines deterministic", "Fingerprint of 5 (CodeQL 3) repeats", "All splits", "Identical findings", "Identical for all 4 engines × 3 splits", "Pass"],
    ["T09", "Holdout recall ≥ 0.80 (O5)", "Line level vs labels", "17 vulnerable holdout cases", "≥ 14 of 17", "15 of 17 (0.882); h01 XXE, h12 traceback missed", "Pass"],
    ["T10", "No alarms on holdout safe files", "Line level vs labels", "9 safe look-alikes", "0 flagged", "1 flagged (h25, Semgrep CWE-79 despite escape())", "Fail"],
    ["T11", "CWE agreement (Report #1 target)", "exact/related/incorrect", "Dev, detected cases", "≥ 10 of 11 exact", "10 exact, 2 related, 0 incorrect of 12", "Pass"],
    ["T12", "Rule curation keeps recall (Report #1 target)", "Curated vs full, 5 repeats", "All splits", "< 20 s; recall ≥ 0.750", "4.84 s; recall equal on all splits", "Pass"],
    ["T13", "Unit tests", "pytest", "11 tests", "All pass", "11 passed", "Pass"],
    ["T14", "v06 path traversal re-tested", "Line level", "dev v06", "Detected", "Detected by CodeQL (CWE-22)", "Pass"],
    ["T15", "External data, independent labels", "File level vs SecurityEval", "121 cases", "Report only", "0.661 recall; 55 exact CWE", "Info"],
], start=len(T[24].rows))
prepend(T[25].rows[0].cells[0], [
    "**Main results** (line level; run " + RUN + "; 95 % Wilson intervals; Fig. 4):",
    ("li", f"**Held-out set (17 vulnerable, 9 safe):** union recall {R('holdout', U)}; CWE-exact recall "
           f"{R('holdout', U, 'cwe_exact_recall')} (14 exact, 1 related, 0 incorrect). Single engines: CodeQL "
           f"{m['holdout']['codeql']['recall'][0]:.3f}, Semgrep {m['holdout']['semgrep']['recall'][0]:.3f}, Bandit "
           f"{m['holdout']['bandit']['recall'][0]:.3f}. Record precision 0.548 [0.38–0.71]: 17 of 31 records lie on a sink line."),
    ("li", f"**Dev set:** union recall {R('dev', U)}, CWE-exact 0.833 (10 exact, 2 related). These results are optimistic, "
           "because the pipeline was tuned on this set."),
    ("li", f"**SecurityEval (121, file level, no safe files):** union recall {R('securityeval', U)}; CWE exact 55, related 11, "
           "incorrect 14, missed 41."),
    ("li", "**Taint flows:** of the 10 cross-statement cases in the held-out set, CodeQL found 10, Semgrep 5 and Bandit 2."),
    "**Why record precision is low on the held-out set.** Of the 13 off-target records:",
    ("li", "9 lie on the source or intermediate lines of the same labelled flow (e.g. h15 lines 9–10);"),
    ("li", "2 flag an import line (Bandit B402, B413);"),
    ("li", "1 lies on the line after the sink;"),
    ("li", "1 is a different, plausible issue (h02 line 11, reflected content)."),
    "Sink-only labels therefore understate precision. Cycle 3 will label the whole flow.",
    "**Origin bias in SecurityEval (Fig. 5).** CodeQL detects 29 of 34 samples taken from CodeQL documentation (0.85) but "
    "only 9 of 43 samples written by the data-set authors (0.21). A benchmark built from a tool's own examples favours that "
    "tool, so results are reported per origin.",
    "**Failures:**",
    ("li", "T10: h25 uses markupsafe.escape(), but a pattern rule still reports XSS."),
    ("li", "h01 (lxml with resolve_entities=True) and h12 (traceback returned to the client) are missed by all three engines."),
    "**Runtime** (mean ± sd of total wall time, holdout): Bandit 0.18 ± 0.02 s; Semgrep curated 4.76 ± 0.08 s; Semgrep "
    "full 21.01 ± 0.17 s; CodeQL 23.53 ± 0.48 s. Start-up alone takes 0.15 s, 4.62 s, 20.87 s and 18.88 s respectively, "
    "so on these small sets start-up dominates and scan-only time is under 5 s for every engine. Full table: evidence/" + RUN + "/results/timing.json.",
    "**Limitations:** own cases are still synthetic and their labels are not yet independently checked; SecurityEval has file-level "
    "labels only and no safe files; samples are small, so most intervals overlap.",
])
put_image(T[26].rows[0].cells[0], "/home/claude/gp2/fig/fig4_recall_ci.png", 6.4)

# ================================================================ risks / next cycle
fill_rows(T[27], [
    ["R2  Benchmark small or synthetic, so results overstated", "Med", "High", "[C2] Partly mitigated: 44 own + 121 external cases, frozen holdout. Open: real-world code, independent label check", "H. E. Sarıçayır", "08.12.2026"],
    ["R1  LLM gives unstable or hallucinated verdicts", "Med", "High", "[C2] Schema, temperature 0, seed, full logging implemented; stability tests defined (docs/llm_protocol.md)", "H. E. Sarıçayır", "08.12.2026"],
    ["R6  [New] Data-set origin bias (tool-derived samples)", "High", "Med", "Report results per origin (Fig. 5); add real-world vulnerable code", "H. E. Sarıçayır", "08.12.2026"],
    ["R7  [New] Wrong CWE metadata in tool rules", "High", "Med", "CWE correction table; keep all candidates (D10)", "H. E. Sarıçayır", "24.11.2026"],
    ["R8  [New] No independent label reviewer available", "Med", "Med", "Supervisor asked for a reviewer; otherwise report reviewer background as a limitation", "H. E. Sarıçayır", "24.11.2026"],
    ["R3  Laptop hardware too weak for a local LLM", "Med", "Med", "Quantised 7B model; hosted API only on public code (guard implemented)", "H. E. Sarıçayır", "08.12.2026"],
    ["R4  Licence restrictions", "Low", "Med", "[C2] Mitigated: CodeQL academic clause; rule texts and SecurityEval not redistributed", "H. E. Sarıçayır", "Closed"],
    ["R5  Semgrep scan time", "Low", "Low", "[C2] Closed: cause was a blocked version check; curated set runs in 4.8 s", "H. E. Sarıçayır", "Closed"],
])
fill_rows(T[28], [
    ["Run LLM triage with local Qwen2.5-Coder 7B; tune prompt on dev only", "H. E. Sarıçayır", "llm_logs/*.jsonl; triage metrics", "100 % valid verdicts; FP reduction and recall loss on holdout reported (O3)", "08.12.2026", "Ollama on student laptop"],
    ["Verdict stability tests", "H. E. Sarıçayır", "Stability table", "Same-seed repeat and renamed-identifier agreement reported", "08.12.2026", "Previous task"],
    ["Flow-aware labels (source + sink lines) and re-scoring", "H. E. Sarıçayır", "labels v2 + new run", "All 29 own vulnerable cases relabelled; precision re-reported", "24.11.2026", "–"],
    ["CWE correction table for tool rules", "H. E. Sarıçayır", "rules/cwe_corrections.csv", "Covers tempfile-insecure → CWE-377 and both tainted-sql-string rules → CWE-89", "24.11.2026", "–"],
    ["Complete independent label review", "H. E. Sarıçayır", "Scored form; kappa", "15 cases scored; kappa reported", "24.11.2026", "Reviewer (R8)"],
    ["GitHub Actions workflow uploading SARIF", "H. E. Sarıçayır", ".github/workflows/scan.yml", "Runs on push; SARIF visible in code scanning", "08.12.2026", "–"],
], start=1)
set_cell(T[29].rows[0].cells[0], [
    ("tag", C2),
    "Demonstrable now from the command line: one command scans the three data sets with three engines, prints the metrics, "
    "and writes SARIF and a hashed evidence folder (Fig. 2).",
    "By Report #3: first LLM triage verdicts on the held-out findings, produced by a local model, with the JSONL log.",
    "If time is short, tasks are done in this order: LLM run, flow-aware labels, CWE corrections, label review, GitHub Actions.",
    "A short screen recording of the scan and the first triage run will be uploaded to the Blackboard video area with Report #3.",
])

# ================================================================ supervisor feedback (22 items)
fb = "08.11.2026"
items = [
    ("Preserve baseline; identify Cycle 2 changes", "Mark additions, corrections and responses", "Every narrative box has a 'Cycle 2 update' block above the unchanged Report #1 text; corrections marked [Correction]; new rows marked [C2]", "Done", "Whole report"),
    ("Record this evaluation in the feedback table", "One row per required improvement", "This table: 22 rows", "Done", "Sec. 10"),
    ("Git commit IDs for own code", "Version control", "github.com/HakanEgeS/graduation-project; Report #1 code = commit 32b5c47 (hash-identical to the 25.10 package)", "Done", "App. E"),
    ("Preserve raw tool outputs and logs", "Evidence folders", "evidence/<run>/raw, console.log, commands.log, env.txt, SHA256SUMS", "Done", "Fig. 2; App. E"),
    ("Benchmark ≥ 40 cases", "Extend benchmark", "44 own cases (18 dev + 26 holdout), 25 CWE types", "Done", "Sec. 08; App. D"),
    ("Independently labelled public data set", "Add external data", "SecurityEval, 121 cases, 69 CWEs, labelled by its authors", "Done", "Sec. 08; Fig. 5"),
    ("Independent review of part of the ground truth", "Human reviewer", "Anonymised 15-case kit; key hash committed (fef39e8); reviewer requested", "In progress", "review/; R8"),
    ("Line- or finding-level evaluation", "Replace file-level matching", "Sink-line matching; file level kept for comparison", "Done", "Sec. 08; D11"),
    ("Report exact, related, incorrect CWE separately", "CWE agreement", "Hierarchy-based agreement (CWE v4.9)", "Done", "Fig. 4; T11"),
    ("Keep all candidate CWEs", "Merge change", "All candidate CWEs kept per record", "Done", "Fig. 3; D10"),
    ("Better merge key than file + line", "Merge change", "File + line + related CWE; unit-tested", "Done", "D10; tests"),
    ("Document non-CWE findings", "Policy and review", "Kept, excluded from scores, reviewed: 36 reviewed, 3 genuine", "Done", "docs/non_cwe_findings.md"),
    ("SARIF 2.1.0 export validated", "Implement and validate", "Export passes the OASIS schema on all splits", "Done", "T07; Fig. 3"),
    ("CodeQL within licence", "Integrate CodeQL", "Integrated under the academic-research clause", "Done", "D9"),
    ("Repeated runtime with statistics", "Timing method", "5 repeats (CodeQL 3), mean/sd/min/max; start-up separate", "Done", "Sec. 08; timing.json"),
    ("Document curated rule selection", "Procedure", "Criteria and counts documented; renaming defect fixed", "Done", "docs/semgrep_rule_curation.md"),
    ("Does curation change recall / CWE coverage?", "Comparison", "No change on any split; −77 % runtime", "Done", "T12"),
    ("Separate development and evaluation data", "Data roles", "Dev / frozen holdout (3fefab1) / external", "Done", "D8"),
    ("Log LLM prompts, responses, models, parameters, seeds", "Logging", "Implemented in llm_triage.py; first real runs in cycle 3", "Partly done", "Sec. 06"),
    ("No source code to hosted services unless synthetic or public", "Privacy guard", "Hosted endpoints refused otherwise (tested)", "Done", "D14"),
    ("Define evaluation of LLM explanations and patches", "Protocol", "Triage, stability, CWE, explanation (two raters), patch (compile + re-scan)", "Done", "docs/llm_protocol.md"),
    ("Required filename and .docx", "Compliance", "This report: SE401-Report#2-220706031.HakanEge.Saricayir.docx", "Done", "File name"),
]
rows = [[fb, rec, act, resp, st, ev] for rec, act, resp, st, ev in items]
fill_rows(T[30], rows, start=1)
set_cell(T[31].rows[0].cells[0], [
    ("tag", C2),
    "The evaluation of Report #1 (08.11.2026, 94/100) asked for 22 improvements. 20 are done, 1 is partly done (LLM logging "
    "exists but has not yet been used with a model) and 1 is in progress (the independent label review, which needs a reviewer).",
    "The four points submitted for approval in Report #1 (objectives O1–O6, DAST out of scope, hosted LLMs only on public "
    "code, Python first) are still open, and the supervisor has been asked about them and about a reviewer.",
])
for c in T[31].rows[0].cells[0].paragraphs[-1:]:
    for r in c.runs:
        r.font.highlight_color = WD_COLOR_INDEX.YELLOW
set_cell(T[32].rows[1].cells[2], "17.11.2026", highlight=True)

# ================================================================ references
refcell = T[33].rows[0].cells[0]
ppr, sz = _fmt(refcell)
for txt in [
    "[24] M. L. Siddiq and J. C. S. Santos, “SecurityEval dataset: Mining vulnerability examples to evaluate machine learning-based code generation techniques,” in Proc. 1st Int. Workshop Mining Software Repositories Applications for Privacy and Security (MSR4P&S), 2022, doi: 10.1145/3549035.3561184.",
    "[25] GitHub, Inc., “CodeQL CLI bundle 2.27.4 and python-security-extended query suite.” [Online]. Available: https://github.com/github/codeql-action/releases (accessed Nov. 11, 2026).",
    "[26] The MITRE Corporation, “CWE List version 4.9,” accessed through the cwe2 Python package 3.0.0. [Online]. Available: https://cwe.mitre.org/ and https://pypi.org/project/cwe2/ (accessed Nov. 11, 2026).",
    "[27] E. B. Wilson, “Probable inference, the law of succession, and statistical inference,” J. Amer. Statist. Assoc., vol. 22, no. 158, pp. 209–212, 1927.",
    "[28] J. Cohen, “A coefficient of agreement for nominal scales,” Educ. Psychol. Meas., vol. 20, no. 1, pp. 37–46, 1960.",
]:
    _mk(refcell, ppr, sz, "p", txt)

# ================================================================ appendix index + appendices
fill_rows(T[34], [
    ["D", "[C2] Held-out benchmark and per-case results", "26 cases: label, CWE, pattern, engines, reported CWEs, agreement", "Sec. 08"],
    ["E", "[C2] Repository and evidence index", "Commit list and evidence folders", "Sec. 03, 07, 10"],
    ["F", "[C2] Report #1 figures (baseline, unchanged)", "Figures 1–4 of Report #1", "Sec. 06–08"],
], start=len(T[34].rows))

anchor = None
for p in d.paragraphs:
    if p.text.startswith("python3 prototype/scan_pipeline.py bench"):
        anchor = p._p
assert anchor is not None


def new_par(text, bold=False, size=10, italic=False):
    p = d.add_paragraph()
    r = p.add_run(text)
    r.bold, r.italic = bold, italic
    r.font.size = Pt(size)
    r.font.color.rgb = NAVY if bold else INK
    p.paragraph_format.space_before = Pt(8 if bold else 0)
    p.paragraph_format.space_after = Pt(4)
    return p


def new_table(header, rows, widths):
    t = d.add_table(rows=1 + len(rows), cols=len(header))
    t.style = d.styles["Table Grid"]
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        r = c.paragraphs[0].add_run(h)
        r.bold, r.font.size = True, Pt(8)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), "1F3B5C")
        c._tc.get_or_add_tcPr().append(shd)
    for ri, row in enumerate(rows):
        for ci, v in enumerate(row):
            r = t.rows[ri + 1].cells[ci].paragraphs[0].add_run(str(v))
            r.font.size = Pt(8)
            r.font.color.rgb = INK
    for row in t.rows:
        for ci, w in enumerate(widths):
            row.cells[ci].width = Inches(w)
    return t


import csv
labels = {r["case_id"]: r for r in csv.DictReader(open(f"{REPO}/bench/holdout/labels_holdout.csv"))}
pc = m["holdout"][U]["per_case"]
rowsD = []
for c in pc:
    l = labels[c["case"]]
    rowsD.append([c["case"], l["label"], l["cwe"], l["sink_lines"] or "–", l["pattern"],
                  "+".join(c["tools"]) or "–", ", ".join(c["reported_cwes"]) or "–", c["agreement"]])

elems = [new_par("Appendix D – Held-out benchmark and per-case results (run " + RUN + ", union of three engines, line level)", bold=True, size=11),
         new_table(["Case", "Label", "CWE", "Sink", "Pattern", "Detected by", "Reported CWEs (sink line)", "Agreement"],
                   rowsD, [1.35, 0.7, 0.65, 0.4, 0.95, 0.9, 1.15, 0.7]),
         new_par("Appendix E – Repository and evidence index", bold=True, size=11),
         new_par("Repository: https://github.com/HakanEgeS/graduation-project (branch main). The cycle-1 code was placed under "
                 "version control on 11.11.2026; commit 32b5c47 contains it unchanged (SHA-256 of every file identical to the "
                 "package delivered with Report #1 on 25.10.2026). Evidence folders: evidence/20261110T234538Z (first full run, "
                 "kept as evidence of the curation defect), evidence/" + RUN + " (results reported here), "
                 "evidence/report1-runtime-recheck. Each holds a SHA256SUMS file.")]
log = subprocess.run(["git", "-C", REPO, "log", "--reverse", "--format=%h|%ad|%s", "--date=format:%d.%m.%Y %H:%M"],
                     capture_output=True, text=True).stdout.strip().splitlines()
elems.append(new_table(["Commit", "Date (UTC+3)", "Message"], [l.split("|", 2) for l in log], [0.8, 1.2, 4.8]))
elems.append(new_par("Appendix F – Report #1 figures (baseline evidence, unchanged)", bold=True, size=11))
caps = {18: "Report #1 Figure 1 – Four-layer system architecture (cycle 1)",
        20: "Report #1 Figure 2 – Baseline pipeline run (25.10.2026)",
        22: "Report #1 Figure 3 – Benchmark pair v01/s01 and normalised finding",
        26: "Report #1 Figure 4 – File-level precision, recall and F1 (cycle 1)"}
import io
for idx in (18, 20, 22, 26):
    p = d.add_paragraph()
    p.add_run().add_picture(io.BytesIO(old_imgs[idx]), width=Inches(5.6 if idx != 22 else 5.0))
    elems.append(p)
    elems.append(new_par(caps[idx], size=9, italic=True))
for e in reversed(elems):
    anchor.addnext(e._tbl if hasattr(e, "_tbl") else e._p)

# ================================================================ figure captions + Figure 5
caps2 = {
    "Figure 1": "Figure 1  System architecture v0.2 (green: implemented; yellow: prototype, not yet evaluated; grey dashed: planned)",
    "Figure 2": f"Figure 2  Unedited console log of evaluation run {RUN} (3 data sets, 4 engine configurations, 5 repetitions)",
    "Figure 3": "Figure 3  Merged findings in SARIF 2.1.0 for case h15: all candidate CWEs kept; unrelated CWE kept separate",
    "Figure 4": "Figure 4  Recall and CWE-exact recall with 95 % Wilson intervals per engine and data set",
}
fig4_par = None
for p in d.paragraphs:
    for k, v in caps2.items():
        if p.text.startswith(k + " "):
            p.runs[0].text = v
            for r in p.runs[1:]:
                r._r.getparent().remove(r._r)
            if k == "Figure 4":
                fig4_par = p
img = d.add_paragraph()
img.alignment = 1
img.add_run().add_picture("/home/claude/gp2/fig/fig5_origin_bias.png", width=Inches(6.0))
cap = copy.deepcopy(fig4_par._p)
fig4_par._p.addnext(img._p)
img._p.addnext(cap)
from docx.text.paragraph import Paragraph
capp = Paragraph(cap, fig4_par._parent)
capp.runs[0].text = "Figure 5  [C2] SecurityEval file-level recall by sample origin: CodeQL is strongest on samples taken from CodeQL documentation"

d.core_properties.title = "SE 401 Graduation Project Progress Report #2"
import os
os.makedirs("/home/claude/gp2/out", exist_ok=True)
d.save(OUT)
print("saved", OUT)
