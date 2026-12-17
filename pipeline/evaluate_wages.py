"""Evaluate +1 wage-level shift across lca_worksites and populate lca_evaluation for a given fiscal year.

Usage:
    python pipeline/evaluate_wages.py --year 2026
    python pipeline/evaluate_wages.py --year 2024
    python pipeline/evaluate_wages.py --year 2025
"""

from __future__ import annotations

import argparse
import sqlite3
import time
from pathlib import Path

DB_PATH = Path("data/lca_analysis.db")


def evaluate_year(year: int) -> None:
    t0 = time.time()
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("PRAGMA temp_store = MEMORY;")
        conn.execute("PRAGMA cache_size = -64000;")

        print(f"Evaluating FY {year} worksite floors and case-level lca_evaluation...")
        with conn:
            conn.executescript(
                f"""
                DROP TABLE IF EXISTS tmp_ws_eval;
                CREATE TEMP TABLE tmp_ws_eval (
                    worksite_id INTEGER PRIMARY KEY,
                    new_floor REAL,
                    lookup_status TEXT,
                    fails_floor INTEGER,
                    wage_gap REAL
                );

                INSERT INTO tmp_ws_eval (worksite_id, new_floor, lookup_status, fails_floor, wage_gap)
                SELECT
                    w.worksite_id,
                    nf.new_floor,
                    CASE
                        WHEN w.is_oews = 0 THEN 'no_oews_level'
                        WHEN w.area_code IS NULL THEN 'unmatched_area'
                        WHEN nf.ow_matched IS NULL THEN 'unmatched_soc_area'
                        WHEN nf.new_floor IS NULL THEN 'no_leveled_wage_in_table'
                        ELSE 'matched'
                    END AS lookup_status,
                    CASE
                        WHEN w.is_oews = 1 AND nf.new_floor IS NOT NULL AND w.eval_wage_annual IS NOT NULL THEN
                            CASE WHEN w.eval_wage_annual < nf.new_floor THEN 1 ELSE 0 END
                        ELSE NULL
                    END AS fails_floor,
                    CASE
                        WHEN w.is_oews = 1 AND nf.new_floor IS NOT NULL AND w.eval_wage_annual IS NOT NULL THEN
                            CASE WHEN w.eval_wage_annual < nf.new_floor
                                 THEN ROUND(nf.new_floor - w.eval_wage_annual, 2)
                                 ELSE 0.0
                            END
                        ELSE NULL
                    END AS wage_gap
                FROM lca_worksites w
                JOIN lca_cases c ON c.case_number = w.case_number
                LEFT JOIN (
                    SELECT
                        w2.worksite_id,
                        ow.area_code AS ow_matched,
                        CASE w2.pw_wage_level
                            WHEN 'I'   THEN ow.level2_annual
                            WHEN 'II'  THEN ow.level3_annual
                            WHEN 'III' THEN ow.level4_annual
                            WHEN 'IV'  THEN ow.level5_synthetic_annual
                            ELSE NULL
                        END AS new_floor
                    FROM lca_worksites w2
                    JOIN lca_cases c2 ON c2.case_number = w2.case_number
                    LEFT JOIN oflc_wages ow
                           ON ow.area_code = w2.area_code
                          AND ow.soc_code  = c2.soc_code
                    WHERE w2.fiscal_year = {year}
                ) nf ON nf.worksite_id = w.worksite_id
                WHERE w.fiscal_year = {year};

                UPDATE lca_worksites
                SET
                    new_required_floor_annual = (SELECT t.new_floor FROM tmp_ws_eval t WHERE t.worksite_id = lca_worksites.worksite_id),
                    floor_lookup_status       = (SELECT t.lookup_status FROM tmp_ws_eval t WHERE t.worksite_id = lca_worksites.worksite_id),
                    fails_new_floor           = (SELECT t.fails_floor FROM tmp_ws_eval t WHERE t.worksite_id = lca_worksites.worksite_id),
                    wage_gap_annual           = (SELECT t.wage_gap FROM tmp_ws_eval t WHERE t.worksite_id = lca_worksites.worksite_id)
                WHERE fiscal_year = {year};

                DROP TABLE IF EXISTS tmp_ws_eval;

                DELETE FROM lca_evaluation WHERE fiscal_year = {year};

                INSERT INTO lca_evaluation (
                    case_number, fiscal_year, total_worker_positions, worksite_count,
                    is_multi_worksite, is_oews, eval_status, fails_primary_worksite,
                    fails_any_worksite, fails_secondary_only, failed_worksite_count,
                    max_wage_gap_annual
                )
                WITH ws_agg AS (
                    SELECT
                        case_number,
                        COUNT(*) AS worksite_count,
                        MAX(is_oews) AS any_ws_oews,
                        SUM(CASE WHEN floor_lookup_status = 'matched' THEN 1 ELSE 0 END) AS matched_ws_count,
                        MAX(CASE WHEN is_primary = 1 THEN fails_new_floor END) AS fails_primary,
                        MAX(fails_new_floor) AS fails_any,
                        SUM(CASE WHEN fails_new_floor = 1 THEN 1 ELSE 0 END) AS failed_ws_count,
                        COALESCE(MAX(wage_gap_annual), 0.0) AS max_gap
                    FROM lca_worksites
                    WHERE fiscal_year = {year}
                    GROUP BY case_number
                )
                SELECT
                    c.case_number,
                    c.fiscal_year,
                    c.total_worker_positions,
                    COALESCE(a.worksite_count, 0),
                    CASE WHEN COALESCE(a.worksite_count, 0) > 1 THEN 1 ELSE 0 END,
                    c.is_oews,
                    CASE
                        WHEN c.is_oews = 0 AND COALESCE(a.any_ws_oews, 0) = 0 THEN 'excluded_non_oews'
                        WHEN COALESCE(a.matched_ws_count, 0) > 0 THEN 'evaluated'
                        ELSE 'unmatched_wage_data'
                    END,
                    a.fails_primary,
                    a.fails_any,
                    CASE
                        WHEN a.fails_any = 1 AND COALESCE(a.fails_primary, 0) = 0 THEN 1
                        WHEN a.fails_any IS NOT NULL THEN 0
                        ELSE NULL
                    END,
                    COALESCE(a.failed_ws_count, 0),
                    COALESCE(a.max_gap, 0.0)
                FROM lca_cases c
                LEFT JOIN ws_agg a ON a.case_number = c.case_number
                WHERE c.fiscal_year = {year};
                """
            )

        print(f"--- FY {year} lca_evaluation status ---")
        for status, cases, workers in conn.execute(
            "SELECT eval_status, COUNT(*), SUM(total_worker_positions) FROM lca_evaluation WHERE fiscal_year = ? GROUP BY eval_status ORDER BY COUNT(*) DESC",
            (year,),
        ):
            print(f"  {status:22s}: {cases:8,d} cases | {workers:10,d} workers")
    finally:
        conn.close()

    print(f"FY {year} evaluation complete in {time.time() - t0:.1f}s")


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate +1 wage-level shift for a fiscal year.")
    parser.add_argument("--year", type=int, default=2026, choices=[2024, 2025, 2026])
    args = parser.parse_args()
    evaluate_year(args.year)


if __name__ == "__main__":
    main()
