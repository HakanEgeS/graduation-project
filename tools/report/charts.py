import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "Liberation Sans", "font.size": 10, "axes.edgecolor": "#BBBBBB",
                     "axes.labelcolor": "#191919", "xtick.color": "#666666", "ytick.color": "#191919"})
BLUE, ORANGE, GRAY, INK, INK2 = "#257de0", "#f47230", "#9a9a9a", "#191919", "#666666"

# ---- Fig 4: record precision, sink vs flow level, holdout --------------------------------
eng = ["Bandit", "Semgrep (curated)", "CodeQL", "Union of three"]
sink = [0.667, 0.556, 0.857, 0.571]; flow = [0.778, 0.944, 0.929, 0.857]
recs = ["9 records", "18 records", "14 records", "28 records"]
fig, ax = plt.subplots(figsize=(7.2, 2.9), dpi=220)
for i, (s, f) in enumerate(zip(sink, flow)):
    y = len(eng) - 1 - i
    ax.plot([s, f], [y, y], color="#cfcfcf", lw=2, zorder=1, solid_capstyle="round")
    ax.scatter([s], [y], s=70, color=GRAY, zorder=2, edgecolor="white", linewidth=2)
    ax.scatter([f], [y], s=70, color=BLUE, zorder=3, edgecolor="white", linewidth=2)
    ax.text(s - 0.015, y, f"{s:.3f}", ha="right", va="center", color=INK2, fontsize=9)
    ax.text(f + 0.015, y, f"{f:.3f}", ha="left", va="center", color=INK, fontsize=9, fontweight="bold")
ax.set_yticks(range(len(eng))); ax.set_yticklabels(list(reversed(eng)))
ax.set_xlim(0.45, 1.02); ax.set_xlabel("Record precision on the held-out set (share of merged records on a labelled line)")
for sp in ("top", "right", "left"): ax.spines[sp].set_visible(False)
ax.tick_params(axis="y", length=0); ax.grid(axis="x", color="#eeeeee", lw=0.8); ax.set_axisbelow(True)
ax.scatter([], [], color=GRAY, s=50, label="Sink line only (Report #2 rule)")
ax.scatter([], [], color=BLUE, s=50, label="Any line of the labelled flow (cycle 3)")
ax.legend(loc="lower center", bbox_to_anchor=(0.45, 1.0), ncol=2, frameon=False, fontsize=9)
fig.tight_layout(); fig.savefig("fig4_precision_sink_flow.png"); plt.close(fig)

# ---- Fig 5: false-positive records left after triage, holdout flow level ------------------
rows = [("SAST union, no triage", 4, GRAY, "baseline"),
        ("Non-LLM filter: drop Bandit import warnings\n(exploratory, found after looking at results)", 2, GRAY, ""),
        ("LLM prompt v1 (frozen in cycle 2)", 4, BLUE, ""),
        ("LLM prompt v2, pre-registered reading", 4, BLUE, ""),
        ("LLM prompt v2, lenient reading\n(exploratory, not pre-registered)", 2, ORANGE, "")]
fig, ax = plt.subplots(figsize=(7.2, 3.2), dpi=220)
for i, (lab, v, c, _) in enumerate(rows):
    y = len(rows) - 1 - i
    ax.barh(y, v, height=0.52, color=c, zorder=2)
    ax.text(v + 0.06, y, f"{v} of 4", va="center", color=INK, fontsize=9)
ax.axvline(2, color=INK, lw=1, ls=(0, (3, 3)), zorder=3)
ax.text(2, len(rows) - 0.35, "O3 target: at most 2 of 4 left (≥ 50 % fewer)", ha="left", va="bottom",
        fontsize=8.5, color=INK, transform=ax.transData)
ax.set_yticks(range(len(rows))); ax.set_yticklabels([r[0] for r in reversed(rows)], fontsize=8.8)
ax.set_xlim(0, 4.9); ax.set_xticks([0, 1, 2, 3, 4])
ax.set_xlabel("False-positive records left on the held-out set (flow level)")
for sp in ("top", "right", "left"): ax.spines[sp].set_visible(False)
ax.tick_params(axis="y", length=0); ax.grid(axis="x", color="#eeeeee", lw=0.8); ax.set_axisbelow(True)
fig.tight_layout(); fig.savefig("fig5_triage_fp.png"); plt.close(fig)
print("ok")
