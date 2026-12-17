"""Analyze 2029 H-1B LCA failures assuming a 3%/yr merit raise, broken into 4 shortfall quartiles."""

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
AMBER = "#D97706"
LIGHT_BG = "#F8FAFC"
GRID_COLOR = "#E2E8F0"


def get_quartile_stats(conn: sqlite3.Connection, where_clause: str) -> tuple[int, int, list[dict]]:
    tot = conn.execute(f"SELECT COUNT(*) FROM lca_individuals WHERE fiscal_year = 2026 AND ({where_clause})").fetchone()[0]
    fail = conn.execute(
        f"SELECT COUNT(*) FROM lca_individuals WHERE fiscal_year = 2026 AND ({where_clause}) AND fails_renewal_3pct_merit = 1"
    ).fetchone()[0]

    rows = conn.execute(
        f"""
        WITH ranked AS (
            SELECT
                total_raise_pct_needed AS total_raise_pct_2029,
                annual_cagr_pct_needed AS annual_cagr_pct_2029,
                dollar_gap_after_3pct AS gap_after_3pct_merit,
                NTILE(4) OVER (ORDER BY total_raise_pct_needed) AS quartile
            FROM lca_individuals
            WHERE fiscal_year = 2026
              AND ({where_clause})
              AND fails_renewal_3pct_merit = 1
        )
        SELECT
            quartile,
            COUNT(*) AS workers,
            MIN(total_raise_pct_2029) AS min_tot,
            MAX(total_raise_pct_2029) AS max_tot,
            AVG(total_raise_pct_2029) AS avg_tot,
            MIN(annual_cagr_pct_2029) AS min_cagr,
            MAX(annual_cagr_pct_2029) AS max_cagr,
            AVG(annual_cagr_pct_2029) AS avg_cagr,
            AVG(gap_after_3pct_merit) AS avg_gap_after_3pct
        FROM ranked
        GROUP BY quartile
        ORDER BY quartile
        """
    ).fetchall()

    # Also compute exact medians per quartile
    med_rows = conn.execute(
        f"""
        WITH ranked AS (
            SELECT
                total_raise_pct_needed AS total_raise_pct_2029,
                annual_cagr_pct_needed AS annual_cagr_pct_2029,
                dollar_gap_after_3pct AS gap_after_3pct_merit,
                NTILE(4) OVER (ORDER BY total_raise_pct_needed) AS quartile
            FROM lca_individuals
            WHERE fiscal_year = 2026
              AND ({where_clause})
              AND fails_renewal_3pct_merit = 1
        ),
        numbered AS (
            SELECT
                quartile,
                total_raise_pct_2029,
                annual_cagr_pct_2029,
                gap_after_3pct_merit,
                ROW_NUMBER() OVER (PARTITION BY quartile ORDER BY total_raise_pct_2029) AS rn,
                COUNT(*) OVER (PARTITION BY quartile) AS cnt
            FROM ranked
        )
        SELECT
            quartile,
            total_raise_pct_2029 AS med_tot,
            annual_cagr_pct_2029 AS med_cagr,
            gap_after_3pct_merit AS med_gap_after_3pct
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
            "avg_gap_after_3pct": r["avg_gap_after_3pct"],
            "med_gap_after_3pct": m["med_gap_after_3pct"],
        })
    return tot, fail, out


def make_chart(tot_all: int, fail_all: int, q_all: list[dict], tot_ext: int, fail_ext: int, q_ext: list[dict]) -> None:
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": "#CBD5E1"})

    fig, ax = plt.subplots(figsize=(11.2, 6.5))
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

    # Reference line: normal 3%/yr compounded 3 years = +9.3%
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
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.9, f"{h:.1f}%",
                    ha="center", va="bottom", fontsize=10.5, fontweight="bold", color="#0F172A")

    ax.set_xticks(x)
    ax.set_xticklabels(q_labels, fontsize=10, fontweight="bold")
    ax.set_ylabel("Median Total 3-Year Base-Salary Raise Needed (%)", fontsize=11, fontweight="bold", color="#1E293B")
    ax.set_ylim(0, max(all_tot_med) + 9.5)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax.legend(loc="upper left", frameon=True, facecolor="white", edgecolor=GRID_COLOR, fontsize=10)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    ax.set_title(
        "Median Total 3-Year Base-Salary Raise Needed to Clear 2029 Prevailing Wage Floors (by Shortfall Quartile)",
        fontsize=11.3, fontweight="bold", color=NAVY, pad=12,
    )
    fig.suptitle(
        f"{fail_all/tot_all*100:.1f}% of Individual H-1B Workers ({fail_ext/tot_ext*100:.1f}% of Extensions) Fail Projected 2029 Prevailing Wage Floors",
        fontsize=12.6, fontweight="bold", color="#0F172A", y=0.97,
    )
    fig.text(
        0.5, 0.015,
        f"Source: DOL FY 2026 Certified H-1B LCAs ({tot_all:,} single-worker, full-time, OEWS, single-metro cases) & OFLC 2026–27 Wage Tables.\n"
        "Model: +1 wage-level shift + 3%/yr inflation compounded 3 years (2026→2029); ranged LCAs evaluated conservatively at WAGE_TO.",
        ha="center", fontsize=8.3, color="#475569", style="italic",
    )
    plt.tight_layout(rect=[0, 0.06, 1, 0.93])
    out_path = CHART_DIR / "03_2029_quartiles_3pct_merit.png"
    fig.savefig(out_path, dpi=220)
    plt.close(fig)
    print(f"\nSaved chart: {out_path}")


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        tot_all, fail_all, q_all = get_quartile_stats(conn, "1=1")
        tot_ext, fail_ext, q_ext = get_quartile_stats(conn, "is_pure_extension = 1")

        for title, tot, fail, qs in [
            (f"ALL INDIVIDUAL H-1B WORKERS ({tot_all:,} total)", tot_all, fail_all, q_all),
            (f"PURE H-1B EXTENSIONS ONLY ({tot_ext:,} total)", tot_ext, fail_ext, q_ext),
        ]:
            print("=" * 108)
            print(f"{title} — FAILING IN 2029 EVEN WITH 3%/YR MERIT RAISES: {fail:,} / {tot:,} ({fail/tot*100:.2f}%)")
            print("=" * 108)
            print(
                f"{'Quartile (25% of failing each)':30s} | {'Workers':>8s} | {'Total 3-Yr Raise Range':>22s} | "
                f"{'Med 3-Yr':>8s} | {'Annual Raise Range':>18s} | {'Med/Yr':>7s} | {'Med 2029 Gap*':>13s}"
            )
            print("-" * 108)
            for d in qs:
                lbl = f"Q{d['quartile']} ({['Smallest gap','Moderate gap','Large gap','Largest gap'][d['quartile']-1]})"
                tot_rng = f"{d['min_tot']:.1f}% – {d['max_tot']:.1f}%"
                cagr_rng = f"{d['min_cagr']:.1f}% – {d['max_cagr']:.1f}%"
                print(
                    f"{lbl:30s} | {d['workers']:8,d} | {tot_rng:>22s} | {d['med_tot']:7.1f}% | "
                    f"{cagr_rng:>18s} | {d['med_cagr']:6.1f}% | ${d['med_gap_after_3pct']:12,.0f}"
                )
            print("*Med 2029 Gap = remaining annual dollar shortfall in 2029 AFTER assuming 3%/yr merit raises.\n")

        make_chart(tot_all, fail_all, q_all, tot_ext, fail_ext, q_ext)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
