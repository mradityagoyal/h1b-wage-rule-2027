"""Validation & outlier analysis on lca_individuals_2029: extreme raises, employers, SOCs, metros, H-1B dependent."""

from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path("data/lca_analysis.db")


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        # 1. Extreme raise % outliers (e.g. >100% raise needed)
        print("=" * 100)
        print("1. EXTREME OUTLIER CHECK (total_raise_pct_2029 > 100%)")
        print("=" * 100)
        ext_cnt = conn.execute(
            "SELECT COUNT(*) FROM lca_individuals_2029 WHERE total_raise_pct_2029 > 100"
        ).fetchone()[0]
        tot_fail = conn.execute(
            "SELECT COUNT(*) FROM lca_individuals_2029 WHERE fails_2029_with_3pct_merit = 1"
        ).fetchone()[0]
        print(f"Workers needing >100% raise: {ext_cnt:,} / {tot_fail:,} failing ({ext_cnt/tot_fail*100:.2f}%)")
        print("\nTop 10 extreme outlier rows:")
        for r in conn.execute(
            """
            SELECT case_number, employer_name, soc_code, soc_title, area_name, pw_wage_level,
                   eval_base_wage_2026, current_pw_annual, floor_2027_annual, total_raise_pct_2029
            FROM lca_individuals_2029
            ORDER BY total_raise_pct_2029 DESC
            LIMIT 10
            """
        ):
            print(
                f"  {r['case_number']} | {r['employer_name'][:24]:24s} | {r['soc_code']} L-{r['pw_wage_level']} | "
                f"Offer=${r['eval_base_wage_2026']:,.0f} vs CurPW=${(r['current_pw_annual'] or 0):,.0f} "
                f"vs 2027Flr=${r['floor_2027_annual']:,.0f} ({r['total_raise_pct_2029']:.0f}%)"
            )

        print("\nTop 8 SOC codes among >100% raise outliers:")
        for r in conn.execute(
            """
            SELECT soc_code, MAX(soc_title) AS title, COUNT(*) AS cnt,
                   ROUND(AVG(eval_base_wage_2026), 0) AS avg_offer,
                   ROUND(AVG(floor_2027_annual), 0) AS avg_f27
            FROM lca_individuals_2029
            WHERE total_raise_pct_2029 > 100
            GROUP BY soc_code
            ORDER BY cnt DESC
            LIMIT 8
            """
        ):
            print(f"  {r['soc_code']} | {r['title'][:40]:40s} | {r['cnt']:4,d} | AvgOffer=${r['avg_offer']:,.0f} vs Avg2027=${r['avg_f27']:,.0f}")

        # 2. Top 15 Employers by Failing Workers (assuming 3%/yr raises)
        print("\n" + "=" * 100)
        print("2. TOP 15 EMPLOYERS BY FAILING INDIVIDUAL WORKERS IN 2029 (ASSUMING 3%/YR MERIT RAISES)")
        print("=" * 100)
        print(f"{'Employer':40s} | {'Eval':>6s} | {'Fail':>6s} | {'Fail %':>7s} | {'Avg 2026 Pay':>12s} | {'Avg 2029 Gap':>12s}")
        print("-" * 100)
        for r in conn.execute(
            """
            SELECT employer_name,
                   COUNT(*) AS n,
                   SUM(fails_2029_with_3pct_merit) AS f,
                   ROUND(AVG(eval_base_wage_2026), 0) AS avg_pay,
                   ROUND(AVG(CASE WHEN fails_2029_with_3pct_merit=1 THEN floor_2029_annual - eval_base_wage_2026*1.092727 END), 0) AS avg_gap
            FROM lca_individuals_2029
            GROUP BY employer_name
            ORDER BY f DESC
            LIMIT 15
            """
        ):
            print(
                f"{r['employer_name'][:40]:40s} | {r['n']:6,d} | {r['f']:6,d} | {r['f']/r['n']*100:6.1f}% | "
                f"${r['avg_pay']:11,.0f} | ${(r['avg_gap'] or 0):11,.0f}"
            )

        # 3. Highest & Lowest Failure Rates among Large Employers (>= 500 individual OEWS filings)
        print("\n" + "=" * 100)
        print("3. LARGE EMPLOYERS (>= 500 INDIVIDUAL FILINGS): HIGHEST vs. LOWEST FAILURE RATES")
        print("=" * 100)
        print("  [Highest Failure Rates]")
        for r in conn.execute(
            """
            SELECT employer_name, COUNT(*) AS n, SUM(fails_2029_with_3pct_merit) AS f,
                   ROUND(SUM(fails_2029_with_3pct_merit)*100.0/COUNT(*), 1) AS fpct,
                   ROUND(AVG(eval_base_wage_2026), 0) AS avg_pay
            FROM lca_individuals_2029
            GROUP BY employer_name
            HAVING COUNT(*) >= 500
            ORDER BY fpct DESC
            LIMIT 10
            """
        ):
            print(f"    {r['employer_name'][:42]:42s} | {r['n']:5,d} | Fail: {r['fpct']:5.1f}% | AvgPay=${r['avg_pay']:,.0f}")

        print("\n  [Lowest Failure Rates]")
        for r in conn.execute(
            """
            SELECT employer_name, COUNT(*) AS n, SUM(fails_2029_with_3pct_merit) AS f,
                   ROUND(SUM(fails_2029_with_3pct_merit)*100.0/COUNT(*), 1) AS fpct,
                   ROUND(AVG(eval_base_wage_2026), 0) AS avg_pay
            FROM lca_individuals_2029
            GROUP BY employer_name
            HAVING COUNT(*) >= 500
            ORDER BY fpct ASC
            LIMIT 10
            """
        ):
            print(f"    {r['employer_name'][:42]:42s} | {r['n']:5,d} | Fail: {r['fpct']:5.1f}% | AvgPay=${r['avg_pay']:,.0f}")

        # 4. Top 15 SOC Codes by Failing Workers
        print("\n" + "=" * 100)
        print("4. TOP 15 SOC OCCUPATIONS BY FAILING INDIVIDUAL WORKERS (2029 WITH 3%/YR RAISES)")
        print("=" * 100)
        print(f"{'SOC':8s} | {'Occupation Title':38s} | {'Eval':>7s} | {'Fail':>7s} | {'Fail %':>7s} | {'Avg 2026 Pay':>12s}")
        print("-" * 100)
        for r in conn.execute(
            """
            SELECT soc_code, MAX(soc_title) AS title, COUNT(*) AS n,
                   SUM(fails_2029_with_3pct_merit) AS f,
                   ROUND(AVG(eval_base_wage_2026), 0) AS avg_pay
            FROM lca_individuals_2029
            GROUP BY soc_code
            ORDER BY f DESC
            LIMIT 15
            """
        ):
            print(
                f"{r['soc_code']:8s} | {r['title'][:38]:38s} | {r['n']:7,d} | {r['f']:7,d} | "
                f"{r['f']/r['n']*100:6.1f}% | ${r['avg_pay']:11,.0f}"
            )

        # 5. Top 15 Metro Areas by Failing Workers
        print("\n" + "=" * 100)
        print("5. TOP 15 METRO AREAS BY FAILING INDIVIDUAL WORKERS (2029 WITH 3%/YR RAISES)")
        print("=" * 100)
        print(f"{'Metro Area':44s} | {'Eval':>7s} | {'Fail':>7s} | {'Fail %':>7s} | {'Avg 2026 Pay':>12s}")
        print("-" * 100)
        for r in conn.execute(
            """
            SELECT area_name, COUNT(*) AS n, SUM(fails_2029_with_3pct_merit) AS f,
                   ROUND(AVG(eval_base_wage_2026), 0) AS avg_pay
            FROM lca_individuals_2029
            GROUP BY area_code
            ORDER BY f DESC
            LIMIT 15
            """
        ):
            print(
                f"{(r['area_name'] or '')[:44]:44s} | {r['n']:7,d} | {r['f']:7,d} | "
                f"{r['f']/r['n']*100:6.1f}% | ${r['avg_pay']:11,.0f}"
            )

        # 6. H-1B Dependent Employers vs. Non-H-1B Dependent Employers
        print("\n" + "=" * 100)
        print("6. H-1B DEPENDENT vs. NON-H-1B DEPENDENT EMPLOYERS")
        print("=" * 100)
        for r in conn.execute(
            """
            SELECT COALESCE(NULLIF(c.h1b_dependent, ''), '<BLANK>') AS dep,
                   COUNT(*) AS n,
                   SUM(i.fails_2029_with_3pct_merit) AS f,
                   ROUND(AVG(i.eval_base_wage_2026), 0) AS avg_pay
            FROM lca_individuals_2029 i
            JOIN lca_cases c ON c.case_number = i.case_number
            GROUP BY dep
            ORDER BY n DESC
            """
        ):
            print(f"  H-1B Dependent = {r['dep']:8s} | {r['n']:8,d} workers | Fail: {r['f']/r['n']*100:5.2f}% | AvgPay=${r['avg_pay']:,.0f}")

    finally:
        conn.close()


if __name__ == "__main__":
    main()

