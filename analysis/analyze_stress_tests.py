"""Generate Wage-Level (I-IV) breakdown and Robustness Stress-Test chart across FY 2024-2026 (or a single year).

Usage:
    python analysis/analyze_stress_tests.py                # Default: all loaded years pooled (FY 2024-2026)
    python analysis/analyze_stress_tests.py --year 2024    # FY 2024 -> 2027 only

Generates:
  - charts/06_wage_level_and_stress_tests.png
"""

from __future__ import annotations

import argparse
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
SLATE = "#5C6F82"
LIGHT_BG = "#F8FAFC"
GRID_COLOR = "#E2E8F0"


def resolve_scope(conn: sqlite3.Connection, year_arg: str) -> tuple[str, str]:
    if year_arg == "all":
        years = [r[0] for r in conn.execute("SELECT DISTINCT fiscal_year FROM lca_individuals ORDER BY fiscal_year")]
        if len(years) == 1:
            year_arg = str(years[0])
        else:
            return "(fiscal_year = 2026 OR renews_after_feb2027 = 1)", f"FY {years[0]}–{years[-1]}"
    y = int(year_arg)
    if y == 2026:
        return "fiscal_year = 2026", "FY 2026"
    return f"fiscal_year = {y} AND renews_after_feb2027 = 1", f"FY {y}"


def pct(conn: sqlite3.Connection, scope: str, extra: str, col: str = "fails_renewal_3pct_merit") -> tuple[int, float]:
    r = conn.execute(
        f"SELECT COUNT(*) AS n, AVG({col}) * 100.0 AS p FROM lca_individuals WHERE ({scope}) AND ({extra})"
    ).fetchone()
    return r["n"], (r["p"] or 0.0)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate wage-level & robustness stress-test chart.")
    parser.add_argument("--year", choices=["2024", "2025", "2026", "all"], default="all")
    args = parser.parse_args()

    CHART_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        scope, yr_span = resolve_scope(conn, args.year)
        tot_n, st_all = pct(conn, scope, "1=1")
        _, st_from = pct(conn, scope, "1=1", col="fails_renewal_from_3pct_merit")
        _, st_exact = pct(conn, scope, "has_wage_to = 0")
        _, st_l13 = pct(conn, scope, "pw_wage_level IN ('I','II','III')")
        _, st_unavoid = pct(conn, scope, "is_unavoidable_rule = 1")
        _, st_ext = pct(conn, scope, "is_pure_extension = 1")
        _, st_5pct = pct(conn, scope, "1=1", col="fails_renewal_5pct_merit")

        lvls = ["I", "II", "III", "IV"]
        all_l = [pct(conn, scope, f"pw_wage_level = '{lv}'")[1] for lv in lvls]
        ext_l = [pct(conn, scope, f"pw_wage_level = '{lv}' AND is_pure_extension = 1")[1] for lv in lvls]

        plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": "#CBD5E1"})
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 6.2), gridspec_kw={"width_ratios": [1.05, 1.2]})
        fig.patch.set_facecolor("white")

        # Left panel: Failure rate by current wage level
        lvl_labels = ["Level I\n(→ L-II)", "Level II\n(→ L-III)", "Level III\n(→ L-IV)", "Level IV\n(→ Syn. V)"]
        x = np.arange(4)
        w = 0.36
        ax1.set_facecolor(LIGHT_BG)
        ax1.grid(axis="y", color=GRID_COLOR, linestyle="--", linewidth=0.8, zorder=0)
        ax1.set_axisbelow(True)

        b1 = ax1.bar(x - w / 2, all_l, w, label="All Clean Individual Renewals", color=NAVY, zorder=3)
        b2 = ax1.bar(x + w / 2, ext_l, w, label="Pure H-1B Extensions", color=CORAL, zorder=3)
        ax1.axhline(50, color="#64748B", linestyle=":", linewidth=1.2, zorder=2)

        for bars in (b1, b2):
            for bar in bars:
                h = bar.get_height()
                ax1.text(bar.get_x() + bar.get_width() / 2, h + 1.2, f"{h:.1f}%",
                         ha="center", va="bottom", fontsize=9.2, fontweight="bold", color="#0F172A")

        ax1.set_xticks(x)
        ax1.set_xticklabels(lvl_labels, fontsize=10, fontweight="bold")
        ax1.set_ylim(0, 96)
        ax1.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
        ax1.set_ylabel("% Failing Projected Renewal Floor (+3%/yr Raises)", fontsize=10.2, fontweight="bold", color="#1E293B")
        ax1.set_title("Failure Rate by Current Wage Level", fontsize=12, fontweight="bold", color=NAVY, pad=12)
        ax1.legend(loc="upper right", frameon=True, facecolor="white", edgecolor=GRID_COLOR, fontsize=9)
        ax1.spines["top"].set_visible(False)
        ax1.spines["right"].set_visible(False)

        # Right panel: 6 Robustness Stress Tests
        ax2.set_facecolor(LIGHT_BG)
        ax2.grid(axis="x", color=GRID_COLOR, linestyle="--", linewidth=0.8, zorder=0)
        ax2.set_axisbelow(True)

        tests = [
            ("Minimum Pay Bound\n(Evaluated at WAGE_FROM)", st_from, CORAL),
            ("Exact-Salary Filings Only\n(No Salary Range Posted)", st_exact, NAVY),
            ("Levels I–III Only\n(Official Tables, No Syn. V)", st_l13, NAVY),
            ("Unavoidable Renewals\n(Expiring After Aug 9, 2027)", st_unavoid, NAVY),
            ("All Clean Individuals\n(Conservative WAGE_TO)", st_all, TEAL),
            ("Pure H-1B Extensions\n(CONTINUED_EMPLOYMENT)", st_ext, SLATE),
            ("Assuming +5%/yr Raises\n(+15.8% Over 3 Years)", st_5pct, SLATE),
        ]
        y2 = np.arange(len(tests))
        bars2 = ax2.barh(y2, [t[1] for t in tests], height=0.58, color=[t[2] for t in tests], zorder=3)
        ax2.axvline(50, color="#0F172A", linestyle="--", linewidth=1.2, zorder=4)
        ax2.text(50.8, len(tests) - 0.55, "50% mark", fontsize=8.5, fontweight="bold", color="#0F172A")

        for bar, (_, val, _) in zip(bars2, tests):
            ax2.text(val + 1.1, bar.get_y() + bar.get_height() / 2, f"{val:.1f}%",
                     va="center", ha="left", fontsize=9.8, fontweight="bold", color="#0F172A")

        ax2.set_yticks(y2)
        ax2.set_yticklabels([t[0] for t in tests], fontsize=9.0, fontweight="bold")
        ax2.invert_yaxis()
        ax2.set_xlim(0, 88)
        ax2.xaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
        ax2.set_xlabel("% Failing Projected Renewal Prevailing Wage Floor", fontsize=10.2, fontweight="bold", color="#1E293B")
        ax2.set_title("Stress-Testing the ~60% Failure Finding", fontsize=12, fontweight="bold", color=NAVY, pad=12)
        ax2.spines["top"].set_visible(False)
        ax2.spines["right"].set_visible(False)

        fig.suptitle(
            f"Wage-Level Exposure & Sensitivity Checks Across {yr_span} H-1B Renewals (n = {tot_n:,})",
            fontsize=13.5, fontweight="bold", color="#0F172A", y=0.975,
        )
        fig.text(
            0.5, 0.013,
            f"Source: DOL {yr_span} Certified H-1B LCAs ({tot_n:,} clean single-worker, full-time, OEWS, single-metro renewals ≥ Feb 9, 2027) & OFLC 2026–27 Wage Tables.\n"
            "Model: +1 wage-level shift + 3%/yr merit raises (except bottom bar at +5%/yr); evaluated conservatively at WAGE_TO unless noted.",
            ha="center", fontsize=8.2, color="#475569", style="italic",
        )
        plt.tight_layout(rect=[0, 0.055, 1, 0.93])
        out = CHART_DIR / "06_wage_level_and_stress_tests.png"
        fig.savefig(out, dpi=220)
        plt.close(fig)
        print(f"Saved chart: {out}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
