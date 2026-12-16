"""Validate key assumptions and compute required salary increase (%) distribution for failing LCAs."""

from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path("data/lca_analysis.db")


def weighted_percentiles(pairs: list[tuple[float, int]], percentiles: list[int]) -> dict[int, float]:
    """Compute weighted percentiles from sorted (value, weight) pairs."""
    total_w = sum(w for _, w in pairs)
    out: dict[int, float] = {}
    if total_w == 0:
        return {p: 0.0 for p in percentiles}
    cum = 0
    p_idx = 0
    sorted_ps = sorted(percentiles)
    for val, w in pairs:
        cum += w
        while p_idx < len(sorted_ps) and cum >= total_w * (sorted_ps[p_idx] / 100.0):
            out[sorted_ps[p_idx]] = val
            p_idx += 1
        if p_idx >= len(sorted_ps):
            break
    return out


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        print("=" * 84)
        print("A. ASSUMPTION VALIDATION STRESS TESTS")
        print("=" * 84)

        # 1. Q4 ONLY vs Q1-Q3 (Wage Year 2026-27 exact match check!)
        print("\n1) Quarter-by-Quarter Check (Q4 was filed under the EXACT same 7/2026-6/2027 wage table):")
        print(f"   {'Quarter':8s} | {'Eval Workers':>12s} | {'Fail Workers':>12s} | {'Fail %':>8s} | {'Ext Eval Wkrs':>13s} | {'Ext Fail %':>10s}")
        for r in conn.execute(
            """
            SELECT
                c.quarter,
                SUM(e.total_worker_positions) AS eval_w,
                SUM(CASE WHEN e.fails_any_worksite = 1 THEN e.total_worker_positions ELSE 0 END) AS fail_w,
                SUM(c.continued_employment) AS ext_eval_w,
                SUM(CASE WHEN e.fails_any_worksite = 1 THEN c.continued_employment ELSE 0 END) AS ext_fail_w
            FROM lca_evaluation e
            JOIN lca_cases c ON c.case_number = e.case_number
            WHERE e.eval_status = 'evaluated'
            GROUP BY c.quarter
            ORDER BY c.quarter
            """
        ):
            print(
                f"   {r['quarter']:8s} | {r['eval_w']:12,d} | {r['fail_w']:12,d} | {r['fail_w']/r['eval_w']*100:7.2f}% | "
                f"{r['ext_eval_w']:13,d} | {r['ext_fail_w']/r['ext_eval_w']*100:9.2f}%"
            )

        # 2. Full-time vs Part-time
        print("\n2) Full-Time vs. Part-Time Check:")
        for r in conn.execute(
            """
            SELECT
                c.full_time_position AS ft,
                COUNT(*) AS cases,
                SUM(e.total_worker_positions) AS eval_w,
                SUM(CASE WHEN e.fails_any_worksite = 1 THEN e.total_worker_positions ELSE 0 END) AS fail_w
            FROM lca_evaluation e
            JOIN lca_cases c ON c.case_number = e.case_number
            WHERE e.eval_status = 'evaluated'
            GROUP BY c.full_time_position
            """
        ):
            print(
                f"   FULL_TIME={r['ft']:3s} | {r['cases']:8,d} cases | {r['eval_w']:10,d} workers | "
                f"Fail: {r['fail_w']:10,d} ({r['fail_w']/r['eval_w']*100:5.2f}%)"
            )

        # 3. Single-worker LCAs vs Multi-worker (Blanket) LCAs
        print("\n3) Single-Worker LCAs (=1) vs. Multi-Worker LCAs (>1):")
        for r in conn.execute(
            """
            SELECT
                CASE WHEN e.total_worker_positions = 1 THEN '1 worker (individual)' ELSE '2+ workers (blanket)' END AS grp,
                COUNT(*) AS cases,
                SUM(e.total_worker_positions) AS eval_w,
                SUM(CASE WHEN e.fails_any_worksite = 1 THEN e.total_worker_positions ELSE 0 END) AS fail_w,
                SUM(c.continued_employment) AS ext_w,
                SUM(CASE WHEN e.fails_any_worksite = 1 THEN c.continued_employment ELSE 0 END) AS ext_fail_w
            FROM lca_evaluation e
            JOIN lca_cases c ON c.case_number = e.case_number
            WHERE e.eval_status = 'evaluated'
            GROUP BY grp
            """
        ):
            print(
                f"   {r['grp']:24s} | {r['cases']:8,d} cases | {r['eval_w']:10,d} wkrs (Fail {r['fail_w']/r['eval_w']*100:5.2f}%) | "
                f"Ext: {r['ext_w']:8,d} wkrs (Fail {r['ext_fail_w']/r['ext_w']*100:5.2f}%)"
            )

        # 4. Data sanity: How many matched worksites appear to fail their OWN current reported PREVAILING_WAGE?
        anom = conn.execute(
            """
            SELECT
                COUNT(*) AS total_ws,
                SUM(CASE WHEN eval_wage_annual < current_pw_annual - 1.0 THEN 1 ELSE 0 END) AS below_cur_pw,
                SUM(CASE WHEN eval_wage_annual < 10000 THEN 1 ELSE 0 END) AS below_10k
            FROM lca_worksites
            WHERE floor_lookup_status = 'matched'
            """
        ).fetchone()
        print("\n4) Data Hygiene / Annualization Sanity Check (Matched Worksites):")
        print(f"   Total matched worksites:                {anom['total_ws']:,}")
        print(f"   Offered wage < Current PW (-$1 tol):    {anom['below_cur_pw']:,} ({anom['below_cur_pw']/anom['total_ws']*100:.3f}%)")
        print(f"   Offered wage < $10,000/yr (likely typo): {anom['below_10k']:,} ({anom['below_10k']/anom['total_ws']*100:.3f}%)")

        # 5. Exclude Synthetic Level V (Levels I-III only)
        l13 = conn.execute(
            """
            SELECT
                SUM(e.total_worker_positions) AS eval_w,
                SUM(CASE WHEN e.fails_any_worksite = 1 THEN e.total_worker_positions ELSE 0 END) AS fail_w,
                SUM(c.continued_employment) AS ext_w,
                SUM(CASE WHEN e.fails_any_worksite = 1 THEN c.continued_employment ELSE 0 END) AS ext_fail_w
            FROM lca_evaluation e
            JOIN lca_cases c ON c.case_number = e.case_number
            WHERE e.eval_status = 'evaluated'
              AND c.primary_pw_wage_level IN ('I', 'II', 'III')
            """
        ).fetchone()
        print("\n5) Excluding Level IV (No Synthetic Level V — Official OFLC Tables Only, Levels I-III):")
        print(f"   All Workers (L I-III):  {l13['fail_w']:,} / {l13['eval_w']:,} ({l13['fail_w']/l13['eval_w']*100:.2f}% fail)")
        print(f"   Extensions  (L I-III):  {l13['ext_fail_w']:,} / {l13['ext_w']:,} ({l13['ext_fail_w']/l13['ext_w']*100:.2f}% fail)")

        # 6. Strictest possible lower bound: What if 100% of Non-OEWS + Unmatched PASS?
        all_h1b = conn.execute(
            """
            SELECT
                SUM(e.total_worker_positions) AS tot_w,
                SUM(CASE WHEN e.eval_status = 'evaluated' AND e.fails_any_worksite = 1 THEN e.total_worker_positions ELSE 0 END) AS fail_w,
                SUM(c.continued_employment) AS tot_ext_w,
                SUM(CASE WHEN e.eval_status = 'evaluated' AND e.fails_any_worksite = 1 THEN c.continued_employment ELSE 0 END) AS fail_ext_w
            FROM lca_evaluation e
            JOIN lca_cases c ON c.case_number = e.case_number
            """
        ).fetchone()
        print("\n6) Absolute Worst-Case Skeptic Bound (Assume 100% of Non-OEWS & Unmatched Workers PASS):")
        print(f"   All Certified H-1B Workers: {all_h1b['fail_w']:,} / {all_h1b['tot_w']:,} ({all_h1b['fail_w']/all_h1b['tot_w']*100:.2f}% fail)")
        print(f"   All Certified Extensions:   {all_h1b['fail_ext_w']:,} / {all_h1b['tot_ext_w']:,} ({all_h1b['fail_ext_w']/all_h1b['tot_ext_w']*100:.2f}% fail)")

        # 7. Extensions breakdown by Wage Level
        print("\n7) Extensions (CONTINUED_EMPLOYMENT) Failure Rate by Wage Level:")
        for r in conn.execute(
            """
            SELECT
                c.primary_pw_wage_level AS lvl,
                SUM(c.continued_employment) AS ext_w,
                SUM(CASE WHEN e.fails_any_worksite = 1 THEN c.continued_employment ELSE 0 END) AS ext_fail_w
            FROM lca_evaluation e
            JOIN lca_cases c ON c.case_number = e.case_number
            WHERE e.eval_status = 'evaluated' AND c.continued_employment > 0
              AND c.primary_pw_wage_level IN ('I', 'II', 'III', 'IV')
            GROUP BY c.primary_pw_wage_level
            ORDER BY CASE c.primary_pw_wage_level WHEN 'I' THEN 1 WHEN 'II' THEN 2 WHEN 'III' THEN 3 WHEN 'IV' THEN 4 END
            """
        ):
            print(f"   Level {r['lvl']:3s}: {r['ext_fail_w']:8,d} / {r['ext_w']:8,d} ({r['ext_fail_w']/r['ext_w']*100:5.2f}% fail)")

        # ==============================================================================
        # B. REQUIRED SALARY INCREASE (%) DISTRIBUTION AMONG FAILING CASES
        # ==============================================================================
        print("\n" + "=" * 84)
        print("B. REQUIRED SALARY INCREASE (%) AMONG FAILING WORKERS")
        print("=" * 84)

        rows = conn.execute(
            """
            SELECT
                e.case_number,
                e.total_worker_positions AS wkrs,
                c.continued_employment AS ext_wkrs,
                MAX((w.new_required_floor_annual - w.eval_wage_annual) * 100.0 / w.eval_wage_annual) AS pct_raise_needed,
                MAX(w.new_required_floor_annual - w.eval_wage_annual) AS dollar_gap
            FROM lca_evaluation e
            JOIN lca_cases c ON c.case_number = e.case_number
            JOIN lca_worksites w ON w.case_number = e.case_number
            WHERE e.eval_status = 'evaluated'
              AND e.fails_any_worksite = 1
              AND w.fails_new_floor = 1
              AND w.eval_wage_annual >= 10000
            GROUP BY e.case_number
            """
        ).fetchall()

        all_pairs = sorted((r["pct_raise_needed"], r["wkrs"]) for r in rows)
        ext_pairs = sorted((r["pct_raise_needed"], r["ext_wkrs"]) for r in rows if r["ext_wkrs"] > 0)
        dollar_pairs = sorted((r["dollar_gap"], r["wkrs"]) for r in rows)

        pcts = [10, 20, 25, 40, 50, 60, 75, 80, 90]
        wp_all = weighted_percentiles(all_pairs, pcts)
        wp_ext = weighted_percentiles(ext_pairs, pcts)
        wp_dol = weighted_percentiles(dollar_pairs, [20, 40, 50, 60, 80])

        print("\n1) Quintiles & Key Percentiles — All Failing Workers (n =", f"{sum(w for _, w in all_pairs):,}):")
        for p in [20, 40, 50, 60, 80, 90]:
            print(f"   {p:2d}th percentile: {wp_all[p]:6.2f}% raise needed")
        print(f"   Dollar shortfall percentiles: 20th=${wp_dol[20]:,.0f} | 40th=${wp_dol[40]:,.0f} | Median=${wp_dol[50]:,.0f} | 60th=${wp_dol[60]:,.0f} | 80th=${wp_dol[80]:,.0f}")

        print("\n2) Quintiles — Failing EXTENSION Workers (n =", f"{sum(w for _, w in ext_pairs):,}):")
        for p in [20, 40, 50, 60, 80, 90]:
            print(f"   {p:2d}th percentile: {wp_ext[p]:6.2f}% raise needed")

        # Intuitive buckets
        buckets = [
            ("0% - 5%", 0, 5),
            ("5% - 10%", 5, 10),
            ("10% - 15%", 10, 15),
            ("15% - 20%", 15, 20),
            ("20% - 30%", 20, 30),
            ("30% - 50%", 30, 50),
            ("50%+", 50, 1e9),
        ]
        tot_all_w = sum(w for _, w in all_pairs)
        tot_ext_w = sum(w for _, w in ext_pairs)
        print("\n3) Intuitive Raise-Needed Buckets:")
        print(f"   {'Raise Needed':12s} | {'All Fail Wkrs':>13s} | {'% of Failing':>12s} | {'Ext Fail Wkrs':>13s} | {'% of Ext Fail':>13s}")
        print("   " + "-" * 74)
        for label, lo, hi in buckets:
            aw = sum(w for v, w in all_pairs if lo <= v < hi)
            ew = sum(w for v, w in ext_pairs if lo <= v < hi)
            print(f"   {label:12s} | {aw:13,d} | {aw/tot_all_w*100:11.2f}% | {ew:13,d} | {ew/tot_ext_w*100:12.2f}%")

    finally:
        conn.close()


if __name__ == "__main__":
    main()

