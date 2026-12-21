"""Build Report #4 cumulatively on top of the submitted Report #3 document.
Every narrative box gets a 'Cycle 4 update' block at the top; the Report #3 text (with its own Cycle 3/2/1
blocks) follows unchanged. New rows are marked [C4]; corrections [Correction]; yellow = the student must confirm.
Numbers come from the evidence folders; LLM v3 numbers stay yellow '[pending]' until the v3 evidence exists.

    SRC=r3.docx OUT=out.docx FIG=figdir L3=llm-<id>-v3 python tools/report/fill_report4.py
"""
import copy, csv, io, json, os, re, subprocess
from pathlib import Path
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_COLOR_INDEX
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.text.paragraph import Paragraph

REPO = os.environ.get("REPO", str(Path(__file__).resolve().parents[2]))
SRC = os.environ.get("SRC", "/home/claude/gp4/r3.docx")
OUT = os.environ.get("OUT", "/home/claude/gp4/out/SE401-Report#4-220706031.HakanEge.Saricayir.docx")
FIG = os.environ.get("FIG", "/home/claude/gp4/fig")
RUN = "20261221T124014Z"
RW = "realworld-20261221T231512Z"
L3 = os.environ.get("L3", "")
CI_RUN = os.environ.get("CI_RUN", "50803915755")
EVAL_DATE = "21.12.2026"
SUBMIT = "23.12.2026"
C4 = "Cycle 4 update (10.12.2026 – 23.12.2026)"
d = docx.Document(SRC)
T = d.tables
INK = RGBColor(0x22, 0x22, 0x22)
NAVY = RGBColor(0x1F, 0x3B, 0x5C)


# ------------------------------------------------------------------ docx helpers (as in fill_report3.py)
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
        for j, sub in enumerate(re.split(r"\^\^", part)):      # ^^text^^ = highlighted span
            if not sub:
                continue
            r = p.add_run(sub)
            r.font.color.rgb = color or INK
            if size or sz:
                r.font.size = size or sz
            if kind in ("h", "tag") or i % 2 == 1:
                r.bold = True
            if highlight or j % 2 == 1:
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
    ppr, sz = _fmt(cell)
    old = list(cell.paragraphs)
    new = [_mk(cell, ppr, sz, "tag", C4, color=NAVY)]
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
        for ci_, v in enumerate(vals):
            if v is not None:
                set_cell(t.rows[start + ri].cells[ci_], v, highlight=highlight)


def put_image(cell, path, width_in):
    for p in list(cell.paragraphs)[1:]:
        p._p.getparent().remove(p._p)
    p = cell.paragraphs[0]
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    p.add_run().add_picture(path, width=Inches(width_in))


def find_row(t, startswith):
    return next(i for i, r in enumerate(t.rows) if r.cells[0].text.strip().startswith(startswith))


# ------------------------------------------------------------------ data: SAST, real world
ev = Path(REPO) / "evidence"
m = json.load(open(ev / RUN / "results/metrics.json"))
mf = json.load(open(ev / RUN / "results/metrics_flow.json"))
U = next(k for k in m["holdout2"] if k.startswith("union"))
h2s, h2f = m["holdout2"][U], mf["holdout2"][U]
assert (h2s["records_total"], h2f["records_true_positive"], h2s["safe_files_flagged"]) == (40, 21, 11)
H2_FP = h2s["records_total"] - h2f["records_true_positive"]           # 19 false-positive records at flow level
rw = json.load(open(ev / RW / "results.json"))
RW_N = sum(r["detected"] for r in rw)


def ci(v):
    return f"{v[0]:.3f} [{v[1]:.2f}–{v[2]:.2f}]"


def pct(v):
    return f"{100 * v:.0f} %"


# ------------------------------------------------------------------ data: LLM v3 (pending until the zip is analysed)
A3 = json.load(open(ev / L3 / "analysis/llm_analysis.json")) if L3 and (ev / L3 / "analysis/llm_analysis.json").exists() else None
P = "^^[pending]^^"


def v3(fn, default=P):
    try:
        return fn(A3) if A3 else default
    except (KeyError, TypeError, StopIteration):
        return default


def tri(model):
    return A3["runs"][f"holdout2_v3_{model}"]["triage"]["flow"]


def red(model, policy="keep_unsure"):
    t = tri(model)
    k = t[policy]
    return f"{t['fp_records']} → {k['fp_kept']} ({pct(k['fp_reduction'])}), recall loss {k['recall_loss_pp']} pp"


def met(model):
    return tri(model)["keep_unsure"]["o3_met"]


def valid(model):
    runs = [r for n, r in A3["runs"].items() if n.endswith(f"_v3_{model}") or n.endswith(f"_v3_{model}_repeat")]
    return sum(r["valid_final"] for r in runs), sum(r["records"] for r in runs)


def patches(model):
    p = A3["patches_by_run"][f"holdout2_v3_{model}"]
    n = p["n_true_positive_verdicts_on_tp_records"]
    k3 = sum(bool(r.get("passes_1_to_3")) for r in p["rows"])
    k4 = sum(bool(r.get("passes_1_to_4")) for r in p["rows"])
    return n, k3, k4


O3_7 = v3(lambda a: met("7b"), None)
O3_14 = v3(lambda a: met("14b"), None)
O3_TXT = (P if O3_7 is None else
          "met with the 7B model" if O3_7 else
          "met only with the 14B model" if O3_14 else "not met")
FILTER = v3(lambda a: red("7b", "import_filter"))
R7, R14 = v3(lambda a: red("7b")), v3(lambda a: red("14b"))
COMBO7 = v3(lambda a: red("7b", "keep_unsure_plus_import_filter"))
V7 = v3(lambda a: "{} of {} ({})".format(*valid("7b"), pct(valid("7b")[0] / valid("7b")[1])))
V14 = v3(lambda a: "{} of {} ({})".format(*valid("14b"), pct(valid("14b")[0] / valid("14b")[1])))
SE7 = v3(lambda a: f"{A3['runs']['securityeval_v3_7b']['triage']['file']['keep_unsure']['recall_loss_pp']} pp")
SE14 = v3(lambda a: f"{A3['runs']['securityeval_v3_14b']['triage']['file']['keep_unsure']['recall_loss_pp']} pp")
REP7 = v3(lambda a: "{c}/{c}".format(c=A3["stability"]["repeat_holdout2_v3_7b"]["common"])
          if A3["stability"]["repeat_holdout2_v3_7b"]["same_verdict"][0] == 1.0 else
          f"{round(A3['stability']['repeat_holdout2_v3_7b']['same_verdict'][0] * A3['stability']['repeat_holdout2_v3_7b']['common'])}"
          f"/{A3['stability']['repeat_holdout2_v3_7b']['common']}")
PT7 = v3(lambda a: "{1} of {0} pass (1)–(3), {2} of {0} also (4)".format(*patches("7b")))
PT14 = v3(lambda a: "{1} of {0} pass (1)–(3), {2} of {0} also (4)".format(*patches("14b")))
O4_7 = v3(lambda a: patches("7b")[1] / max(1, patches("7b")[0]) >= 0.8, None)
O4_14 = v3(lambda a: patches("14b")[1] / max(1, patches("14b")[0]) >= 0.8, None)
O4_TXT = (P if O4_7 is None else "met with the 7B model" if O4_7 else
          "met only with the 14B model" if O4_14 else "not met")
EXPL7 = v3(lambda a: pct(A3["runs"]["holdout2_v3_7b"]["explanations_auto"]["rates"]["mentions_flagged_line"][0]))
H1_7 = v3(lambda a: (lambda t: f"{t['fp_records']} → {t['keep_unsure']['fp_kept']}, recall loss "
                                 f"{t['keep_unsure']['recall_loss_pp']} pp")(A3["runs"]["holdout_v3_7b"]["triage"]["flow"]))
LAT7 = v3(lambda a: f"{A3['runs']['holdout2_v3_7b']['latency_s']['mean']:.1f}")
LAT14 = v3(lambda a: f"{A3['runs']['holdout2_v3_14b']['latency_s']['mean']:.1f}")
L3_NAME = L3 or "^^llm-<id>-v3 (pending)^^"
ADDS_VALUE = v3(lambda a: tri("7b")["keep_unsure"]["fp_kept"] < tri("7b")["import_filter"]["fp_kept"]
                and tri("7b")["keep_unsure"]["recall_loss_pp"] <= 5, None)
VALUE_TXT = (P if ADDS_VALUE is None else "removes more false-positive records than the import filter"
             if ADDS_VALUE else "does not beat the import filter")

# keep the Report #3 figures for a new appendix
old_imgs = {}
for idx in (18, 20, 22, 26):
    rid = T[idx]._tbl.xpath(".//a:blip")[0].get(qn("r:embed"))
    old_imgs[idx] = d.part.related_parts[rid].blob
fig5_par = next(p for p in d.paragraphs if p.text.startswith("Figure 5 "))
fig5_img_par = Paragraph(fig5_par._p.getprevious(), fig5_par._parent)
old_imgs["fig5"] = d.part.related_parts[fig5_img_par._p.xpath(".//a:blip")[0].get(qn("r:embed"))].blob

# ================================================================ cover / identity / history
fill_rows(T[0], [[None, "Report #4"], [None, "10.12.2026 – 23.12.2026 (cumulative since 06.10.2026)"]], start=5)
fill_rows(T[3], [
    [None, "Report #4 (cumulative; builds on Reports #1–#3)"],
    [None, "10.12.2026 – 23.12.2026 (project assigned 06.10.2026)"],
    [None, f"SE401-Report#3-220706031.HakanEge.Saricayir.docx (submitted 09.12.2026; evaluated {EVAL_DATE}, 97/100)"],
    [None, "SE401-Report#4-220706031.HakanEge.Saricayir.docx"],
], start=5)
i4 = find_row(T[4], "#4")
fill_rows(T[4], [["#4", SUBMIT, "4.0",
                  "Second frozen held-out set (30 cases, 19 false-positive records); pre-registered prompt v3 run with a 7B and "
                  "a 14B model; patch behaviour checks; GitHub Actions with SARIF upload to code scanning and a live LLM job "
                  "on the runner CPU; scan CLI for any folder; real-world check on 3 fixed CVEs.",
                  "Yes – 6 required improvements of the Report #3 evaluation (Section 10)"],
                 ["#5", "–", "–", "To be completed.", "–"]], start=i4)

# ================================================================ at a glance / milestones / workstreams
fill_rows(T[5], [["45 %", f"On schedule; O3 {O3_TXT}",
                  "v0.4.0: detection, normalisation, LLM triage and fix evaluated on a second frozen holdout; CI with "
                  "SARIF upload and a live LLM job",
                  "Graduation Project I final report and demonstration video (M6) – end of Fall semester"]])
i5 = find_row(T[6], "M5")
set_cell(T[6].rows[find_row(T[6], "M6")].cells[1], "End of Fall semester")
fill_rows(T[6], [
    ["M5  Fix suggestion, GitHub Actions integration, comparative evaluation", "29.12.2026 (done 23.12.2026)", "Complete", "100 %",
     f"[C4] .github/workflows/scan.yml; evidence/{RUN}; evidence/{L3_NAME}; evidence/{RW}",
     f"[C4] CI and live LLM job running; O3 {O3_TXT}; O4 {O4_TXT}"],
], start=i5)
fill_rows(T[7], [
    ["Research and requirements", "Complete", "[C4] +5 references [33]–[37]; pre-registration of prompt v3", "Complete"],
    ["Architecture and design", "Active", "[C4] v0.4 (Fig. 1): scan CLI, CI output layer, live LLM on the CI runner", "Active"],
    ["Implementation or prototyping", "Active", "[C4] vulnreview 0.4.0; prompt v3; 7B+14B runner; scan CLI; CI workflow; "
     "behaviour checks; 61 automated tests", "Active"],
    ["Testing and validation", "Active", "[C4] holdout2; T30–T47; real-world CVE check", "Active"],
    ["Documentation and presentation", "Active", "[C4] Report #4; docs/holdout2.md, docs/llm_prompt_v3.md; live CI demo", "Active"],
])

# ================================================================ progress summary
prepend(T[8].rows[0].cells[0], [
    f"**Cumulative status.** About 45 % of the two-semester plan is complete. Milestones M1–M5 are complete; M6 (final "
    f"report and video of Graduation Project I) is next. The false-positive target O3 is **{O3_TXT}** on the new "
    "held-out set; the patch target O4 is **" + O4_TXT + "**.",
    "**New in this cycle:**",
    ("li", f"**Second frozen held-out set (holdout2):** 30 cases (14 vulnerable, 16 safe look-alikes, 3 new CWE types), "
           f"committed before any scan. The engines find all 14 vulnerable cases but flag 11 of the 16 safe files: "
           f"{H2_FP} false-positive records at flow level, against 4 on the first holdout, so O3 can now be measured (Fig. 3)."),
    ("li", f"**Prompt v3 (pre-registered):** an explicit attack scenario before the verdict, answer fields that cannot break "
           f"the schema, four worked examples from dev, schema-constrained decoding. Main result (7B, holdout2): false-positive "
           f"records {R7}; 14B: {R14}; non-LLM import filter: {FILTER} (Fig. 4)."),
    ("li", f"**Patches:** a behaviour check per vulnerable holdout2 case (normal input still works, the exploit no longer "
           f"does) was written and validated before the run. 7B: {PT7}; 14B: {PT14} (Fig. 5)."),
    ("li", "**GitHub Actions:** every push and pull request runs 61 tests and a Bandit + Semgrep + CodeQL scan and uploads "
           "SARIF 2.1.0 to GitHub code scanning. A manual job installs Ollama on the GitHub-hosted runner and triages findings "
           f"**live** on its CPU (Fig. 2; first run: 6 of 6 valid answers, about 33 s per finding)."),
    ("li", f"**Real-world check:** at the parent of the fix commit of 3 known CVEs, the engines report {RW_N} of 3 at a "
           "labelled line (pytorch-lightning; missed: Pillow's builtins.eval and pyLoad's js2py call)."),
    ("li", "**Not done:** the independent human label review: no human reviewer could be found in time (a request to the supervisor on 11.11.2026 also found none). Instead, a second AI opinion (Gemini, another model family, given the same blind 15-case kit) agrees with all 15 labels (Cohen's kappa 1.0) and all 10 sink lines; CWE: 1 exact, 6 related, 3 different (CWE-284 for CWE-22, CWE-377 and CWE-798). The 15 cases come from dev and the first holdout; holdout2 is not covered. This is not a human review."),
])

# ================================================================ objectives / scope / change control
prepend(T[9].rows[0].cells[0], ["No change to the problem, users or intended value in this cycle."])
prepend(T[10].rows[0].cells[0], [
    "Status of each objective at the end of cycle 4:",
    ("li", "**O1 Multi-engine detection – achieved** (unchanged)."),
    ("li", "**O2 Normalisation – achieved** (unchanged); the scan CLI applies it to any folder."),
    ("li", f"**O3 LLM triage – {O3_TXT}** on holdout2 (pre-registered reading, flow level): 7B {R7}; 14B {R14}. "
           f"Target ≥ 50 % fewer false positives with ≤ 5 pp recall loss. The LLM {VALUE_TXT}."),
    ("li", f"**O4 Explanation and fix – {O4_TXT}:** 7B {PT7}; 14B {PT14} (target ≥ 80 % pass (1)–(3)). "
           f"The flagged line is named in {EXPL7} of the 7B explanations."),
    ("li", f"**O5 Evaluation – stage 3 achieved:** 74 own cases (target ≥ 50 by the end of the semester), 28 CWE types, "
           f"SecurityEval, and a real-world check on 3 CVEs."),
    ("li", "**O6 Delivery – achieved:** CLI, SARIF, GitHub Actions with code-scanning upload and run summary; the web "
           "dashboard stays a stretch goal."),
])
prepend(T[11].rows[0].cells[0], [
    ("li", "**CI and privacy:** the CI LLM job runs Ollama on the GitHub-hosted runner itself (endpoint 127.0.0.1), so the "
           "privacy guard treats it as local; it triages only the public repository's own code or the synthetic holdout2 "
           "cases. No hosted LLM API is used."),
    ("li", "**Python tarfile default:** case g11 is labelled for the upstream CPython 3.13 default (no extraction filter) [36]. "
           "The Linux evaluation environment sets the 'data' filter through a site hook; the behaviour check restores the "
           "upstream default so that the label holds."),
    ("li", "**Ground truth:** no independent human review of the labels; the holdout2 labels were written with the AI assistant (Section 05). Only a second AI opinion (Gemini, another model family, given the same blind 15-case kit) agrees with all 15 labels (Cohen's kappa 1.0) and all 10 sink lines; CWE: 1 exact, 6 related, 3 different (CWE-284 for CWE-22, CWE-377 and CWE-798). The 15 cases come from dev and the first holdout; holdout2 is not covered. This is not a human review. (Section 10)"),
])
fill_rows(T[12], [
    ["[C4] Second frozen held-out set (holdout2) with 16 safe look-alikes", "Report #3 risk R9 (4 FP records too few)",
     "O3 measured on 19 FP records; first holdout becomes secondary (no longer blind)", "Pending (reported here)"],
    ["[C4] Prompt v3 pre-registered; 14B model added as comparison", "O3 not met with v1/v2",
     "One formal run per model on holdout2 (exceptions: D24); decision rules fixed in advance", "Pending (reported here)"],
    ["[C4] Live LLM shown in GitHub Actions on the runner CPU", f"Supervisor evaluation of {EVAL_DATE}",
     "Demo runs live instead of replaying a log", "Requested by supervisor"],
    ["[C4] Real-world check limited to 3 CVEs and the folder of the fixed file", "Time; CodeQL cost on 2 CPUs",
     "Indicative only; extension planned", "Pending (reported here)"],
], start=len(T[12].rows))

# ================================================================ work completed / tasks / decisions
prepend(T[13].rows[0].cells[0], [
    "All tasks below were carried out by the student with the assistance of the AI assistant Claude (Anthropic) (individual "
    "project). Claude was used for the code, the holdout2 cases and labels, prompt v3, the analysis, the demo video and the "
    "draft of this report; the student set the priorities and ran the formal LLM experiment on his own PC. Commit IDs refer to "
    "the GitHub repository (Appendix E).",
    ("li", "**holdout2 (165ddc1):** 30 cases and labels with sink and flow lines, frozen before any scan; docs/holdout2.md."),
    ("li", "**Prompt v3 pre-registration (3052bd4):** docs/llm_prompt_v3.md; prompt, schema, worked examples and "
           "constrained decoding in vulnreview/llm_triage.py; runner for 7B + 14B in one command."),
    ("li", "**CI, scan CLI, behaviour checks (8ad236f, 36082e9, 066784a):** .github/workflows/scan.yml, vulnreview/scan.py, "
           "scripts/ci_llm_live.py, tests/behaviour/ (14 checks, validated against reference fixes)."),
    ("li", f"**Evaluation run (b1caf8c):** evidence/{RUN} on dev, holdout, renamed holdout, holdout2 and SecurityEval; frozen "
           "LLM inputs experiments/llm_inputs_c4/ with SHA-256 manifest."),
    ("li", f"**Real-world check (a26b34a; label corrected in 1c4c902):** scripts/realworld_cve_scan.py; evidence/{RW}."),
    ("li", f"**LLM run 3 (prompt v3, 7B and 14B; a273cae):** evidence/{L3_NAME}, run by the student on his PC (RTX 4060)."),
])
fill_rows(T[14], [
    ["[C4] Second frozen holdout ≥ 20 cases, ≥ 10 safe look-alikes (planned)", "H. E. Sarıçayır", "bench/holdout2 + commit",
     f"30 cases, 16 safe; {H2_FP} FP records", "Complete", "Fig. 3; T30–T32"],
    ["[C4] Triage v3 pre-registered, 14B comparison (planned)", "H. E. Sarıçayır", "docs + run on holdout2",
     f"7B {R7}; 14B {R14}", "Complete" + ("" if O3_7 else " – target " + ("met by 14B only" if O3_14 else "not met")) if O3_7 is not None else P,
     "Fig. 4; T37–T42"],
    ["[C4] Patch check step (4): behaviour tests (planned)", "H. E. Sarıçayır", "tests per case",
     f"14 checks; 7B {PT7}", "Complete", "Fig. 5; T33, T43–T44"],
    ["[C4] GitHub Actions workflow uploading SARIF (planned)", "H. E. Sarıçayır", ".github/workflows/scan.yml",
     "Tests + scan on push/PR; SARIF in code scanning; live LLM job", "Complete", "Fig. 2; T34–T36"],
    ["[C4] Real-world code: 3 projects with known CVE fixes (planned)", "H. E. Sarıçayır", "evidence run",
     f"{RW_N} of 3 CVEs at a labelled line", "Complete", "T46; App. L"],
    ["[C4] Scan CLI for unlabelled code (new)", "H. E. Sarıçayır", "vulnreview/scan.py",
     "Repository-relative SARIF; optional live triage", "Complete", "Sec. 06"],
], start=len(T[14].rows))
prepend(T[15].rows[0].cells[0], [
    ("li", "**D21 – holdout2 uses deliberate hard negatives:** safe code shapes that SAST rules commonly report, chosen from "
           "general knowledge of the rule families and frozen before any scan. This lowers raw SAST precision on purpose; it "
           "is disclosed in docs/holdout2.md."),
    ("li", "**D22 – Prompt v3 ties the verdict to an attack scenario** and uses schema-constrained decoding, so a "
           "false_positive answer can no longer fail on a formatting detail (the v2 failure)."),
    ("li", "**D23 – Behaviour checks must be shown to work** before they judge LLM patches: each check fails on the "
           "original code and passes on a separately written reference fix (28 test cases)."),
    ("li", "**D24 – Live LLM in CI without a hosted API:** Ollama is installed on the GitHub-hosted runner; the default "
           "target of the manual job is the project's own code. **Disclosure:** apart from the formal run and its planned repeat, "
           "prompt v3 also saw holdout2 findings in the first CI run (6 findings) and in the set-up check on the student's PC "
           "(2 findings, both models), both before the formal run, and in the demo run (8 findings) after it. Prompt, labels and "
           "decision rules were not changed after 3052bd4."),
    ("li", "**D25 – An LLM verdict never deletes a finding in the CI output:** a false_positive verdict lowers the SARIF "
           "level to 'note' and is shown with its explanation."),
    ("li", "**D26 – Real-world labels come from fix commits [35]:** the lines a CVE's fix commit changes. Exception: the pyLoad "
           "fix only adds a call and removes unrelated imports, so its label is the vulnerable call and its caller, set by hand."),
])

# ================================================================ system development
prepend(T[16].rows[0].cells[0], [
    "**vulnreview 0.4.0** (Fig. 1) adds:",
    ("li", "**scan.py:** scans any folders with Bandit, Semgrep and CodeQL, applies CWE corrections, merges, optionally "
           "triages with the local model, writes repository-relative SARIF 2.1.0 and a Markdown summary."),
    ("li", "**llm_triage.py:** prompt v3 (attack scenario, flat fix fields, new_imports, 4 worked examples, "
           "schema-constrained decoding [34])."),
    ("li", "**scripts/run_llm_experiments.py --prompt v3:** both models in one command, structured-output pre-check."),
    ("li", "**scripts/analyse_llm_results.py:** holdout2, patch step (4), per-model patches."),
    ("li", "**tests/behaviour/:** one behaviour check per vulnerable holdout2 case; network, database and process calls "
           "replaced by recorders."),
    ("li", "**.github/workflows/scan.yml, scripts/ci_llm_live.py:** CI jobs test, scan (matrix: own code, holdout2) and llm-live."),
    ("li", "**scripts/realworld_cve_scan.py:** the real-world check."),
])
prepend(T[17].rows[0].cells[0], [
    ("li", "qwen2.5-coder:14b (Q4_K_M, partly offloaded to the CPU on the 8 GB GPU) [30]"),
    ("li", "GitHub Actions, ubuntu-latest runner (4 vCPU, no GPU); Ollama 0.40.25 on the runner; github/codeql-action/upload-sarif v4 [33]"),
    ("li", "Flask 3.1.3, PyJWT, PyYAML (behaviour checks only; requirements-ci.txt)"),
])
put_image(T[18].rows[0].cells[0], f"{FIG}/fig1_architecture_v04.png", 6.4)
prepend(T[19].rows[0].cells[0], [
    "Changes since Report #3 (Report #3 version in Appendix N):",
    ("li", "GitHub Actions is implemented (green): tests, scan, SARIF upload, live LLM job."),
    ("li", "A scan entry point for unlabelled code sits next to the evaluation runner."),
    ("li", "The evaluation harness includes holdout2."),
    ("li", "Triage and fix boxes show the v3 result: green if the target was met, orange if not."),
    ("li", "The web dashboard remains planned."),
])

# ================================================================ evidence figures
put_image(T[20].rows[0].cells[0], f"{FIG}/fig2_ci_live.png", 6.4)
prepend(T[21].rows[0].cells[0], [
    f"**Date:** 21.12.2026. **Version:** repository commit 8ad236f. **Evidence:** GitHub Actions run {CI_RUN} "
    "(workflow 'vulnreview', started by hand); job log and artifacts llm-live-log and scan-holdout2-demo.",
    "**Action shown:** the job installs Ollama 0.40.25 on a GitHub-hosted runner (AMD EPYC, 4 vCPU, no GPU), pulls "
    "qwen2.5-coder:7b (same digest dae161e2… as on the student's PC) and triages 6 findings of the scan job of the same "
    "run with prompt v3.",
    "**Run status:** GitHub shows this run as failed, because its unit-test job stopped on a missing pytest package (fixed in "
    "066784a); its scan and llm-live jobs passed. All four jobs pass in the later run 50907765834 (Section 09).",
    "**Result:** 6 of 6 valid answers, 200 s of model time; all 6 verdicts are the same as in the formal 7B run on the "
    "student's GPU (same model digest, temperature 0). The same workflow's scan jobs uploaded SARIF to GitHub code "
    "scanning. **Disclosure:** this first CI run used 6 holdout2 findings after prompt v3 had been committed (3052bd4) and "
    "before the formal run; nothing was changed afterwards. The manual job now defaults to the project's own code (D24).",
    "**Supports:** M5; O6; tests T34–T36.",
])
put_image(T[22].rows[0].cells[0], f"{FIG}/fig3_holdout2_sast.png", 6.4)
prepend(T[23].rows[0].cells[0], [
    f"Figure 3 compares the two held-out sets. On holdout2 the union of the three engines finds every vulnerable case "
    f"(recall {ci(h2s['recall'])}) but also reports {h2s['records_in_safe_files']} records in 11 of 16 safe files; record "
    f"precision is {ci(h2f['record_precision'])} at flow level (first holdout: 0.857).",
    "Not flagged: g18 (MD5 with usedforsecurity=False [37]), g25 (secure_filename), g26 (CR/LF removed before logging), "
    "g27 (CSafeLoader), g29 (mkstemp).",
    "Supports O3 and O5; tests T30–T32.",
])

# ================================================================ testing
fill_rows(T[24], [
    ["T30", "[C4] holdout2 frozen before any scan", "Commit order", "Git history", "Freeze commit first",
     "165ddc1 (15:34) before first scan run (15:40, after 3052bd4)", "Pass"],
    ["T31", "[C4] holdout2 recall (O5)", "Line level vs labels", "14 vulnerable cases", "Report",
     f"{h2s['recall'][0]:.3f}; CWE 11 exact, 2 related, 1 incorrect", "Info"],
    ["T32", "[C4] Enough FP records for O3", "Flow level", "holdout2 union", "≥ 10", f"{H2_FP} (11 of 16 safe files)", "Pass"],
    ["T33", "[C4] Behaviour checks valid", "pytest", "14 originals + 14 reference fixes",
     "Original insecure, fix secure", "28 of 28", "Pass"],
    ["T34", "[C4] CI tests and scan", "GitHub Actions", "push to main", "Jobs pass", "test + 2 scan jobs pass (after 2 dependency fixes)", "Pass"],
    ["T35", "[C4] SARIF accepted by code scanning", "upload-sarif v4", "2 categories", "Upload succeeds", "Accepted", "Pass"],
    ["T36", "[C4] Live LLM in CI", "Manual job", "6 findings, CPU", "Valid answers", "6 of 6, ~33 s each", "Pass"],
    ["T37", "[C4] Valid v3 answers", "JSON schema", "all v3 runs", "≥ 95 %", f"7B {V7}; 14B {V14}",
     v3(lambda a: "Pass" if valid("7b")[0] / valid("7b")[1] >= 0.95 else "Fail")],
    ["T38", "[C4] O3 on holdout2, 7B", "Flow level, KEEP-UNSURE", f"40 records, {H2_FP} FP", "≥ 50 % fewer FP, ≤ 5 pp loss",
     R7, v3(lambda a: "Pass" if met("7b") else "Fail")],
    ["T39", "[C4] O3 on holdout2, 14B", "Same", "Same", "Same", R14, v3(lambda a: "Pass" if met("14b") else "Fail")],
    ["T40", "[C4] LLM vs import filter", "Same records", "holdout2", "LLM removes more", f"filter {FILTER}",
     v3(lambda a: "Pass" if ADDS_VALUE else "Fail")],
    ["T41", "[C4] Determinism v3", "Same settings twice", "holdout2, 7B", "Same verdicts", REP7, "Info"],
    ["T42", "[C4] SecurityEval recall loss", "File level", "129 records", "≤ 5 pp", f"7B {SE7}; 14B {SE14}",
     v3(lambda a: "Pass" if max(A3['runs'][f'securityeval_v3_{m_}']['triage']['file']['keep_unsure']['recall_loss_pp']
                               for m_ in ('7b', '14b')) <= 5 else "Fail")],
    ["T43", "[C4] O4 patches (1)–(3)", "Apply, compile, re-scan", "TP verdicts, holdout2", "≥ 80 %", f"7B {PT7}",
     v3(lambda a: "Pass" if O4_7 else "Fail")],
    ["T44", "[C4] Patches incl. behaviour (4)", "Behaviour check", "Same", "Report", f"14B {PT14}", "Info"],
    ["T45", "[C4] Explanation checks", "Automatic", "holdout2, 7B", "Report", f"flagged line named {EXPL7}", "Info"],
    ["T46", "[C4] Real-world CVEs", "Labelled lines (D26)", "3 CVEs", "Report", f"{RW_N} of 3 detected", "Info"],
    ["T47", "[C4] Second AI opinion on labels (not human)", "Blind 15-case kit", "Gemini", "Report",
     "15/15 labels (kappa 1.0), 10/10 lines; CWE 1 exact, 6 related, 3 different", "Info"],
], start=len(T[24].rows))

prepend(T[25].rows[0].cells[0], [
    f"**SAST results** (run {RUN}; 95 % Wilson intervals). dev, holdout and SecurityEval reproduce the cycle-3 numbers "
    "exactly (same tools and rules).",
    ("li", f"**holdout2:** union recall {ci(h2s['recall'])}; CWE 11 exact, 2 related, 1 incorrect. Record precision "
           f"{ci(h2s['record_precision'])} at sink level and {ci(h2f['record_precision'])} at flow level; {H2_FP} of 40 "
           "records are false positives at flow level, 17 of them in safe files (Fig. 3). Single engines: CodeQL has the "
           "highest flow-level precision (0.769) and the lowest recall (0.714)."),
    f"**LLM triage, prompt v3** (evidence/{L3_NAME}; Fig. 4; Appendix K):",
    ("li", f"**Main result (7B, holdout2, pre-registered):** false-positive records {R7}. O3 **{O3_TXT}**."),
    ("li", f"**14B:** {R14}; mean {LAT14} s per call (7B {LAT7} s)."),
    ("li", "**Uncertainty (95 % Wilson interval of the reduction):** 7B 7 of 19 removed [0.19–0.59], 14B 13 of 19 removed "
           "[0.46–0.85]. The 14B estimate is above the 50 % target, but its interval still includes values below it."),
    ("li", f"**Baseline:** the import filter alone gives {FILTER}; the LLM {VALUE_TXT}. LLM + filter (7B): {COMBO7}."),
    ("li", f"**Validity:** 7B {V7}, 14B {V14} valid answers (schema-constrained decoding). Same verdicts on repeat: {REP7}."),
    ("li", f"**SecurityEval recall loss:** 7B {SE7}, 14B {SE14} (limit 5 pp)."),
    ("li", f"**First holdout (secondary, not blind for v3):** 7B {H1_7}."),
    ("li", f"**Patches (O4):** 7B {PT7}; 14B {PT14}. Step (4) runs the case's behaviour check on the patched file (Fig. 5)."),
    ("li", f"**Explanations:** flagged line named in {EXPL7} of the 7B and 100 % of the 14B holdout2 explanations. On the same set as v2 (first holdout) the rate rises from 65 % "
           "to 100 % (7B). One 14B answer contradicts itself (g22: attack scenario 'none', verdict true_positive); "
           "the author rating sheet is prepared and the rating follows in the next report."),
    "**Error analysis (after the pre-registered reading):**",
    ("li", "**False positives the 14B model kept (6):** SHA-1 used for an HTTP ETag (g19), random jitter in a retry delay "
           "(g20), chmod 0o755 on a hook (g22), a constant render_template_string template (g23), requests.get to a fixed "
           "host with an int-converted id (g28), and a CodeQL XSS report on the JSON reply of g09. All six are weak APIs or "
           "taint shapes used in a non-security context. The 7B model also kept the SQL column allow-list (g17), the "
           "redirect allow-list (g24) and shlex.quote with shell=True (g30)."),
    ("li", "**Patches:** step (4) rejects about half of the patches that pass steps (1)–(3). Typical errors: a "
           "non-existent function (secrets.choices), a return inserted before the database call, the send_file line "
           "dropped, a hard-coded JWT key without an algorithm list, and a ? placeholder without the parameter. "
           "The patch rate is not directly comparable with v2 (18 of 24 on the first holdout): holdout2 is a different set "
           "with more cross-statement flows, and a patch on one line of a flow often leaves the finding on another."),
    ("li", "**Limits of step (3):** it re-scans with Bandit and Semgrep only. An additional CodeQL re-scan (exploratory) still "
           "reports the original finding in 1 of the 14 (14B) and 2 of the 11 (7B) passing patches, which leaves 13 and 9 of 21. "
           "In the other direction, Bandit reports every use of subprocess, so the usual correct fix for g02 fails step (3) by design."),
    f"**Real-world check** (evidence/{RW}; Appendix L): {RW_N} of 3 CVEs reported at a labelled line. CVE-2022-0845 "
    "(pytorch-lightning, eval of an environment variable) is found by Bandit and Semgrep. CVE-2022-22817 (Pillow) is "
    "missed because the call is written builtins.eval(...), which the eval rules do not match. CVE-2023-0297 (pyLoad) is "
    "missed because no engine models js2py.eval_js as a code-execution sink. The scanned folders produced 44, 31 and 6 "
    "merged records, almost all of them unlabelled warnings.",
    "**Labels:** a second AI opinion (Gemini, another model family, given the same blind 15-case kit) agrees with all 15 labels (Cohen's kappa 1.0) and all 10 sink lines; CWE: 1 exact, 6 related, 3 different (CWE-284 for CWE-22, CWE-377 and CWE-798). The 15 cases come from dev and the first holdout; holdout2 is not covered. This is not a human review. The answer key was re-created by content match and its SHA-256 committed (ad8c8df) before the kit "
    "was sent out (evidence/label-review-ai-gemini-20261222; Appendix M).",
    "**Limitations:** synthetic own cases without independent human verification of the labels; holdout2 cases, labels and prompt v3 were written with the same AI assistant, so they may share its blind spots; holdout2 negatives chosen as hard cases (D21); one "
    "model family; real-world check on 3 CVEs only.",
])
put_image(T[26].rows[0].cells[0], f"{FIG}/fig4_triage_holdout2.png", 6.4)

# ================================================================ risks / next cycle / demo
fill_rows(T[27], [
    ["R9 Holdout too small to measure FP reduction", "–", "High", "[C4] Closed: holdout2 gives 19 FP records", "H. E. Sarıçayır", "Closed"],
    ["R11 [New] Hard-negative design flatters or penalises the LLM", "Med", "Med",
     "Report holdout and holdout2 separately; add naturally occurring code (real-world set)", "H. E. Sarıçayır", "Final report"],
    ["R12 [New] CI live job slow or rate-limited (model download, CPU)", "Med", "Low",
     "Manual trigger only; 6 findings by default; artifacts kept", "H. E. Sarıçayır", "Ongoing"],
    ["R8 No independent label reviewer", "–", "Med", "[C4] Still open: no human reviewer found; AI second opinion (Gemini) only", "H. E. Sarıçayır", "Final report"],
], start=len(T[27].rows))
fill_rows(T[28], [
    ["Explanation rating of the v3 answers (single rater) and error analysis of v3 verdicts", "H. E. Sarıçayır",
     "scored sheet + docs", "Mean ≥ 1.5 of 2", "End of Fall semester (M6)", "–"],
    ["Extend the real-world check (≥ 10 CVEs, whole repositories)", "H. E. Sarıçayır", "evidence run",
     "Recall on labelled lines reported", "End of Fall semester (M6)", "–"],
    ["Pull-request comment from the CI summary", "H. E. Sarıçayır", "workflow step", "Comment on a test PR",
     "End of Fall semester (M6)", "–"],
    ["Graduation Project I final report and demonstration video (M6)", "H. E. Sarıçayır", "Final report + video",
     "Submitted on Blackboard", "End of Fall semester (M6)", "All of the above"],
], start=1)
for row in T[28].rows[5:]:
    row._tr.getparent().remove(row._tr)
prepend(T[29].rows[0].cells[0], [
    "**Live demonstration (Report #3 evaluation item 5):** the LLM now runs live in GitHub Actions. On the repository "
    "page, Actions → vulnreview → Run workflow starts the tests, the scan with SARIF upload and the llm-live job; the "
    "job log shows Ollama being installed, the model being pulled and each finding being triaged on the runner CPU, and "
    "the run summary lists the verdicts with explanations (Fig. 2).",
    "**Demo video:** SE401-Report#4-Demo-220706031.HakanEge.Saricayir.mp4 (1 min 44 s, silent, captions). It shows the "
    "live run 50907765834 (21.12.2026, 21:51–22:03 UTC, commit 96c10ba): screenshots of the public run page taken while "
    "the run was in progress, and selected lines of the llm-live job log at their real timestamps (time-lapse; the download progress is condensed to one line). The run was "
    "started and captured by the assistant (Claude) at the student's request; nothing was re-run.",
    "**What the live run shows:** 8 holdout2 findings spread over the list, triaged by qwen2.5-coder:7b on the runner CPU "
    "(about 40 s each). All 4 vulnerable cases were kept; 3 of the 4 safe look-alikes were wrongly kept (5 of 8 correct). "
    "7 of the 8 verdicts equal the formal 7B run on the student's GPU; g22 differs, most likely because CPU and GPU "
    "arithmetic differ slightly at temperature 0.",
    "**Link:** https://drive.google.com/file/d/1Jyw1JOsU7uC_xKfXg3rv9O9Z0BQKv8DR/view?usp=sharing",
])

# ================================================================ supervisor feedback (6 items)
items = [
    ("Achieve the targeted false-positive reduction of at least 50 %", "O3 on a larger set",
     f"New frozen holdout2 (19 FP records); pre-registered prompt v3 with 7B and 14B. Result (7B): {R7}; 14B: {R14}.",
     "Done" + ("" if O3_7 else " – target " + ("met by 14B" if O3_14 else "not met")) if O3_7 is not None else P,
     "Fig. 4; T38–T40"),
    ("Improve the AI-generated patch success rate from 75 % to at least 80 %", "O4",
     f"new_imports field, worked examples, behaviour checks (step 4). 7B: {PT7}; 14B: {PT14}. Lower than v2's 75 % on "
     f"the first holdout; holdout2 is a different, harder set, and step (4) shows that half of the patches that pass "
     f"(1)–(3) are still wrong.",
     "Done" if O4_7 else ("Done – target met by 14B" if O4_14 else "Evaluated – target not met") if O4_7 is not None else P,
     "Fig. 5; T43–T44"),
    ("Improve the technical accuracy and consistency of AI-generated explanations", "Explanations",
     f"Attack-scenario step, worked examples, rule against calling unsafe APIs safe; automatic checks: flagged line named "
     f"in {EXPL7} (7B) and 100 % (14B) on holdout2; first holdout: v2 65 %, v3 100 %; same verdicts on repeat {REP7}. Author rating in the next report.", "Partly done", "T41, T45"),
    ("Obtain independent human verification of the benchmark labels", "Human label review",
     "Not carried out: no human reviewer could be found in time (request of 11.11.2026 also found none). Instead, a second AI opinion (Gemini, another model family, given the same blind 15-case kit) agrees with all 15 labels (Cohen's kappa 1.0) and all 10 sink lines; CWE: 1 exact, 6 related, 3 different (CWE-284 for CWE-22, CWE-377 and CWE-798). The 15 cases come from dev and the first holdout; holdout2 is not covered. This is not a human review. "
     "Labels remain without independent human verification; reported as a limitation.", "Not done (AI second opinion only)", "T47; App. M"),
    ("Complete GitHub Actions integration and demonstrate the LLM operating live", "CI + live LLM",
     f"Workflow with tests, scan, SARIF upload to code scanning; manual llm-live job runs the model on the runner CPU "
     f"(run {CI_RUN}: 6 of 6 valid).", "Done", "Fig. 2; T34–T36"),
    ("Submit the report in the required Word (.docx) format", "Compliance",
     "This report is uploaded as SE401-Report#4-220706031.HakanEge.Saricayir.docx. Report #3 was also uploaded as .docx; "
     "the PDF in the evaluation was most likely produced by Blackboard's conversion (as for Report #1).", "Done", "File name"),
    ("Record this evaluation in the Supervisor Feedback section", "This table", "7 rows", "Done", "Sec. 10"),
]
fill_rows(T[30], [[EVAL_DATE, a, b, c, s, e] for a, b, c, s, e in items], start=len(T[30].rows))
prepend(T[31].rows[0].cells[0], [
    f"The evaluation of Report #3 ({EVAL_DATE}, 97/100) asked for six improvements. GitHub Actions with a live LLM job "
    f"and the .docx format are done; the false-positive target is {O3_TXT}; the patch target is {O4_TXT}; explanations "
    "were addressed in the prompt design and measured; the independent human label review was not carried out (only a second AI opinion). "
    "Negative results are reported as they are.",
])
set_cell(T[32].rows[1].cells[2], SUBMIT)

# ================================================================ references
refcell = T[33].rows[0].cells[0]
ppr, sz = _fmt(refcell)
for txt in [
    "[33] GitHub, Inc., “Uploading a SARIF file to GitHub,” GitHub Docs. [Online]. Available: https://docs.github.com/en/code-security/code-scanning/integrating-with-code-scanning/uploading-a-sarif-file-to-github (accessed Dec. 22, 2026).",
    "[34] Ollama, “Structured outputs,” Ollama documentation. [Online]. Available: https://docs.ollama.com/capabilities/structured-outputs (accessed Dec. 22, 2026).",
    "[35] Fix commits: python-pillow/Pillow 8531b01 (CVE-2022-22817), Lightning-AI/pytorch-lightning 8b7a12c (CVE-2022-0845), pyload/pyload 7d73ba7 (CVE-2023-0297). GitHub. [Online]. Available: https://github.com/python-pillow/Pillow/commit/8531b01d6cdf0b70f256f93092caa2a5d91afc11; https://github.com/Lightning-AI/pytorch-lightning/commit/8b7a12c52e52a06408e9231647839ddb4665e8ae; https://github.com/pyload/pyload/commit/7d73ba7919e594d783b3411d7ddb87885aea782d (accessed Dec. 22, 2026).",
    "[36] Python Software Foundation, “tarfile – Extraction filters,” Python 3.13 documentation. [Online]. Available: https://docs.python.org/3.13/library/tarfile.html#extraction-filters (accessed Dec. 22, 2026).",
    "[37] Python Software Foundation, “hashlib – usedforsecurity,” Python 3.13 documentation. [Online]. Available: https://docs.python.org/3.13/library/hashlib.html (accessed Dec. 22, 2026).",
]:
    _mk(refcell, ppr, sz, "p", txt)

# ================================================================ appendix index + new appendices
fill_rows(T[34], [
    ["J", "[C4] holdout2 cases and SAST results", "30 cases: label, CWE, why safe, engines", "Sec. 08"],
    ["K", "[C4] LLM v3 results per run", "Runs, validity, verdicts, triage effect, latency", "Sec. 08"],
    ["L", "[C4] Real-world CVE check", "CVE, fix commit, label lines, detected by", "Sec. 08"],
    ["M", "[C4] Second AI opinion on the labels (Gemini)", "15 blind cases: key vs AI answer", "Sec. 08, 10"],
    ["N", "[C4] Report #3 figures (unchanged)", "Figures 1–5 of Report #3", "Sec. 06–08"],
], start=len(T[34].rows))

# new appendices go after the end of Appendix I (its closing note, written by fill_report3.py)
anchor = next(p._p for p in d.paragraphs if p.text.startswith("The model second opinion is not an independent human review"))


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
            if "[pending]" in str(v):
                r.font.highlight_color = WD_COLOR_INDEX.YELLOW
    for row in t.rows:
        for ci_, w in enumerate(widths):
            row.cells[ci_].width = Inches(w)
    return t


why = {}
for line in (Path(REPO) / "docs/holdout2.md").read_text(encoding="utf-8").splitlines():
    mm = re.match(r"\| (g\d\d_\w+) \| (.+?) \| (.+?) \|$", line)
    if mm:
        why[mm.group(1)] = mm.group(3).replace("`", "")
labels = list(csv.DictReader(open(Path(REPO) / "bench/holdout2/labels_holdout2.csv")))
pc = {c["case"]: c for c in h2s["per_case"]}
rowsJ = [[r["case_id"], r["label"], r["cwe"], r["sink_lines"] or "–", r["pattern"],
          "+".join(pc[r["case_id"]]["tools"]) or "–", ", ".join(pc[r["case_id"]]["reported_cwes"]) or "–",
          pc[r["case_id"]]["agreement"], why.get(r["case_id"], "")] for r in labels]
elems = [new_par("Appendix J – holdout2 cases and per-case SAST results (run " + RUN + ", union, line level)", bold=True, size=11),
         new_table(["Case", "Label", "CWE", "Sink", "Pattern", "Detected by", "Reported CWEs", "Result", "Why safe"],
                   rowsJ, [1.3, 0.55, 0.6, 0.35, 0.8, 0.9, 0.8, 0.6, 1.4])]
rowsK = []
if A3:
    for name, r in A3["runs"].items():
        t = r["triage"].get("flow") or r["triage"].get("file")
        k = t["keep_unsure"]
        v = r["verdicts"]
        rowsK.append([name, r["records"], r["valid_final"], f"{v.get('true_positive', 0)}/{v.get('false_positive', 0)}/{v.get('uncertain', 0)}",
                      f"{t['fp_records']}→{k['fp_kept']}" if r["split"] != "securityeval" else "n/a",
                      k["recall_loss_pp"], f"{r['latency_s']['mean']:.2f}" if r.get("latency_s") else "–"])
else:
    rowsK.append(["[pending]"] * 7)
elems += [new_par("Appendix K – LLM v3 results per run (flow level; SecurityEval file level; policy KEEP-UNSURE, "
                  "pre-registered reading)", bold=True, size=11),
          new_table(["Run", "Findings", "Valid", "TP/FP/unsure", "FP records", "Recall loss (pp)", "Mean s/call"],
                    rowsK, [1.9, 0.6, 0.5, 0.9, 0.8, 0.8, 0.7]),
          new_par(f"Temperature 0, seed 42. Source: evidence/{L3_NAME}/analysis.", size=9, italic=True)]
rowsL = [[r["cve"], r["project"], r["vulnerable_commit"][:10], r["fix"][:10],
          "; ".join(f"{f}:{','.join(map(str, ls))}" for f, ls in r["label_lines"].items()),
          "yes – " + "+".join(sorted({t for h in r["hits"] for t in h["tools"]})) if r["detected"] else "no",
          r["records_total"]] for r in rw]
elems += [new_par("Appendix L – Real-world check: known CVEs at the parent of the fix commit", bold=True, size=11),
          new_table(["CVE", "Project", "Vulnerable", "Fix", "Label lines", "Detected", "Records in folder"],
                    rowsL, [1.0, 1.0, 0.8, 0.8, 1.9, 0.9, 0.7]),
          new_par("Only the folders of the labelled files were scanned (Bandit, curated Semgrep, CodeQL). pyLoad: see D26. Raw outputs are not kept "
                  f"because they quote third-party code; scripts/realworld_cve_scan.py re-creates them. Source: evidence/{RW}.",
                  size=9, italic=True)]
cmpN = json.load(open(ev / "label-review-ai-gemini-20261222/comparison.json"))
rowsN = [[r["review_id"], r["case"], r["key_label"], r["key_cwe"], r["key_sink"] or "–",
          "yes" if r["reviewer_vulnerable"] else "no", r["reviewer_cwe"] or "–", r["reviewer_line"] or "–",
          r["cwe_relation"] or "–"] for r in cmpN["rows"]]
elems += [new_par("Appendix M – Second AI opinion on the labels (Gemini; not a human review)", bold=True, size=11),
          new_table(["Kit ID", "Case", "Label", "CWE", "Sink", "AI: vuln?", "AI CWE", "AI line", "CWE relation"],
                    rowsN, [0.5, 1.6, 0.7, 0.7, 0.4, 0.6, 0.7, 0.5, 0.8]),
          new_par("The same blind kit as prepared for a human reviewer (review/). The form's reviewer sheet names the "
                  "reviewer as an AI evaluator (Gemini). Key re-created with review/make_key.py; SHA-256 530bb116… committed "
                  "in ad8c8df before the kit was sent. Comparison: review/compare.py.", size=9, italic=True)]
elems.append(new_par("Appendix N – Report #3 figures (baseline evidence, unchanged)", bold=True, size=11))
caps = {18: "Report #3 Figure 1 – System architecture v0.3",
        20: "Report #3 Figure 2 – Console log of LLM run llm-20261204T172620Z",
        22: "Report #3 Figure 3 – The same import-line finding under prompts v1 and v2",
        26: "Report #3 Figure 4 – Record precision, sink line versus flow, first holdout",
        "fig5": "Report #3 Figure 5 – False-positive records left on the first holdout after triage"}
for k in (18, 20, 22, 26, "fig5"):
    p = d.add_paragraph()
    p.add_run().add_picture(io.BytesIO(old_imgs[k]), width=Inches(5.6))
    elems += [p, new_par(caps[k], size=9, italic=True)]

# Appendix E: add cycle-4 commits to the commit table (T38)
known = {r.cells[0].text.strip() for r in T[38].rows}
log = subprocess.run(["git", "-C", REPO, "log", "--reverse", "--format=%h|%ad|%s", "--date=format:%d.%m.%Y %H:%M"],
                     capture_output=True, text=True).stdout.strip().splitlines()
newc = [l.split("|", 2) for l in log if l.split("|")[0] not in known and l.split("|", 2)[2].startswith("[C4]")]
fill_rows(T[38], [[h, dt_, s] for h, dt_, s in newc], start=len(T[38].rows))

for e in reversed(elems):
    anchor.addnext(e._tbl if hasattr(e, "_tbl") else e._p)

# ================================================================ captions + Figure 5
caps2 = {
    "Figure 1": "Figure 1  System architecture v0.4 (green: implemented, or evaluated and target met; orange: evaluated, target not met; grey dashed: planned)",
    "Figure 2": f"Figure 2  [C4] Live LLM triage on a GitHub-hosted runner (selected lines of the job log, long lines shortened; run {CI_RUN})",
    "Figure 3": "Figure 3  [C4] The two held-out sets: false-positive records available to the triage layer and safe files flagged",
    "Figure 4": "Figure 4  [C4] False-positive records left on holdout2 after triage (flow level, pre-registered reading)",
}
for p in d.paragraphs:
    for k, v in caps2.items():
        if p.text.startswith(k + " "):
            p.runs[0].text = v
            for r in p.runs[1:]:
                r._r.getparent().remove(r._r)
for r in list(fig5_img_par.runs):
    r._r.getparent().remove(r._r)
fig5_img_par.add_run().add_picture(f"{FIG}/fig5_patches_holdout2.png", width=Inches(6.2))
fig5_par.runs[0].text = "Figure 5  [C4] Patch checks on holdout2: share of patches passing each step"
for r in fig5_par.runs[1:]:
    r._r.getparent().remove(r._r)

# [Correction] cycles 1-3: name the AI assistance (student's decision of 22.12.2026)
AI = "with the assistance of the AI assistant Claude (Anthropic)"
OLD = [("All tasks below were carried out by the student (individual project)",
        f"[Correction, 22.12.2026] All tasks below were carried out by the student {AI} (individual project)"),
       ("All tasks were carried out by the student, Hakan Ege Sarıçayır (individual project)",
        f"[Correction, 22.12.2026] All tasks were carried out by the student, Hakan Ege Sarıçayır, {AI} (individual project)"),
       ("The author rated all 26 holdout v2 explanations (single rater,",
        "[Correction, 22.12.2026] The scores of all 26 holdout v2 explanations were pre-filled by Claude and reviewed and "
        "approved by the author (single rater,")]
hits = {o: 0 for o, _ in OLD}
for t in d.tables:
    for par in t._tbl.iter(qn("w:t")):
        for o, n in OLD:
            if par.text and o in par.text:
                par.text = par.text.replace(o, n); hits[o] += 1
assert list(hits.values()) == [2, 1, 1], hits
# [Correction] an unfilled builder variable in the submitted Report #3 text
nfix = 0
for t in d.tables:
    for par in t._tbl.iter(qn("w:t")):
        if par.text and "{L2}" in par.text:
            par.text = par.text.replace("{L2}", "llm-20261204T175956Z-v2"); nfix += 1
print("placeholder fixed:", nfix)
d.core_properties.title = "SE 401 Graduation Project Progress Report #4"
Path(OUT).parent.mkdir(parents=True, exist_ok=True)
d.save(OUT)
print("saved", OUT, "| new commits:", len(newc), "| LLM v3 evidence:", L3 or "pending")
