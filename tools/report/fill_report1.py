import copy, json, re
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_COLOR_INDEX
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

SRC = "tpl/template.docx"
OUT = "out/SE401-Report#1-220706031.HakanEge.Saricayir.docx"
d = docx.Document(SRC)
T = d.tables
INK = RGBColor(0x22, 0x22, 0x22)
REVIEW = []  # cells the student must personally confirm (highlighted)


def _base(cell):
    p0 = cell.paragraphs[0]
    ppr = copy.deepcopy(p0._p.pPr) if p0._p.pPr is not None else None
    sz = None
    for r in p0.runs:
        if r.font.size:
            sz = r.font.size
            break
    jc = p0.alignment
    return ppr, sz, jc


def set_cell(cell, content, bold=False, highlight=False, size=None):
    """content: str or list of str / ('b', str) / ('li', str) / ('h', str)."""
    ppr, sz, jc = _base(cell)
    sz = size or sz
    for p in list(cell.paragraphs):
        p._p.getparent().remove(p._p)
    items = content if isinstance(content, list) else [content]
    for it in items:
        kind, text = (it if isinstance(it, tuple) else ("p", it))
        p = cell.add_paragraph()
        if ppr is not None:
            p._p.insert(0, copy.deepcopy(ppr))
        if kind == "li":
            p.paragraph_format.left_indent = Inches(0.18)
            p.paragraph_format.first_line_indent = Inches(-0.14)
            text = "• " + text
        if len(items) > 1:
            p.paragraph_format.space_after = Pt(4)
        # inline **bold** support
        for i, part in enumerate(re.split(r"\*\*", text)):
            if not part:
                continue
            r = p.add_run(part)
            r.font.color.rgb = INK
            if sz:
                r.font.size = sz
            if bold or kind == "h" or i % 2 == 1:
                r.bold = True
            if highlight:
                r.font.highlight_color = WD_COLOR_INDEX.YELLOW


def fill_rows(t, rows, start=1):
    for ri, vals in enumerate(rows):
        for ci, v in enumerate(vals):
            if v is None:
                continue
            set_cell(t.rows[start + ri].cells[ci], v)


def set_par(p, text, keep_first_bold=False):
    runs = p.runs
    if keep_first_bold:
        for r in runs[1:]:
            r._r.getparent().remove(r._r)
        p.add_run(text)
    else:
        runs[0].text = text
        for r in runs[1:]:
            r._r.getparent().remove(r._r)


def put_image(cell, path, width_in):
    for p in list(cell.paragraphs)[1:]:
        p._p.getparent().remove(p._p)
    p = cell.paragraphs[0]
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    p.add_run().add_picture(path, width=Inches(width_in))


ev = json.load(open("results/findings.json"))["evaluation"]
per_file = json.load(open("results/per_file.json"))

# ---------------- Cover (T0) ----------------
fill_rows(T[0], [
    [None, "AI-Powered Vulnerability Detection and Secure Code Review System"],
    [None, "Hakan Ege Sarıçayır"],
    [None, "220706031"],
    [None, "Software Engineering"],
    [None, "SE 401 – Graduation Project I, Section 01"],
    [None, "Report #1"],
    [None, "06.10.2026 – 27.10.2026"],
    [None, "2026–2027 / Fall"],
], start=0)

# ---------------- Pre-submission check (T2) ----------------
checks = {(0, 0): True, (0, 1): False, (1, 0): True, (1, 1): True,
          (2, 0): True, (2, 1): True, (3, 0): True, (3, 1): False}
for (r, c), ok in checks.items():
    cell = T[2].rows[r].cells[c]
    for run in cell.paragraphs[0].runs:
        if "☐" in run.text and ok:
            run.text = run.text.replace("☐", "☒")
# File naming paragraphs: keep template text (they are instructions)

# ---------------- Identity (T3) ----------------
fill_rows(T[3], [
    [None, "AI-Powered Vulnerability Detection and Secure Code Review System"],
    [None, "Hakan Ege Sarıçayır (individual project)"],
    [None, "220706031"],
    [None, "Software Engineering"],
    [None, "SE 401 – Graduation Project I, Section 01 (Advisor: Prof. Dr. Asaf Varol)"],
    [None, "Report #1 (baseline report)"],
    [None, "06.10.2026 – 27.10.2026 (project assigned 06.10.2026)"],
    [None, "Not applicable – first report of the semester"],
    [None, "SE401-Report#1-220706031.HakanEge.Saricayir.docx"],
], start=0)

# ---------------- Version history (T4) ----------------
fill_rows(T[4], [
    ["#1", "27.10.2026", "1.0",
     "Baseline version: problem definition, measurable objectives, scope and constraints, literature and tool survey, "
     "four-layer architecture, 18-case labelled benchmark, baseline Bandit + Semgrep pipeline with first evaluation, risks and next-cycle plan.",
     "No – no prior feedback (first report)"],
    ["#2", "17.11.2026 (planned)", "–", "To be completed in the next cycle.", "–"],
    ["#3", "08.12.2026 (planned)", "–", "To be completed.", "–"],
    ["#4", "29.12.2026 (planned)", "–", "To be completed.", "–"],
])

# ---------------- Cycle at a glance (T5) ----------------
fill_rows(T[5], [["10 %", "On track", "Concept (baseline detection pipeline running)",
                  "SARIF export + LLM triage prototype – Report #2, 17.11.2026"]])

# ---------------- Milestones (T6) ----------------
fill_rows(T[6], [
    ["M1  Problem definition, objectives, literature and tool survey", "27.10.2026", "Complete", "100 %", "Sec. 04, 05; Refs [1]–[20]", "Baseline for all later reports"],
    ["M2  Baseline SAST pipeline and labelled micro-benchmark", "27.10.2026", "Complete", "100 %", "Fig. 2–4; App. B", "Bandit + Semgrep integrated"],
    ["M3  SARIF 2.1.0 export, CWE normalisation, CodeQL adapter, benchmark ≥ 40 cases", "17.11.2026", "Not started", "0 %", "Report #2", "Next cycle"],
    ["M4  LLM triage layer (true/false positive + explanation) – first experiment", "08.12.2026", "Not started", "0 %", "Report #3", "Local model first"],
    ["M5  Fix suggestion, GitHub Actions integration, comparative evaluation", "29.12.2026", "Not started", "0 %", "Report #4", ""],
    ["M6  Graduation Project I final report and demonstration video", "End of Fall semester (Blackboard date)", "Not started", "0 %", "Final report", "Compilation of Reports #1–#4"],
])

# ---------------- Workstreams (T7) ----------------
fill_rows(T[7], [
    ["Research and requirements", "– (first report)", "Problem analysis, 20 sources reviewed, objectives O1–O6, scope", "Complete (baseline)"],
    ["Architecture and design", "– (first report)", "Four-layer architecture and unified finding schema (Fig. 1)", "Active"],
    ["Implementation or prototyping", "– (first report)", "scan_pipeline.py: Bandit + Semgrep adapters, CWE filter, merge, evaluator", "Active"],
    ["Testing and validation", "– (first report)", "18-file labelled benchmark; tests T01–T06 (Sec. 08)", "Active"],
    ["Documentation and presentation", "– (first report)", "Report #1, figures, appendices", "Active"],
])

# ---------------- Progress summary (T8) ----------------
set_cell(T[8].rows[0].cells[0], [
    "**Cumulative status.** This is the first report, so the cumulative status and the work of this cycle are the same. "
    "The project is about 10 % complete against the two-semester plan and is on track.",
    "**Work completed in this cycle (06.10.2026 – 27.10.2026):**",
    ("li", "Defined the problem and proposed six measurable objectives (O1–O6) with explicit scope and constraints (Section 04)."),
    ("li", "Reviewed 12 academic and standards sources on learning-based and LLM-based vulnerability detection, and 8 technical "
           "sources on SAST tools, SARIF and LLM back-ends (Section 11)."),
    ("li", "Compared five SAST/code-review tools and selected Bandit and Semgrep as the first engines; CodeQL is planned next (Section 05, Appendix A)."),
    ("li", "Designed a four-layer architecture: detection, normalisation, AI review and output (Figure 1)."),
    ("li", "Built an 18-file labelled Python micro-benchmark (12 vulnerable files covering 11 CWE types, 6 safe counterparts)."),
    ("li", "Implemented the baseline orchestrator scan_pipeline.py and ran the first evaluation. The merged Bandit + Semgrep "
           f"output reached precision {ev['union']['precision']:.3f}, recall {ev['union']['recall']:.3f} and F1 {ev['union']['f1']:.3f} at file level (Sections 07–08)."),
    "**Main finding:** the two engines complement each other, but one vulnerability class (path traversal) was missed by both, one safe file "
    "was flagged, and only 6 of 11 detected files received the ground-truth CWE label. These gaps define the work of the next cycles.",
])

# ---------------- Objectives & scope ----------------
set_cell(T[9].rows[0].cells[0], [
    "**Problem.** Static application security testing (SAST) tools find many real weaknesses, but they produce large numbers "
    "of false alarms and give little explanation. In an industrial study about 76 % of static-analysis alarms were false "
    "positives, and each alarm takes a developer roughly 10–20 minutes to review [11]. Deep-learning detectors report high "
    "benchmark scores, but these results do not hold on cleaned, realistic data [6], [7]. Stand-alone large language models "
    "(LLMs) give unstable and sometimes hallucinated verdicts [9].",
    "**Intended users.** Software developers, code reviewers and small development teams, including student and open-source "
    "projects, that do not have a dedicated security team.",
    "**Value.** The system combines the deterministic, CWE-mapped findings of established SAST engines with an LLM layer. The LLM "
    "layer is limited to triaging those findings, explaining them in plain language and proposing fixes; it does not search "
    "for vulnerabilities on its own. Recent hybrid work shows this combination can raise detection and remove most false "
    "positives [10], [11]. The expected value is fewer false alarms, faster and more understandable secure code review, and "
    "feedback inside the pull-request workflow.",
])
set_cell(T[10].rows[0].cells[0], [
    "Objectives are proposed in this report for supervisor approval. The status at the end of cycle 1 is given in brackets.",
    ("li", "**O1 – Multi-engine detection:** integrate at least three SAST engines (Bandit, Semgrep, CodeQL) behind one orchestrator. "
           "[Advanced: 2 of 3 integrated]"),
    ("li", "**O2 – Normalisation:** convert all findings into one schema and SARIF 2.1.0, map them to CWE, and merge duplicate "
           "findings across tools. [Advanced: unified schema, CWE filter and line-level merge implemented; SARIF pending]"),
    ("li", "**O3 – LLM triage:** classify each finding as a true or false positive with a rationale. Target: at least 50 % fewer "
           "false positives than the raw SAST union, with a recall loss of at most 5 percentage points. [Not started]"),
    ("li", "**O4 – Explanation and fix:** generate a CWE-specific explanation and patch. Target: at least 80 % of patches remove "
           "the finding on re-scan and keep the code syntactically valid. [Not started]"),
    ("li", "**O5 – Evaluation:** grow the labelled benchmark to at least 50 cases covering at least 15 CWE types from the 2025 CWE "
           "Top 25 / OWASP Top 10:2025, and add a public dataset. Report precision, recall, F1, false-positive reduction and "
           "runtime. [Advanced: 18-case baseline and evaluator built]"),
    ("li", "**O6 – Delivery:** a command-line tool and a GitHub Actions workflow that comments on pull requests; a web dashboard "
           "is a stretch goal. [Advanced: CLI with JSON report]"),
])
set_cell(T[11].rows[0].cells[0], [
    "**Included:** static analysis of source code at repository and pull-request level; Python as the first target language, "
    "with later extension through Semgrep's multi-language rules; triage, explanation and fix suggestions for SAST findings; "
    "evaluation on labelled benchmarks.",
    "**Excluded:** dynamic testing (DAST), penetration testing or exploitation of running systems, binary analysis, and "
    "committing fixes automatically without human approval.",
    "**Constraints:**",
    ("li", "**Privacy:** source code sent to a hosted LLM leaves the developer's machine. The default back-end will therefore be "
           "a local open-weight model; hosted APIs are used only on synthetic or public code [16], [17]."),
    ("li", "**Ethics:** vulnerable samples are synthetic and written for this project; no third-party system is scanned without permission."),
    ("li", "**Licensing:** the Semgrep rules are used under the Semgrep Rules License for non-commercial research [13]. The CodeQL CLI "
           "will be used only for academic research or on OSI-licensed public code, as its terms require [15]."),
    ("li", "**Cost and resources:** zero budget, one student, two semesters, consumer laptop hardware. Any local model must run on CPU "
           "or a consumer GPU (7B-parameter class)."),
    ("li", "**Schedule:** one report every three weeks (Section 09)."),
])
fill_rows(T[12], [
    ["None – baseline report; objectives O1–O6 are proposed for approval", "First definition of scope", "None", "Pending (objectives to be confirmed)"],
    ["None", "–", "–", "Not required"],
    ["None", "–", "–", "Not required"],
])

# ---------------- Work completed (T13–T15) ----------------
set_cell(T[13].rows[0].cells[0], [
    "All tasks were carried out by the student, Hakan Ege Sarıçayır (individual project).",
    ("li", "**Project definition:** analysed the approved title, the reporting rules and the evaluation rubric; wrote the problem "
           "statement, objectives O1–O6, scope and constraints."),
    ("li", "**Literature review:** studied deep-learning detectors (VulDeePecker [1], Devign [2], LineVul [3]), benchmark datasets and "
           "their data-quality problems [4]–[8], LLM evaluations [9], hybrid SAST + LLM systems [10], [11] and the current "
           "weakness taxonomies [12], [13a]."),
    ("li", "**Tool survey:** compared Semgrep CE, Bandit, CodeQL, SonarQube Community Build, Snyk Code and GitHub Copilot Autofix by "
           "licence, languages, analysis method, CWE support and output formats (Appendix A). Also studied the SARIF 2.1.0 "
           "standard [19] and the trade-offs between local and hosted LLM back-ends [16]–[18]."),
    ("li", "**Architecture:** designed the four-layer architecture in Figure 1 and the unified finding schema "
           "(tool, rule_id, file, line, severity, cwe, message, tools)."),
    ("li", "**Benchmark:** wrote 18 small Python files: 12 vulnerable files covering 11 CWE types (two share CWE-502) and 6 safe "
           "counterparts implementing the recommended secure pattern, and recorded the ground truth in labels.csv (Appendix B)."),
    ("li", "**Baseline prototype:** implemented scan_pipeline.py, which runs both engines, normalises their JSON output, filters "
           "findings that have no CWE mapping, merges findings on the same line and computes precision, recall and F1 against "
           "the labels (Figures 2–4)."),
])
fill_rows(T[14], [
    ["Problem definition, objectives, scope", "H. E. Sarıçayır", "Problem statement and measurable objectives", "Aim, O1–O6, scope and constraints", "Complete", "Sec. 04"],
    ["Literature review", "H. E. Sarıçayır", "≥ 10 relevant sources", "12 academic / standards sources", "Complete", "Refs [1]–[13b]"],
    ["SAST tool and LLM back-end survey", "H. E. Sarıçayır", "Tool comparison and selection", "6 tools compared; Bandit + Semgrep selected", "Complete", "App. A; Refs [14]–[20]"],
    ["System architecture design", "H. E. Sarıçayır", "Architecture diagram", "Four-layer architecture and finding schema", "Complete", "Fig. 1"],
    ["Labelled micro-benchmark", "H. E. Sarıçayır", "≥ 15 labelled cases", "18 cases, 11 CWE types", "Complete", "Fig. 3; App. B"],
    ["Baseline pipeline and evaluation", "H. E. Sarıçayır", "Two engines integrated with metrics", "scan_pipeline.py with P/R/F1 per tool; SARIF export not yet", "Partial", "Fig. 2, 4; Sec. 08"],
])
set_cell(T[15].rows[0].cells[0], [
    ("li", "**D1 – Hybrid SAST-first design (instead of an end-to-end deep-learning detector or a stand-alone LLM).** "
           "Deep-learning detectors lose most of their accuracy on de-duplicated, time-split data: F1 drops from 68.26 % to "
           "3.09 % on PrimeVul [7], and 20–71 % of labels in common datasets are wrong [6]. Stand-alone LLMs change their answer "
           "in 17–26 % of cases after trivial renaming [9]. Using the LLM only to triage and explain SAST findings has been shown "
           "to double detections [10] and remove 94–98 % of false positives [11]."),
    ("li", "**D2 – Bandit and Semgrep as the first engines.** Both are free, install with pip and output JSON with CWE metadata [13], "
           "[14]. SonarQube Community Build was rejected because it needs a server and has no taint analysis in the free "
           "edition [20]. Snyk Code was rejected because it is proprietary and limited to 100 tests per month. CodeQL offers "
           "the deepest data-flow analysis [15] but has licence restrictions, so it is scheduled for cycle 2."),
    ("li", "**D3 – Python as the first target language.** Bandit is Python-specific and both engines have mature Python rule sets. "
           "Python web frameworks such as Flask also cover several OWASP Top 10:2025 categories."),
    ("li", "**D4 – SARIF 2.1.0 as the interchange format.** SARIF is an OASIS standard [19] that Semgrep, Bandit and CodeQL can all "
           "emit and that GitHub code scanning imports. Cycle 1 uses the native JSON outputs; SARIF export is planned for cycle 2."),
    ("li", "**D5 – LLM back-end behind an OpenAI-compatible interface.** The default is a local model served by Ollama, for privacy "
           "and reproducibility with a fixed seed and temperature 0 [17], [18]. A hosted API is used for comparison runs on "
           "non-sensitive code only [16]."),
    ("li", "**D6 – Count only CWE-mapped findings.** The first run showed that three Semgrep findings came from code-quality rules "
           "(for example use-raise-for-status) and inflated Semgrep's apparent detection of v04. The evaluator now excludes "
           "findings without a CWE by default; they can be restored with --include-non-security."),
    ("li", "**D7 – Pin the Semgrep rule set.** The community rules are cloned at commit 16b9e6d (21.10.2026) instead of being "
           "fetched online at each run, so that results are reproducible."),
])

# ---------------- System development (T16–T19) ----------------
set_cell(T[16].rows[0].cells[0], [
    "The current system is a command-line baseline of the detection and normalisation layers (green boxes in Figure 1).",
    ("li", "**Orchestrator** (scan_pipeline.py, about 150 lines of Python): receives a target directory, runs the engine adapters "
           "and writes results/findings.json."),
    ("li", "**Bandit adapter:** runs bandit -r -f json and maps each result to the unified schema, taking the CWE from issue_cwe."),
    ("li", "**Semgrep adapter:** runs semgrep scan --json --metrics=off with the pinned Python rule set and reads the CWE from each "
           "rule's metadata."),
    ("li", "**Normaliser:** drops findings without a CWE, then merges findings at the same file and line into one record whose "
           "'tools' field lists every engine that reported it."),
    ("li", "**Evaluator:** compares flagged files with labels.csv and reports TP, FP, FN, TN, precision, recall and F1 for each "
           "engine and for the union."),
    "**Data flow:** source files → engines → raw JSON → unified findings → merged findings → JSON report and evaluation table. "
    "The interface to the planned AI review layer is the merged finding record shown in Figure 3.",
])
set_cell(T[17].rows[0].cells[0], [
    ("li", "**Added this cycle:**"),
    ("li", "Python 3.13.17"),
    ("li", "Bandit 1.9.4"),
    ("li", "Semgrep CE 1.182.1, with the semgrep-rules repository pinned at commit 16b9e6d (337 Python rule files)"),
    ("li", "matplotlib, for charts"),
    ("li", "Graphviz, for diagrams"),
    ("li", "Git, for version control"),
    ("li", "**Platform:** Linux"),
    ("li", "**Dataset:** project micro-benchmark bench/ (18 files) with labels.csv"),
    ("li", "**Planned for the next cycles:**"),
    ("li", "CodeQL CLI with the Python query pack"),
    ("li", "Ollama with Qwen2.5-Coder 7B as the local LLM [18]"),
    ("li", "A hosted LLM API for comparison runs"),
    ("li", "GitHub Actions for CI"),
    ("li", "A SARIF validator"),
])
put_image(T[18].rows[0].cells[0], "fig/fig1_architecture.png", 6.2)
set_cell(T[19].rows[0].cells[0], [
    "Figure 1 shows the target architecture. Green solid boxes were implemented in this cycle; grey dashed boxes are planned. "
    "Layer 1 runs independent SAST engines. Layer 2 turns their different outputs into one CWE-mapped schema; this enables "
    "cross-tool merging and evaluation, and later SARIF export. Layer 3 is the project's main contribution: an LLM that only "
    "judges and explains findings that a deterministic engine has already produced, which addresses the instability reported "
    "for stand-alone LLMs [9]. Layer 4 delivers the results to developers.",
    "Because this is the first report, there is no earlier version to compare with. Future reports will mark which boxes changed status.",
])

# ---------------- Evidence (T20–T23) ----------------
put_image(T[20].rows[0].cells[0], "fig/fig2_pipeline_run.png", 6.2)
set_cell(T[21].rows[0].cells[0], [
    "**Date:** 25.10.2026. **Version:** scan_pipeline.py v0.1 (cycle 1). **Configuration:** Python 3.13.17, Bandit 1.9.4, Semgrep "
    "1.182.1, rules pinned at commit 16b9e6d, default CWE filter on.",
    "**Action shown:** a full scan of the 18-file benchmark.",
    "**Result:** Bandit produced 16 findings in 0.17 s and Semgrep 14 findings in 118.88 s. After filtering 3 findings without "
    "a CWE, they merged into 15 unique findings. Eight lines were reported by both engines and appear once, marked bandit+semgrep.",
    "This evidence supports tasks 5 and 6 in the Task Record, milestone M2 and objectives O1, O2 and O5. It also shows a "
    "performance issue: Semgrep loads all 337 rule files and takes about 700 times longer than Bandit. This is recorded as risk R5.",
])
put_image(T[22].rows[0].cells[0], "fig/fig3_sample_and_finding.png", 5.6)
set_cell(T[23].rows[0].cells[0], [
    "Figure 3 shows one benchmark pair and the normalised output it produces. v01_sqli.py builds an SQL query by string "
    "formatting (CWE-89). s01_sqli_param.py is the safe counterpart with a parameterised query. The JSON record is the "
    "merged finding for v01: both engines reported line 4 and the CWE matches the ground truth. The safe version produced no finding.",
    "This record is the input format the planned LLM triage layer (objective O3) will receive. It is linked to the benchmark "
    "task, objective O2 and tests T01–T02.",
])

# ---------------- Testing (T24–T26) ----------------
fill_rows(T[24], [
    ["T01", "Pipeline runs both engines (O1)", "Execution", "bench/ (18 files)", "JSON report containing results of both tools", "16 Bandit + 14 Semgrep findings, report written", "Pass"],
    ["T02", "Cross-tool merge (O2)", "Output inspection", "findings.json", "A line reported by both tools appears once", "8 lines merged, tools = bandit+semgrep", "Pass"],
    ["T03", "Non-security findings excluded (D6)", "Output inspection", "Default run", "No finding without CWE", "3 code-quality findings filtered", "Pass"],
    ["T04", "Union recall ≥ 0.90 on vulnerable files (O5)", "Metric vs labels.csv", "12 vulnerable files", "≥ 11 of 12 detected", "11 of 12 (0.917); v06 path traversal missed", "Pass"],
    ["T05", "No alarms on safe files (O3 baseline)", "Metric vs labels.csv", "6 safe files", "0 flagged", "1 flagged (s02, Bandit B404/B607, Low)", "Fail"],
    ["T06", "Reported CWE matches ground truth (O2)", "Per-file comparison", "11 detected files", "11 of 11 exact match", "6 of 11 exact match", "Fail"],
])
set_cell(T[25].rows[0].cells[0], [
    "**Quantitative results** (file level; full per-file table in Appendix B):",
    ("li", f"**Bandit:** precision {ev['bandit']['precision']:.3f}, recall {ev['bandit']['recall']:.3f}, F1 {ev['bandit']['f1']:.3f}."),
    ("li", f"**Semgrep:** precision {ev['semgrep']['precision']:.3f}, recall {ev['semgrep']['recall']:.3f}, F1 {ev['semgrep']['f1']:.3f}."),
    ("li", f"**Union:** precision {ev['union']['precision']:.3f}, recall {ev['union']['recall']:.3f}, F1 {ev['union']['f1']:.3f}."),
    "Merging the two engines raised recall from 0.833 and 0.750 to 0.917, so they complement each other. Bandit alone found "
    "v04 (hard-coded password) and v11 (insecure random); Semgrep alone found v07 (reflected XSS).",
    "**Failures and anomalies:**",
    ("li", "**v06 path traversal (CWE-22) was missed by both engines.** Detecting it requires tracking data from request.args into "
           "send_file, which pattern rules without cross-statement taint tracking do not cover. Planned action: add CodeQL data-flow "
           "queries and Semgrep taint-mode rules."),
    ("li", "**T05 failed.** The safe s02 file was flagged by Bandit's informational checks B404 (subprocess import) and B607 (partial "
           "executable path). This is the kind of low-value alarm that the LLM triage layer is meant to remove."),
    ("li", "**T06 failed.** Five detected files received a different but related CWE: CWE-259 instead of CWE-798, CWE-327 instead of "
           "CWE-328, CWE-78 instead of CWE-95, CWE-20 instead of CWE-502, and CWE-94 instead of CWE-489. The merge also keeps "
           "only the first engine's CWE. Planned action: a CWE normalisation table using the CWE hierarchy, and keeping all "
           "candidate CWEs."),
    "**Limitations.** The benchmark is small, synthetic and written by the author, and results are measured at file level. "
    "The scores are therefore a functional baseline and say little about real-world accuracy; realistic benchmarks give much "
    "lower scores [6], [7]. Next validation step: a benchmark of at least 40 cases, line-level matching, and a public dataset.",
])
put_image(T[26].rows[0].cells[0], "fig/fig4_baseline_results.png", 6.0)

# ---------------- Risks (T27) ----------------
fill_rows(T[27], [
    ["R1  LLM gives unstable or hallucinated verdicts [9]", "Med", "High", "LLM sees only SAST findings plus context; structured JSON output; temperature 0 and fixed seed; all prompts logged; explanation faithfulness measured", "H. E. Sarıçayır", "08.12.2026"],
    ["R2  Benchmark too small or synthetic, so results overstated [6], [7]", "High", "High", "Grow to ≥ 40 cases, then ≥ 50; add a public dataset; line-level matching; state limitations", "H. E. Sarıçayır", "17.11.2026"],
    ["R3  Laptop hardware too weak for a local LLM", "Med", "Med", "Quantised 7B model; batch processing; hosted API fallback on non-sensitive code only", "H. E. Sarıçayır", "08.12.2026"],
    ["R4  Licence restrictions (Semgrep rules, CodeQL terms) [13], [15]", "Low", "Med", "Academic, non-commercial use only; CodeQL on public OSI-licensed code; Opengrep as an alternative", "H. E. Sarıçayır", "17.11.2026"],
    ["R5  Semgrep scan time (≈ 119 s on 18 files)", "High", "Med", "Curated security-only rule subset; measure runtime per rule set", "H. E. Sarıçayır", "17.11.2026"],
])
fill_rows(T[28], [
    ["SARIF 2.1.0 export and CWE normalisation table", "H. E. Sarıçayır", "sarif_export.py, cwe_map.json", "Output validates against the SARIF 2.1.0 schema; T06 ≥ 10 of 11", "17.11.2026", "–"],
    ["Curated Semgrep security rule set", "H. E. Sarıçayır", "rules/ subset with runtime log", "Scan time < 20 s; recall not lower than 0.750", "10.11.2026", "–"],
    ["Extend benchmark (taint cases, safe look-alikes)", "H. E. Sarıçayır", "bench/ ≥ 40 cases, ≥ 15 CWE types", "Labels reviewed; covers CWE-22 and further Top 25 entries", "14.11.2026", "–"],
    ["CodeQL adapter for Python", "H. E. Sarıçayır", "codeql adapter in pipeline", "Runs on the benchmark; findings merged; v06 re-tested", "17.11.2026", "CodeQL CLI installed"],
    ["Local LLM set-up and triage prompt prototype", "H. E. Sarıçayır", "llm_triage.py (prototype)", "Valid JSON verdict for 100 % of the 15 baseline findings", "17.11.2026", "Ollama model download"],
    ["Prepare and submit Report #2", "H. E. Sarıçayır", "SE401-Report#2-… .docx", "Submitted before the deadline with feedback addressed", "17.11.2026", "Supervisor feedback on Report #1"],
])
set_cell(T[29].rows[0].cells[0], [
    "By Report #2 the following will be demonstrable from the command line:",
    ("li", "a scan of the extended benchmark with three engines (Bandit, Semgrep, CodeQL);"),
    ("li", "a SARIF 2.1.0 file that passes validation;"),
    ("li", "the first LLM triage verdicts (true or false positive, with rationale) for the baseline findings, produced by the local model."),
    "Once triage works end to end, a short screen-recorded demonstration video will be uploaded to the Blackboard video "
    "submission area, as the reporting rules require.",
])

# ---------------- Supervisor feedback (T30–T32) ----------------
fill_rows(T[30], [
    ["–", "No supervisor feedback session had taken place before this first report.", "–", "Feedback on Report #1 will be recorded here and addressed in Report #2.", "Not applicable", "–"],
])
for c in T[30].rows[1].cells:
    for p in c.paragraphs:
        for r in p.runs:
            r.font.highlight_color = WD_COLOR_INDEX.YELLOW
set_cell(T[31].rows[0].cells[0],
         "This is the baseline report, so no supervisor feedback has been incorporated yet. Advice from Prof. Dr. Asaf Varol, in "
         "particular approval of objectives O1–O6 and the proposed scope, will be summarised here and acted on in Report #2.",
         highlight=True)
set_cell(T[32].rows[1].cells[0], "Hakan Ege Sarıçayır")
set_cell(T[32].rows[1].cells[2], "27.10.2026", highlight=True)

# ---------------- References (T33) ----------------
refs = [
    "[1] Z. Li et al., “VulDeePecker: A deep learning-based system for vulnerability detection,” in Proc. NDSS, 2018. [Online]. Available: https://arxiv.org/abs/1801.01681",
    "[2] Y. Zhou, S. Liu, J. Siow, X. Du, and Y. Liu, “Devign: Effective vulnerability identification by learning comprehensive program semantics via graph neural networks,” in Proc. NeurIPS, 2019.",
    "[3] M. Fu and C. Tantithamthavorn, “LineVul: A transformer-based line-level vulnerability prediction,” in Proc. 19th Int. Conf. Mining Software Repositories (MSR), 2022. [Online]. Available: https://ieeexplore.ieee.org/document/9796256",
    "[4] J. Fan, Y. Li, S. Wang, and T. N. Nguyen, “A C/C++ code vulnerability dataset with code changes and CVE summaries,” in Proc. 17th Int. Conf. Mining Software Repositories (MSR), 2020.",
    "[5] Y. Chen, Z. Ding, L. Alowain, X. Chen, and D. Wagner, “DiverseVul: A new vulnerable source code dataset for deep learning based vulnerability detection,” in Proc. RAID, 2023. [Online]. Available: https://arxiv.org/abs/2304.00409",
    "[6] R. Croft, M. A. Babar, and M. M. Kholoosi, “Data quality for software vulnerability datasets,” in Proc. 45th IEEE/ACM Int. Conf. Software Engineering (ICSE), 2023. [Online]. Available: https://arxiv.org/abs/2301.05456",
    "[7] Y. Ding et al., “Vulnerability detection with code language models: How far are we?,” in Proc. 47th IEEE/ACM Int. Conf. Software Engineering (ICSE), 2025. [Online]. Available: https://arxiv.org/abs/2403.18624",
    "[8] National Institute of Standards and Technology, “Juliet Test Suite for C/C++ v1.3 and Java v1.3,” Software Assurance Reference Dataset. [Online]. Available: https://samate.nist.gov/SARD/test-suites/112",
    "[9] S. Ullah, M. Han, S. Pujar, H. Pearce, A. Coskun, and G. Stringhini, “LLMs cannot reliably identify and reason about security vulnerabilities (yet?): A comprehensive evaluation, framework, and benchmarks,” in Proc. IEEE Symp. Security and Privacy (SP), 2024, pp. 862–880, doi: 10.1109/SP54263.2024.00210.",
    "[10] Z. Li, S. Dutta, and M. Naik, “IRIS: LLM-assisted static analysis for detecting security vulnerabilities,” in Proc. 13th Int. Conf. Learning Representations (ICLR), 2025. [Online]. Available: https://arxiv.org/abs/2405.17238",
    "[11] X. Du et al., “Reducing false positives in static bug detection with LLMs: An empirical study in industry,” arXiv:2601.18844, 2026 (preprint).",
    "[12] MITRE, “2025 CWE Top 25 Most Dangerous Software Weaknesses,” Dec. 2025. [Online]. Available: https://cwe.mitre.org/top25/",
    "[13a] OWASP Foundation, “OWASP Top 10:2025.” [Online]. Available: https://top10.owasp.org/2025/",
    "[13] Semgrep, Inc., “Licensing” and “Supported languages for Semgrep Community Edition,” Semgrep Docs. [Online]. Available: https://docs.semgrep.dev/licensing (accessed Oct. 25, 2026).",
    "[14] PyCQA, “Bandit documentation.” [Online]. Available: https://bandit.readthedocs.io/ (accessed Oct. 25, 2026).",
    "[15] GitHub, Inc., “GitHub CodeQL terms and conditions” and “About data flow analysis.” [Online]. Available: https://codeql.github.com/docs/ (accessed Oct. 25, 2026).",
    "[16] Anthropic PBC, “Commercial terms of service.” [Online]. Available: https://www.anthropic.com/legal/commercial-terms (accessed Oct. 25, 2026).",
    "[17] Ollama, “OpenAI compatibility.” [Online]. Available: https://docs.ollama.com/api/openai-compatibility (accessed Oct. 25, 2026).",
    "[18] Qwen Team, “Ollama – Qwen documentation.” [Online]. Available: https://qwen.readthedocs.io/en/stable/run_locally/ollama.html (accessed Oct. 25, 2026).",
    "[19] OASIS, “Static Analysis Results Interchange Format (SARIF) Version 2.1.0,” OASIS Standard, Mar. 2020. [Online]. Available: https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html",
    "[20] SonarSource S.A., “SonarQube Community Build – Languages overview” and “Why upgrade from Community Build.” [Online]. Available: https://docs.sonarsource.com/sonarqube-community-build/ (accessed Oct. 25, 2026).",
]
set_cell(T[33].rows[0].cells[0], refs, size=Pt(8.5))

fill_rows(T[34], [
    ["A", "SAST tool comparison", "Licence, languages, analysis method, CWE support and output format of 6 tools", "Sec. 05 (D2)"],
    ["B", "Benchmark labels and per-file results", "18 benchmark files, ground-truth CWE, engines that flagged each file, reported CWE", "Sec. 07, 08"],
    ["C", "Prototype source code and reproduction", "Repository layout and command to reproduce Figures 2–4", "Sec. 06, 08"],
    ["–", "–", "–", "–"],
    ["–", "–", "–", "–"],
    ["–", "–", "–", "–"],
])

# ---------------- Appendices (inserted after appendix index table) ----------------
anchor = T[34]._tbl


def new_par(text, bold=False, size=10, after=None, italic=False):
    p = d.add_paragraph()
    r = p.add_run(text)
    r.bold = bold
    r.italic = italic
    r.font.size = Pt(size)
    r.font.color.rgb = RGBColor(0x1F, 0x3B, 0x5C) if bold else INK
    p.paragraph_format.space_before = Pt(8 if bold else 0)
    p.paragraph_format.space_after = Pt(4)
    return p


def new_table(header, rows, widths):
    t = d.add_table(rows=1 + len(rows), cols=len(header))
    t.style = d.styles["Table Grid"]
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        r = c.paragraphs[0].add_run(h)
        r.bold = True
        r.font.size = Pt(8)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        tcPr = c._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), "1F3B5C")
        tcPr.append(shd)
    for ri, row in enumerate(rows):
        for ci, v in enumerate(row):
            c = t.rows[ri + 1].cells[ci]
            c.text = ""
            r = c.paragraphs[0].add_run(str(v))
            r.font.size = Pt(8)
            r.font.color.rgb = INK
    for row in t.rows:
        for ci, w in enumerate(widths):
            row.cells[ci].width = Inches(w)
    return t


elems = []
elems.append(new_par("Appendix A – SAST tool comparison (sources [13]–[15], [20]; accessed 25.10.2026)", bold=True, size=11))
elems.append(new_table(
    ["Tool", "Licence / cost", "Languages", "Analysis method", "CWE support", "Output", "Decision"],
    [
        ["Semgrep CE", "LGPL-2.1 engine; rules under Semgrep Rules License", "30+ incl. Python, Java, JS/TS, Go, C/C++", "Pattern matching; taint mode limited to one function in CE", "CWE/OWASP metadata on security rules", "JSON, SARIF, JUnit", "Selected (cycle 1)"],
        ["Bandit", "Apache-2.0, free", "Python only", "AST plug-in checks, no taint tracking", "issue_cwe per finding", "JSON, SARIF, CSV, HTML", "Selected (cycle 1)"],
        ["CodeQL", "Free for academic research and OSI-licensed code", "C/C++, C#, Go, Java/Kotlin, JS/TS, Python, Ruby, Rust, Swift", "Relational DB + QL; global data flow and taint tracking", "Every security query mapped to CWE", "SARIF, CSV", "Planned (cycle 2)"],
        ["SonarQube Community Build", "LGPL core; analysers source-available", "22 languages (no C/C++)", "Rule-based; no taint analysis in free edition", "CWE/OWASP reports paid", "Server UI; imports SARIF", "Rejected"],
        ["Snyk Code", "Proprietary; free tier 100 tests/month", "Many", "Cloud-based SAST", "Yes", "Cloud UI / CLI", "Comparison only"],
        ["GitHub Copilot Autofix", "Free on public repos (CodeQL alerts)", "CodeQL languages", "LLM fix generation from CodeQL alerts", "Inherited from CodeQL", "GitHub code scanning", "Baseline for O4"],
    ], [0.85, 1.15, 1.0, 1.25, 0.95, 0.8, 0.8]))
elems.append(new_par("Appendix B – Benchmark labels and per-file results (run of 25.10.2026)", bold=True, size=11))
elems.append(new_table(
    ["File", "Label", "Ground-truth CWE", "Flagged by", "Reported CWE", "CWE match"],
    [[f, "Vulnerable" if v == "1" else "Safe", cwe, tools, rc, ("Yes" if m else ("No" if v == "1" and tools != "-" else "–"))]
     for f, v, cwe, tools, rc, m in per_file],
    [1.75, 0.85, 1.1, 1.2, 1.1, 0.8]))
elems.append(new_par("Appendix C – Prototype source code and reproduction", bold=True, size=11))
elems.append(new_par("Repository layout: prototype/scan_pipeline.py (orchestrator, adapters, merge, evaluator); bench/vuln/*.py and "
                     "bench/safe/*.py (benchmark); bench/labels.csv (ground truth); results/findings.json and results/console.txt "
                     "(outputs of the run shown in Figure 2). Reproduction command:"))
elems.append(new_par("python3 prototype/scan_pipeline.py bench --rules semgrep-rules/python --labels bench/labels.csv --out results/findings.json", size=8.5, italic=True))
for e in reversed(elems):
    anchor.addnext(e._tbl if hasattr(e, "_tbl") else e._p)

d.core_properties.author = "Hakan Ege Sarıçayır"
d.core_properties.title = "SE 401 Graduation Project Progress Report #1"
import os
os.makedirs("out", exist_ok=True)
d.save(OUT)
print("saved", OUT)
