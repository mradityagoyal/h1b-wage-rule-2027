"""Analyze PERM green-card queue workers (India & China H-1B) across FY 2024-2026 in `perm_cases`.

Generates:
  - charts/07_perm_backlog_2027_impact.png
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
LIGHT_BG = "#F8FAFC"
GRID_COLOR = "#E2E8F0"


def summarize_slice(conn: sqlite3.Connection, where: str) -> dict:
    r = conn.execute(
        f"""
        SELECT
            COUNT(*) AS n,
            AVG(fails_renewal_flat)*100 AS f0,
            AVG(fails_renewal_3pct_merit)*100 AS f3,
            AVG(fails_renewal_5pct_merit)*100 AS f5,
            AVG(fails_renewal_from_3pct_merit)*100 AS ff3,
            AVG(has_wage_to)*100 AS ranged
        FROM perm_cases
        WHERE is_clean_eval = 1 AND ({where})
        """
    ).fetchone()
    return dict(r)


def make_chart(conn: sqlite3.Connection, years: list[int]) -> None:
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": "#CBD5E1"})

    yr_span = f"FY {years[0]}–{years[-1]}" if len(years) > 1 else f"FY {years[0]}"

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.8, 6.3), gridspec_kw={"width_ratios": [1.15, 1.0]})
    fig.patch.set_facecolor("white")

    groups = [
        ("India H-1B\n(EB-2/EB-3 Queue)", "class_of_admission = 'H-1B' AND country_of_citizenship = 'INDIA'"),
        ("China H-1B\n(EB-2/EB-3 Queue)", "class_of_admission = 'H-1B' AND country_of_citizenship = 'CHINA'"),
        ("Rest of World\nH-1B", "class_of_admission = 'H-1B' AND country_of_citizenship NOT IN ('INDIA','CHINA')"),
        ("All Certified\nPERM (All Visas)", "1=1"),
    ]
    g_stats = [(lbl, summarize_slice(conn, w)) for lbl, w in groups]
    x = np.arange(len(g_stats))
    w = 0.34

    ax1.set_facecolor(LIGHT_BG)
    ax1.grid(axis="y", color=GRID_COLOR, linestyle="--", linewidth=0.8, zorder=0)
    ax1.set_axisbelow(True)

    v_to = [s["f3"] for _, s in g_stats]
    v_from = [s["ff3"] for _, s in g_stats]
    b1 = ax1.bar(x - w / 2, v_to, w, color=NAVY, label="Conservative (WAGE_TO, +3%/yr raises)", zorder=3)
    b2 = ax1.bar(x + w / 2, v_from, w, color=CORAL, label="Minimum Pay (WAGE_FROM, +3%/yr raises)", zorder=3)
    ax1.axhline(50, color="#64748B", linestyle=":", linewidth=1.2, zorder=2)

    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, h + 1.2, f"{h:.1f}%",
                     ha="center", va="bottom", fontsize=9.5, fontweight="bold", color="#0F172A")

    ax1.set_xticks(x)
    ax1.set_xticklabels([f"{lbl}\n(n={s['n']:,})" for lbl, s in g_stats], fontsize=9.2, fontweight="bold")
    ax1.set_ylim(0, 104)
    ax1.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax1.set_ylabel("% Failing Projected Renewal Prevailing Wage Floor", fontsize=10.3, fontweight="bold", color="#1E293B")
    ax1.set_title(f"Failure Rate by Green-Card Queue Cohort ({yr_span})", fontsize=11.8, fontweight="bold", color=NAVY, pad=12)
    ax1.legend(loc="upper center", ncol=2, frameon=True, facecolor="white", edgecolor=GRID_COLOR, fontsize=8.4)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Right panel: India + China H-1B Queue by Wage Level (I-IV)
    lvls = ["I", "II", "III", "IV"]
    l_stats = [
        summarize_slice(
            conn,
            f"class_of_admission = 'H-1B' AND country_of_citizenship IN ('INDIA','CHINA') AND pw_wage_level = '{lv}'",
        )
        for lv in lvls
    ]
    x2 = np.arange(4)
    ax2.set_facecolor(LIGHT_BG)
    ax2.grid(axis="y", color=GRID_COLOR, linestyle="--", linewidth=0.8, zorder=0)
    ax2.set_axisbelow(True)

    l_to = [s["f3"] for s in l_stats]
    l_from = [s["ff3"] for s in l_stats]
    b3 = ax2.bar(x2 - w / 2, l_to, w, color=NAVY, label="WAGE_TO (+3%/yr)", zorder=3)
    b4 = ax2.bar(x2 + w / 2, l_from, w, color=CORAL, label="WAGE_FROM (+3%/yr)", zorder=3)
    ax2.axhline(50, color="#64748B", linestyle=":", linewidth=1.2, zorder=2)

    for bars in (b3, b4):
        for bar in bars:
            h = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, h + 1.2, f"{h:.1f}%",
                     ha="center", va="bottom", fontsize=9.2, fontweight="bold", color="#0F172A")

    lvl_labels = [f"Level {lv}\n(n={s['n']:,})" for lv, s in zip(lvls, l_stats)]
    ax2.set_xticks(x2)
    ax2.set_xticklabels(lvl_labels, fontsize=9.5, fontweight="bold")
    ax2.set_ylim(0, 104)
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax2.set_ylabel("% Failing Projected Renewal Prevailing Wage Floor", fontsize=10.3, fontweight="bold", color="#1E293B")
    ax2.set_title(f"India & China H-1B PERM Filings by Wage Level ({yr_span})", fontsize=11.8, fontweight="bold", color=NAVY, pad=12)
    ax2.legend(loc="upper left", frameon=True, facecolor="white", edgecolor=GRID_COLOR, fontsize=8.8)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    ind = g_stats[0][1]
    chn = g_stats[1][1]
    fig.suptitle(
        f"Green-Card Queue Impact ({yr_span} PERM): {ind['f3']:.1f}% of India H-1B ({chn['f3']:.1f}% of China H-1B) Fail New Wage Floors",
        fontsize=12.6, fontweight="bold", color="#0F172A", y=0.975,
    )
    fig.text(
        0.5, 0.013,
        f"Source: DOL {yr_span} Certified/Certified-Expired PERM Disclosure Data & OFLC 2026–27 Wage Tables (+1 level shift).\n"
        "Model: PERM offered wage compounded +3%/yr over 3 yrs vs. renewal floor (2027: 0% extra, 2028: +3%, 2029: +3%/yr x 3); base salary only.",
        ha="center", fontsize=8.1, color="#475569", style="italic",
    )
    plt.tight_layout(rect=[0, 0.055, 1, 0.93])
    out = CHART_DIR / "07_perm_backlog_2027_impact.png"
    fig.savefig(out, dpi=220)
    plt.close(fig)
    print(f"\nSaved chart: {out}")


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        years = [
            r[0]
            for r in conn.execute("SELECT DISTINCT fiscal_year FROM perm_cases WHERE is_clean_eval = 1 ORDER BY fiscal_year")
        ]
        if not years:
            print("No evaluated rows found in perm_cases.")
            return

        print("=" * 114)
        print("PERM GREEN-CARD QUEUE IMPACT BY FISCAL YEAR (INDIA & CHINA H-1B, +3%/YR RAISES, +1 LEVEL SHIFT)")
        print("=" * 114)
        print(f"{'Fiscal Year':14s} | {'All Clean':>9s} | {'India H1B':>9s} | {'Ind TO%':>8s} | {'Ind FR%':>8s} | {'China H1B':>9s} | {'Chn TO%':>8s} | {'Chn FR%':>8s} | {'Exact TO%':>9s}")
        print("-" * 114)
        for y in years:
            all_s = summarize_slice(conn, f"fiscal_year = {y}")
            ind_s = summarize_slice(conn, f"fiscal_year = {y} AND class_of_admission = 'H-1B' AND country_of_citizenship = 'INDIA'")
            chn_s = summarize_slice(conn, f"fiscal_year = {y} AND class_of_admission = 'H-1B' AND country_of_citizenship = 'CHINA'")
            ex_s = summarize_slice(conn, f"fiscal_year = {y} AND class_of_admission = 'H-1B' AND country_of_citizenship IN ('INDIA','CHINA') AND has_wage_to = 0")
            print(
                f"FY {y} -> {y+3}  | {all_s['n']:9,d} | {ind_s['n']:9,d} | {ind_s['f3']:7.2f}% | {ind_s['ff3']:7.2f}% | "
                f"{chn_s['n']:9,d} | {chn_s['f3']:7.2f}% | {chn_s['ff3']:7.2f}% | {ex_s['f3']:8.2f}%"
            )

        print("\n" + "=" * 114)
        print(f"COMBINED PERM SUMMARY (FY {years[0]}-{years[-1]})")
        print("=" * 114)
        print(f"{'Cohort':40s} | {'Workers':>8s} | {'Flat 0%':>8s} | {'+3%/yr TO':>9s} | {'+5%/yr TO':>9s} | {'+3% FROM':>9s} | {'% Ranged':>8s}")
        print("-" * 114)
        slices = [
            ("All Clean OEWS PERM", "1=1"),
            ("All H-1B PERM Beneficiaries", "class_of_admission = 'H-1B'"),
            ("  ├─ India H-1B (EB-2/EB-3 Queue)", "class_of_admission = 'H-1B' AND country_of_citizenship = 'INDIA'"),
            ("  ├─ China H-1B (EB-2/EB-3 Queue)", "class_of_admission = 'H-1B' AND country_of_citizenship = 'CHINA'"),
            ("  └─ Rest of World H-1B", "class_of_admission = 'H-1B' AND country_of_citizenship NOT IN ('INDIA','CHINA')"),
            ("India + China H-1B Combined", "class_of_admission = 'H-1B' AND country_of_citizenship IN ('INDIA','CHINA')"),
            ("  ├─ Exact-Salary Only (no WAGE_TO)", "class_of_admission = 'H-1B' AND country_of_citizenship IN ('INDIA','CHINA') AND has_wage_to = 0"),
            ("  ├─ Levels I-III Only (no Syn V)", "class_of_admission = 'H-1B' AND country_of_citizenship IN ('INDIA','CHINA') AND pw_wage_level IN ('I','II','III')"),
            ("  ├─ Level IV Only (Syn V)", "class_of_admission = 'H-1B' AND country_of_citizenship IN ('INDIA','CHINA') AND pw_wage_level = 'IV'"),
            ("  ├─ Master's+ Required (EB-2 proxy)", "class_of_admission = 'H-1B' AND country_of_citizenship IN ('INDIA','CHINA') AND minimum_education IN (\"Master's\", 'Doctorate')"),
            ("  └─ Bachelor's Required (EB-3 proxy)", "class_of_admission = 'H-1B' AND country_of_citizenship IN ('INDIA','CHINA') AND minimum_education = \"Bachelor's\""),
        ]
        for lbl, w in slices:
            s = summarize_slice(conn, w)
            if s["n"]:
                print(
                    f"{lbl:40s} | {s['n']:8,d} | {s['f0']:7.2f}% | {s['f3']:8.2f}% | "
                    f"{s['f5']:8.2f}% | {s['ff3']:8.2f}% | {s['ranged']:7.1f}%"
                )

        make_chart(conn, years)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
