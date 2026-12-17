"""Analyze H-1B renewal shortfall quartiles across FY 2024-2026 (or a single fiscal year).

Usage:
    python analysis/analyze_quartiles.py                # Default: all loaded years pooled (FY 2024-2026)
    python analysis/analyze_quartiles.py --year 2024    # FY 2024 -> 2027 renewals (>= Feb 9, 2027)
    python analysis/analyze_quartiles.py --year 2025    # FY 2025 -> 2028 renewals (>= Feb 9, 2027)
    python analysis/analyze_quartiles.py --year 2026    # FY 2026 -> 2029 renewals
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
LIGHT_BG = "#F8FAFC"
GRID_COLOR = "#E2E8F0"


def resolve_scope(conn: sqlite3.Connection, year_arg: str) -> tuple[str, str, str, str]:
    if year_arg == "all":
        years = [r[0] for r in conn.execute("SELECT DISTINCT fiscal_year FROM lca_individuals ORDER BY fiscal_year")]
        if len(years) == 1:
            year_arg = str(years[0])
        else:
            yr_span = f"FY {years[0]}–{years[-1]}"
            ren_span = f"{years[0]+3}–{years[-1]+3}"
            return (
                "(fiscal_year = 2026 OR renews_after_feb2027 = 1)",
                yr_span,
                ren_span,
                "02_renewal_shortfall_quartiles.png",
            )

    y = int(year_arg)
    scope = "fiscal_year = 2026" if y == 2026 else f"fiscal_year = {y} AND renews_after_feb2027 = 1"
    return scope, f"FY {y}", str(y + 3), f"02_fy{y}_{y+3}_shortfall_quartiles.png"


def get_quartile_stats(conn: sqlite3.Connection, base_scope: str, extra_where: str) -> tuple[int, int, list[dict]]:
    where = f"({base_scope}) AND ({extra_where})"
    tot = conn.execute(f"SELECT COUNT(*) FROM lca_individuals WHERE {where}").fetchone()[0]
    fail = conn.execute(
        f"SELECT COUNT(*) FROM lca_individuals WHERE {where} AND fails_renewal_3pct_merit = 1"
    ).fetchone()[0]

    rows = conn.execute(
        f"""
        WITH ranked AS (
            SELECT
                total_raise_pct_needed AS tot_r,
                annual_cagr_pct_needed AS cagr,
                dollar_gap_after_3pct AS gap,
                NTILE(4) OVER (ORDER BY total_raise_pct_needed) AS quartile
            FROM lca_individuals
            WHERE {where} AND fails_renewal_3pct_merit = 1
        )
        SELECT
            quartile,
            COUNT(*) AS workers,
            MIN(tot_r) AS min_tot,
            MAX(tot_r) AS max_tot,
            MIN(cagr) AS min_cagr,
            MAX(cagr) AS max_cagr
        FROM ranked
        GROUP BY quartile
        ORDER BY quartile
        """
    ).fetchall()

    med_rows = conn.execute(
        f"""
        WITH ranked AS (
            SELECT
                total_raise_pct_needed AS tot_r,
                annual_cagr_pct_needed AS cagr,
                dollar_gap_after_3pct AS gap,
                NTILE(4) OVER (ORDER BY total_raise_pct_needed) AS quartile
            FROM lca_individuals
            WHERE {where} AND fails_renewal_3pct_merit = 1
        ),
        numbered AS (
            SELECT
                quartile, tot_r, cagr, gap,
                ROW_NUMBER() OVER (PARTITION BY quartile ORDER BY tot_r) AS rn,
                COUNT(*) OVER (PARTITION BY quartile) AS cnt
            FROM ranked
        )
        SELECT quartile, tot_r AS med_tot, cagr AS med_cagr, gap AS med_gap
        FROM numbered
        WHERE rn = (cnt + 1) / 2
        ORDER BY quartile
        """
    ).fetchall()
    med_map = {r["quartile"]: r for r in med_rows}

    out = []
    for r in rows:
        q = r["quartile"]
        m = med_map[q]
        out.append({
            "quartile": q,
            "workers": r["workers"],
            "min_tot": r["min_tot"],
            "max_tot": r["max_tot"],
            "med_tot": m["med_tot"],
            "min_cagr": r["min_cagr"],
            "max_cagr": r["max_cagr"],
            "med_cagr": m["med_cagr"],
            "med_gap": m["med_gap"],
        })
    return tot, fail, out


def make_chart(
    yr_span: str,
    ren_span: str,
    out_name: str,
    tot_all: int,
    fail_all: int,
    q_all: list[dict],
    tot_ext: int,
    fail_ext: int,
    q_ext: list[dict],
) -> None:
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": "#CBD5E1"})

    fig, ax = plt.subplots(figsize=(11.4, 6.5))
    fig.patch.set_facecolor("white")

    q_labels = [
        "Quartile 1\n(Smallest Gap\n25% of Failing)",
        "Quartile 2\n(Moderate Gap\n25% of Failing)",
        "Quartile 3\n(Large Gap\n25% of Failing)",
        "Quartile 4\n(Largest Gap\n25% of Failing)",
    ]
    x = np.arange(4)
    w = 0.34

    ax.set_facecolor(LIGHT_BG)
    ax.grid(axis="y", color=GRID_COLOR, linestyle="--", linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)

    all_tot_med = [d["med_tot"] for d in q_all]
    ext_tot_med = [d["med_tot"] for d in q_ext]

    b1 = ax.bar(x - w / 2, all_tot_med, w, color=NAVY, label=f"All Failing Individuals (n={fail_all:,})", zorder=3)
    b2 = ax.bar(x + w / 2, ext_tot_med, w, color=CORAL, label=f"Failing Pure Extensions (n={fail_ext:,})", zorder=3)

    ax.axhline(9.27, color=TEAL, linestyle="--", linewidth=1.8, zorder=4)
    ax.text(
        0.02, 9.27, " Normal 3%/yr raises over 3 years = +9.3% ",
        fontsize=9.2, fontweight="bold", color=TEAL, va="center", ha="left",
        bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor=TEAL, alpha=0.95),
        zorder=5,
    )

    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax.text(
                bar.get_x() + bar.get_width() / 2, h + 0.9, f"{h:.1f}%",
                ha="center", va="bottom", fontsize=10.5, fontweight="bold", color="#0F172A",
            )

    ax.set_xticks(x)
    ax.set_xticklabels(q_labels, fontsize=10, fontweight="bold")
    ax.set_ylabel("Median Total 3-Year Base-Salary Raise Needed (%)", fontsize=11, fontweight="bold", color="#1E293B")
    ax.set_ylim(0, max(all_tot_med) + 10.0)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax.legend(loc="upper left", frameon=True, facecolor="white", edgecolor=GRID_COLOR, fontsize=10)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    ax.set_title(
        f"Median Total 3-Year Base-Salary Raise Needed to Clear {ren_span} Prevailing Wage Floors (by Shortfall Quartile)",
        fontsize=11.0, fontweight="bold", color=NAVY, pad=12,
    )
    fig.suptitle(
        f"{fail_all/tot_all*100:.1f}% of {yr_span} Individual H-1B Renewals ({fail_ext/tot_ext*100:.1f}% of Extensions) Fail {ren_span} Wage Floors",
        fontsize=12.4, fontweight="bold", color="#0F172A", y=0.97,
    )
    fig.text(
        0.5, 0.015,
        f"Source: DOL {yr_span} Certified H-1B LCAs ({tot_all:,} clean single-worker, full-time, OEWS, single-metro renewals ≥ Feb 9, 2027) & OFLC 2026–27 Wage Tables.\n"
        "Model: +1 wage-level shift vs. 2027 (0% extra), 2028 (+3%), and 2029 (+3%/yr x 3) floors; ranged LCAs evaluated conservatively at WAGE_TO.",
        ha="center", fontsize=8.1, color="#475569", style="italic",
    )
    plt.tight_layout(rect=[0, 0.06, 1, 0.93])
    out_path = CHART_DIR / out_name
    fig.savefig(out_path, dpi=220)
    plt.close(fig)
    print(f"\nSaved chart: {out_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze 3-year shortfall quartiles across fiscal years.")
    parser.add_argument("--year", choices=["2024", "2025", "2026", "all"], default="all")
    args = parser.parse_args()

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        base_scope, yr_span, ren_span, out_name = resolve_scope(conn, args.year)
        tot_all, fail_all, q_all = get_quartile_stats(conn, base_scope, "1=1")
        tot_ext, fail_ext, q_ext = get_quartile_stats(conn, base_scope, "is_pure_extension = 1")

        for title, tot, fail, qs in [
            (f"ALL {yr_span} -> {ren_span} INDIVIDUALS ({tot_all:,} total)", tot_all, fail_all, q_all),
            (f"PURE {yr_span} -> {ren_span} EXTENSIONS ONLY ({tot_ext:,} total)", tot_ext, fail_ext, q_ext),
        ]:
            print("=" * 108)
            print(f"{title} — FAILING WITH 3%/YR RAISES: {fail:,} / {tot:,} ({fail/tot*100:.2f}%)")
            print("=" * 108)
            print(
                f"{'Quartile (25% of failing each)':30s} | {'Workers':>8s} | {'Total 3-Yr Raise Range':>22s} | "
                f"{'Med 3-Yr':>8s} | {'Annual Raise Range':>18s} | {'Med/Yr':>7s} | {'Med Gap*':>12s}"
            )
            print("-" * 108)
            for d in qs:
                lbl = f"Q{d['quartile']} ({['Smallest gap','Moderate gap','Large gap','Largest gap'][d['quartile']-1]})"
                tot_rng = f"{d['min_tot']:.1f}% – {d['max_tot']:.1f}%"
                cagr_rng = f"{d['min_cagr']:.1f}% – {d['max_cagr']:.1f}%"
                print(
                    f"{lbl:30s} | {d['workers']:8,d} | {tot_rng:>22s} | {d['med_tot']:7.1f}% | "
                    f"{cagr_rng:>18s} | {d['med_cagr']:6.1f}% | ${d['med_gap']:11,.0f}"
                )
            print("*Med Gap = remaining annual dollar shortfall at renewal AFTER assuming 3%/yr merit raises.\n")

        make_chart(yr_span, ren_span, out_name, tot_all, fail_all, q_all, tot_ext, fail_ext, q_ext)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
