"""Analyze and chart employers and occupations with the highest and lowest 2029 prevailing wage failure rates.

Cohort: lca_individuals_2029 (360,301 clean individual FY 2026 H-1B workers).
Generates:
  - charts/04_employer_failure_rates.png
  - charts/05_occupation_failure_rates.png
"""

from __future__ import annotations

import argparse
import re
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

EMPLOYER_MIN_N_SINGLE = 500
OCCUPATION_MIN_N_SINGLE = 1000
TOP_K = 10

# Clean display overrides for ALL-CAPS / verbose legal employer names
EMPLOYER_DISPLAY_OVERRIDES = {
    "COGNIZANT TECHNOLOGY SOLUTIONS US CORP": "Cognizant Technology Solutions",
    "GP TECHNOLOGIES LLC": "GP Technologies LLC",
    "RANDSTAD DIGITAL, LLC": "Randstad Digital LLC",
    "INFINITE COMPUTER SOLUTIONS, INC.": "Infinite Computer Solutions",
    "COMPUNNEL SOFTWARE GROUP, INC": "Compunnel Software Group",
    "LTIMINDTREE LIMITED": "LTIMindtree Limited",
    "CVS SHARED SERVICES RESOURCES LLC": "CVS Shared Services Resources",
    "TECH MAHINDRA (AMERICAS), INC": "Tech Mahindra (Americas)",
    "HCL AMERICA INC": "HCL America Inc.",
    "CAPGEMINI AMERICA INC": "Capgemini America Inc.",
    "INFOSYS LIMITED": "Infosys Limited",
    "CITIBANK, N.A.": "Citibank, N.A.",
    "META PLATFORMS, INC": "Meta Platforms, Inc.",
    "BYTEDANCE INC.": "ByteDance Inc.",
    "TATA CONSULTANCY SERVICES LIMITED": "Tata Consultancy Services",
    "WAL-MART ASSOCIATES, INC.": "Walmart Associates, Inc.",
    "FORD MOTOR COMPANY": "Ford Motor Company",
    "INTEL CORPORATION": "Intel Corporation",
    "NVIDIA CORPORATION": "NVIDIA Corporation",
    "BOSTON CONSULTING GROUP, INC.": "Boston Consulting Group",
    "APPLE INC.": "Apple Inc.",
    "CAPITAL ONE SERVICES, LLC": "Capital One Services, LLC",
    "DELOITTE CONSULTING LLP": "Deloitte Consulting LLP",
    "AMAZON DATA SERVICES, INC.": "Amazon Data Services, Inc.",
}

ACRONYMS = {"LLC", "LLP", "INC", "US", "U.S.", "USA", "N.A.", "GP", "CVS", "HCL", "NVIDIA", "IBM", "IT"}


def clean_employer_name(raw_upper: str, raw_sample: str) -> str:
    if raw_upper in EMPLOYER_DISPLAY_OVERRIDES:
        return EMPLOYER_DISPLAY_OVERRIDES[raw_upper]
    # If sample already has mixed case, use it directly
    if raw_sample and raw_sample != raw_sample.upper():
        return raw_sample.strip()
    words = raw_upper.split()
    out = []
    for w in words:
        stripped = w.strip(".,()")
        if stripped in ACRONYMS:
            out.append(w)
        else:
            out.append(w.capitalize())
    return " ".join(out)


def clean_soc_title(raw_title: str) -> str:
    s = raw_title.strip()
    if s == s.upper():
        small = {"and", "or", "of", "the", "in", "for", "except", "all", "other"}
        parts = s.split()
        titled = []
        for i, w in enumerate(parts):
            lw = w.lower()
            if i > 0 and lw.strip(",") in small:
                titled.append(lw)
            else:
                titled.append(re.sub(r"([a-zA-Z]+)", lambda m: m.group(1).capitalize(), lw))
        s = " ".join(titled)
    # Shorten a few very long official BLS SOC titles for clean chart labels
    replacements = [
        ("Architects, Except Landscape and Naval", "Architects (Excl. Landscape/Naval)"),
        ("Medical Scientists, Except Epidemiologists", "Medical Scientists (Excl. Epidemiol.)"),
        ("Computer and Information Research Scientists", "Computer & Info. Research Scientists"),
        ("Electronics Engineers, Except Computer", "Electronics Engineers (Excl. Computer)"),
        ("Medical and Clinical Laboratory Technologists", "Medical & Clinical Lab Technologists"),
        ("Elementary School Teachers, Except Special Education", "Elementary School Teachers"),
    ]
    for old, new in replacements:
        if s.lower() == old.lower():
            return new
    if len(s) > 38:
        return s[:36].rstrip() + "…"
    return s


def year_where(conn: sqlite3.Connection, year_arg: str) -> tuple[str, str, int, int]:
    if year_arg == "all":
        years = [r[0] for r in conn.execute("SELECT DISTINCT fiscal_year FROM lca_individuals ORDER BY fiscal_year")]
        if len(years) == 1:
            year_arg = str(years[0])
        else:
            mult = len(years)
            return (
                "(fiscal_year = 2026 OR renews_after_feb2027 = 1)",
                f"FY {years[0]}–{years[-1]}",
                EMPLOYER_MIN_N_SINGLE * mult,
                OCCUPATION_MIN_N_SINGLE * mult,
            )
    y = int(year_arg)
    scope = "fiscal_year = 2026" if y == 2026 else f"fiscal_year = {y} AND renews_after_feb2027 = 1"
    return scope, f"FY {y}", EMPLOYER_MIN_N_SINGLE, OCCUPATION_MIN_N_SINGLE


def query_employers(conn: sqlite3.Connection, scope_sql: str, min_n: int) -> tuple[list[dict], list[dict], int, float]:
    overall = conn.execute(
        f"SELECT COUNT(*) AS n, AVG(fails_renewal_3pct_merit) * 100.0 AS pct FROM lca_individuals WHERE {scope_sql}"
    ).fetchone()
    rows = conn.execute(
        f"""
        SELECT
            UPPER(TRIM(employer_name)) AS emp_key,
            MAX(employer_name) AS sample_name,
            COUNT(*) AS workers,
            SUM(fails_renewal_3pct_merit) AS failing,
            AVG(fails_renewal_3pct_merit) * 100.0 AS fail_pct,
            AVG(has_wage_to) * 100.0 AS ranged_pct
        FROM lca_individuals
        WHERE {scope_sql}
          AND employer_name IS NOT NULL AND TRIM(employer_name) != ''
        GROUP BY UPPER(TRIM(employer_name))
        HAVING COUNT(*) >= ?
        ORDER BY fail_pct DESC, workers DESC
        """,
        (min_n,),
    ).fetchall()

    items = [
        {
            "label": clean_employer_name(r["emp_key"], r["sample_name"]),
            "workers": r["workers"],
            "failing": r["failing"],
            "fail_pct": r["fail_pct"],
            "ranged_pct": r["ranged_pct"],
        }
        for r in rows
    ]
    highest = items[:TOP_K]
    lowest = list(reversed(items[-TOP_K:]))  # lowest fail rate at top of panel
    return highest, lowest, len(items), overall["pct"]


def query_occupations(conn: sqlite3.Connection, scope_sql: str, min_n: int) -> tuple[list[dict], list[dict], int, float]:
    overall = conn.execute(
        f"SELECT COUNT(*) AS n, AVG(fails_renewal_3pct_merit) * 100.0 AS pct FROM lca_individuals WHERE {scope_sql}"
    ).fetchone()
    rows = conn.execute(
        f"""
        SELECT
            soc_code,
            UPPER(TRIM(soc_title)) AS title_key,
            MAX(soc_title) AS sample_title,
            COUNT(*) AS workers,
            SUM(fails_renewal_3pct_merit) AS failing,
            AVG(fails_renewal_3pct_merit) * 100.0 AS fail_pct
        FROM lca_individuals
        WHERE {scope_sql}
          AND soc_code IS NOT NULL AND soc_title IS NOT NULL
        GROUP BY soc_code, UPPER(TRIM(soc_title))
        HAVING COUNT(*) >= ?
        ORDER BY fail_pct DESC, workers DESC
        """,
        (min_n,),
    ).fetchall()

    items = [
        {
            "soc_code": r["soc_code"],
            "label": f"{clean_soc_title(r['sample_title'])} ({r['soc_code']})",
            "workers": r["workers"],
            "failing": r["failing"],
            "fail_pct": r["fail_pct"],
        }
        for r in rows
    ]
    highest = items[:TOP_K]
    lowest = list(reversed(items[-TOP_K:]))  # lowest fail rate at top of panel
    return highest, lowest, len(items), overall["pct"]


def plot_two_panel_barh(
    highest: list[dict],
    lowest: list[dict],
    overall_pct: float,
    suptitle: str,
    left_title: str,
    right_title: str,
    footnote: str,
    out_path: Path,
    mark_ranged: bool = False,
) -> None:
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": "#CBD5E1"})

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16.8, 7.0))
    fig.patch.set_facecolor("white")

    panels = [
        (ax1, highest, CORAL, left_title, 134),
        (ax2, lowest, TEAL, right_title, 105),
    ]

    for ax, data, color, title, xlim_max in panels:
        ax.set_facecolor(LIGHT_BG)
        ax.grid(axis="x", color=GRID_COLOR, linestyle="--", linewidth=0.8, zorder=0)
        ax.set_axisbelow(True)

        y = np.arange(len(data))
        vals = [d["fail_pct"] for d in data]
        labels = [
            f"{d['label']}{' *' if (mark_ranged and d.get('ranged_pct', 0) >= 80) else ''}"
            for d in data
        ]

        bars = ax.barh(y, vals, height=0.60, color=color, zorder=3)
        ax.axvline(overall_pct, color=NAVY, linestyle="--", linewidth=1.3, zorder=4)
        ax.text(
            overall_pct,
            -0.78,
            f"Cohort avg: {overall_pct:.1f}%",
            fontsize=8.4,
            fontweight="bold",
            color=NAVY,
            va="center",
            ha="center",
            bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor=NAVY, alpha=0.95),
            zorder=5,
        )

        for bar, d in zip(bars, data):
            v = d["fail_pct"]
            ax.text(
                v + 1.4,
                bar.get_y() + bar.get_height() / 2,
                f"{v:.1f}%  (n={d['workers']:,})",
                va="center",
                ha="left",
                fontsize=8.6,
                fontweight="bold",
                color="#0F172A",
                bbox=dict(boxstyle="square,pad=0.08", facecolor=LIGHT_BG, edgecolor="none", alpha=0.88),
                zorder=5,
            )

        ax.set_yticks(y)
        ax.set_yticklabels(labels, fontsize=9.1, fontweight="bold", color="#1E293B")
        ax.set_ylim(len(data) - 0.35, -1.15)
        ax.set_xlim(0, xlim_max)
        ax.set_xticks([0, 20, 40, 60, 80, 100])
        ax.xaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
        ax.set_xlabel("% Failing Projected Renewal Prevailing Wage Floor", fontsize=10, fontweight="bold", color="#1E293B")
        ax.set_title(title, fontsize=11.5, fontweight="bold", color=NAVY, pad=12)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    fig.suptitle(suptitle, fontsize=13.8, fontweight="bold", color="#0F172A", y=0.975)
    fig.text(0.5, 0.014, footnote, ha="center", fontsize=8.4, color="#475569", style="italic")
    plt.tight_layout(rect=[0, 0.055, 1, 0.93], w_pad=2.5)
    fig.savefig(out_path, dpi=220)
    plt.close(fig)
    print(f"Saved chart: {out_path}")


def print_table(title: str, rows: list[dict], show_ranged: bool = False) -> None:
    print("=" * 94)
    print(title)
    print("=" * 94)
    if show_ranged:
        print(f"{'Name':42s} | {'Workers':>8s} | {'Failing':>8s} | {'Fail %':>7s} | {'% Ranged':>8s}")
        print("-" * 94)
        for d in rows:
            print(
                f"{d['label'][:42]:42s} | {d['workers']:8,d} | {d['failing']:8,d} | "
                f"{d['fail_pct']:6.1f}% | {d['ranged_pct']:7.1f}%"
            )
    else:
        print(f"{'Occupation':50s} | {'Workers':>8s} | {'Failing':>8s} | {'Fail %':>7s}")
        print("-" * 94)
        for d in rows:
            print(f"{d['label'][:50]:50s} | {d['workers']:8,d} | {d['failing']:8,d} | {d['fail_pct']:6.1f}%")
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze employer and occupation prevailing wage failure rates.")
    parser.add_argument("--year", choices=["2024", "2025", "2026", "all"], default="all")
    args = parser.parse_args()

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        scope_sql, yr_label, emp_min_n, occ_min_n = year_where(conn, args.year)
        emp_hi, emp_lo, emp_total, overall_pct = query_employers(conn, scope_sql, emp_min_n)
        occ_hi, occ_lo, occ_total, _ = query_occupations(conn, scope_sql, occ_min_n)

        print_table(f"TOP {TOP_K} HIGHEST FAILURE-RATE EMPLOYERS ({yr_label}, n >= {emp_min_n:,}, {emp_total} qualifying)", emp_hi, show_ranged=True)
        print_table(f"TOP {TOP_K} LOWEST FAILURE-RATE EMPLOYERS ({yr_label}, n >= {emp_min_n:,}, {emp_total} qualifying)", emp_lo, show_ranged=True)
        print_table(f"TOP {TOP_K} HIGHEST FAILURE-RATE OCCUPATIONS ({yr_label}, n >= {occ_min_n:,}, {occ_total} qualifying)", occ_hi)
        print_table(f"TOP {TOP_K} LOWEST FAILURE-RATE OCCUPATIONS ({yr_label}, n >= {occ_min_n:,}, {occ_total} qualifying)", occ_lo)

        plot_two_panel_barh(
            highest=emp_hi,
            lowest=emp_lo,
            overall_pct=overall_pct,
            suptitle=f"H-1B Prevailing Wage Failure Rates by Employer ({yr_label} Individual Renewals, n >= {emp_min_n:,})",
            left_title=f"Highest Failure Rates (Top {TOP_K} of {emp_total} Employers)",
            right_title=f"Lowest Failure Rates (Bottom {TOP_K} of {emp_total} Employers)",
            footnote=(
                f"Source: DOL {yr_label} Certified H-1B LCAs (clean individual renewals ≥ Feb 9, 2027; case-insensitive employer grouping) & OFLC 2026–27 Wage Tables.\n"
                "Model: +1 wage-level shift + 3%/yr merit raises, evaluated conservatively at WAGE_TO. "
                "* >=80% of employer's LCAs list a salary range (wide ranges can lower WAGE_TO failure rates)."
            ),
            out_path=CHART_DIR / "04_employer_failure_rates.png",
            mark_ranged=True,
        )

        plot_two_panel_barh(
            highest=occ_hi,
            lowest=occ_lo,
            overall_pct=overall_pct,
            suptitle=f"H-1B Prevailing Wage Failure Rates by Occupation ({yr_label} Individual Renewals, n >= {occ_min_n:,})",
            left_title=f"Highest Failure Rates (Top {TOP_K} of {occ_total})",
            right_title=f"Lowest Failure Rates (Bottom {TOP_K} of {occ_total})",
            footnote=(
                f"Source: DOL {yr_label} Certified H-1B LCAs (clean individual renewals ≥ Feb 9, 2027; grouped by SOC code & title) & OFLC 2026–27 Wage Tables.\n"
                "Model: +1 wage-level shift + 3%/yr merit raises, evaluated conservatively at WAGE_TO (fallback WAGE_FROM)."
            ),
            out_path=CHART_DIR / "05_occupation_failure_rates.png",
            mark_ranged=False,
        )
    finally:
        conn.close()


if __name__ == "__main__":
    main()
