"""Report #4 figures. Usage: FIG=outdir L3=llm-<id>-v3 python tools/report/charts4.py
Figures 4 and 5 show 'pending' until the v3 analysis exists. Figure 2 is rendered from the CI job log
(gh run view <run> --log), passed as CI_LOG=<file>."""
import json, os, re, subprocess
from pathlib import Path
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

REPO = Path(os.environ.get("REPO", Path(__file__).resolve().parents[2]))
FIG = Path(os.environ.get("FIG", "/home/claude/gp4/fig")); FIG.mkdir(parents=True, exist_ok=True)
L3 = os.environ.get("L3", "")
RUN = "20261221T124014Z"
plt.rcParams.update({"font.family": "Liberation Sans", "font.size": 10, "axes.edgecolor": "#BBBBBB",
                     "axes.labelcolor": "#191919", "xtick.color": "#666666", "ytick.color": "#191919"})
BLUE, ORANGE, GRAY, GREEN, INK, INK2 = "#257de0", "#f47230", "#9a9a9a", "#2e9e5b", "#191919", "#666666"
A3p = REPO / "evidence" / L3 / "analysis/llm_analysis.json"
A3 = json.load(open(A3p)) if L3 and A3p.exists() else None


def clean(ax):
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", color="#eeeeee", lw=0.8)
    ax.set_axisbelow(True)


def pending(name, title):
    fig, ax = plt.subplots(figsize=(7.2, 2.4), dpi=220)
    ax.axis("off")
    ax.text(0.5, 0.55, title, ha="center", va="center", fontsize=11, color=INK)
    ax.text(0.5, 0.3, "[pending: LLM v3 evidence not analysed yet]", ha="center", va="center", fontsize=10, color=ORANGE)
    fig.savefig(FIG / name); plt.close(fig)


# ---- Fig 3: holdout vs holdout2, flow-level record precision and FP records ---------------------------------
mf = json.load(open(REPO / f"evidence/{RUN}/results/metrics_flow.json"))
U = lambda s: next(k for k in mf[s] if k.startswith("union"))  # noqa: E731
eng = [("bandit", "Bandit"), ("semgrep", "Semgrep (curated)"), ("codeql", "CodeQL"), (None, "Union of three")]
fig, ax = plt.subplots(figsize=(7.2, 3.0), dpi=220)
for i, (k, lab) in enumerate(eng):
    y = len(eng) - 1 - i
    a = mf["holdout"][k or U("holdout")]; b = mf["holdout2"][k or U("holdout2")]
    pa, pb = a["record_precision"][0], b["record_precision"][0]
    fa, fb = a["records_total"] - a["records_true_positive"], b["records_total"] - b["records_true_positive"]
    ax.plot([pb, pa], [y, y], color="#cfcfcf", lw=2, zorder=1, solid_capstyle="round")
    ax.scatter([pa], [y], s=70, color=GRAY, zorder=2, edgecolor="white", linewidth=2)
    ax.scatter([pb], [y], s=70, color=BLUE, zorder=3, edgecolor="white", linewidth=2)
    ax.text(pa + 0.015, y, f"{pa:.3f}  ({fa} FP)", ha="left", va="center", color=INK2, fontsize=9)
    ax.text(pb - 0.015, y, f"({fb} FP)  {pb:.3f}", ha="right", va="center", color=INK, fontsize=9, fontweight="bold")
ax.set_yticks(range(len(eng))); ax.set_yticklabels([e[1] for e in reversed(eng)])
ax.set_xlim(0.25, 1.12); ax.set_xlabel("Flow-level record precision (FP = false-positive records)")
clean(ax)
ax.scatter([], [], color=GRAY, s=50, label="First holdout (26 cases, 9 safe)")
ax.scatter([], [], color=BLUE, s=50, label="holdout2 (30 cases, 16 safe look-alikes)")
ax.legend(loc="lower center", bbox_to_anchor=(0.45, 1.0), ncol=2, frameon=False, fontsize=9)
fig.tight_layout(); fig.savefig(FIG / "fig3_holdout2_sast.png"); plt.close(fig)

# ---- Fig 4: FP records left on holdout2 after triage -----------------------------------------------------------
if A3:
    t7 = A3["runs"]["holdout2_v3_7b"]["triage"]["flow"]
    t14 = A3["runs"].get("holdout2_v3_14b", {}).get("triage", {}).get("flow")
    n = t7["fp_records"]
    rows = [("SAST union, no triage", n, GRAY, t7["recall_before"][0]),
            ("Non-LLM filter: drop Bandit import warnings", t7["import_filter"]["fp_kept"], GRAY, t7["import_filter"]["recall_after"][0]),
            ("LLM prompt v3, qwen2.5-coder 7B", t7["keep_unsure"]["fp_kept"], BLUE, t7["keep_unsure"]["recall_after"][0])]
    if t14:
        rows.append(("LLM prompt v3, qwen2.5-coder 14B", t14["keep_unsure"]["fp_kept"], BLUE, t14["keep_unsure"]["recall_after"][0]))
    rows.append(("7B + import filter", t7["keep_unsure_plus_import_filter"]["fp_kept"], ORANGE,
                 t7["keep_unsure_plus_import_filter"]["recall_after"][0]))
    fig, ax = plt.subplots(figsize=(7.2, 3.1), dpi=220)
    for i, (lab, v, c, rec) in enumerate(rows):
        y = len(rows) - 1 - i
        ax.barh(y, v, height=0.52, color=c, zorder=2)
        ax.text(v + 0.25, y, f"{v} of {n}   (case recall {rec:.3f})", va="center", color=INK, fontsize=9)
    lim = n // 2 if n % 2 else n // 2
    ax.axvline(n * 0.5, color=INK, lw=1, ls=(0, (3, 3)), zorder=3)
    ax.text(n * 0.5, len(rows) - 0.4, f" O3 target: at most {int(n * 0.5)} of {n} left", ha="left", va="bottom", fontsize=9, color=INK)
    ax.set_yticks(range(len(rows))); ax.set_yticklabels([r[0] for r in reversed(rows)])
    ax.set_xlim(0, n * 1.55); ax.set_xlabel("False-positive records left on holdout2 (flow level, KEEP-UNSURE)")
    clean(ax)
    fig.tight_layout(); fig.savefig(FIG / "fig4_triage_holdout2.png"); plt.close(fig)
else:
    pending("fig4_triage_holdout2.png", "False-positive records left on holdout2 after triage")

# ---- Fig 5: patch steps --------------------------------------------------------------------------------------
if A3 and A3.get("patches_by_run"):
    steps = ["Patch given", "(2) compiles", "(3) finding gone,\nno new finding", "(4) behaviour check\n(normal works, exploit fails)"]
    fig, ax = plt.subplots(figsize=(7.2, 3.0), dpi=220)
    runs = [(k, v) for k, v in sorted(A3["patches_by_run"].items())]
    w = 0.8 / max(1, len(runs))
    for j, (name, p) in enumerate(runs):
        rows = p["rows"]; nn = max(1, len(rows))
        vals = [sum(r["has_patch"] for r in rows), sum(bool(r.get("compiles")) for r in rows),
                sum(bool(r.get("passes_1_to_3")) for r in rows), sum(bool(r.get("passes_1_to_4")) for r in rows)]
        xs = [i + (j - (len(runs) - 1) / 2) * w for i in range(4)]
        ax.bar(xs, [v / nn for v in vals], width=w * 0.9, color=[BLUE, ORANGE][j % 2], zorder=2,
               label=f"{name.replace('holdout2_v3_', '').upper()} ({nn} true-positive verdicts on TP records)")
        for x, v in zip(xs, vals):
            ax.text(x, v / nn + 0.02, f"{v}", ha="center", fontsize=8, color=INK)
    ax.axhline(0.8, color=INK, lw=1, ls=(0, (3, 3)))
    ax.text(3.45, 0.81, "O4 target 80 % (steps 1–3)", ha="right", va="bottom", fontsize=8)
    ax.set_xticks(range(4)); ax.set_xticklabels(steps, fontsize=8.5)
    ax.set_ylim(0, 1.12); ax.set_ylabel("Share of patches")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.grid(axis="y", color="#eeeeee", lw=0.8); ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=8, loc="upper right", bbox_to_anchor=(1.0, 1.18), ncol=2)
    fig.tight_layout(); fig.savefig(FIG / "fig5_patches_holdout2.png"); plt.close(fig)
else:
    pending("fig5_patches_holdout2.png", "Patch checks on holdout2")

# ---- Fig 1: architecture v0.4 -----------------------------------------------------------------------------
def box(ok):   # green = met / implemented, orange = evaluated, target not met, grey = pending
    if ok is None:
        return 'fillcolor="#F3F3F3", color="#888888"'
    return 'fillcolor="#D9EAD3", color="#1E7B34"' if ok else 'fillcolor="#FCE5CD", color="#B45F06"'


o3 = o4 = None
tri_lab, fix_lab = "LLM triage prompt v3\\n(result pending)", "CWE explanation + fix\\n(result pending)"
if A3:
    t7 = A3["runs"]["holdout2_v3_7b"]["triage"]["flow"]
    t14 = A3["runs"].get("holdout2_v3_14b", {}).get("triage", {}).get("flow")
    o3 = t7["keep_unsure"]["o3_met"] or bool(t14 and t14["keep_unsure"]["o3_met"])
    tri_lab = (f"LLM triage (prompts v1–v3)\\nholdout2 FP {t7['fp_records']} → {t7['keep_unsure']['fp_kept']} (7B)"
               + (f", {t14['keep_unsure']['fp_kept']} (14B)" if t14 else ""))
    p = A3["patches_by_run"]["holdout2_v3_7b"]; nn = max(1, len(p["rows"]))
    k3 = sum(bool(r.get("passes_1_to_3")) for r in p["rows"])
    o4 = k3 / nn >= 0.8 or any(sum(bool(r.get("passes_1_to_3")) for r in q["rows"]) / max(1, len(q["rows"])) >= 0.8
                               for q in A3["patches_by_run"].values())
    fix_lab = f"CWE explanation + fix\\npatches (7B): {k3} of {nn} pass (1)–(3)"
dot = f'''digraph G {{
  graph [rankdir=TB, fontname="Liberation Sans", fontsize=13, nodesep=0.35, ranksep=0.42, dpi=200, pad=0.2];
  node  [shape=box, style="rounded,filled", fontname="Liberation Sans", fontsize=12, penwidth=1.6, margin="0.14,0.06"];
  edge  [color="#555555", arrowsize=0.7, penwidth=1.1];
  node [fillcolor="#D9EAD3", color="#1E7B34"];
  leg [shape=plaintext, style="", label=<<TABLE BORDER="1" COLOR="#BBBBAA" CELLBORDER="1" CELLSPACING="6" CELLPADDING="5" STYLE="ROUNDED">
    <TR><TD BORDER="0" ALIGN="LEFT"><FONT POINT-SIZE="10">Legend</FONT></TD>
    <TD BGCOLOR="#D9EAD3" COLOR="#1E7B34" STYLE="ROUNDED"><FONT POINT-SIZE="10">Implemented / target met</FONT></TD>
    <TD BGCOLOR="#FCE5CD" COLOR="#B45F06" STYLE="ROUNDED"><FONT POINT-SIZE="10">Evaluated, target not met</FONT></TD>
    <TD BGCOLOR="#F3F3F3" COLOR="#888888" STYLE="ROUNDED"><FONT POINT-SIZE="10">Planned (dashed)</FONT></TD></TR></TABLE>>];
  src [label="Source code: repository, pull request,\\nor labelled split"];
  run [label="[C4] scan CLI  vulnreview.scan  |  evidence runner  vulnreview.run\\n(v0.4.0; raw outputs, logs, SHA256SUMS)"];
  src -> run;
  {{rank=same; leg; src}}
  subgraph cluster_det {{ label="1  Detection layer"; labeljust=l; color="#999999"; style=rounded;
    cq [label="CodeQL 2.27.4\\npython-security-extended"];
    sg [label="Semgrep 1.182.1\\ncurated 261 security rules"];
    bd [label="Bandit 1.9.4\\n(AST rules)"];
  }}
  run -> cq; run -> sg; run -> bd;
  subgraph cluster_norm {{ label="2  Normalisation layer"; labeljust=l; color="#999999"; style=rounded;
    corr [label="CWE correction table\\n9 rule corrections, original CWE kept"];
    merge [label="Finding schema + CWE-aware merge\\n(file, line, related CWE)"];
    ev [label="Evaluation harness\\nsink + flow level; dev / holdout /\\n[C4] holdout2 / SecurityEval / real-world CVEs"];
    sarif [label="SARIF 2.1.0 export\\n(validated, repository-relative paths)"];
  }}
  cq -> corr; sg -> corr; bd -> corr; corr -> merge; merge -> ev; merge -> sarif;
  subgraph cluster_ai {{ label="3  AI review layer"; labeljust=l; color="#999999"; style=rounded;
    llm [label="Local model (Ollama)\\nqwen2.5-coder 7B / 14B: RTX 4060\\n[C4] or CI runner CPU", shape=cylinder];
    priv [label="Privacy guard\\n±8 lines, secret redaction,\\nlocal endpoint, dry-run"];
    tri [label="{tri_lab}", {box(o3)}];
    fix [label="{fix_lab}\\n[C4] + behaviour checks", {box(o4)}];
  }}
  merge -> priv -> tri; tri -> llm [dir=both, style=dotted]; tri -> fix;
  subgraph cluster_out {{ label="4  Output layer"; labeljust=l; color="#999999"; style=rounded;
    cli [label="CLI / JSON + SARIF report\\n+ JSONL LLM logs"];
    gha [label="[C4] GitHub Actions: tests, scan,\\nSARIF to code scanning, live LLM job"];
    web [label="Web dashboard", fillcolor="#F3F3F3", color="#888888", style="rounded,dashed,filled"];
  }}
  sarif -> cli; sarif -> gha; fix -> cli; fix -> gha; fix -> web [style=dashed];
}}'''
(FIG / "arch_v04.dot").write_text(dot)
subprocess.run(["dot", "-Tpng", str(FIG / "arch_v04.dot"), "-o", str(FIG / "fig1_architecture_v04.png")], check=True)

# ---- Fig 2: CI job log excerpt ------------------------------------------------------------------------------
ci_log = os.environ.get("CI_LOG")
if ci_log and Path(ci_log).exists():
    keep = []
    for raw in Path(ci_log).read_text(encoding="utf-8", errors="replace").splitlines():
        parts = raw.split("\t")
        if len(parts) < 3:
            continue
        line = re.sub(r"\x1b\[[0-9;]*m", "", parts[2])
        line = re.sub(r"^\S+Z ", "", line)
        if line.startswith("lscpu"):
            continue
        if re.search(r"ollama version|CPU\(s\)|Model name|LIVE triage|Ollama 0|\[ci-live \d+/\d+\]|valid answers|success$", line):
            keep.append(line if len(line) <= 104 else line[:101] + "...")
    keep = keep[:22]
    fig, ax = plt.subplots(figsize=(7.4, 0.24 * len(keep) + 0.7), dpi=220)
    ax.axis("off"); fig.patch.set_facecolor("#1e1e1e")
    ax.text(0.01, 0.99, f"GitHub Actions · vulnreview · job llm-live (excerpt; omitted lines not shown)", color="#9cdcfe",
            fontsize=8, va="top", family="DejaVu Sans Mono", transform=ax.transAxes)
    for i, line in enumerate(keep):
        ax.text(0.01, 0.93 - i * (0.9 / max(1, len(keep))), line, color="#d4d4d4", fontsize=6.6, va="top",
                family="DejaVu Sans Mono", transform=ax.transAxes)
    fig.savefig(FIG / "fig2_ci_live.png", facecolor=fig.get_facecolor()); plt.close(fig)
elif not (FIG / "fig2_ci_live.png").exists():
    pending("fig2_ci_live.png", "Live LLM triage in GitHub Actions (job log excerpt)")
print("figures in", FIG, "| v3:", "yes" if A3 else "pending")
