"""Step 6: Generate baseline FY 2026 pass/fail report, audit metrics, and spot-check samples."""

from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path("data/lca_analysis.db")


def run_report() -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        # 1. Dataset funnel
        print("=" * 84)
        print("1. FY 2026 CERTIFIED H-1B DATASET FUNNEL")
        print("=" * 84)
        tot = conn.execute(
            "SELECT COUNT(*) AS cases, SUM(total_worker_positions) AS workers FROM lca_evaluation WHERE fiscal_year = 2026"
        ).fetchone()
        tot_c, tot_w = tot["cases"], tot["workers"]
        print(f"{'Category':28s} | {'Cases':>10s} | {'% Cases':>7s} | {'Workers':>11s} | {'% Workers':>9s}")
        print("-" * 84)
        for row in conn.execute(
            """
            SELECT eval_status, COUNT(*) AS cases, SUM(total_worker_positions) AS workers
            FROM lca_evaluation
            WHERE fiscal_year = 2026
            GROUP BY eval_status
            ORDER BY workers DESC
            """
        ):
            print(
                f"{row['eval_status']:28s} | {row['cases']:10,d} | {row['cases']/tot_c*100:6.2f}% | "
                f"{row['workers']:11,d} | {row['workers']/tot_w*100:8.2f}%"
            )
        print("-" * 84)
        print(f"{'TOTAL CERTIFIED H-1B':28s} | {tot_c:10,d} | 100.00% | {tot_w:11,d} |   100.00%")

        # 2. Headline Pass / Fail (Evaluated OEWS filings)
        print("\n" + "=" * 84)
        print("2. HEADLINE PASS / FAIL (+1 LEVEL SHIFT, EVALUATED ON WAGE_TO FALLBACK WAGE_FROM)")
        print("=" * 84)
        hl = conn.execute(
            """
            SELECT
                COUNT(*) AS eval_cases,
                SUM(total_worker_positions) AS eval_workers,
                SUM(CASE WHEN fails_any_worksite = 1 THEN 1 ELSE 0 END) AS fail_any_cases,
                SUM(CASE WHEN fails_any_worksite = 1 THEN total_worker_positions ELSE 0 END) AS fail_any_workers,
                SUM(CASE WHEN fails_primary_worksite = 1 THEN 1 ELSE 0 END) AS fail_pri_cases,
                SUM(CASE WHEN fails_primary_worksite = 1 THEN total_worker_positions ELSE 0 END) AS fail_pri_workers,
                SUM(CASE WHEN fails_secondary_only = 1 THEN 1 ELSE 0 END) AS fail_sec_cases,
                SUM(CASE WHEN fails_secondary_only = 1 THEN total_worker_positions ELSE 0 END) AS fail_sec_workers
            FROM lca_evaluation
            WHERE fiscal_year = 2026 AND eval_status = 'evaluated'
            """
        ).fetchone()
        ec, ew = hl["eval_cases"], hl["eval_workers"]
        print(f"Evaluated Pool: {ec:,} cases | {ew:,} workers")
        print(f"\n  FAIL (Any Worksite Fails — Primary Rule):")
        print(f"    Workers: {hl['fail_any_workers']:10,d} / {ew:,} ({hl['fail_any_workers']/ew*100:5.2f}%)")
        print(f"    Cases:   {hl['fail_any_cases']:10,d} / {ec:,} ({hl['fail_any_cases']/ec*100:5.2f}%)")
        print(f"\n  PASS (All Evaluated Worksites Pass):")
        print(f"    Workers: {ew - hl['fail_any_workers']:10,d} / {ew:,} ({(ew - hl['fail_any_workers'])/ew*100:5.2f}%)")
        print(f"    Cases:   {ec - hl['fail_any_cases']:10,d} / {ec:,} ({(ec - hl['fail_any_cases'])/ec*100:5.2f}%)")

        # 3. Multi-Worksite Audit ("Fudge Factor")
        print("\n" + "=" * 84)
        print("3. MULTI-WORKSITE IMPACT AUDIT (PRIMARY-ONLY VS. ANY-WORKSITE-FAILS)")
        print("=" * 84)
        print(f"  If judged on PRIMARY worksite only:")
        print(f"    Fail Workers: {hl['fail_pri_workers']:10,d} ({hl['fail_pri_workers']/ew*100:5.2f}%)")
        print(f"    Fail Cases:   {hl['fail_pri_cases']:10,d} ({hl['fail_pri_cases']/ec*100:5.2f}%)")
        print(f"  Added failures SOLELY from secondary worksites (passed primary, failed secondary):")
        print(f"    Extra Fail Workers: +{hl['fail_sec_workers']:9,d} (+{hl['fail_sec_workers']/ew*100:4.2f} percentage points)")
        print(f"    Extra Fail Cases:   +{hl['fail_sec_cases']:9,d} (+{hl['fail_sec_cases']/ec*100:4.2f} percentage points)")

        # 4. Breakdown by Current PW_WAGE_LEVEL
        print("\n" + "=" * 84)
        print("4. FAILURE RATE BY CURRENT PW_WAGE_LEVEL (EVALUATED POOL)")
        print("=" * 84)
        print(f"{'Level':8s} | {'Eval Cases':>10s} | {'Fail Cases %':>12s} | {'Eval Workers':>12s} | {'Fail Workers':>12s} | {'Fail Wkrs %':>11s} | {'Avg Gap ($)':>11s}")
        print("-" * 84)
        for row in conn.execute(
            """
            SELECT
                c.primary_pw_wage_level AS lvl,
                COUNT(*) AS cases,
                SUM(CASE WHEN e.fails_any_worksite = 1 THEN 1 ELSE 0 END) AS fail_cases,
                SUM(e.total_worker_positions) AS workers,
                SUM(CASE WHEN e.fails_any_worksite = 1 THEN e.total_worker_positions ELSE 0 END) AS fail_workers,
                AVG(CASE WHEN e.fails_any_worksite = 1 THEN e.max_wage_gap_annual END) AS avg_gap
            FROM lca_evaluation e
            JOIN lca_cases c ON c.case_number = e.case_number
            WHERE e.fiscal_year = 2026 AND e.eval_status = 'evaluated'
            GROUP BY c.primary_pw_wage_level
            ORDER BY CASE c.primary_pw_wage_level WHEN 'I' THEN 1 WHEN 'II' THEN 2 WHEN 'III' THEN 3 WHEN 'IV' THEN 4 ELSE 5 END
            """
        ):
            lvl = row["lvl"] or "<BLANK>"
            avg_gap = row["avg_gap"] or 0.0
            print(
                f"{lvl:8s} | {row['cases']:10,d} | {row['fail_cases']/row['cases']*100:11.2f}% | "
                f"{row['workers']:12,d} | {row['fail_workers']:12,d} | {row['fail_workers']/row['workers']*100:10.2f}% | "
                f"${avg_gap:10,.0f}"
            )

        # 5. Breakdown by Employment Type (Extensions vs New Employment etc.)
        print("\n" + "=" * 84)
        print("5. FAILURE RATE BY EMPLOYMENT TYPE (WORKER COUNTS FROM ETA-9035 ITEM 7a-7f)")
        print("=" * 84)
        print(f"{'Employment Type':28s} | {'Eval Workers':>12s} | {'Fail Workers':>12s} | {'Fail %':>8s}")
        print("-" * 84)
        for col, label in [
            ("new_employment", "New Employment (7a)"),
            ("continued_employment", "Continued / Extension (7b)"),
            ("change_previous_employment", "Change Prev. Emp. (7c)"),
            ("new_concurrent_employment", "Concurrent Emp. (7d)"),
            ("change_employer", "Change Employer (7e)"),
            ("amended_petition", "Amended Petition (7f)"),
        ]:
            r = conn.execute(
                f"""
                SELECT
                    SUM(c.{col}) AS eval_w,
                    SUM(CASE WHEN e.fails_any_worksite = 1 THEN c.{col} ELSE 0 END) AS fail_w
                FROM lca_evaluation e
                JOIN lca_cases c ON c.case_number = e.case_number
                WHERE e.fiscal_year = 2026 AND e.eval_status = 'evaluated'
                """
            ).fetchone()
            ev_w = r["eval_w"] or 0
            fl_w = r["fail_w"] or 0
            pct = (fl_w / ev_w * 100) if ev_w else 0.0
            print(f"{label:28s} | {ev_w:12,d} | {fl_w:12,d} | {pct:7.2f}%")

        # 6. Sensitivity check: FROM vs TO (how conservative is TO?)
        print("\n" + "=" * 84)
        print("6. SANITY CHECK: WAGE_TO (CONSERVATIVE) VS. WAGE_FROM")
        print("=" * 84)
        sens = conn.execute(
            """
            SELECT
                SUM(CASE WHEN w.wage_from_annual < w.new_required_floor_annual THEN 1 ELSE 0 END) AS ws_fail_from,
                SUM(CASE WHEN w.eval_wage_annual < w.new_required_floor_annual THEN 1 ELSE 0 END) AS ws_fail_to,
                COUNT(*) AS ws_total,
                SUM(CASE WHEN w.eval_wage_annual < w.new_required_floor_annual
                          AND (w.new_required_floor_annual - w.eval_wage_annual) <= 10.0 THEN 1 ELSE 0 END) AS within_10_usd
            FROM lca_worksites w
            WHERE w.fiscal_year = 2026 AND w.floor_lookup_status = 'matched'
            """
        ).fetchone()
        print(f"  Matched worksites: {sens['ws_total']:,}")
        print(f"    Fail on WAGE_TO (fallback FROM): {sens['ws_fail_to']:,} ({sens['ws_fail_to']/sens['ws_total']*100:.2f}%)")
        print(f"    Fail on WAGE_FROM (min offer):   {sens['ws_fail_from']:,} ({sens['ws_fail_from']/sens['ws_total']*100:.2f}%)")
        print(f"    Boundary check (failing by <= $10/yr): {sens['within_10_usd']:,} worksites")

        # 7. Spot-check samples
        print("\n" + "=" * 84)
        print("7. SPOT-CHECK SAMPLES (3 FAILING, 3 PASSING, 3 SECONDARY-ONLY FAILING)")
        print("=" * 84)
        for title, where_clause in [
            ("Sample FAILING cases", "e.eval_status='evaluated' AND e.fails_any_worksite=1 AND e.is_multi_worksite=0"),
            ("Sample PASSING cases", "e.eval_status='evaluated' AND e.fails_any_worksite=0 AND e.is_multi_worksite=0"),
            ("Sample SECONDARY-ONLY FAILING cases", "e.eval_status='evaluated' AND e.fails_secondary_only=1"),
        ]:
            print(f"\n  [{title}]")
            rows = conn.execute(
                f"""
                SELECT
                    c.case_number, c.employer_name, c.soc_code, c.primary_pw_wage_level,
                    c.total_worker_positions, w.worksite_seq, w.worksite_county_raw, w.worksite_state_raw,
                    w.eval_wage_annual, w.current_pw_annual, w.new_required_floor_annual, w.fails_new_floor
                FROM lca_evaluation e
                JOIN lca_cases c ON c.case_number = e.case_number
                JOIN lca_worksites w ON w.case_number = c.case_number
                WHERE c.case_number IN (
                    SELECT e2.case_number FROM lca_evaluation e2
                    WHERE e2.fiscal_year = 2026 AND {where_clause.replace('e.', 'e2.')}
                    LIMIT 3
                )
                ORDER BY c.case_number, w.worksite_seq
                """
            ).fetchall()
            for r in rows:
                print(
                    f"    {r['case_number']} | ws#{r['worksite_seq']} | {r['employer_name'][:24]:24s} | "
                    f"SOC {r['soc_code']} L-{r['primary_pw_wage_level']} | wkrs={r['total_worker_positions']} | "
                    f"{r['worksite_county_raw']}, {r['worksite_state_raw'][:2]} | "
                    f"Offer=${r['eval_wage_annual']:,.0f} vs CurPW=${(r['current_pw_annual'] or 0):,.0f} "
                    f"vs NewFloor=${(r['new_required_floor_annual'] or 0):,.0f} | fail={r['fails_new_floor']}"
                )
    finally:
        conn.close()


if __name__ == "__main__":
    run_report()

