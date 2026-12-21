"""Build Report #3 cumulatively on top of the submitted Report #2 document.
Every narrative box gets a 'Cycle 3 update' block at the top; the Report #2 text (with its own
'Cycle 2 update' and 'Cycle 1 baseline' blocks) follows unchanged. New rows are marked [C3];
corrections are marked [Correction]. Yellow highlight = value the student must confirm."""
import copy, csv, io, json, re, subprocess
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_COLOR_INDEX
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.text.paragraph import Paragraph

SRC = "/home/claude/gp3/r2.docx"
OUT = "/home/claude/gp3/out/SE401-Report#3-220706031.HakanEge.Saricayir.docx"
REPO = "/home/claude/repo"
FIG = "/home/claude/gp3/fig"
RUN = "20261204T150256Z"
L1, L2 = "llm-20261204T172620Z", "llm-20261204T175956Z-v2"
EVAL_DATE = "04.12.2026"
d = docx.Document(SRC)
T = d.tables
INK = RGBColor(0x22, 0x22, 0x22)
NAVY = RGBColor(0x1F, 0x3B, 0x5C)
C3 = "Cycle 3 update (18.11.2026 – 09.12.2026)"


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
        hl = highlight
        for j, sub in enumerate(re.split(r"\^\^", part)):      # ^^text^^ = highlighted span
            if not sub:
                continue
            r = p.add_run(sub)
            r.font.color.rgb = color or INK
            if size or sz:
                r.font.size = size or sz
            if kind in ("h", "tag") or i % 2 == 1:
                r.bold = True
            if hl or j % 2 == 1:
                r.font.highlight_color = WD_COLOR_INDEX.YELLOW
    return p


def set_cell(cell, content, highlight=False, size=None):
    ppr, sz = _fmt(cell)
    for p in list(cell.paragraphs):
        p._p.getparent().remove(p._p)
    for it in (content if isinstance(content, list) else [content]):
        kind, text = it if isinstance(it, tuple) else ("p", it)
        _mk(cell, ppr, sz, kind, text, highlight, size=size)


def prepend(cell, items):
    """Cycle 3 block on top; the existing Report #2 text stays below with its own labels."""
    ppr, sz = _fmt(cell)
    old = list(cell.paragraphs)
    new = [_mk(cell, ppr, sz, "tag", C3, color=NAVY)]
    for it in items:
        kind, text = it if isinstance(it, tuple) else ("p", it)
        new.append(_mk(cell, ppr, sz, kind, text))
    anchor = old[0]._p
    for p in new:
        anchor.addprevious(p._p)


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


# ------------------------------------------------------------------ data
m = json.load(open(f"{REPO}/evidence/{RUN}/results/metrics.json"))
mf = json.load(open(f"{REPO}/evidence/{RUN}/results/metrics_flow.json"))
A1 = json.load(open(f"{REPO}/evidence/{L1}/analysis/llm_analysis.json"))
A2 = json.load(open(f"{REPO}/evidence/{L2}/analysis/llm_analysis.json"))
U = next(k for k in m["holdout"] if k.startswith("union"))


def ci(v):
    return f"{v[0]:.3f} [{v[1]:.2f}–{v[2]:.2f}]"


h_s, h_f = m["holdout"][U], mf["holdout"][U]
assert h_s["records_total"] == 28 and h_f["records_true_positive"] == 24 and h_s["records_true_positive"] == 16
r1h = A1["runs"]["holdout_t0_s42"]
r2h = A2["runs"]["holdout_v2_t0_s42"]
lenh = A2["lenient_exploratory"]["holdout_v2_t0_s42"]["triage"]["flow"]["keep_unsure"]
lense = A2["lenient_exploratory"]["securityeval_v2_t0_s42"]["triage"]["file"]["keep_unsure"]
assert r1h["verdicts"] == {"true_positive": 28} and lenh["fp_kept"] == 2 and lenh["recall_loss_pp"] == 0.0
st1 = A1["stability"]
p1, p2 = A1["patches"], A2["patches"]
n_pass1 = sum(bool(r.get("passes_1_to_3")) for r in p1["rows"])
n_pass2 = sum(bool(r.get("passes_1_to_3")) for r in p2["rows"])
assert (n_pass1, len(p1["rows"]), n_pass2, len(p2["rows"])) == (14, 24, 18, 24)
lo = A1["label_opinion"]
valid1 = sum(r["valid_final"] for r in A1["runs"].values()); rec1 = sum(r["records"] for r in A1["runs"].values())
valid2 = sum(r["valid_final"] for r in A2["runs"].values()); rec2 = sum(r["records"] for r in A2["runs"].values())
assert (valid1, rec1, valid2, rec2) == (312, 316, 180, 204)
se1 = A1["runs"]["securityeval_t0_s42"]["cwe"]

# keep Report #2 figures for Appendix G
old_imgs = {}
for idx in (18, 20, 22, 26):
    blip = T[idx]._tbl.xpath(".//a:blip")
    rid = blip[0].get(qn("r:embed"))
    old_imgs[idx] = d.part.related_parts[rid].blob
fig5_par = next(p for p in d.paragraphs if p.text.startswith("Figure 5 "))
fig5_img_par = Paragraph(fig5_par._p.getprevious(), fig5_par._parent)
rid5 = fig5_img_par._p.xpath(".//a:blip")[0].get(qn("r:embed"))
old_imgs["fig5"] = d.part.related_parts[rid5].blob

# ================================================================ cover / identity / history
fill_rows(T[0], [[None, "Report #3"], [None, "18.11.2026 – 09.12.2026 (cumulative since 06.10.2026)"]], start=5)
fill_rows(T[3], [
    [None, "Report #3 (cumulative; builds on Reports #1 and #2)"],
    [None, "18.11.2026 – 09.12.2026 (project assigned 06.10.2026)"],
    [None, "SE401-Report#2-220706031.HakanEge.Saricayir.docx (submitted 17.11.2026; evaluated 04.12.2026, 98/100)"],
    [None, "SE401-Report#3-220706031.HakanEge.Saricayir.docx"],
], start=5)
fill_rows(T[4], [["#3", "09.12.2026", "3.0",
                  "Flow-level labels and scoring; CWE correction table with measured effect; root-cause analysis of misses "
                  "and false alarms; first real LLM experiments (local Qwen2.5-Coder 7B, two prompts, 592 logged calls) with "
                  "triage, stability, CWE, explanation and patch evaluation; privacy hardening; one-command reproducible LLM runner.",
                  "Yes – 12 required improvements of the Report #2 evaluation: 11 done, 1 not done (label review "
                  "cancelled) (Section 10)"]], start=3)

# ================================================================ at a glance / milestones / workstreams
fill_rows(T[5], [["38 %", "On schedule; O3 target not met",
                  "Detection, normalisation and LLM layers implemented and evaluated (v0.3.0)",
                  "Improved triage on a new frozen holdout set and CI integration – Report #4, 29.12.2026"]])
fill_rows(T[6], [
    ["M3  SARIF 2.1.0 export, CWE normalisation, CodeQL adapter, benchmark ≥ 40 cases", "17.11.2026", "Complete", "100 %",
     f"Report #2; [C3] CWE corrections, run {RUN}", "[C3] CWE correction table added in cycle 3"],
    ["M4  LLM triage layer (true/false positive + explanation) – first experiment", "08.12.2026", "Complete", "100 %",
     f"[C3] evidence/{L1}, evidence/{L2}; Fig. 2, 3, 5", "[C3] Experiment done; O3 target not met"],
    ["M5  Fix suggestion, GitHub Actions integration, comparative evaluation", "29.12.2026", "In progress", "25 %",
     "[C3] patch check in scripts/analyse_llm_results.py", "[C3] Fixes evaluated (18 of 24 pass); CI not started"],
], start=3)
fill_rows(T[7], [
    ["Research and requirements", "Complete", "[C3] +3 references [30]–[32]; pre-registration of prompt v2", "Complete"],
    ["Architecture and design", "Active", "[C3] v0.3 (Fig. 1): CWE correction layer, privacy guard, evaluated AI layer", "Active"],
    ["Implementation or prototyping", "Active", "[C3] vulnreview 0.3.0; LLM runner, analysis, renamed-identifier generator; 26 unit tests", "Active"],
    ["Testing and validation", "Active", "[C3] flow-level scoring; 2 LLM runs on 4 splits; T16–T28", "Active"],
    ["Documentation and presentation", "Active", "[C3] Report #3; 4 new method documents, LLM protocol updated; demo video script", "Active"],
])

# ================================================================ progress summary
prepend(T[8].rows[0].cells[0], [
    "**Cumulative status.** About 38 % of the two-semester plan is complete. Milestones M1–M4 are complete and M5 has "
    "started. The first LLM experiment is done, but its main target (O3) was **not met**.",
    "**New in this cycle:**",
    ("li", "**Flow-level labels and scoring.** Every vulnerable own case now lists the lines from the untrusted source to "
           "the sink. On the held-out set, record precision rises from 0.571 (sink line only) to 0.857 (any flow line) at "
           "unchanged recall 0.882 (Fig. 4): most 'off-target' findings were on the source lines of the flow."),
    ("li", "**CWE correction table** for 9 wrong tool CWEs, applied by default, original CWE kept. Bandit's incorrect CWEs "
           "fall on all three data sets; on SecurityEval the union gets 2 cases worse, where the data set uses the generic CWE-20."),
    ("li", "**Root-cause analysis** of every missed vulnerability and false alarm (docs/root_cause_analysis.md). Five of eight "
           "false-positive records are Bandit warnings on an import line."),
    ("li", "**First real LLM experiments**: qwen2.5-coder:7b through Ollama on the student's PC (RTX 4060), no code leaving the "
           "machine; 592 logged calls in two runs with all prompts, raw answers, parameters, model digest and hashes."),
    ("li", "**Main result:** with prompt v1 the model called every finding a true positive (confidence 1.0), so no false "
           "positive was removed. A second prompt (v2), fixed in advance from the dev split only, also removed none under the "
           "pre-registered rule: its false_positive answers broke the answer schema and the fail-safe rule kept those "
           "findings. Read leniently (exploratory), v2 removes 2 of 4 false-positive records with no recall loss – exactly the "
           "two that a one-line non-LLM filter removes (Fig. 5)."),
    ("li", f"**Fixes:** 18 of 24 v2 patches compile, remove the finding and add no new one (v1: 14 of 24); O4 target 80 % not met."),
    ("li", "**Not done:** the independent human label review was cancelled because no reviewer could be found; this is "
           "reported as a limitation. A blind model second opinion was used as a supplementary check only."),
])

# ================================================================ objectives / scope / change control
prepend(T[9].rows[0].cells[0], ["No change to the problem, users or intended value in this cycle."])
prepend(T[10].rows[0].cells[0], [
    "Status of each objective at the end of cycle 3:",
    ("li", "**O1 Multi-engine detection – achieved** (unchanged)."),
    ("li", "**O2 Normalisation – achieved:** the CWE correction table was the open item; it is implemented and measured."),
    ("li", "**O3 LLM triage – evaluated, target not met:** 0 % false-positive reduction with prompts v1 and v2 "
           "(pre-registered reading); target ≥ 50 % with ≤ 5 pp recall loss. Exploratory reading: 50 % (2 of 4), the same "
           "as a non-LLM filter."),
    ("li", "**O4 Explanation and fix – evaluated, target not met:** 18 of 24 patches pass compile + re-scan checks (75 %; "
           "target 80 %). Explanations: automatic checks and consistency measured; author rating mean 1.46 of 2 (target 1.5)."),
    ("li", "**O5 Evaluation – stage 2 achieved:** flow-level scoring, renamed-identifier variant, external set."),
    ("li", "**O6 Delivery – partial:** CLI, SARIF, JSONL logs; GitHub Actions moved to Report #4."),
])
prepend(T[11].rows[0].cells[0], [
    ("li", "**Privacy (strengthened):** only ±8 lines around a finding are sent, never a whole file; only .py files under "
           "256 KB; secret-looking literals are replaced by a placeholder before sending; a dry-run shows the exact "
           "prompts; all model runs used a local endpoint."),
    ("li", "**[Correction, 05.12.2026]** While preparing the demo, a gap in the redaction was found: tool messages were not "
           "redacted (Bandit's B105 message quotes the password) and passwords in comparisons (if password == \"…\") were "
           "missed. In both experiment runs, 6 of the 204 distinct prompts therefore still contained a test password "
           "(1 own fixture, 5 public SecurityEval samples). Both runs used only the local model, so nothing left the "
           "machine. Fixed in commit f03b9ea with two new tests; all 6 prompts are now fully redacted."),
    ("li", "**Hardware:** the LLM runs used the student's desktop (Ryzen 9 7900, 32 GB RAM, RTX 4060 8 GB) instead of a laptop."),
    ("li", "**Ground truth:** labels remain the author's own; no independent human review (cancelled, Sec. 10)."),
])
fill_rows(T[12], [
    ["[C3] Flow-level scoring added next to sink-level scoring", "Supervisor evaluation of Report #2", "Precision measured on the whole flow; sink level still reported", "Requested by supervisor"],
    ["[C3] Independent human label review cancelled", "No reviewer could be found", "Labels remain author-only (limitation); blind model second opinion as supplement", "Pending (reported here)"],
    ["[C3] Second LLM prompt (v2), pre-registered before running", "Agreement bias of prompt v1", "Holdout used once per prompt; decision rules fixed in advance", "Pending (reported here)"],
    ["[C3] GitHub Actions workflow moved to Report #4", "Time used for the LLM experiments", "O6 delivery later", "Pending (reported here)"],
], start=len(T[12].rows))

# ================================================================ work completed / tasks / decisions
prepend(T[13].rows[0].cells[0], [
    "All tasks below were carried out by the student (individual project); commit IDs refer to the GitHub repository (Appendix E).",
    ("li", "**Flow labels and scoring (112aa40):** flow_lines for all 29 vulnerable own cases, rule in docs/flow_labels.md; "
           "evaluator scores sink and flow level."),
    ("li", "**CWE corrections (112aa40):** rules/cwe_corrections.csv (9 rows), tempfile-insecure added to the curated rules "
           "with CWE-377; before/after effect written by every run."),
    ("li", f"**New evaluation run (4e5f477):** evidence/{RUN} on dev, holdout, renamed holdout and SecurityEval."),
    ("li", "**Root-cause analysis (acf5eab):** docs/root_cause_analysis.md."),
    ("li", "**LLM package (4e5f477, c398a05):** privacy hardening, one-command runner with pinned inputs "
           "(experiments/llm_inputs/MANIFEST.sha256), analysis script, blind label second opinion, Windows guide."),
    ("li", f"**LLM run 1 (6934dda, 008bc55):** evidence/{L1} – 388 calls, analysed here."),
    ("li", f"**Prompt v2 pre-registration (6934dda) and LLM run 2 (2faa3df):** docs/llm_prompt_v2.md; evidence/{L2} – 204 calls."),
    ("li", "**Privacy fix (f03b9ea, 05.12.2026):** tool messages and comparisons are now redacted (see the correction in Section 04)."),
    ("li", "**Demo video:** 5 min 50 s, produced from real runs (Sec. 09)."),
])
fill_rows(T[14], [
    ["[C3] Run LLM triage with local Qwen2.5-Coder 7B (planned)", "H. E. Sarıçayır", "Logs; triage metrics", "592 calls; 98.7 % (v1) / 88.2 % (v2) valid; FP reduction 0 %", "Complete – target not met", "Fig. 2, 5; T19–T20"],
    ["[C3] Verdict stability tests (planned)", "H. E. Sarıçayır", "Stability table", "Repeat 28/28, renamed 27/28 same verdict", "Complete", "T21–T23"],
    ["[C3] Flow-aware labels and re-scoring (planned)", "H. E. Sarıçayır", "labels + new run", "29 cases; precision 0.571 → 0.857", "Complete", "Fig. 4; T16"],
    ["[C3] CWE correction table (planned)", "H. E. Sarıçayır", "rules/cwe_corrections.csv", "9 corrections + 1 curated addition; effect measured", "Complete", "T17"],
    ["[C3] Independent label review (planned)", "H. E. Sarıçayır", "Scored form; kappa", "Cancelled – no reviewer; model second opinion instead", "Not done", "Sec. 10"],
    ["[C3] GitHub Actions workflow (planned)", "H. E. Sarıçayır", ".github/workflows/scan.yml", "Not started", "Moved to Report #4", "T12"],
    ["[C3] Privacy hardening (new)", "H. E. Sarıçayır", "Redaction, limits, dry-run", "Implemented; 6 tests", "Complete", "T27"],
    ["[C3] Root-cause analysis of misses and false alarms (new)", "H. E. Sarıçayır", "Document", "All 2 holdout misses, 8 FP records, 41 SecurityEval misses", "Complete", "docs/"],
    ["[C3] Pre-registered prompt v2 (new)", "H. E. Sarıçayır", "docs/llm_prompt_v2.md + run", "Committed before running; run analysed", "Complete – target not met", "Fig. 3, 5"],
], start=len(T[14].rows))
prepend(T[15].rows[0].cells[0], [
    ("li", "**D15 – Flow labels follow a fixed rule** (source or definition to sink, no imports or decorators; configuration "
           "weaknesses get only the defining line). They were added after the cycle-2 results were seen; the rule was "
           "written before re-scoring, and sink-level scores are still reported."),
    ("li", "**D16 – CWE corrections are on by default and switchable (--no-cwe-corrections);** the tool's original CWE is "
           "kept in every finding, and each run reports the effect with and without corrections."),
    ("li", "**D17 – LLM experiments run only on a local model, from pinned inputs, with one command;** the runner refuses to "
           "start if any input differs from the SHA-256 manifest."),
    ("li", "**D18 – Pre-registration [31]:** after the first run, the second prompt and its decision rules were committed "
           "before it was run; the holdout is used once per prompt and both results are reported."),
    ("li", "**D19 – Fail-safe triage:** an answer that does not match the schema keeps the finding. This is why prompt v2's "
           "false_positive answers with a malformed fix field did not remove anything."),
    ("li", "**D20 – The LLM must beat a non-LLM baseline** (dropping Bandit import warnings), not only the raw SAST output."),
])

# ================================================================ system development
prepend(T[16].rows[0].cells[0], [
    "**vulnreview 0.3.0** (Fig. 1) adds:",
    ("li", "**adapters.py:** CWE correction table applied to every finding; original CWE kept."),
    ("li", "**evaluate.py / run.py:** sink- and flow-level metrics; CWE-correction effect; renamed holdout split."),
    ("li", "**llm_triage.py:** secret redaction, file-type and size limits, dry-run, environment capture (Ollama version, "
           "model digest and quantisation, GPU), prompt versions v1 and v2."),
    ("li", "**llm_label_opinion.py:** blind model labels for the 44 own files (supplementary)."),
    ("li", "**scripts/run_llm_experiments.py:** one command; checks inputs, runs the plan, hashes and zips the evidence; resumable."),
    ("li", "**scripts/analyse_llm_results.py:** triage metrics, stability, CWE, explanation checks, rating sheet, patch check "
           "(apply, py_compile, re-scan with Bandit and Semgrep), label-opinion kappa."),
    ("li", "**scripts/make_renamed_variants.py:** renames functions and variables without changing line numbers."),
])
prepend(T[17].rows[0].cells[0], [
    ("li", "Ollama 0.40.21 [32] with qwen2.5-coder:7b, Q4_K_M, digest dae161e2… [30]"),
    ("li", "NVIDIA RTX 4060 8 GB (driver 621.14), Windows 11, Python 3.13 (LLM runs)"),
    ("li", "openpyxl (rating sheet), Graphviz and matplotlib (figures)"),
])
put_image(T[18].rows[0].cells[0], f"{FIG}/fig1_architecture_v03.png", 6.4)
prepend(T[19].rows[0].cells[0], [
    "Changes since Report #2 (Report #2 version in Appendix G):",
    ("li", "A CWE correction step sits between the engines and the merge."),
    ("li", "The AI layer is implemented and evaluated. Triage and fix are orange because their targets were not met."),
    ("li", "A privacy guard filters what is sent to the local model."),
    ("li", "GitHub Actions and the dashboard remain planned."),
])

# ================================================================ evidence figures
put_image(T[20].rows[0].cells[0], f"{FIG}/fig2_llm_console.png", 6.4)
prepend(T[21].rows[0].cells[0], [
    f"**Date:** 04.12.2026, 20:26–20:42 (UTC+3). **Version:** repository commit ab31cce. **Evidence:** evidence/{L1}/ "
    "(console.log, env.json, one JSONL log per run, SHA256SUMS; original zip stored next to it). The figure is an "
    "excerpt of the unedited console.log; omitted lines are marked.",
    "**Result:** all eight triage runs and the label opinion completed in 16 minutes; 312 of 316 triage answers were "
    "valid. The SHA-256 sums were re-checked after upload and again from a fresh clone of the repository.",
    "**Supports:** M4; O3–O5; tests T19–T23.",
])
put_image(T[22].rows[0].cells[0], f"{FIG}/fig3_v1_v2_answers.png", 6.4)
prepend(T[23].rows[0].cells[0], [
    "Figure 3 shows the same finding (a Bandit warning on an import line) under both prompts.",
    ("li", "Prompt v1 judged the snippet, not the flagged line, and answered true_positive with confidence 1."),
    ("li", "Prompt v2 classified the line as an import and answered false_positive, but wrote \"fix\": \"\" instead of an "
           "object. The answer failed the schema twice, so the fail-safe rule (D19) kept the finding."),
    ("li", "The v2 explanation also contains a technical error: it calls DES in ECB mode 'safe as long as the key and "
           "data are handled securely'."),
    "Supports O3 and O4; tests T20 and T25.",
])

# ================================================================ testing
fill_rows(T[24], [
    ["T16", "[C3] Flow-level scoring", "Flow vs sink labels", "Holdout union", "Report both", "Precision 0.571 → 0.857; recall 0.882 both", "Pass"],
    ["T17", "[C3] CWE corrections reduce wrong CWEs", "With / without table", "dev, holdout, SecurityEval", "Fewer incorrect", "Bandit 3→1, 1→0, 19→16; union SecurityEval 14→16", "Partial"],
    ["T18", "[C3] Unit tests", "pytest", "26 tests", "All pass", "26 passed", "Pass"],
    ["T19", "[C3] Valid LLM answers", "JSON schema", "316 (v1) / 204 (v2) findings", "100 %", "98.7 % (v1); 88.2 % (v2)", "Fail"],
    ["T20", "[C3] O3 triage on holdout", "Flow level, KEEP-UNSURE", "28 records, 4 FP", "≥ 50 % fewer FP, ≤ 5 pp loss", "v1 0 %, v2 0 % (lenient: 50 %, 0 pp)", "Fail"],
    ["T21", "[C3] Determinism", "Same settings twice", "Holdout", "Same verdicts", "28/28 verdicts; 21/28 identical texts", "Pass"],
    ["T22", "[C3] Renamed identifiers", "v1 and v2", "Holdout vs renamed", "Report", "27/28 same verdict (both prompts)", "Info"],
    ["T23", "[C3] Sampled consistency", "T = 0.7, seeds 1–3", "Holdout", "Report", "25/28 all same verdict; 22/28 same CWE", "Info"],
    ["T24", "[C3] LLM CWE vs tool CWE", "Agreement", "Detected SecurityEval files", "Report", f"{se1['llm']['exact']} vs {se1['tools_same_cases']['exact']} exact of {se1['cases']}", "Info"],
    ["T25", "[C3] Explanation checks", "Automatic", "Holdout v1 / v2", "Report", "Flagged line named 36 % / 65 %", "Info"],
    ["T26", "[C3] O4 patches", "Apply, compile, re-scan", "24 TP verdicts", "≥ 80 % pass", "v1 58 % (14), v2 75 % (18)", "Fail"],
    ["T27", "[C3] Privacy guard", "Unit tests + dry-run", "All 204 distinct prompts", "No secret sent", "Gap found 05.12.2026: 6 prompts kept a test password (local runs only); fixed in f03b9ea, now 0", "Partial"],
    ["T29", "[C3] Explanation rating (O4)", "Author rating 0–2, 4 criteria", "26 holdout v2 answers", "Mean ≥ 1.5", "Mean 1.46 (fix 0.88)", "Fail"],
    ["T28", "[C3] Label second opinion", "Blind model labels", "44 own files", "Report", f"κ = {lo['cohen_kappa']}; 8 disagreements, all model errors", "Info"],
], start=len(T[24].rows))

prepend(T[25].rows[0].cells[0], [
    f"**SAST results** (run {RUN}; 95 % Wilson intervals):",
    ("li", f"**Held-out set:** union recall {ci(h_s['recall'])}; CWE 14 exact, 1 related, 0 incorrect. Record precision "
           f"{ci(h_s['record_precision'])} at sink level and {ci(h_f['record_precision'])} at flow level (Fig. 4): 24 of 28 "
           "records lie on a labelled flow line. The record count fell from 31 to 28 because three records with wrong CWEs "
           "now merge with the records on the same line."),
    ("li", "**Renamed holdout:** identical results – the engines do not depend on identifier names."),
    ("li", f"**SecurityEval:** union recall {ci(m['securityeval'][U]['recall'])} (file level); 41 files missed, 21 of them "
           "logic or specification weaknesses that pattern and taint analysis cannot see."),
    "**LLM triage** (Fig. 5; full table in Appendix H):",
    ("li", "**Prompt v1:** 28 of 28 holdout findings judged true_positive, every one with confidence 1.0, including the safe "
           "file where the model itself noted the escape() call. False positives 4 → 4; recall unchanged."),
    ("li", "**Prompt v2 (pre-registered):** 0 valid false_positive answers → 0 % reduction. 24 of 204 answers were invalid "
           "(v1: 4 of 316), mostly \"fix\": \"\" on lines the model judged harmless."),
    ("li", f"**Prompt v2, lenient reading (exploratory):** false positives 4 → 2 on the holdout with 0 pp recall loss; on "
           f"SecurityEval file-level recall falls {abs(lense['recall_loss_pp'])} pp. The two removed records are the Bandit "
           "import warnings that the non-LLM filter also removes, so the LLM adds nothing over that filter here."),
    ("li", "**Stability:** same verdicts on repeat (28/28) although only 21/28 answer texts were identical; renaming "
           "identifiers changed 1 of 28 verdicts; with sampling (T = 0.7) 25/28 verdicts agreed in all three runs, and the "
           f"explanations shared on average {st1['sampled_t07']['explanation_jaccard_mean']:.2f} of their words (Jaccard)."),
    ("li", f"**CWE:** on SecurityEval the model's CWE was exact for {se1['llm']['exact']} of {se1['cases']} detected files, "
           f"the tools' for {se1['tools_same_cases']['exact']}."),
    ("li", "**Explanations:** with v2 the flagged line is named in 65 % of the holdout explanations (v1 36 %); all named "
           "lines lie inside the shown code. Errors seen include calling DES-ECB safe (Fig. 3). The author rated all 26 "
           "holdout v2 explanations (single rater, evidence/{L2}/analysis/explanation_rating_scored.xlsx): mean 1.46 of 2 "
           "(correct weakness 1.81, source and sink lines 1.35, nothing invented 1.81, fix 0.88); the protocol target of "
           "1.5 is narrowly missed, and the fixes are the weak part. With one rater no inter-rater agreement can be given."),
    ("li", "**Patches:** v2 18 of 24 pass compile + finding removed + no new finding (v1 14). Failures: literal '\\n' in "
           "the patch text, an exec() replaced by eval(), redirect checks still bypassable."),
    ("li", f"**Label second opinion (not a human review):** agreement {lo['agreement']}, κ = {lo['cohen_kappa']} [28]; all 8 "
           "disagreements were model errors on inspection (e.g. ast.literal_eval and defusedxml called unsafe). No label was changed."),
    "**Why triage failed:** the 7B model defers to the security tool and judges the snippet rather than the flagged line; "
    "when it does judge the line, it breaks the answer format. The holdout also has only 4 false-positive records, so "
    "any reduction is a count out of 4.",
    "**Limitations:** one model size; synthetic own cases; labels not independently reviewed; prompts in English only.",
])
put_image(T[26].rows[0].cells[0], f"{FIG}/fig4_precision_sink_flow.png", 6.4)

# ================================================================ risks / next cycle / demo
fill_rows(T[27], [
    ["R1  LLM gives unstable or hallucinated verdicts", "High", "High", "[C3] Occurred as agreement bias (all true_positive) and format errors. Next: new frozen holdout, larger model comparison, schema that allows an empty fix", "H. E. Sarıçayır", "29.12.2026"],
    ["R8  No independent label reviewer available", "–", "Med", "[C3] Occurred: review cancelled; limitation stated; blind model second opinion as supplement", "H. E. Sarıçayır", "Closed"],
    ["R9  [New] Holdout too small to measure FP reduction (4 FP records)", "High", "High", "Write a second frozen holdout with more safe look-alikes before the next LLM run", "H. E. Sarıçayır", "22.12.2026"],
    ["R10 [New] Prompt tuned to the holdout", "Med", "High", "Pre-registration; holdout used once per prompt; dev only for design", "H. E. Sarıçayır", "Ongoing"],
    ["R3  Laptop hardware too weak for a local LLM", "Low", "Med", "[C3] Closed: desktop RTX 4060 runs 7B at 2.7–3.9 s per call", "H. E. Sarıçayır", "Closed"],
], start=len(T[27].rows))
fill_rows(T[28], [
    ["Second frozen holdout (≥ 20 cases, ≥ 10 safe look-alikes) committed before any scan", "H. E. Sarıçayır", "bench/holdout2 + commit", "≥ 10 FP records available for O3", "22.12.2026", "–"],
    ["Triage v3 (pre-registered): schema allowing an empty fix, few-shot examples from dev, plus a 14B model comparison", "H. E. Sarıçayır", "docs + run on holdout2", "O3 measured once; compared with the import filter", "29.12.2026", "Previous task"],
    ["Patch check step (4): behaviour tests for each patched case", "H. E. Sarıçayır", "tests per case", "O4 ≥ 80 % pass (1)–(4)", "29.12.2026", "–"],
    ["GitHub Actions workflow uploading SARIF", "H. E. Sarıçayır", ".github/workflows/scan.yml", "Runs on push; SARIF in code scanning", "29.12.2026", "–"],
    ["Real-world code: scan of 3 open-source Python projects with known CVE fixes", "H. E. Sarıçayır", "evidence run", "Recall on known CVEs reported", "29.12.2026", "–"],
], start=1)
for row in T[28].rows[6:]:
    row._tr.getparent().remove(row._tr)
prepend(T[29].rows[0].cells[0], [
    "Demonstrable now: one command scans four data sets; one command runs the full local LLM experiment and packs its "
    "evidence; the analysis script turns that evidence into the numbers of Section 08.",
    "**Demo video (Report #2 evaluation item 10):** SE401-Report#3-Demo-220706031.HakanEge.Saricayir.mp4, 5 min 50 s, "
    "silent with English captions, 9 scenes: repository and commit history; labelled source-to-sink flow (h15); 26 unit "
    "tests; a full Bandit + Semgrep + CodeQL run on the held-out set (time-compressed); one SARIF result; the privacy "
    "dry-run with redaction; a replay of the LLM run logged on the student's PC on 04.12.2026; the results; next steps.",
    "Terminal scenes show real commands run on 05.12.2026 in the project's Linux evaluation environment with unedited "
    "output; long waits are time-compressed and marked. The LLM scene replays console.log from the student's PC (the "
    "model is not run live in the video). Link: https://drive.google.com/file/d/1SCaHIdNVB7h7wBcE7LKmrfGWqO34Sh2t/view?usp=sharing",
])

# ================================================================ supervisor feedback (12 items)
items = [
    ("Complete independent verification of benchmark labels", "Human label review", "Not completed: no reviewer could be found and the review was cancelled. Evidence of the attempt: anonymised kit and key hash (fef39e8), request of 11.11.2026. Supplement: blind model second opinion, κ = 0.552; its 8 disagreements were all model errors.", "Not done", "Sec. 10; T28"),
    ("Run real experiments with the LLM triage", "Local model runs", f"Two runs, 592 calls, qwen2.5-coder:7b on RTX 4060 (evidence/{L1}, evidence/{L2})", "Done", "Fig. 2; App. H"),
    ("Evaluate ≥ 50 % FP reduction with ≤ 5 pp recall loss", "O3 evaluation", "Evaluated: 0 % with v1 and v2 (pre-registered); 50 % only in an exploratory reading, equal to a non-LLM filter. Target not met.", "Done – target not met", "Fig. 5; T20"),
    ("Document prompts, responses, model versions, parameters, reproducibility", "Logging", "JSONL per call (prompt, SHA-256, raw answer, parameters, latency), env.json (Ollama version, digest, GPU), input manifest, zips", "Done", "evidence/llm-*"),
    ("Evaluate consistency and technical accuracy of explanations", "Explanation evaluation", "Repeat, renamed and sampled runs; automatic checks; author rating of 26 explanations (mean 1.46 of 2; single rater)", "Done", "T21–T25, T29"),
    ("Complete vulnerability-flow annotations", "Flow labels", "29 cases, documented rule, flow-level scoring", "Done", "Fig. 4; T16"),
    ("Investigate remaining false positives and missed vulnerabilities", "Root-cause analysis", "All holdout misses and FP records, 41 SecurityEval misses grouped", "Done", "docs/root_cause_analysis.md"),
    ("Implement and evaluate the CWE correction mechanism", "Correction table", "9 corrections, switchable, effect measured on 3 data sets", "Done", "T17"),
    ("Strengthen privacy for code sent to AI services", "Privacy", "Context limit, file limits, secret redaction, dry-run, local endpoint. A redaction gap (tool messages) was found on 05.12.2026 and fixed (f03b9ea); 6 of 204 prompts of the local runs were affected", "Done", "T27"),
    ("Provide a functional demo video", "Demo", "5 min 50 s video: real commands run in the project's Linux evaluation environment plus a replay of the LLM log from the student's PC", "Done", "Sec. 09"),
    ("Keep GitHub records and preserve raw evidence", "Version control", "All work committed; Windows evidence stored byte-exact with original zips; hashes verified from a fresh clone", "Done", "App. E"),
    ("Record this evaluation in the Supervisor Feedback section", "This table", "12 rows", "Done", "Sec. 10"),
]
fill_rows(T[30], [[EVAL_DATE, a, b, c, s, e] for a, b, c, s, e in items], start=len(T[30].rows))
prepend(T[31].rows[0].cells[0], [
    "The evaluation of Report #2 (04.12.2026, 98/100) asked for 12 improvements for Report #3. 11 are done – several of "
    "them with negative or mixed results that are reported as they are (O3 not met, CWE corrections mixed on "
    "SecurityEval, explanation rating 1.46 of 2 with one rater) – and 1 is not done: the independent label review was "
    "cancelled because no reviewer could be found.",
])
set_cell(T[32].rows[1].cells[2], "09.12.2026")

# ================================================================ references
refcell = T[33].rows[0].cells[0]
ppr, sz = _fmt(refcell)
for txt in [
    "[30] B. Hui et al., “Qwen2.5-Coder technical report,” arXiv:2409.12186, 2024.",
    "[31] B. A. Nosek, C. R. Ebersole, A. C. DeHaven, and D. T. Mellor, “The preregistration revolution,” Proc. Natl. Acad. Sci. USA, vol. 115, no. 11, pp. 2600–2606, 2018, doi: 10.1073/pnas.1708274114.",
    "[32] Ollama, “Ollama – run large language models locally,” version 0.40.21. [Online]. Available: https://ollama.com (accessed Dec. 4, 2026).",
]:
    _mk(refcell, ppr, sz, "p", txt)

# ================================================================ appendix index + new appendices
fill_rows(T[34], [
    ["G", "[C3] Report #2 figures (unchanged)", "Figures 1–5 of Report #2", "Sec. 06–08"],
    ["H", "[C3] LLM experiment results per run", "Runs, validity, verdicts, triage effect, latency", "Sec. 08"],
    ["I", "[C3] CWE corrections and label second opinion", "Correction table; 8 model disagreements and their check", "Sec. 08, 10"],
], start=len(T[34].rows))

anchor = next(p._p for p in d.paragraphs if p.text.startswith("Report #1 Figure 4"))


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
        for ci_, v in enumerate(row):
            r = t.rows[ri + 1].cells[ci_].paragraphs[0].add_run(str(v))
            r.font.size = Pt(8)
            r.font.color.rgb = INK
    for row in t.rows:
        for ci_, w in enumerate(widths):
            row.cells[ci_].width = Inches(w)
    return t


elems = [new_par("Appendix G – Report #2 figures (baseline evidence, unchanged)", bold=True, size=11)]
caps = {18: "Report #2 Figure 1 – System architecture v0.2", 20: "Report #2 Figure 2 – Console log of run 20261110T235920Z",
        22: "Report #2 Figure 3 – SARIF excerpt for case h15", 26: "Report #2 Figure 4 – Recall and CWE-exact recall with 95 % intervals",
        "fig5": "Report #2 Figure 5 – SecurityEval recall by sample origin"}
for k in (18, 20, 22, 26, "fig5"):
    p = d.add_paragraph()
    p.add_run().add_picture(io.BytesIO(old_imgs[k]), width=Inches(5.6))
    elems += [p, new_par(caps[k], size=9, italic=True)]

rowsH = []
for A, tag in ((A1, "v1"), (A2, "v2")):
    for name, r in A["runs"].items():
        t = r["triage"].get("flow") or r["triage"].get("file")
        k = t["keep_unsure"]
        v = r["verdicts"]
        rowsH.append([name, r["records"], r["valid_final"], f"{v.get('true_positive', 0)}/{v.get('false_positive', 0)}/{v.get('uncertain', 0)}",
                      f"{t['fp_records']}→{k['fp_kept']}" if r["split"] != "securityeval" else "n/a",
                      f"{k['recall_loss_pp']}", f"{r['latency_s']['mean']:.2f}"])
elems += [new_par("Appendix H – LLM experiment results per run (flow level; SecurityEval file level; policy KEEP-UNSURE, "
                  "pre-registered reading)", bold=True, size=11),
          new_table(["Run", "Findings", "Valid", "TP/FP/unsure", "FP records", "Recall loss (pp)", "Mean s/call"],
                    rowsH, [1.9, 0.6, 0.5, 0.9, 0.8, 0.8, 0.7]),
          new_par("Runs ending in _t07_s1…s3 use temperature 0.7 with seeds 1–3; all others temperature 0, seed 42. "
                  f"Exploratory lenient reading of v2: holdout FP 4→2, 0 pp; SecurityEval −{abs(lense['recall_loss_pp'])} pp. "
                  f"Source: evidence/{L1}/analysis and evidence/{L2}/analysis.", size=9, italic=True)]

corr = list(csv.DictReader(open(f"{REPO}/rules/cwe_corrections.csv")))
elems += [new_par("Appendix I – CWE corrections and label second opinion", bold=True, size=11),
          new_table(["Tool", "Rule", "Tool CWE", "Corrected"], [[c["tool"], c["rule_id"], c["original_cwe"], c["corrected_cwe"]] for c in corr],
                    [0.8, 3.3, 1.0, 1.0])]
why = {"h19_sha256_checksum": "SHA-256 checksum of a file the caller names (look-alike of the weak-hash case)", "h21_literal_eval": "ast.literal_eval evaluates literals only",
       "h22_defusedxml": "defusedxml blocks external entities", "h23_send_from_directory": "send_from_directory rejects paths outside the base folder",
       "s02_subprocess_list": "list arguments, no shell: no injection", "s03_json": "json.loads executes no code",
       "s04_env_secret": "reading a secret from the environment is the safe pattern", "v11_insecure_random": "random.choice for a token is CWE-330"}
dis = [r for r in lo["rows"] if r.get("model") != r["author"]]
assert len(dis) == 8 and all(r["case"] in why for r in dis)
elems += [new_table(["Case", "Author label", "Model label", "Check by the author"],
                    [[r["case"], r["author"], r["model"], why[r["case"]]] for r in dis], [1.5, 0.9, 0.9, 2.8]),
          new_par("The model second opinion is not an independent human review; no label was changed.", size=9, italic=True)]

# Appendix E: add cycle-3 commits to the commit table (T38)
known = {r.cells[0].text.strip() for r in T[38].rows}
log = subprocess.run(["git", "-C", REPO, "log", "--reverse", "--format=%h|%ad|%s", "--date=format:%d.%m.%Y %H:%M"],
                     capture_output=True, text=True).stdout.strip().splitlines()
newc = [l.split("|", 2) for l in log if l.split("|")[0] not in known]
fill_rows(T[38], [[h, dt, "[C3] " + s] for h, dt, s in newc], start=len(T[38].rows))

for e in reversed(elems):
    anchor.addnext(e._tbl if hasattr(e, "_tbl") else e._p)

# ================================================================ captions + Figure 5
caps2 = {
    "Figure 1": "Figure 1  System architecture v0.3 (green: implemented; orange: implemented and evaluated, target not met; grey dashed: planned)",
    "Figure 2": f"Figure 2  Excerpt of the unedited console log of LLM run {L1} on the student's PC (omitted lines marked)",
    "Figure 3": "Figure 3  The same import-line finding under prompt v1 and prompt v2 (raw model answers from the JSONL logs)",
    "Figure 4": "Figure 4  Record precision on the held-out set: sink line only versus any line of the labelled flow",
}
for p in d.paragraphs:
    for k, v in caps2.items():
        if p.text.startswith(k + " "):
            p.runs[0].text = v
            for r in p.runs[1:]:
                r._r.getparent().remove(r._r)
for r in list(fig5_img_par.runs):
    r._r.getparent().remove(r._r)
fig5_img_par.add_run().add_picture(f"{FIG}/fig5_triage_fp.png", width=Inches(6.2))
fig5_par.runs[0].text = ("Figure 5  [C3] False-positive records left on the held-out set after triage (flow level); case "
                         "recall stays 15 of 17 in every row")
for r in fig5_par.runs[1:]:
    r._r.getparent().remove(r._r)

d.core_properties.title = "SE 401 Graduation Project Progress Report #3"
d.save(OUT)
print("saved", OUT, "new commits:", len(newc))
