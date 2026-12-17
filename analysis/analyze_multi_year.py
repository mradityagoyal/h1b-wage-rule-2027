"""Compare H-1B prevailing wage failure rates across FY 2024 (->2027), FY 2025 (->2028), and FY 2026 (->2029).

Reads whichever of `lca_individuals_fy2024`, `lca_individuals_fy2025`, and `lca_individuals_2029`
exist in `data/lca_analysis.db`, prints a side-by-side summary table, and generates
`charts/06_multi_year_renewal_comparison.png` when 2+ years are present.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np

DB_PATH = Path("data/lca_analysis.db")
CHART_DIR = Path("charts")

NAVY = "#1B365D"
CORAL = "#D94F3D"
TEAL = "#2A9D8F"
SLATE = "#475569"
LIGHT_BG = "#F8FAFC"
GRID_COLOR = "#E2E8F0"


def table_exists(conn: sqlite3.Connection, name: str) -> bool:
    return (
        conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
        ).fetchone()
        is not None
    )


def collect_fy_summary(conn: sqlite3.Connection, year: int) -> dict | None:
    if year in (2024, 2025):
        tbl = f"lca_individuals_fy{year}"
        if not table_exists(conn, tbl):
            return None
        r = conn.execute(
            f"""
            SELECT
                COUNT(*) AS n_all,
                SUM(fails_renewal_3pct_merit) AS f_all,
                SUM(fails_renewal_5pct_merit) AS f_all_5,
                SUM(fails_renewal_from_3pct_merit) AS f_all_from,
                SUM(CASE WHEN is_pure_extension = 1 THEN 1 ELSE 0 END) AS n_ext,
                SUM(CASE WHEN is_pure_extension = 1 THEN fails_renewal_3pct_merit ELSE 0 END) AS f_ext,
                SUM(CASE WHEN is_pure_extension = 1 THEN fails_renewal_5pct_merit ELSE 0 END) AS f_ext_5,
                SUM(CASE WHEN has_wage_to = 0 THEN 1 ELSE 0 END) AS n_exact,
                SUM(CASE WHEN has_wage_to = 0 THEN fails_renewal_3pct_merit ELSE 0 END) AS f_exact,
                SUM(CASE WHEN is_unavoidable_rule = 1 THEN 1 ELSE 0 END) AS n_unavoid,
                SUM(CASE WHEN is_unavoidable_rule = 1 THEN fails_renewal_3pct_merit ELSE 0 END) AS f_unavoid
            FROM {tbl}
            WHERE renews_after_feb2027 = 1
            """
        ).fetchone()
        return {
            "year": year,
            "renewal_year": year + 3,
            "label": f"FY {year} → {year + 3}\n(Renewals ≥ Feb 2027)",
            "n_all": r["n_all"],
            "all_3pct": r["f_all"] / r["n_all"] * 100.0,
            "all_5pct": r["f_all_5"] / r["n_all"] * 100.0,
            "all_from": r["f_all_from"] / r["n_all"] * 100.0,
            "n_ext": r["n_ext"],
            "ext_3pct": r["f_ext"] / r["n_ext"] * 100.0,
            "ext_5pct": r["f_ext_5"] / r["n_ext"] * 100.0,
            "n_exact": r["n_exact"],
            "exact_3pct": r["f_exact"] / r["n_exact"] * 100.0,
            "n_unavoid": r["n_unavoid"],
            "unavoid_3pct": (r["f_unavoid"] / r["n_unavoid"] * 100.0) if r["n_unavoid"] else 0.0,
        }

    if year == 2026:
        tbl = "lca_individuals_2029"
        if not table_exists(conn, tbl):
            return None
        r = conn.execute(
            """
            SELECT
                COUNT(*) AS n_all,
                SUM(fails_2029_with_3pct_merit) AS f_all,
                SUM(fails_2029_with_5pct_merit) AS f_all_5,
                SUM(CASE WHEN (wage_from_annual * 1.092727) < floor_2029_annual THEN 1 ELSE 0 END) AS f_all_from,
                SUM(CASE WHEN is_pure_extension = 1 THEN 1 ELSE 0 END) AS n_ext,
                SUM(CASE WHEN is_pure_extension = 1 THEN fails_2029_with_3pct_merit ELSE 0 END) AS f_ext,
                SUM(CASE WHEN is_pure_extension = 1 THEN fails_2029_with_5pct_merit ELSE 0 END) AS f_ext_5,
                SUM(CASE WHEN has_wage_to = 0 THEN 1 ELSE 0 END) AS n_exact,
                SUM(CASE WHEN has_wage_to = 0 THEN fails_2029_with_3pct_merit ELSE 0 END) AS f_exact
            FROM lca_individuals_2029
            """
        ).fetchone()
        return {
            "year": 2026,
            "renewal_year": 2029,
            "label": "FY 2026 → 2029\n(All Clean Filings)",
            "n_all": r["n_all"],
            "all_3pct": r["f_all"] / r["n_all"] * 100.0,
            "all_5pct": r["f_all_5"] / r["n_all"] * 100.0,
            "all_from": r["f_all_from"] / r["n_all"] * 100.0,
            "n_ext": r["n_ext"],
            "ext_3pct": r["f_ext"] / r["n_ext"] * 100.0,
            "ext_5pct": r["f_ext_5"] / r["n_ext"] * 100.0,
            "n_exact": r["n_exact"],
            "exact_3pct": r["f_exact"] / r["n_exact"] * 100.0,
            "n_unavoid": r["n_all"],
            "unavoid_3pct": r["f_all"] / r["n_all"] * 100.0,
        }
    return None


def make_comparison_chart(summaries: list[dict]) -> None:
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": "#CBD5E1"})

    fig, ax = plt.subplots(figsize=(11.8, 6.5))
    fig.patch.set_facecolor("white")
    ax.set_facecolor(LIGHT_BG)
    ax.grid(axis="y", color=GRID_COLOR, linestyle="--", linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)

    x = np.arange(len(summaries))
    w = 0.25

    all_vals = [s["all_3pct"] for s in summaries]
    ext_vals = [s["ext_3pct"] for s in summaries]
    exact_vals = [s["exact_3pct"] for s in summaries]

    b1 = ax.bar(x - w, all_vals, w, color=NAVY, label="All Clean Individual Renewals (WAGE_TO)", zorder=3)
    b2 = ax.bar(x, ext_vals, w, color=CORAL, label="Pure H-1B Extensions (WAGE_TO)", zorder=3)
    b3 = ax.bar(x + w, exact_vals, w, color=TEAL, label="Exact-Salary Filings Only (No Range)", zorder=3)

    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                h + 1.1,
                f"{h:.1f}%",
                ha="center",
                va="bottom",
                fontsize=10,
                fontweight="bold",
                color="#0F172A",
            )

    xlabels = [
        f"FY {s['year']} → {s['renewal_year']}\n(n = {s['n_all']:,})"
        for s in summaries
    ]
    ax.set_xticks(x)
    ax.set_xticklabels(xlabels, fontsize=10.5, fontweight="bold")
    ax.set_ylabel("% Failing Projected Renewal Prevailing Wage Floor", fontsize=10.8, fontweight="bold", color="#1E293B")
    ax.set_ylim(0, 88)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax.axhline(50, color="#64748B", linestyle=":", linewidth=1.2, zorder=2)
    ax.legend(loc="upper center", ncol=3, frameon=True, facecolor="white", edgecolor=GRID_COLOR, fontsize=9.2)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    ax.set_title(
        "Share of Clean Individual H-1B Filings Failing Their 3-Year Renewal Floor (+3%/yr Merit Raises)",
        fontsize=11.3, fontweight="bold", color=NAVY, pad=12,
    )
    fig.suptitle(
        "Three Consecutive H-1B Renewal Waves (2027–2029) Face 58%–63% Prevailing Wage Failure Rates",
        fontsize=12.8, fontweight="bold", color="#0F172A", y=0.97,
    )
    fig.text(
        0.5, 0.014,
        "Source: DOL FY 2024, FY 2025, and FY 2026 Certified H-1B LCAs & OFLC 2026–27 Wage Tables (+1 level shift; FY24–25 filtered to end_date >= 2027-02-09).\n"
        "Model: Base salaries compounded +3%/yr over 3 yrs vs. 2027 (0% extra), 2028 (+3%), and 2029 (+3%/yr x 3) floors; ranged LCAs evaluated conservatively at WAGE_TO.",
        ha="center", fontsize=8.1, color="#475569", style="italic",
    )
    plt.tight_layout(rect=[0, 0.06, 1, 0.93])
    out_path = CHART_DIR / "06_multi_year_renewal_comparison.png"
    fig.savefig(out_path, dpi=220)
    plt.close(fig)
    print(f"\nSaved chart: {out_path}")


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        summaries = [s for y in (2024, 2025, 2026) if (s := collect_fy_summary(conn, y)) is not None]
        if not summaries:
            print("No lca_individuals tables found in data/lca_analysis.db.")
            return

        print("=" * 116)
        print("MULTI-YEAR H-1B RENEWAL IMPACT COMPARISON (CLEAN INDIVIDUAL COHORTS, +3%/YR MERIT RAISES)")
        print("=" * 116)
        print(
            f"{'Renewal Wave':16s} | {'Workers':>9s} | {'All +3%':>8s} | {'All +5%':>8s} | "
            f"{'Ext n':>8s} | {'Ext +3%':>8s} | {'Exact +3%':>10s} | {'FROM +3%':>9s} | {'Unavoid +3%':>11s}"
        )
        print("-" * 116)
        for s in summaries:
            wave = f"FY {s['year']} -> {s['renewal_year']}"
            print(
                f"{wave:16s} | {s['n_all']:9,d} | {s['all_3pct']:7.2f}% | {s['all_5pct']:7.2f}% | "
                f"{s['n_ext']:8,d} | {s['ext_3pct']:7.2f}% | {s['exact_3pct']:9.2f}% | "
                f"{s['all_from']:8.2f}% | {s['unavoid_3pct']:10.2f}%"
            )

        if len(summaries) >= 2:
            make_comparison_chart(summaries)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
