"""Build unified clean individual H-1B renewal rows in `lca_individuals` for FY 2024, FY 2025, or FY 2026.

Usage:
    python pipeline/build_individuals.py --year 2026
    python pipeline/build_individuals.py --year 2024
    python pipeline/build_individuals.py --year 2025

Renewal floor inflation relative to official 2026-27 OFLC wage tables (+1 level shift):
  - FY 2024 -> 2027: 0 yrs extra inflation (x 1.000000)
  - FY 2025 -> 2028: 1 yr  of 3% inflation (x 1.030000)
  - FY 2026 -> 2029: 3 yrs of 3% inflation (x 1.092727)
"""

from __future__ import annotations

import argparse
import sqlite3
import time
from pathlib import Path

DB_PATH = Path("data/lca_analysis.db")

MERIT_3PCT_3YR = 1.03 ** 3  # 1.092727
MERIT_5PCT_3YR = 1.05 ** 3  # 1.157625

FLOOR_INFLATION = {
    2024: 1.0,
    2025: 1.03,
    2026: 1.03 ** 3,
}

ACWIA_MIN_RATIO = {
    2024: 0.60,
    2025: 0.62,
    2026: 0.65,
}


def build_year(year: int) -> None:
    t0 = time.time()
    renewal_year = year + 3
    floor_infl = FLOOR_INFLATION[year]
    acwia_ratio = ACWIA_MIN_RATIO[year]

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            conn.executescript(
                f"""
                DELETE FROM lca_individuals WHERE fiscal_year = {year};

                WITH single_metro_cases AS (
                    SELECT
                        w.case_number,
                        COUNT(*) AS ws_count,
                        MIN(w.area_code) AS area_code
                    FROM lca_worksites w
                    WHERE w.fiscal_year = {year}
                    GROUP BY w.case_number
                    HAVING COUNT(DISTINCT w.area_code) = 1
                       AND SUM(CASE WHEN w.area_code IS NULL THEN 1 ELSE 0 END) = 0
                ),
                area_lookup AS (
                    SELECT area_code, MIN(area_name) AS area_name
                    FROM oflc_geographies
                    GROUP BY area_code
                ),
                base AS (
                    SELECT
                        c.case_number,
                        c.fiscal_year,
                        {renewal_year} AS renewal_year,
                        c.quarter,
                        c.decision_date,
                        c.begin_date,
                        c.end_date,
                        CASE WHEN c.end_date >= '2027-02-09' THEN 1 ELSE 0 END AS renews_after_feb2027,
                        CASE WHEN c.end_date > '2027-08-09' THEN 1 ELSE 0 END AS is_unavoidable_rule,
                        c.employer_name,
                        c.soc_code,
                        c.soc_title,
                        CASE
                            WHEN c.continued_employment = 1 AND c.new_employment = 0 AND c.change_previous_employment = 0
                                 AND c.change_employer = 0 AND c.amended_petition = 0 AND c.new_concurrent_employment = 0
                                 THEN 'extension'
                            WHEN c.new_employment = 1 AND c.continued_employment = 0 AND c.change_previous_employment = 0
                                 AND c.change_employer = 0 AND c.amended_petition = 0 AND c.new_concurrent_employment = 0
                                 THEN 'new_hire'
                            WHEN c.change_employer = 1 AND c.new_employment = 0 AND c.continued_employment = 0
                                 AND c.change_previous_employment = 0 AND c.amended_petition = 0 AND c.new_concurrent_employment = 0
                                 THEN 'change_employer'
                            WHEN c.amended_petition = 1 AND c.new_employment = 0 AND c.continued_employment = 0
                                 AND c.change_previous_employment = 0 AND c.change_employer = 0 AND c.new_concurrent_employment = 0
                                 THEN 'amended_petition'
                            WHEN c.change_previous_employment = 1 AND c.new_employment = 0 AND c.continued_employment = 0
                                 AND c.change_employer = 0 AND c.amended_petition = 0 AND c.new_concurrent_employment = 0
                                 THEN 'change_prev_emp'
                            WHEN c.new_concurrent_employment = 1 AND c.new_employment = 0 AND c.continued_employment = 0
                                 AND c.change_previous_employment = 0 AND c.change_employer = 0 AND c.amended_petition = 0
                                 THEN 'concurrent'
                            ELSE 'mixed'
                        END AS filing_type,
                        CASE
                            WHEN c.continued_employment = 1 AND c.new_employment = 0 AND c.change_previous_employment = 0
                                 AND c.change_employer = 0 AND c.amended_petition = 0 AND c.new_concurrent_employment = 0
                                 THEN 1 ELSE 0
                        END AS is_pure_extension,
                        sm.ws_count AS worksite_count,
                        CASE WHEN sm.ws_count > 1 THEN 1 ELSE 0 END AS is_hybrid_same_metro,
                        pw.worksite_city,
                        pw.worksite_county_raw AS worksite_county,
                        pw.worksite_state_raw AS worksite_state,
                        sm.area_code,
                        al.area_name,
                        pw.pw_wage_level,
                        pw.wage_from_annual,
                        pw.wage_to_annual,
                        pw.wage_to_populated AS has_wage_to,
                        pw.eval_wage_annual AS eval_base_wage,
                        ROUND(pw.eval_wage_annual * {MERIT_3PCT_3YR:.10f}, 2) AS proj_wage_3pct,
                        ROUND(pw.eval_wage_annual * {MERIT_5PCT_3YR:.10f}, 2) AS proj_wage_5pct,
                        pw.current_pw_annual,
                        pw.new_required_floor_annual AS floor_2027_annual,
                        ROUND(pw.new_required_floor_annual * {floor_infl:.10f}, 2) AS floor_renewal_annual
                    FROM lca_cases c
                    JOIN single_metro_cases sm ON sm.case_number = c.case_number
                    JOIN lca_worksites pw ON pw.case_number = c.case_number AND pw.is_primary = 1 AND pw.fiscal_year = {year}
                    JOIN oflc_wages ow ON ow.area_code = sm.area_code AND ow.soc_code = c.soc_code
                    LEFT JOIN area_lookup al ON al.area_code = sm.area_code
                    WHERE c.fiscal_year = {year}
                      AND c.is_oews = 1
                      AND c.total_worker_positions = 1
                      AND c.full_time_position = 'Y'
                      AND pw.floor_lookup_status = 'matched'
                      AND pw.eval_wage_annual >= 10000
                      AND pw.eval_wage_annual <= 1000000
                      AND NOT (pw.wage_unit_of_pay = 'Hour' AND (pw.wage_from_raw > 1000 OR COALESCE(pw.wage_to_raw, 0) > 1000))
                      AND pw.current_pw_annual >= {acwia_ratio} * (
                          CASE pw.pw_wage_level
                              WHEN 'I'   THEN ow.level1_annual
                              WHEN 'II'  THEN ow.level2_annual
                              WHEN 'III' THEN ow.level3_annual
                              WHEN 'IV'  THEN ow.level4_annual
                          END
                      )
                )
                INSERT INTO lca_individuals
                SELECT
                    case_number, fiscal_year, renewal_year, quarter, decision_date, begin_date, end_date,
                    renews_after_feb2027, is_unavoidable_rule, employer_name, soc_code, soc_title,
                    filing_type, is_pure_extension, worksite_count, is_hybrid_same_metro,
                    worksite_city, worksite_county, worksite_state, area_code, area_name,
                    pw_wage_level, wage_from_annual, wage_to_annual, has_wage_to,
                    eval_base_wage, proj_wage_3pct, proj_wage_5pct, current_pw_annual,
                    floor_2027_annual, floor_renewal_annual,
                    CASE WHEN eval_base_wage < floor_2027_annual THEN 1 ELSE 0 END AS fails_2027,
                    CASE WHEN eval_base_wage < floor_renewal_annual THEN 1 ELSE 0 END AS fails_renewal_flat,
                    CASE WHEN proj_wage_3pct < floor_renewal_annual THEN 1 ELSE 0 END AS fails_renewal_3pct_merit,
                    CASE WHEN proj_wage_5pct < floor_renewal_annual THEN 1 ELSE 0 END AS fails_renewal_5pct_merit,
                    CASE WHEN (wage_from_annual * {MERIT_3PCT_3YR:.10f}) < floor_renewal_annual THEN 1 ELSE 0 END AS fails_renewal_from_3pct_merit,
                    CASE WHEN proj_wage_3pct < floor_2027_annual THEN 1 ELSE 0 END AS fails_vs_2027_floor_3pct_merit,
                    CASE WHEN proj_wage_3pct < floor_renewal_annual
                         THEN ROUND(floor_renewal_annual - proj_wage_3pct, 2) ELSE 0.0 END AS dollar_gap_after_3pct,
                    CASE WHEN eval_base_wage < floor_renewal_annual
                         THEN ROUND((floor_renewal_annual - eval_base_wage) * 100.0 / eval_base_wage, 2) ELSE 0.0 END AS total_raise_pct_needed,
                    CASE WHEN eval_base_wage < floor_renewal_annual
                         THEN ROUND((POWER(floor_renewal_annual / eval_base_wage, 1.0 / 3.0) - 1.0) * 100.0, 2) ELSE 0.0 END AS annual_cagr_pct_needed
                FROM base;
                """
            )

        scope = "1=1" if year == 2026 else "renews_after_feb2027 = 1"
        r = conn.execute(
            f"""
            SELECT
                COUNT(*) AS n,
                AVG(fails_renewal_3pct_merit)*100 AS f3,
                AVG(fails_renewal_5pct_merit)*100 AS f5,
                AVG(fails_renewal_from_3pct_merit)*100 AS ff3,
                SUM(CASE WHEN is_pure_extension=1 THEN 1 ELSE 0 END) AS ext_n,
                SUM(CASE WHEN is_pure_extension=1 THEN fails_renewal_3pct_merit ELSE 0 END)*100.0
                    / NULLIF(SUM(CASE WHEN is_pure_extension=1 THEN 1 ELSE 0 END), 0) AS ext_f3
            FROM lca_individuals
            WHERE fiscal_year = {year} AND {scope}
            """
        ).fetchone()
        print(
            f"Built FY {year} -> {renewal_year} lca_individuals in {time.time() - t0:.1f}s: "
            f"n={r['n']:,} | +3%/yr={r['f3']:.2f}% | +5%/yr={r['f5']:.2f}% | "
            f"FROM+3%={r['ff3']:.2f}% | Ext (n={r['ext_n']:,})={r['ext_f3']:.2f}%"
        )
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Build clean individual renewal cohort for a fiscal year.")
    parser.add_argument("--year", type=int, default=2026, choices=[2024, 2025, 2026])
    args = parser.parse_args()
    build_year(args.year)


if __name__ == "__main__":
    main()
