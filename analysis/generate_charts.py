"""Generate publication-quality charts for LCA prevailing wage impact analysis."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np

DB_PATH = Path("data/lca_analysis.db")
CHART_DIR = Path("charts")

# Clean modern palette
NAVY = "#1B365D"
CORAL = "#D94F3D"
SLATE = "#5C6F82"
TEAL = "#2A9D8F"
LIGHT_BG = "#F8FAFC"
GRID_COLOR = "#E2E8F0"


def weighted_percentiles(pairs: list[tuple[float, int]], percentiles: list[int]) -> dict[int, float]:
    total_w = sum(w for _, w in pairs)
    out: dict[int, float] = {}
    cum = 0
    idx = 0
    ps = sorted(percentiles)
    for val, w in pairs:
        cum += w
        while idx < len(ps) and cum >= total_w * (ps[idx] / 100.0):
            out[ps[idx]] = val
            idx += 1
        if idx >= len(ps):
            break
    return out


def make_charts() -> None:
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    # ------------------------------------------------------------------
    # Query 1: Raise % needed for failing workers
    # ------------------------------------------------------------------
    rows = conn.execute(
        """
        SELECT
            e.total_worker_positions AS wkrs,
            c.continued_employment AS ext_wkrs,
            MAX((w.new_required_floor_annual - w.eval_wage_annual) * 100.0 / w.eval_wage_annual) AS pct_raise
        FROM lca_evaluation e
        JOIN lca_cases c ON c.case_number = e.case_number
        JOIN lca_worksites w ON w.case_number = e.case_number
        WHERE e.fiscal_year = 2026
          AND e.eval_status = 'evaluated'
          AND e.fails_any_worksite = 1
          AND w.fails_new_floor = 1
          AND w.eval_wage_annual >= 10000
        GROUP BY e.case_number
        """
    ).fetchall()

    all_pairs = sorted((r["pct_raise"], r["wkrs"]) for r in rows)
    ext_pairs = sorted((r["pct_raise"], r["ext_wkrs"]) for r in rows if r["ext_wkrs"] > 0)
    tot_all = sum(w for _, w in all_pairs)
    tot_ext = sum(w for _, w in ext_pairs)

    buckets = [
        ("0–5%", 0, 5),
        ("5–10%", 5, 10),
        ("10–15%", 10, 15),
        ("15–20%", 15, 20),
        ("20–30%", 20, 30),
        ("30–50%", 30, 50),
        ("50%+", 50, 1e9),
    ]
    labels = [b[0] for b in buckets]
    all_pcts = [sum(w for v, w in all_pairs if lo <= v < hi) / tot_all * 100 for _, lo, hi in buckets]
    ext_pcts = [sum(w for v, w in ext_pairs if lo <= v < hi) / tot_ext * 100 for _, lo, hi in buckets]

    wp_all = weighted_percentiles(all_pairs, [20, 40, 50, 60, 80, 90])
    wp_ext = weighted_percentiles(ext_pairs, [20, 40, 50, 60, 80, 90])

    # ------------------------------------------------------------------
    # CHART 1: Required Base-Salary Raise Distribution + Quintiles
    # ------------------------------------------------------------------
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": "#CBD5E1"})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6.2), gridspec_kw={"width_ratios": [1.35, 1]})
    fig.patch.set_facecolor("white")

    # Left panel: Raise buckets
    x = np.arange(len(labels))
    width = 0.38
    ax1.set_facecolor(LIGHT_BG)
    ax1.grid(axis="y", color=GRID_COLOR, linestyle="--", linewidth=0.8, zorder=0)
    ax1.set_axisbelow(True)

    # Highlight the "typical 3-5% merit raise" zone
    ax1.axvspan(-0.5, 0.5, color="#DCFCE7", alpha=0.7, zorder=0)
    ax1.text(0, max(all_pcts) + 3.2, "Typical 3–5%\nmerit raise", ha="center", va="bottom",
             fontsize=8.5, fontweight="bold", color="#166534")

    b1 = ax1.bar(x - width / 2, all_pcts, width, label=f"All Failing H-1B Workers (n={tot_all:,})", color=NAVY, zorder=3)
    b2 = ax1.bar(x + width / 2, ext_pcts, width, label=f"Failing H-1B Extensions (n={tot_ext:,})", color=CORAL, zorder=3)

    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, h + 0.6, f"{h:.1f}%",
                     ha="center", va="bottom", fontsize=8, fontweight="bold", color="#1E293B")

    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=10, fontweight="bold")
    ax1.set_ylabel("% of Failing Workers", fontsize=10.5, fontweight="bold", color="#1E293B")
    ax1.set_xlabel("Base-Salary Increase Required to Pass New Wage Floor", fontsize=10.5, fontweight="bold", color="#1E293B")
    ax1.set_ylim(0, max(all_pcts) + 8.5)
    ax1.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax1.set_title("Share of Failing Workers by Raise Required", fontsize=12.5, fontweight="bold", color=NAVY, pad=12)
    ax1.legend(loc="upper right", frameon=True, facecolor="white", edgecolor=GRID_COLOR, fontsize=9)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Right panel: Quintile cutoffs (20% bands)
    ax2.set_facecolor(LIGHT_BG)
    ax2.grid(axis="x", color=GRID_COLOR, linestyle="--", linewidth=0.8, zorder=0)
    ax2.set_axisbelow(True)

    q_labels = ["20th pct\n(Bottom 20%)", "40th pct", "Median\n(50th pct)", "60th pct", "80th pct\n(Top 20% above)", "90th pct\n(Top 10% above)"]
    q_keys = [20, 40, 50, 60, 80, 90]
    y = np.arange(len(q_labels))
    h_bar = 0.36

    all_q = [wp_all[k] for k in q_keys]
    ext_q = [wp_ext[k] for k in q_keys]

    ax2.barh(y + h_bar / 2, all_q, h_bar, color=NAVY, label="All Failing", zorder=3)
    ax2.barh(y - h_bar / 2, ext_q, h_bar, color=CORAL, label="Failing Extensions", zorder=3)

    for i, (av, ev) in enumerate(zip(all_q, ext_q)):
        ax2.text(av + 0.5, y[i] + h_bar / 2, f"{av:.1f}%", va="center", ha="left", fontsize=8.5, fontweight="bold", color=NAVY)
        ax2.text(ev + 0.5, y[i] - h_bar / 2, f"{ev:.1f}%", va="center", ha="left", fontsize=8.5, fontweight="bold", color=CORAL)

    ax2.set_yticks(y)
    ax2.set_yticklabels(q_labels, fontsize=9.5, fontweight="bold")
    ax2.invert_yaxis()
    ax2.set_xlabel("Required Base-Salary Increase (%)", fontsize=10.5, fontweight="bold", color="#1E293B")
    ax2.set_xlim(0, max(all_q) + 6.5)
    ax2.xaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax2.set_title("Percentile Cutoffs (Every 20% Band)", fontsize=12.5, fontweight="bold", color=NAVY, pad=12)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.suptitle(
        "How Big a Raise Is Needed? Most Failing H-1B Workers Need a 15%–30% Base-Salary Jump",
        fontsize=14.5, fontweight="bold", color="#0F172A", y=0.98
    )
    fig.text(
        0.5, 0.012,
        "Source: DOL FY 2026 Certified H-1B LCA Disclosure Data & OFLC 2026–27 Prevailing Wage Tables | Conservative model: +1 level shift evaluated on WAGE_TO (fallback WAGE_FROM); base salary only (RSUs/bonuses excluded).",
        ha="center", fontsize=8.5, color="#475569", style="italic"
    )
    plt.tight_layout(rect=[0, 0.04, 1, 0.93])
    p1 = CHART_DIR / "01_raise_needed_distribution.png"
    fig.savefig(p1, dpi=220)
    plt.close(fig)
    print(f"Saved {p1}")

    # ------------------------------------------------------------------
    # Query 2: Wage levels & stress tests for Chart 2
    # ------------------------------------------------------------------
    lvl_rows = conn.execute(
        """
        SELECT
            c.primary_pw_wage_level AS lvl,
            SUM(CASE WHEN e.fails_any_worksite = 1 THEN e.total_worker_positions ELSE 0 END) * 100.0
                / SUM(e.total_worker_positions) AS all_fail_pct,
            SUM(CASE WHEN e.fails_any_worksite = 1 THEN c.continued_employment ELSE 0 END) * 100.0
                / SUM(c.continued_employment) AS ext_fail_pct
        FROM lca_evaluation e
        JOIN lca_cases c ON c.case_number = e.case_number
        WHERE e.fiscal_year = 2026
          AND e.eval_status = 'evaluated'
          AND c.primary_pw_wage_level IN ('I', 'II', 'III', 'IV')
        GROUP BY c.primary_pw_wage_level
        ORDER BY CASE c.primary_pw_wage_level WHEN 'I' THEN 1 WHEN 'II' THEN 2 WHEN 'III' THEN 3 WHEN 'IV' THEN 4 END
        """
    ).fetchall()

    # Stress-test values (FY 2026)
    st_all = conn.execute("SELECT SUM(CASE WHEN fails_any_worksite=1 THEN total_worker_positions ELSE 0 END)*100.0/SUM(total_worker_positions) FROM lca_evaluation WHERE fiscal_year=2026 AND eval_status='evaluated'").fetchone()[0]
    st_ext = conn.execute("SELECT SUM(CASE WHEN e.fails_any_worksite=1 THEN c.continued_employment ELSE 0 END)*100.0/SUM(c.continued_employment) FROM lca_evaluation e JOIN lca_cases c ON c.case_number=e.case_number WHERE e.fiscal_year=2026 AND e.eval_status='evaluated'").fetchone()[0]
    st_l13 = conn.execute("SELECT SUM(CASE WHEN e.fails_any_worksite=1 THEN e.total_worker_positions ELSE 0 END)*100.0/SUM(e.total_worker_positions) FROM lca_evaluation e JOIN lca_cases c ON c.case_number=e.case_number WHERE e.fiscal_year=2026 AND e.eval_status='evaluated' AND c.primary_pw_wage_level IN ('I','II','III')").fetchone()[0]
    st_skeptic = conn.execute("SELECT SUM(CASE WHEN eval_status='evaluated' AND fails_any_worksite=1 THEN total_worker_positions ELSE 0 END)*100.0/SUM(total_worker_positions) FROM lca_evaluation WHERE fiscal_year=2026").fetchone()[0]
    st_q4 = conn.execute("SELECT SUM(CASE WHEN e.fails_any_worksite=1 THEN e.total_worker_positions ELSE 0 END)*100.0/SUM(e.total_worker_positions) FROM lca_evaluation e JOIN lca_cases c ON c.case_number=e.case_number WHERE e.fiscal_year=2026 AND e.eval_status='evaluated' AND c.quarter='Q4'").fetchone()[0]

    # ------------------------------------------------------------------
    # CHART 2: Failure Rate by Wage Level + Robustness Stress Tests
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6.0), gridspec_kw={"width_ratios": [1.1, 1.15]})
    fig.patch.set_facecolor("white")

    # Left: By Wage Level
    lvls = [f"Level {r['lvl']}\n→ +{1}" if r["lvl"] != "IV" else "Level IV\n→ Syn. V" for r in lvl_rows]
    lvls = ["Level I\n(→ L-II)", "Level II\n(→ L-III)", "Level III\n(→ L-IV)", "Level IV\n(→ Syn. V)"]
    all_l = [r["all_fail_pct"] for r in lvl_rows]
    ext_l = [r["ext_fail_pct"] for r in lvl_rows]

    x = np.arange(len(lvls))
    w = 0.36
    ax1.set_facecolor(LIGHT_BG)
    ax1.grid(axis="y", color=GRID_COLOR, linestyle="--", linewidth=0.8, zorder=0)
    ax1.set_axisbelow(True)

    b1 = ax1.bar(x - w / 2, all_l, w, label="All Evaluated H-1B Workers", color=NAVY, zorder=3)
    b2 = ax1.bar(x + w / 2, ext_l, w, label="H-1B Extensions (Continued Emp.)", color=CORAL, zorder=3)
    ax1.axhline(50, color="#64748B", linestyle=":", linewidth=1.2, zorder=2)

    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, h + 1.2, f"{h:.1f}%",
                     ha="center", va="bottom", fontsize=9, fontweight="bold", color="#1E293B")

    ax1.set_xticks(x)
    ax1.set_xticklabels(lvls, fontsize=10, fontweight="bold")
    ax1.set_ylim(0, 94)
    ax1.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax1.set_ylabel("% of Workers Failing New Floor", fontsize=10.5, fontweight="bold", color="#1E293B")
    ax1.set_title("Failure Rate by Current Wage Level", fontsize=12.5, fontweight="bold", color=NAVY, pad=12)
    ax1.legend(loc="upper right", frameon=True, facecolor="white", edgecolor=GRID_COLOR, fontsize=9)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Right: Stress-test robustness
    ax2.set_facecolor(LIGHT_BG)
    ax2.grid(axis="x", color=GRID_COLOR, linestyle="--", linewidth=0.8, zorder=0)
    ax2.set_axisbelow(True)

    test_labels = [
        "Levels I–III Only\n(Official Tables, No Syn. V)",
        "H-1B Extensions\n(Full FY 2026 Evaluated)",
        "All H-1B Workers\n(Full FY 2026 Evaluated)",
        "Worst-Case Skeptic Bound\n(100% Non-OEWS Pass)",
        "FY26 Q4 Only\n(Exact Same Wage Year)",
    ]
    test_vals = [st_l13, st_ext, st_all, st_skeptic, st_q4]
    test_colors = [NAVY, CORAL, NAVY, TEAL, SLATE]
    y2 = np.arange(len(test_labels))

    bars2 = ax2.barh(y2, test_vals, height=0.55, color=test_colors, zorder=3)
    ax2.axvline(50, color="#0F172A", linestyle="--", linewidth=1.2, zorder=4)
    ax2.text(50.8, 4.42, "50% mark", fontsize=8.5, fontweight="bold", color="#0F172A")

    for bar, val in zip(bars2, test_vals):
        ax2.text(val + 1.0, bar.get_y() + bar.get_height() / 2, f"{val:.1f}%",
                 va="center", ha="left", fontsize=10, fontweight="bold", color="#0F172A")

    ax2.set_yticks(y2)
    ax2.set_yticklabels(test_labels, fontsize=9.5, fontweight="bold")
    ax2.invert_yaxis()
    ax2.set_xlim(0, 76)
    ax2.xaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax2.set_xlabel("% of Workers Failing New Wage Floor", fontsize=10.5, fontweight="bold", color="#1E293B")
    ax2.set_title("Stress-Testing the ~50%+ Failure Finding", fontsize=12.5, fontweight="bold", color=NAVY, pad=12)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.suptitle(
        "Roughly Half or More of FY 2026 Certified H-1B Workers Would Fail Under +1 Wage-Level Shift",
        fontsize=14.2, fontweight="bold", color="#0F172A", y=0.98
    )
    fig.text(
        0.5, 0.012,
        "Source: DOL FY 2026 Certified H-1B LCA Disclosure Data (492,941 cases / 959,188 workers) & OFLC 2026–27 Wage Tables | Evaluated on WAGE_TO (fallback WAGE_FROM).",
        ha="center", fontsize=8.5, color="#475569", style="italic"
    )
    plt.tight_layout(rect=[0, 0.04, 1, 0.93])
    p2 = CHART_DIR / "02_pass_fail_stress_test.png"
    fig.savefig(p2, dpi=220)
    plt.close(fig)
    print(f"Saved {p2}")

    conn.close()


if __name__ == "__main__":
    make_charts()

