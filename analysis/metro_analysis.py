"""Analyze FY 2026 H-1B LCA +1 wage-level failure rates across 6 target U.S. metro areas."""

from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

DB_PATH = Path("data/lca_analysis.db")

# Standard CBSA / OFLC Area codes for the 6 target metros
# (Verified dynamically against oflc_geographies at runtime)
METRO_GROUPS = [
    ("Greater NYC (NY-NJ)", ["35620"]),
    ("Bay Area — Combined (SF + San Jose)", ["41860", "41940"]),
    ("  ├─ San Jose / South Bay, CA", ["41940"]),
    ("  └─ San Francisco–Oakland, CA", ["41860"]),
    ("Dallas–Fort Worth, TX", ["19100"]),
    ("Washington, DC Metro (DC-VA-MD-WV)", ["47900"]),
    ("Austin, TX", ["12420"]),
    ("Greater Philadelphia (PA-NJ-DE-MD)", ["37980"]),
]


def weighted_median(pairs: list[tuple[float, int]]) -> float:
    if not pairs:
        return 0.0
    pairs_sorted = sorted(pairs)
    total_w = sum(w for _, w in pairs_sorted)
    cum = 0
    for val, w in pairs_sorted:
        cum += w
        if cum >= total_w * 0.5:
            return val
    return pairs_sorted[-1][0]


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze H-1B LCA failure rates across 6 target U.S. metro areas.")
    parser.add_argument("--year", type=int, default=2026, choices=[2024, 2025, 2026])
    args = parser.parse_args()
    fy = args.year

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        print("=== VERIFIED OFLC AREA CODES ===")
        all_codes = sorted({code for _, codes in METRO_GROUPS for code in codes})
        placeholders = ",".join("?" * len(all_codes))
        for r in conn.execute(
            f"SELECT DISTINCT area_code, area_name FROM oflc_geographies WHERE area_code IN ({placeholders}) ORDER BY area_code",
            all_codes,
        ):
            print(f"  {r['area_code']} -> {r['area_name']}")

        print("\n" + "=" * 114)
        print(f"TARGET METRO ANALYSIS — FY {fy} CERTIFIED H-1B (EVALUATED ON PRIMARY WORKSITE METRO, +1 LEVEL SHIFT, WAGE_TO)")
        print("=" * 114)
        print(
            f"{'Metro Area':37s} | {'Eval Wkrs':>9s} | {'Fail Wkrs':>9s} | {'Fail %':>7s} | "
            f"{'Ext Wkrs':>8s} | {'Ext Fail%':>9s} | {'Q4 Fail%':>8s} | {'Med Raise':>9s} | {'Med Gap':>8s}"
        )
        print("-" * 114)

        for label, codes in METRO_GROUPS:
            ph = ",".join("?" * len(codes))
            agg = conn.execute(
                f"""
                SELECT
                    SUM(e.total_worker_positions) AS eval_w,
                    SUM(CASE WHEN e.fails_any_worksite = 1 THEN e.total_worker_positions ELSE 0 END) AS fail_w,
                    SUM(c.continued_employment) AS ext_w,
                    SUM(CASE WHEN e.fails_any_worksite = 1 THEN c.continued_employment ELSE 0 END) AS ext_fail_w,
                    SUM(CASE WHEN c.quarter = 'Q4' THEN e.total_worker_positions ELSE 0 END) AS q4_w,
                    SUM(CASE WHEN c.quarter = 'Q4' AND e.fails_any_worksite = 1 THEN e.total_worker_positions ELSE 0 END) AS q4_fail_w
                FROM lca_evaluation e
                JOIN lca_cases c ON c.case_number = e.case_number
                JOIN lca_worksites pw ON pw.case_number = e.case_number AND pw.is_primary = 1
                WHERE e.fiscal_year = {fy}
                  AND e.eval_status = 'evaluated'
                  AND pw.area_code IN ({ph})
                """,
                codes,
            ).fetchone()

            # Compute median raise % and dollar gap among failing cases in this metro
            fail_rows = conn.execute(
                f"""
                SELECT
                    e.total_worker_positions AS wkrs,
                    MAX((w.new_required_floor_annual - w.eval_wage_annual) * 100.0 / w.eval_wage_annual) AS pct_raise,
                    MAX(w.new_required_floor_annual - w.eval_wage_annual) AS dollar_gap
                FROM lca_evaluation e
                JOIN lca_worksites pw ON pw.case_number = e.case_number AND pw.is_primary = 1
                JOIN lca_worksites w ON w.case_number = e.case_number
                WHERE e.fiscal_year = {fy}
                  AND e.eval_status = 'evaluated'
                  AND e.fails_any_worksite = 1
                  AND pw.area_code IN ({ph})
                  AND w.fails_new_floor = 1
                  AND w.eval_wage_annual >= 10000
                GROUP BY e.case_number
                """,
                codes,
            ).fetchall()

            med_raise = weighted_median([(r["pct_raise"], r["wkrs"]) for r in fail_rows])
            med_gap = weighted_median([(r["dollar_gap"], r["wkrs"]) for r in fail_rows])

            ew = agg["eval_w"] or 0
            fw = agg["fail_w"] or 0
            ext_w = agg["ext_w"] or 0
            ext_fw = agg["ext_fail_w"] or 0
            q4_w = agg["q4_w"] or 0
            q4_fw = agg["q4_fail_w"] or 0

            print(
                f"{label:37s} | {ew:9,d} | {fw:9,d} | {fw/ew*100:6.2f}% | "
                f"{ext_w:8,d} | {ext_fw/ext_w*100:8.2f}% | {q4_fw/q4_w*100:7.2f}% | "
                f"{med_raise:8.1f}% | ${med_gap:7,.0f}"
            )

        # Also check non-OEWS share per metro (e.g. Bay Area / NYC use private surveys more often!)
        print("\n=== NON-OEWS (PRIVATE SURVEY / CBA) SHARE BY METRO ===")
        for label, codes in METRO_GROUPS:
            ph = ",".join("?" * len(codes))
            r = conn.execute(
                f"""
                SELECT
                    SUM(e.total_worker_positions) AS tot_w,
                    SUM(CASE WHEN e.eval_status = 'excluded_non_oews' THEN e.total_worker_positions ELSE 0 END) AS non_oews_w
                FROM lca_evaluation e
                JOIN lca_worksites pw ON pw.case_number = e.case_number AND pw.is_primary = 1
                WHERE e.fiscal_year = {fy}
                  AND pw.area_code IN ({ph})
                """,
                codes,
            ).fetchone()
            tot_w = r["tot_w"] or 1
            no_w = r["non_oews_w"] or 0
            print(f"  {label:37s}: {no_w:7,d} / {tot_w:8,d} workers ({no_w/tot_w*100:5.2f}% non-OEWS)")

    finally:
        conn.close()


if __name__ == "__main__":
    main()

