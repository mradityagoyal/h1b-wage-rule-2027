"""Build and analyze the clean individual H-1B 2027-2029 projection table (lca_individuals_2029)."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path

DB_PATH = Path("data/lca_analysis.db")

INFLATION_3YR = 1.03 ** 3      # 1.092727 (+9.2727%)
MERIT_3PCT_3YR = 1.03 ** 3     # 1.092727 (+9.2727%)
MERIT_5PCT_3YR = 1.05 ** 3     # 1.157625 (+15.7625%)

BUILD_SQL = f"""
DROP TABLE IF EXISTS lca_individuals_2029;

CREATE TABLE lca_individuals_2029 (
    case_number TEXT PRIMARY KEY REFERENCES lca_cases(case_number),
    quarter TEXT NOT NULL,
    decision_date TEXT,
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
    eval_base_wage_2026 REAL NOT NULL,
    current_pw_annual REAL,
    floor_2027_annual REAL NOT NULL,
    floor_2029_annual REAL NOT NULL,
    fails_2027 INTEGER NOT NULL,
    fails_2029_flat INTEGER NOT NULL,
    fails_2029_with_3pct_merit INTEGER NOT NULL,
    fails_2029_with_5pct_merit INTEGER NOT NULL,
    dollar_gap_2027 REAL NOT NULL,
    dollar_gap_2029_flat REAL NOT NULL,
    total_raise_pct_2029 REAL NOT NULL,
    annual_cagr_pct_2029 REAL NOT NULL
);

WITH single_metro_cases AS (
    SELECT
        w.case_number,
        COUNT(*) AS ws_count,
        COUNT(DISTINCT w.area_code) AS distinct_areas,
        MIN(w.area_code) AS area_code,
        SUM(CASE WHEN w.area_code IS NULL THEN 1 ELSE 0 END) AS null_areas
    FROM lca_worksites w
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
        c.quarter,
        c.decision_date,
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
        pw.eval_wage_annual AS eval_base_wage_2026,
        pw.current_pw_annual,
        pw.new_required_floor_annual AS floor_2027_annual,
        ROUND(pw.new_required_floor_annual * {INFLATION_3YR:.10f}, 2) AS floor_2029_annual
    FROM lca_cases c
    JOIN single_metro_cases sm ON sm.case_number = c.case_number
    JOIN lca_worksites pw ON pw.case_number = c.case_number AND pw.is_primary = 1
    JOIN oflc_wages ow ON ow.area_code = sm.area_code AND ow.soc_code = c.soc_code
    LEFT JOIN area_lookup al ON al.area_code = sm.area_code
    WHERE c.is_oews = 1
      AND c.total_worker_positions = 1
      AND c.full_time_position = 'Y'
      AND pw.floor_lookup_status = 'matched'
      AND pw.eval_wage_annual >= 10000
      AND pw.eval_wage_annual <= 1000000
      AND NOT (pw.wage_unit_of_pay = 'Hour' AND (pw.wage_from_raw > 1000 OR COALESCE(pw.wage_to_raw, 0) > 1000))
      AND pw.current_pw_annual >= 0.65 * (
          CASE pw.pw_wage_level
              WHEN 'I'   THEN ow.level1_annual
              WHEN 'II'  THEN ow.level2_annual
              WHEN 'III' THEN ow.level3_annual
              WHEN 'IV'  THEN ow.level4_annual
          END
      )
)
INSERT INTO lca_individuals_2029
SELECT
    case_number,
    quarter,
    decision_date,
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
    eval_base_wage_2026,
    current_pw_annual,
    floor_2027_annual,
    floor_2029_annual,
    CASE WHEN eval_base_wage_2026 < floor_2027_annual THEN 1 ELSE 0 END AS fails_2027,
    CASE WHEN eval_base_wage_2026 < floor_2029_annual THEN 1 ELSE 0 END AS fails_2029_flat,
    CASE WHEN (eval_base_wage_2026 * {MERIT_3PCT_3YR:.10f}) < floor_2029_annual THEN 1 ELSE 0 END AS fails_2029_with_3pct_merit,
    CASE WHEN (eval_base_wage_2026 * {MERIT_5PCT_3YR:.10f}) < floor_2029_annual THEN 1 ELSE 0 END AS fails_2029_with_5pct_merit,
    CASE WHEN eval_base_wage_2026 < floor_2027_annual
         THEN ROUND(floor_2027_annual - eval_base_wage_2026, 2) ELSE 0.0 END AS dollar_gap_2027,
    CASE WHEN eval_base_wage_2026 < floor_2029_annual
         THEN ROUND(floor_2029_annual - eval_base_wage_2026, 2) ELSE 0.0 END AS dollar_gap_2029_flat,
    CASE WHEN eval_base_wage_2026 < floor_2029_annual
         THEN ROUND((floor_2029_annual - eval_base_wage_2026) * 100.0 / eval_base_wage_2026, 2) ELSE 0.0 END AS total_raise_pct_2029,
    CASE WHEN eval_base_wage_2026 < floor_2029_annual
         THEN ROUND((POWER(floor_2029_annual / eval_base_wage_2026, 1.0 / 3.0) - 1.0) * 100.0, 2) ELSE 0.0 END AS annual_cagr_pct_2029
FROM base;

CREATE INDEX idx_ind29_filing ON lca_individuals_2029 (filing_type, fails_2029_flat);
CREATE INDEX idx_ind29_area ON lca_individuals_2029 (area_code, filing_type);
CREATE INDEX idx_ind29_level ON lca_individuals_2029 (pw_wage_level, fails_2029_flat);
CREATE INDEX idx_ind29_qtr ON lca_individuals_2029 (quarter, filing_type);
"""


def percentiles(vals: list[float], ps: list[int]) -> dict[int, float]:
    if not vals:
        return {p: 0.0 for p in ps}
    s = sorted(vals)
    n = len(s)
    return {p: s[min(n - 1, int(n * p / 100.0))] for p in ps}


def main() -> None:
    t0 = time.time()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            conn.executescript(BUILD_SQL)

        tot = conn.execute("SELECT COUNT(*) FROM lca_individuals_2029").fetchone()[0]
        print(f"Built lca_individuals_2029: {tot:,} clean individual H-1B workers in {time.time() - t0:.1f}s\n")

        # 1. Cohort composition
        print("=" * 104)
        print("1. HEADLINE PASS/FAIL BY FILING TYPE (2027 FLOOR vs. 2029 FLOOR WITH 3%/YR INFLATION)")
        print("=" * 104)
        print(
            f"{'Filing Type':18s} | {'Workers':>9s} | {'Fail 2027':>10s} | {'Fail 2029':>10s} | "
            f"{'Fail 2029':>10s} | {'Fail 2029':>10s} | {'Med 3yr':>8s} | {'Med CAGR':>8s}"
        )
        print(
            f"{'':18s} | {'':>9s} | {'(0% infl)':>10s} | {'(Flat pay)':>10s} | "
            f"{'(+3%/yr)':>10s} | {'(+5%/yr)':>10s} | {'Raise %':>8s} | {'(%/yr)':>8s}"
        )
        print("-" * 104)

        def print_group(label: str, where: str) -> None:
            r = conn.execute(
                f"""
                SELECT
                    COUNT(*) AS n,
                    SUM(fails_2027) AS f27,
                    SUM(fails_2029_flat) AS f29_0,
                    SUM(fails_2029_with_3pct_merit) AS f29_3,
                    SUM(fails_2029_with_5pct_merit) AS f29_5
                FROM lca_individuals_2029
                WHERE {where}
                """
            ).fetchone()
            n = r["n"]
            if not n:
                return
            raises = [
                row[0]
                for row in conn.execute(
                    f"SELECT total_raise_pct_2029 FROM lca_individuals_2029 WHERE {where} AND fails_2029_flat = 1"
                )
            ]
            cagrs = [
                row[0]
                for row in conn.execute(
                    f"SELECT annual_cagr_pct_2029 FROM lca_individuals_2029 WHERE {where} AND fails_2029_flat = 1"
                )
            ]
            med_r = percentiles(raises, [50])[50]
            med_c = percentiles(cagrs, [50])[50]
            print(
                f"{label:18s} | {n:9,d} | {r['f27']/n*100:9.2f}% | {r['f29_0']/n*100:9.2f}% | "
                f"{r['f29_3']/n*100:9.2f}% | {r['f29_5']/n*100:9.2f}% | {med_r:7.1f}% | {med_c:7.1f}%"
            )

        print_group("ALL INDIVIDUALS", "1=1")
        print("-" * 104)
        for ft in ["extension", "new_hire", "change_employer", "amended_petition", "change_prev_emp", "concurrent", "mixed"]:
            print_group(ft, f"filing_type = '{ft}'")

        # 2. Robustness checks: Q4 only, FROM-only vs TO-populated, Single-site vs Hybrid same-metro
        print("\n" + "=" * 104)
        print("2. ROBUSTNESS CHECKS ON lca_individuals_2029")
        print("=" * 104)
        print_group("Q4 Only (All)", "quarter = 'Q4'")
        print_group("Q4 Only (Ext)", "quarter = 'Q4' AND is_pure_extension = 1")
        print_group("FROM-only (exact)", "has_wage_to = 0")
        print_group("Has TO (range)", "has_wage_to = 1")
        print_group("1 worksite only", "is_hybrid_same_metro = 0")
        print_group("Hybrid same-metro", "is_hybrid_same_metro = 1")

        # 3. Wage level breakdown
        print("\n" + "=" * 104)
        print("3. BY CURRENT WAGE LEVEL (ALL INDIVIDUALS)")
        print("=" * 104)
        for lvl in ["I", "II", "III", "IV"]:
            print_group(f"Level {lvl}", f"pw_wage_level = '{lvl}'")

        # 4. 3-Year Raise % Distribution among failing 2029 workers (All vs Pure Extensions)
        print("\n" + "=" * 104)
        print("4. REQUIRED 3-YEAR RAISE (%) TO PASS IN 2029 (FLAT 2026 PAY vs. 2029 FLOOR)")
        print("=" * 104)
        for title, where in [
            ("All Failing in 2029", "fails_2029_flat = 1"),
            ("Pure Extensions Failing in 2029", "is_pure_extension = 1 AND fails_2029_flat = 1"),
        ]:
            vals = [r[0] for r in conn.execute(f"SELECT total_raise_pct_2029 FROM lca_individuals_2029 WHERE {where}")]
            cagrs = [r[0] for r in conn.execute(f"SELECT annual_cagr_pct_2029 FROM lca_individuals_2029 WHERE {where}")]
            p = percentiles(vals, [20, 40, 50, 60, 80, 90])
            pc = percentiles(cagrs, [20, 40, 50, 60, 80, 90])
            print(f"\n  [{title} — n = {len(vals):,}]")
            print(f"    Total 3-yr raise quintiles: 20th={p[20]:.1f}% | 40th={p[40]:.1f}% | Median={p[50]:.1f}% | 60th={p[60]:.1f}% | 80th={p[80]:.1f}% | 90th={p[90]:.1f}%")
            print(f"    Annual CAGR (%/yr) needed:  20th={pc[20]:.1f}% | 40th={pc[40]:.1f}% | Median={pc[50]:.1f}% | 60th={pc[60]:.1f}% | 80th={pc[80]:.1f}% | 90th={pc[90]:.1f}%")

            buckets = [
                ("0% - 10%", 0, 10),
                ("10% - 20%", 10, 20),
                ("20% - 30%", 20, 30),
                ("30% - 40%", 30, 40),
                ("40% - 50%", 40, 50),
                ("50%+", 50, 1e9),
            ]
            n = len(vals)
            for lbl, lo, hi in buckets:
                cnt = sum(1 for v in vals if lo <= v < hi)
                print(f"      {lbl:10s}: {cnt:8,d} ({cnt/n*100:5.2f}%)")

    finally:
        conn.close()


if __name__ == "__main__":
    main()

