"""Build clean individual renewal evaluation tables for FY 2024 (->2027) or FY 2025 (->2028).

Usage:
    python pipeline/build_individuals_fy.py --year 2024
    python pipeline/build_individuals_fy.py --year 2025

Methodology:
  - Isolates clean individual FY {year} H-1B filings (1 worker, full-time, OEWS, single-metro,
    excluding ACWIA mismatches and hourly-unit typos) expiring on or after Feb 9, 2027
    (i.e., renewing under the new 2027 prevailing wage rule).
  - Compounds each worker's FY {year} base salary forward 3 years at 0%, 3%/yr (x1.092727),
    and 5%/yr (x1.157625).
  - Compares against:
      * FY 2024 -> 2027: official 2026-27 OFLC wage tables (+1 level shift, 0 yrs extra inflation)
      * FY 2025 -> 2028: official 2026-27 OFLC wage tables (+1 level shift) + 1 yr of 3% inflation
        (also stores comparison against uninflated 2026-27 tables for sensitivity).
"""

from __future__ import annotations

import argparse
import sqlite3
import time
from pathlib import Path

DB_PATH = Path("data/lca_analysis.db")

MERIT_3PCT_3YR = 1.03 ** 3  # 1.092727
MERIT_5PCT_3YR = 1.05 ** 3  # 1.157625


def build_sql(year: int) -> str:
    renewal_year = year + 3
    # 2026-27 OFLC wage tables cover FY24->2027 directly (0 extra yrs); FY25->2028 adds 1 yr of 3% inflation
    floor_infl = 1.0 if year == 2024 else 1.03
    acwia_ratio = 0.60 if year == 2024 else 0.62

    return f"""
DROP TABLE IF EXISTS lca_individuals_fy{year};

CREATE TABLE lca_individuals_fy{year} (
    case_number TEXT PRIMARY KEY REFERENCES lca_cases_fy{year}(case_number),
    fiscal_year INTEGER NOT NULL,
    quarter TEXT NOT NULL,
    decision_date TEXT,
    begin_date TEXT,
    end_date TEXT NOT NULL,
    renews_after_feb2027 INTEGER NOT NULL,
    is_unavoidable_rule INTEGER NOT NULL,
    employer_name TEXT,
    soc_code TEXT,
    soc_title TEXT,
    filing_type TEXT NOT NULL,
    is_pure_extension INTEGER NOT NULL,
    worksite_count INTEGER NOT NULL,
    is_hybrid_same_metro INTEGER NOT NULL,
    worksite_city TEXT,
    worksite_county TEXT,
    worksite_state TEXT,
    area_code TEXT NOT NULL,
    area_name TEXT,
    pw_wage_level TEXT NOT NULL,
    wage_from_annual REAL NOT NULL,
    wage_to_annual REAL,
    has_wage_to INTEGER NOT NULL,
    eval_base_wage REAL NOT NULL,
    proj_wage_3pct REAL NOT NULL,
    proj_wage_5pct REAL NOT NULL,
    current_pw_annual REAL,
    floor_2027_annual REAL NOT NULL,
    floor_renewal_annual REAL NOT NULL,
    fails_renewal_flat INTEGER NOT NULL,
    fails_renewal_3pct_merit INTEGER NOT NULL,
    fails_renewal_5pct_merit INTEGER NOT NULL,
    fails_renewal_from_3pct_merit INTEGER NOT NULL,
    fails_vs_2027_floor_3pct_merit INTEGER NOT NULL,
    dollar_gap_after_3pct REAL NOT NULL,
    total_raise_pct_needed REAL NOT NULL,
    annual_cagr_pct_needed REAL NOT NULL
);

WITH single_metro_cases AS (
    SELECT
        w.case_number,
        COUNT(*) AS ws_count,
        MIN(w.area_code) AS area_code
    FROM lca_worksites_fy{year} w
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
    FROM lca_cases_fy{year} c
    JOIN single_metro_cases sm ON sm.case_number = c.case_number
    JOIN lca_worksites_fy{year} pw ON pw.case_number = c.case_number AND pw.is_primary = 1
    JOIN oflc_wages ow ON ow.area_code = sm.area_code AND ow.soc_code = c.soc_code
    LEFT JOIN area_lookup al ON al.area_code = sm.area_code
    WHERE c.is_oews = 1
      AND c.total_worker_positions = 1
      AND c.full_time_position = 'Y'
      AND c.end_date IS NOT NULL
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
INSERT INTO lca_individuals_fy{year}
SELECT
    case_number,
    fiscal_year,
    quarter,
    decision_date,
    begin_date,
    end_date,
    renews_after_feb2027,
    is_unavoidable_rule,
    employer_name,
    soc_code,
    soc_title,
    filing_type,
    is_pure_extension,
    worksite_count,
    is_hybrid_same_metro,
    worksite_city,
    worksite_county,
    worksite_state,
    area_code,
    area_name,
    pw_wage_level,
    wage_from_annual,
    wage_to_annual,
    has_wage_to,
    eval_base_wage,
    proj_wage_3pct,
    proj_wage_5pct,
    current_pw_annual,
    floor_2027_annual,
    floor_renewal_annual,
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

CREATE INDEX idx_ind{year}_renew ON lca_individuals_fy{year} (renews_after_feb2027, is_pure_extension);
CREATE INDEX idx_ind{year}_unavoid ON lca_individuals_fy{year} (is_unavoidable_rule, is_pure_extension);
CREATE INDEX idx_ind{year}_area ON lca_individuals_fy{year} (area_code, filing_type);
CREATE INDEX idx_ind{year}_level ON lca_individuals_fy{year} (pw_wage_level, fails_renewal_3pct_merit);
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build clean individual renewal table for FY 2024 or FY 2025.")
    parser.add_argument("--year", type=int, required=True, choices=[2024, 2025], help="Fiscal year to evaluate.")
    args = parser.parse_args()
    year = args.year
    renewal_year = year + 3

    t0 = time.time()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            conn.executescript(build_sql(year))

        tot = conn.execute(f"SELECT COUNT(*) FROM lca_individuals_fy{year}").fetchone()[0]
        renew_cnt = conn.execute(
            f"SELECT COUNT(*) FROM lca_individuals_fy{year} WHERE renews_after_feb2027 = 1"
        ).fetchone()[0]
        print(
            f"Built lca_individuals_fy{year}: {tot:,} total clean individuals "
            f"({renew_cnt:,} expiring >= 2027-02-09) in {time.time() - t0:.1f}s\n"
        )

        print("=" * 114)
        print(f"FY {year} -> {renewal_year} RENEWAL FAILURE RATES (EXPIRE >= 2027-02-09, +1 LEVEL SHIFT)")
        print("=" * 114)
        print(
            f"{'Cohort':34s} | {'Workers':>8s} | {'Flat 0%':>8s} | {'+3%/yr':>8s} | "
            f"{'+5%/yr':>8s} | {'FROM+3%':>8s} | {'vs27+3%':>8s}"
        )
        print("-" * 114)

        slices = [
            (f"All FY{year} Renewals (>=Feb 2027)", "renews_after_feb2027 = 1"),
            ("Pure Extensions (CONTINUED_EMP)", "renews_after_feb2027 = 1 AND is_pure_extension = 1"),
            ("Unavoidable (END > 2027-08-09)", "is_unavoidable_rule = 1"),
            ("Unavoidable Pure Extensions", "is_unavoidable_rule = 1 AND is_pure_extension = 1"),
            ("Exact-Salary Only (no WAGE_TO)", "renews_after_feb2027 = 1 AND has_wage_to = 0"),
            ("Ranged-Salary Only (has WAGE_TO)", "renews_after_feb2027 = 1 AND has_wage_to = 1"),
            ("Levels I-III Only (no Syn V)", "renews_after_feb2027 = 1 AND pw_wage_level IN ('I','II','III')"),
            ("Level IV Only (Syn V)", "renews_after_feb2027 = 1 AND pw_wage_level = 'IV'"),
        ]
        for label, where in slices:
            r = conn.execute(
                f"""
                SELECT
                    COUNT(*) AS n,
                    AVG(fails_renewal_flat)*100 AS f0,
                    AVG(fails_renewal_3pct_merit)*100 AS f3,
                    AVG(fails_renewal_5pct_merit)*100 AS f5,
                    AVG(fails_renewal_from_3pct_merit)*100 AS ff3,
                    AVG(fails_vs_2027_floor_3pct_merit)*100 AS f27
                FROM lca_individuals_fy{year}
                WHERE {where}
                """
            ).fetchone()
            if r["n"]:
                print(
                    f"{label:34s} | {r['n']:8,d} | {r['f0']:7.2f}% | {r['f3']:7.2f}% | "
                    f"{r['f5']:7.2f}% | {r['ff3']:7.2f}% | {r['f27']:7.2f}%"
                )
    finally:
        conn.close()


if __name__ == "__main__":
    main()
