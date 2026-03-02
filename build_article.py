#!/usr/bin/env python3
"""Build article PDF with embedded charts from experiment results."""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.ticker as mticker
import numpy as np
from matplotlib.lines import Line2D

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
CHARTS_DIR = Path("article_charts")
CHARTS_DIR.mkdir(exist_ok=True)

NAV_DIR = Path("results/2026-02-27T171351_inventree_bare-concept-index/runs")
CODE_DIR = Path("results/2026-02-27T191044_inventree_bare-concept-index/code_runs")
LEGACY_DIR = Path("results/_legacy_2026-02-27/runs")

# ---------------------------------------------------------------------------
# Professional color palette (muted, accessible)
# ---------------------------------------------------------------------------
C_BARE    = "#6B7280"  # slate gray
C_CI      = "#2563EB"  # bright blue
C_TD      = "#059669"  # emerald
C_BU      = "#7C3AED"  # purple
C_FAIL    = "#DC2626"  # red for failures/warnings
C_ACCENT  = "#F59E0B"  # amber accent

L_BARE = "Bare (no index)"
L_CI   = "Concept Index v2"
L_TD   = "Top-Down (JSON only)"
L_BU   = "Bottom-Up (JSON only)"

# Global style
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Helvetica Neue", "Helvetica", "Arial", "sans-serif"],
    "font.size": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.labelsize": 10,
    "axes.titlesize": 12,
    "axes.titleweight": "bold",
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "axes.edgecolor": "#D1D5DB",
    "axes.grid": True,
    "grid.alpha": 0.3,
    "grid.linewidth": 0.5,
    "grid.color": "#9CA3AF",
    "savefig.dpi": 220,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.2,
    "xtick.color": "#4B5563",
    "ytick.color": "#4B5563",
    "text.color": "#1F2937",
})

# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------
def load_nav():
    data = []
    for f in sorted(NAV_DIR.glob("*.json")):
        d = json.loads(f.read_text())
        m = d["metadata"]
        c = d["cost"]
        data.append({
            "question_id": m["question_id"],
            "condition": m["condition"],
            "tool_calls": len(d["transcript"]["tool_events"]),
            "wall_clock_secs": c["wall_clock_secs"],
            "total_cost_usd": c["total_cost_usd"],
        })
    return data

def load_legacy():
    data = []
    for f in sorted(LEGACY_DIR.glob("*.json")):
        d = json.loads(f.read_text())
        m = d["metadata"]
        c = d["cost"]
        data.append({
            "question_id": m["question_id"],
            "condition": m["condition"],
            "rep": m["rep"],
            "tool_calls": len(d["transcript"]["tool_events"]),
            "wall_clock_secs": c["wall_clock_secs"],
            "total_cost_usd": c["total_cost_usd"],
        })
    return data

def load_code():
    data = []
    for f in sorted(CODE_DIR.glob("*.json")):
        d = json.loads(f.read_text())
        m = d["metadata"]
        c = d["cost"]
        data.append({
            "task_id": m["task_id"],
            "task_type": m["task_type"],
            "condition": m["condition"],
            "tool_calls": len(d["transcript"]["tool_events"]),
            "wall_clock_secs": c["wall_clock_secs"],
            "total_cost_usd": c["total_cost_usd"],
            "judge_score": d["llm_judge"]["score"],
            "correctness": d["llm_judge"]["breakdown"]["correctness"],
            "completeness": d["llm_judge"]["breakdown"]["completeness"],
            "code_quality": d["llm_judge"]["breakdown"]["code_quality"],
            "files_changed": len(d["files_changed"]),
        })
    return data

nav_data = load_nav()
code_data = load_code()
legacy_data = load_legacy()

# ---------------------------------------------------------------------------
# Labels
# ---------------------------------------------------------------------------
TASK_SHORT = {
    "ct1_part_negative_stock": "CT1\nNeg. Stock",
    "ct2_stock_purchase_price": "CT2\nNeg. Price",
    "ct3_part_api_filter": "CT3\nAPI Filter",
    "ct4_stock_days_since": "CT4\nDays Since",
    "ct5_low_stock_notification": "CT5\nNotifications",
    "ct6_part_active_builds": "CT6\nActive Builds",
}

Q_SHORT = {
    "q1_part_model": "Q1\nPart Model",
    "q2_part_api": "Q2\nPart API",
    "q3_stock_tracking": "Q3\nStock",
    "q4_permissions": "Q4\nPermissions",
    "q5_notifications": "Q5\nNotifications",
    "q6_report_labels": "Q6\nReports",
    "q7_frontend_part": "Q7\nFrontend",
    "q8_plugin_system": "Q8\nPlugins",
}

questions = list(Q_SHORT.keys())
tasks = list(TASK_SHORT.keys())

def add_significance_bracket(ax, x1, x2, y, text, color="#6B7280"):
    """Add a bracket with significance annotation between two bars."""
    h = (ax.get_ylim()[1] - ax.get_ylim()[0]) * 0.02
    ax.plot([x1, x1, x2, x2], [y, y+h, y+h, y], lw=0.8, color=color)
    ax.text((x1+x2)/2, y+h+0.3, text, ha="center", va="bottom", fontsize=7.5, color=color)

def paired_bar(ax, labels, bare_vals, ci_vals, ylabel, title, bare_color=C_BARE, ci_color=C_CI,
               bare_label=L_BARE, ci_label=L_CI, show_delta=True, fmt=".0f"):
    """Professional paired bar chart with delta annotations."""
    x = np.arange(len(labels))
    w = 0.35
    bars1 = ax.bar(x - w/2, bare_vals, w, label=bare_label, color=bare_color,
                   edgecolor="white", linewidth=0.5, zorder=3)
    bars2 = ax.bar(x + w/2, ci_vals, w, label=ci_label, color=ci_color,
                   edgecolor="white", linewidth=0.5, zorder=3)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8, linespacing=1.15)
    ax.set_ylabel(ylabel)
    ax.set_title(title, pad=12)
    ax.legend(fontsize=8, framealpha=0.9, edgecolor="#E5E7EB")

    if show_delta:
        for b1, b2 in zip(bars1, bars2):
            bv = b1.get_height()
            cv = b2.get_height()
            if bv > 0:
                pct = (cv - bv) / bv * 100
                sign = "+" if pct > 0 else ""
                color = C_FAIL if pct > 10 else (C_TD if pct < -10 else "#9CA3AF")
                higher = max(bv, cv)
                ax.annotate(
                    f"{sign}{pct:.0f}%",
                    xy=(b2.get_x() + b2.get_width()/2, higher),
                    xytext=(0, 4), textcoords="offset points",
                    ha="center", va="bottom", fontsize=7, color=color, fontweight="bold",
                )
    return bars1, bars2

# ===========================================================================
# FIGURE 1: Development Timeline / Strategy Comparison
# ===========================================================================
fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), gridspec_kw={"wspace": 0.35})

# 1a: Four strategies — aggregate mean tool calls
ax = axes[0]
cond_order = ["bare", "top_down", "bottom_up", "concept_index"]
cond_colors = [C_BARE, C_TD, C_BU, C_FAIL]  # CI v1 failed = red
cond_labels_disp = ["Bare", "Top-Down\n(JSON only)", "Bottom-Up\n(JSON only)", "Concept Idx\nv1 (failed)"]

means = []
stds = []
for cond in cond_order:
    runs = [r for r in legacy_data if r["condition"] == cond]
    vals = [r["tool_calls"] for r in runs]
    means.append(np.mean(vals))
    stds.append(np.std(vals) if len(vals) > 1 else 0)

bars = ax.bar(cond_labels_disp, means, yerr=stds, capsize=4, color=cond_colors,
              edgecolor="white", width=0.6, zorder=3, error_kw={"linewidth": 0.8, "color": "#6B7280"})

for bar, v in zip(bars, means):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + max(stds) + 0.5,
            f"{v:.1f}", ha="center", va="bottom", fontsize=9, fontweight="bold", color="#374151")

# Significance bracket: bare vs top_down
add_significance_bracket(ax, 0, 1, max(means[0], means[1]) + max(stds) + 2, "p=0.007***")

ax.set_ylabel("Mean Tool Calls (8 questions, 2 reps)")
ax.set_title("Fig 1a: Experiment 1 — Four Strategies", pad=12)
ax.set_ylim(0, max(means) + max(stds) + 8)

# 1b: Build cost comparison
ax = axes[1]
strategies = ["Top-Down", "Bottom-Up", "Concept Idx v1"]
costs = [1.11, 4.37, 2.23]
times_min = [350/60, 1285.6/60, 434.4/60]
concepts = [19, 18, 0]
colors_b = [C_TD, C_BU, C_FAIL]

x_b = np.arange(len(strategies))
w_b = 0.35
bars_cost = ax.bar(x_b - w_b/2, costs, w_b, label="Cost (USD)", color=colors_b,
                   edgecolor="white", linewidth=0.5, zorder=3)
ax2 = ax.twinx()
bars_time = ax2.bar(x_b + w_b/2, times_min, w_b, label="Time (min)", color=colors_b,
                    edgecolor="white", linewidth=0.5, alpha=0.4, zorder=3)

for bar, v in zip(bars_cost, costs):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.08,
            f"${v:.2f}", ha="center", va="bottom", fontsize=8, color="#374151", fontweight="bold")
for bar, v, c in zip(bars_time, times_min, concepts):
    ax2.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.3,
             f"{v:.0f}m\n{c}c" if c > 0 else f"{v:.0f}m\n0c!",
             ha="center", va="bottom", fontsize=7, color="#6B7280")

ax.set_xticks(x_b)
ax.set_xticklabels(strategies, fontsize=9)
ax.set_ylabel("Build Cost (USD)")
ax2.set_ylabel("Build Time (minutes)", color="#9CA3AF")
ax2.tick_params(axis="y", labelcolor="#9CA3AF")
ax2.spines["right"].set_visible(True)
ax2.spines["right"].set_color("#D1D5DB")
ax.set_title("Fig 1b: Index Build Cost", pad=12)

# Combined legend
h1, l1 = ax.get_legend_handles_labels()
h2, l2 = ax2.get_legend_handles_labels()
ax.legend(h1+h2, l1+l2, fontsize=7.5, loc="upper left", framealpha=0.9)

fig.savefig(CHARTS_DIR / "fig1_strategy_comparison.png")
plt.close()

# ===========================================================================
# FIGURE 2: Experiment 1 — Per-question breakdown (4 conditions)
# ===========================================================================
fig, ax = plt.subplots(figsize=(12, 5))
conditions = ["bare", "top_down", "bottom_up", "concept_index"]
cond_colors_all = [C_BARE, C_TD, C_BU, C_FAIL]
cond_labels_all = [L_BARE, L_TD, L_BU, "Concept Idx v1 (failed)"]

x = np.arange(len(questions))
n_cond = len(conditions)
w = 0.8 / n_cond

for i, (cond, color, label) in enumerate(zip(conditions, cond_colors_all, cond_labels_all)):
    vals = []
    for q in questions:
        runs = [r for r in legacy_data if r["question_id"] == q and r["condition"] == cond]
        vals.append(np.mean([r["tool_calls"] for r in runs]) if runs else 0)
    ax.bar(x + (i - n_cond/2 + 0.5) * w, vals, w, label=label, color=color,
           edgecolor="white", linewidth=0.5, zorder=3)

ax.set_xticks(x)
ax.set_xticklabels([Q_SHORT[q] for q in questions], fontsize=8, linespacing=1.15)
ax.set_ylabel("Tool Calls (mean of 2 reps)")
ax.set_title("Fig 2: Experiment 1 — Navigation Effort by Question (4 Strategies)", pad=12)
ax.legend(fontsize=8, ncol=2, loc="upper right", framealpha=0.9, edgecolor="#E5E7EB")

# Annotate hardest questions
for q_idx, q in enumerate(questions):
    if q in ["q4_permissions", "q6_report_labels"]:
        bare_val = np.mean([r["tool_calls"] for r in legacy_data if r["question_id"] == q and r["condition"] == "bare"])
        td_val = np.mean([r["tool_calls"] for r in legacy_data if r["question_id"] == q and r["condition"] == "top_down"])
        if bare_val > 0:
            pct = (td_val - bare_val) / bare_val * 100
            ax.annotate(f"{pct:.0f}%", xy=(q_idx + 0.5*w, max(bare_val, td_val) + 1),
                       fontsize=7, ha="center", color=C_TD, fontweight="bold")

fig.savefig(CHARTS_DIR / "fig2_exp1_per_question.png")
plt.close()

# ===========================================================================
# FIGURE 3: Experiment 2 — Navigation with v2 (bare vs concept-index)
# ===========================================================================
fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), gridspec_kw={"wspace": 0.3})

# 3a: Per-question tool calls
ax = axes[0]
q_labels = [Q_SHORT[q] for q in questions]
bare_tools = [next(r["tool_calls"] for r in nav_data if r["question_id"] == q and r["condition"] == "bare") for q in questions]
ci_tools = [next(r["tool_calls"] for r in nav_data if r["question_id"] == q and r["condition"] == "concept_index") for q in questions]

paired_bar(ax, q_labels, bare_tools, ci_tools, "Tool Calls", "Fig 3a: Navigation Tool Calls — Bare vs Concept Index v2")

# Mean lines
ax.axhline(np.mean(bare_tools), color=C_BARE, linestyle="--", alpha=0.5, linewidth=1, zorder=2)
ax.axhline(np.mean(ci_tools), color=C_CI, linestyle="--", alpha=0.5, linewidth=1, zorder=2)
ax.text(len(questions)-0.5, np.mean(bare_tools)+0.5, f"mean={np.mean(bare_tools):.1f}",
        fontsize=7, color=C_BARE, ha="right")
ax.text(len(questions)-0.5, np.mean(ci_tools)+0.5, f"mean={np.mean(ci_tools):.1f}",
        fontsize=7, color=C_CI, ha="right")

# 3b: Improvement waterfall
ax = axes[1]
improvements = [(bare_tools[i] - ci_tools[i]) / bare_tools[i] * 100 if bare_tools[i] > 0 else 0
                for i in range(len(questions))]
colors_wf = [C_CI if imp > 0 else C_FAIL for imp in improvements]
bars_wf = ax.barh(q_labels, improvements, color=colors_wf, edgecolor="white", linewidth=0.5, height=0.6, zorder=3)
for bar, imp in zip(bars_wf, improvements):
    x_pos = bar.get_width() + 1 if imp > 0 else bar.get_width() - 1
    ax.text(x_pos, bar.get_y() + bar.get_height()/2, f"{imp:.0f}%",
            va="center", ha="left" if imp > 0 else "right", fontsize=8, fontweight="bold",
            color="#374151")
ax.axvline(0, color="#D1D5DB", linewidth=0.8)
ax.set_xlabel("Reduction in Tool Calls (%)")
ax.set_title("Fig 3b: Per-Question Improvement", pad=12)
ax.invert_yaxis()

fig.savefig(CHARTS_DIR / "fig3_exp2_navigation.png")
plt.close()

# ===========================================================================
# FIGURE 4: Experiment 3 — Code task tool calls
# ===========================================================================
fig, ax = plt.subplots(figsize=(11, 5))
t_labels = [TASK_SHORT[t] for t in tasks]
bare_ct = [next(r["tool_calls"] for r in code_data if r["task_id"] == t and r["condition"] == "bare") for t in tasks]
ci_ct = [next(r["tool_calls"] for r in code_data if r["task_id"] == t and r["condition"] == "concept_index") for t in tasks]

paired_bar(ax, t_labels, bare_ct, ci_ct, "Tool Calls", "Fig 4: Code Task Tool Calls — Exploration Effort")

# Overall summary annotation
mean_bare = np.mean(bare_ct)
mean_ci = np.mean(ci_ct)
pct_change = (mean_ci - mean_bare) / mean_bare * 100
ax.text(0.98, 0.95, f"Mean: {mean_bare:.0f} to {mean_ci:.0f} ({pct_change:+.0f}%)\np = 0.008, d = 1.94",
        transform=ax.transAxes, ha="right", va="top", fontsize=9, color=C_CI, fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#EFF6FF", edgecolor=C_CI, alpha=0.9))

# Task type annotations
ax.axvline(1.5, color="#E5E7EB", linestyle=":", linewidth=0.8, zorder=1)
ax.text(0.5, ax.get_ylim()[1]*0.95, "Bug Fixes", ha="center", fontsize=8, color="#9CA3AF", style="italic")
ax.text(3.5, ax.get_ylim()[1]*0.95, "Features", ha="center", fontsize=8, color="#9CA3AF", style="italic")

fig.savefig(CHARTS_DIR / "fig4_code_tool_calls.png")
plt.close()

# ===========================================================================
# FIGURE 5: Code task time + cost
# ===========================================================================
fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), gridspec_kw={"wspace": 0.3})

# 5a: Wall clock
ax = axes[0]
bare_time = [next(r["wall_clock_secs"] for r in code_data if r["task_id"] == t and r["condition"] == "bare") for t in tasks]
ci_time = [next(r["wall_clock_secs"] for r in code_data if r["task_id"] == t and r["condition"] == "concept_index") for t in tasks]
paired_bar(ax, t_labels, bare_time, ci_time, "Seconds", "Fig 5a: Wall Clock Time")

# 5b: Cost
ax = axes[1]
bare_cost = [next(r["total_cost_usd"] for r in code_data if r["task_id"] == t and r["condition"] == "bare") for t in tasks]
ci_cost = [next(r["total_cost_usd"] for r in code_data if r["task_id"] == t and r["condition"] == "concept_index") for t in tasks]
paired_bar(ax, t_labels, bare_cost, ci_cost, "Cost (USD)", "Fig 5b: Per-Task API Cost")
ax.yaxis.set_major_formatter(mticker.FormatStrFormatter('$%.2f'))

fig.savefig(CHARTS_DIR / "fig5_code_time_cost.png")
plt.close()

# ===========================================================================
# FIGURE 6: LLM Judge Scores
# ===========================================================================
fig, ax = plt.subplots(figsize=(11, 5))
bare_judge = [next(r["judge_score"] for r in code_data if r["task_id"] == t and r["condition"] == "bare") for t in tasks]
ci_judge = [next(r["judge_score"] for r in code_data if r["task_id"] == t and r["condition"] == "concept_index") for t in tasks]

paired_bar(ax, t_labels, bare_judge, ci_judge, "Judge Score (0–1)",
           "Fig 6: LLM Judge Scores — Code Quality", show_delta=False)
ax.set_ylim(0, 1.1)
ax.axhline(0.5, color="#E5E7EB", linestyle=":", linewidth=0.8, zorder=1)

# p-value annotation
ax.text(0.98, 0.95, "p = 0.698 (n.s.)\nNo significant quality difference",
        transform=ax.transAxes, ha="right", va="top", fontsize=9, color="#9CA3AF",
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#F9FAFB", edgecolor="#E5E7EB", alpha=0.9))

# Footnote
ax.text(0.5, -0.18, "Each solution scored independently by Claude (no reference implementation). "
        "Differences within ~0.2 are within evaluator noise.",
        transform=ax.transAxes, ha="center", fontsize=7.5, color="#9CA3AF", style="italic")

fig.savefig(CHARTS_DIR / "fig6_judge_scores.png")
plt.close()

# ===========================================================================
# FIGURE 7: Judge breakdown (correctness / completeness / quality)
# ===========================================================================
fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=True, gridspec_kw={"wspace": 0.08})

dim_colors = {"Correctness": "#059669", "Completeness": "#2563EB", "Code Quality": "#7C3AED"}

for idx, (cond, cond_label) in enumerate([("bare", L_BARE), ("concept_index", L_CI)]):
    ax = axes[idx]
    cond_data = [r for r in code_data if r["condition"] == cond]
    cond_data.sort(key=lambda r: tasks.index(r["task_id"]))

    t_labs = [TASK_SHORT[r["task_id"]] for r in cond_data]
    correctness = [r["correctness"] for r in cond_data]
    completeness = [r["completeness"] for r in cond_data]
    quality = [r["code_quality"] for r in cond_data]

    x = np.arange(len(t_labs))
    w = 0.25
    ax.bar(x - w, correctness, w, label="Correctness", color=dim_colors["Correctness"],
           edgecolor="white", linewidth=0.5, zorder=3)
    ax.bar(x, completeness, w, label="Completeness", color=dim_colors["Completeness"],
           edgecolor="white", linewidth=0.5, zorder=3)
    ax.bar(x + w, quality, w, label="Code Quality", color=dim_colors["Code Quality"],
           edgecolor="white", linewidth=0.5, zorder=3)

    ax.set_xticks(x)
    ax.set_xticklabels(t_labs, fontsize=7.5, linespacing=1.15)
    ax.set_ylim(0, 1.1)
    ax.set_title(cond_label, pad=10)
    if idx == 0:
        ax.set_ylabel("Score (0–1)")
    ax.legend(fontsize=7, loc="upper right", framealpha=0.9, edgecolor="#E5E7EB")
    ax.axhline(0.5, color="#E5E7EB", linestyle=":", linewidth=0.8, zorder=1)

fig.suptitle("Fig 7: Judge Score Breakdown by Dimension", fontsize=13, fontweight="bold", y=1.02)
fig.savefig(CHARTS_DIR / "fig7_judge_breakdown.png")
plt.close()

# ===========================================================================
# FIGURE 8: Efficiency–Quality Scatter
# ===========================================================================
fig, ax = plt.subplots(figsize=(8, 5.5))

for r in code_data:
    color = C_BARE if r["condition"] == "bare" else C_CI
    marker = "o" if r["condition"] == "bare" else "D"
    size = 90
    ax.scatter(r["tool_calls"], r["judge_score"], c=color, marker=marker, s=size,
               alpha=0.85, edgecolors="white", linewidth=0.8, zorder=3)

    # Label
    tid = r["task_id"].split("_")[0].upper()
    offset_x = 6
    offset_y = 0.02
    ax.annotate(tid, (r["tool_calls"], r["judge_score"]),
                xytext=(offset_x, offset_y*100), textcoords="offset points",
                fontsize=7.5, color="#6B7280", fontweight="bold")

legend_elements = [
    Line2D([0], [0], marker='o', color='w', markerfacecolor=C_BARE, markersize=9, label=L_BARE),
    Line2D([0], [0], marker='D', color='w', markerfacecolor=C_CI, markersize=8, label=L_CI),
]
ax.legend(handles=legend_elements, fontsize=9, framealpha=0.9, edgecolor="#E5E7EB", loc="lower right")
ax.set_xlabel("Tool Calls (exploration effort)")
ax.set_ylabel("LLM Judge Score (code quality)")
ax.set_title("Fig 8: Efficiency vs Quality — Each Point Is One Task Run", pad=12)
ax.set_ylim(-0.08, 1.12)

# Quadrant annotations
ax.axhline(0.5, color="#E5E7EB", linestyle=":", linewidth=0.8, zorder=1)
ax.axvline(40, color="#E5E7EB", linestyle=":", linewidth=0.8, zorder=1)
ax.text(20, 1.05, "Efficient + Good", ha="center", fontsize=8, color=C_TD, style="italic")
ax.text(60, 1.05, "Expensive + Good", ha="center", fontsize=8, color="#9CA3AF", style="italic")
ax.text(20, 0.05, "Efficient + Poor", ha="center", fontsize=8, color="#9CA3AF", style="italic")
ax.text(60, 0.05, "Expensive + Poor", ha="center", fontsize=8, color=C_FAIL, style="italic")

fig.savefig(CHARTS_DIR / "fig8_efficiency_scatter.png")
plt.close()

# ===========================================================================
# FIGURE 9: Development Journey — Iteration Improvement
# ===========================================================================
fig, ax = plt.subplots(figsize=(10, 4.5))

# Three phases: Exp 1 (top-down JSON only), Exp 2 (v2 with tags), Exp 3 (code tasks)
phases = ["Exp 1: Top-Down\n(JSON only)", "Exp 2: Concept Index v2\n(JSON + tags)", "Exp 3: Code Tasks\n(JSON + tags)"]
bare_means = [17.2, 17.8, 55.8]
idx_means = [7.5, 5.0, 28.7]
improvements = [(b-i)/b*100 for b, i in zip(bare_means, idx_means)]

x = np.arange(len(phases))
w = 0.3
bars1 = ax.bar(x - w/2, bare_means, w, label=L_BARE, color=C_BARE, edgecolor="white", linewidth=0.5, zorder=3)
bars2 = ax.bar(x + w/2, idx_means, w, label="Indexed Agent", color=C_CI, edgecolor="white", linewidth=0.5, zorder=3)

# Delta annotations
for i, (b, idx_m, imp) in enumerate(zip(bare_means, idx_means, improvements)):
    ax.annotate(f"−{imp:.0f}%", xy=(x[i] + w/2, max(b, idx_m) + 1),
                ha="center", va="bottom", fontsize=10, color=C_CI, fontweight="bold")

# Connect the progression
ax.annotate("", xy=(1.3, 6), xytext=(0.7, 8),
            arrowprops=dict(arrowstyle="->", color=C_ACCENT, lw=1.5))
ax.text(1.0, 9, "Added\nfile tags", ha="center", fontsize=7.5, color=C_ACCENT, fontweight="bold")

ax.set_xticks(x)
ax.set_xticklabels(phases, fontsize=9)
ax.set_ylabel("Mean Tool Calls")
ax.set_title("Fig 9: Development Journey — Each Iteration Improved Navigation", pad=12)
ax.legend(fontsize=9, framealpha=0.9, edgecolor="#E5E7EB", loc="upper right")

fig.savefig(CHARTS_DIR / "fig9_development_journey.png")
plt.close()

# ===========================================================================
# FIGURE 10: Cross-cutting task deep dive (CT5 + CT6)
# ===========================================================================
fig, axes = plt.subplots(1, 2, figsize=(10, 4.5), gridspec_kw={"wspace": 0.35})

# 10a: CT5 comparison
ax = axes[0]
ct5_data = {
    "bare": {"tools": 71, "time": 388, "cost": 1.26, "judge": 0.21},
    "ci": {"tools": 25, "time": 173, "cost": 0.74, "judge": 0.00},
}
metrics = ["Tool Calls", "Time (s)", "Cost ($)", "Judge Score"]
bare_vals = [71, 388, 1.26, 0.21]
ci_vals = [25, 173, 0.74, 0.00]

# Normalize for grouped bar
x_ct = np.arange(4)
bars_b = ax.bar(x_ct - 0.2, [71/71, 388/388, 1.26/1.26, 0.21/1.0],
                0.35, label=L_BARE, color=C_BARE, edgecolor="white", zorder=3)
bars_c = ax.bar(x_ct + 0.2, [25/71, 173/388, 0.74/1.26, 0.00/1.0],
                0.35, label=L_CI, color=C_CI, edgecolor="white", zorder=3)

# Actual value labels
for i, (bv, cv) in enumerate(zip(bare_vals, ci_vals)):
    fmt_b = f"${bv:.2f}" if i == 2 else f"{bv:.2f}" if i == 3 else f"{bv:.0f}"
    fmt_c = f"${cv:.2f}" if i == 2 else f"{cv:.2f}" if i == 3 else f"{cv:.0f}"
    ax.text(x_ct[i] - 0.2, bars_b[i].get_height() + 0.03, fmt_b,
            ha="center", va="bottom", fontsize=7.5, fontweight="bold", color=C_BARE)
    ax.text(x_ct[i] + 0.2, max(bars_c[i].get_height(), 0.02) + 0.03, fmt_c,
            ha="center", va="bottom", fontsize=7.5, fontweight="bold", color=C_CI)

ax.set_xticks(x_ct)
ax.set_xticklabels(metrics, fontsize=8)
ax.set_ylim(0, 1.25)
ax.set_ylabel("Normalized (1.0 = bare)")
ax.set_title("CT5: Low-Stock Notifications\n(cross-cutting, 5 files)", fontsize=11, fontweight="bold")
ax.legend(fontsize=7.5, framealpha=0.9)
ax.text(0.5, -0.15, "Both failed. CI found files faster but produced 0 changes.",
        transform=ax.transAxes, ha="center", fontsize=7.5, color=C_FAIL, style="italic")

# 10b: CT6 comparison
ax = axes[1]
ct6_bare = [54, 174, 0.76, 0.845]
ct6_ci = [32, 189, 0.87, 0.32]
bars_b = ax.bar(x_ct - 0.2, [54/54, 174/174, 0.76/0.76, 0.845/1.0],
                0.35, label=L_BARE, color=C_BARE, edgecolor="white", zorder=3)
bars_c = ax.bar(x_ct + 0.2, [32/54, 189/174, 0.87/0.76, 0.32/1.0],
                0.35, label=L_CI, color=C_CI, edgecolor="white", zorder=3)

for i, (bv, cv) in enumerate(zip(ct6_bare, ct6_ci)):
    fmt_b = f"${bv:.2f}" if i == 2 else f"{bv:.2f}" if i == 3 else f"{bv:.0f}"
    fmt_c = f"${cv:.2f}" if i == 2 else f"{cv:.2f}" if i == 3 else f"{cv:.0f}"
    ax.text(x_ct[i] - 0.2, bars_b[i].get_height() + 0.03, fmt_b,
            ha="center", va="bottom", fontsize=7.5, fontweight="bold", color=C_BARE)
    ax.text(x_ct[i] + 0.2, bars_c[i].get_height() + 0.03, fmt_c,
            ha="center", va="bottom", fontsize=7.5, fontweight="bold", color=C_CI)

ax.set_xticks(x_ct)
ax.set_xticklabels(metrics, fontsize=8)
ax.set_ylim(0, 1.35)
ax.set_ylabel("Normalized (1.0 = bare)")
ax.set_title("CT6: Active Build Orders\n(cross-cutting, 4 files)", fontsize=11, fontweight="bold")
ax.legend(fontsize=7.5, framealpha=0.9)
ax.text(0.5, -0.15, "CI wrote annotation but never wired it to serializer (dead code).",
        transform=ax.transAxes, ha="center", fontsize=7.5, color=C_FAIL, style="italic")

fig.suptitle("Fig 10: Cross-Cutting Tasks — Where Navigation Isn't Enough", fontsize=13, fontweight="bold", y=1.04)
fig.savefig(CHARTS_DIR / "fig10_cross_cutting.png")
plt.close()

# ===========================================================================
# FIGURE 11: Summary dashboard
# ===========================================================================
fig, axes = plt.subplots(1, 3, figsize=(13, 4), gridspec_kw={"wspace": 0.35})

# 11a: Navigation (Exp 2)
ax = axes[0]
nav_bare_mean = np.mean([r["tool_calls"] for r in nav_data if r["condition"] == "bare"])
nav_ci_mean = np.mean([r["tool_calls"] for r in nav_data if r["condition"] == "concept_index"])
bars = ax.bar(["Bare", "Concept\nIndex v2"], [nav_bare_mean, nav_ci_mean],
              color=[C_BARE, C_CI], edgecolor="white", width=0.5, zorder=3)
for bar, v in zip(bars, [nav_bare_mean, nav_ci_mean]):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.3,
            f"{v:.1f}", ha="center", va="bottom", fontsize=11, fontweight="bold", color="#374151")
pct = (nav_ci_mean - nav_bare_mean) / nav_bare_mean * 100
ax.annotate(f"{pct:.0f}%", xy=(0.5, max(nav_bare_mean, nav_ci_mean) + 2),
            ha="center", fontsize=14, color=C_CI, fontweight="bold")
ax.set_ylabel("Mean Tool Calls")
ax.set_title("Navigation", pad=10)

# 11b: Code efficiency (Exp 3)
ax = axes[1]
code_bare_mean = np.mean([r["tool_calls"] for r in code_data if r["condition"] == "bare"])
code_ci_mean = np.mean([r["tool_calls"] for r in code_data if r["condition"] == "concept_index"])
bars = ax.bar(["Bare", "Concept\nIndex v2"], [code_bare_mean, code_ci_mean],
              color=[C_BARE, C_CI], edgecolor="white", width=0.5, zorder=3)
for bar, v in zip(bars, [code_bare_mean, code_ci_mean]):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5,
            f"{v:.0f}", ha="center", va="bottom", fontsize=11, fontweight="bold", color="#374151")
pct = (code_ci_mean - code_bare_mean) / code_bare_mean * 100
ax.annotate(f"{pct:.0f}%", xy=(0.5, max(code_bare_mean, code_ci_mean) + 3),
            ha="center", fontsize=14, color=C_CI, fontweight="bold")
ax.set_ylabel("Mean Tool Calls")
ax.set_title("Code Tasks (effort)", pad=10)

# 11c: Code quality (Exp 3)
ax = axes[2]
judge_bare = np.mean([r["judge_score"] for r in code_data if r["condition"] == "bare"])
judge_ci = np.mean([r["judge_score"] for r in code_data if r["condition"] == "concept_index"])
bars = ax.bar(["Bare", "Concept\nIndex v2"], [judge_bare, judge_ci],
              color=[C_BARE, C_CI], edgecolor="white", width=0.5, zorder=3)
for bar, v in zip(bars, [judge_bare, judge_ci]):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.01,
            f"{v:.2f}", ha="center", va="bottom", fontsize=11, fontweight="bold", color="#374151")
ax.set_ylim(0, 1.0)
ax.axhline(0.5, color="#E5E7EB", linestyle=":", linewidth=0.8, zorder=1)
ax.annotate("p = 0.698\n(n.s.)", xy=(0.5, max(judge_bare, judge_ci) + 0.05),
            ha="center", fontsize=9, color="#9CA3AF")
ax.set_ylabel("Mean Judge Score")
ax.set_title("Code Tasks (quality)", pad=10)

fig.suptitle("Fig 11: Results Summary", fontsize=14, fontweight="bold", y=1.04)
fig.savefig(CHARTS_DIR / "fig11_summary.png")
plt.close()

print(f"Generated {len(list(CHARTS_DIR.glob('*.png')))} charts in {CHARTS_DIR}/")
