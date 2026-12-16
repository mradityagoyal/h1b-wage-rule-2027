"""Step 5: Evaluate +1 wage-level shift across all worksites and populate lca_evaluation."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path

DB_PATH = Path("data/lca_analysis.db")

EVALUATE_WORKSITES_SQL = """
WITH floor_calc AS (
    SELECT
        w.worksite_id,
        w.is_oews,
        w.area_code,
        w.eval_wage_annual,
        ow.area_code AS ow_matched,
        CASE w.pw_wage_level
            WHEN 'I'   THEN ow.level2_annual
            WHEN 'II'  THEN ow.level3_annual
            WHEN 'III' THEN ow.level4_annual
            WHEN 'IV'  THEN ow.level5_synthetic_annual
            ELSE NULL
        END AS new_floor
    FROM lca_worksites w
    JOIN lca_cases c ON c.case_number = w.case_number
    LEFT JOIN oflc_wages ow
           ON ow.area_code = w.area_code
          AND ow.soc_code  = c.soc_code
)
UPDATE lca_worksites
SET
    new_required_floor_annual = (
        SELECT fc.new_floor FROM floor_calc fc WHERE fc.worksite_id = lca_worksites.worksite_id
    ),
    floor_lookup_status = (
        SELECT
            CASE
                WHEN fc.is_oews = 0 THEN 'no_oews_level'
                WHEN fc.area_code IS NULL THEN 'unmatched_area'
                WHEN fc.ow_matched IS NULL THEN 'unmatched_soc_area'
                WHEN fc.new_floor IS NULL THEN 'no_leveled_wage_in_table'
                ELSE 'matched'
            END
        FROM floor_calc fc
        WHERE fc.worksite_id = lca_worksites.worksite_id
    ),
    fails_new_floor = (
        SELECT
            CASE
                WHEN fc.is_oews = 1 AND fc.new_floor IS NOT NULL AND fc.eval_wage_annual IS NOT NULL THEN
                    CASE WHEN fc.eval_wage_annual < fc.new_floor THEN 1 ELSE 0 END
                ELSE NULL
            END
        FROM floor_calc fc
        WHERE fc.worksite_id = lca_worksites.worksite_id
    ),
    wage_gap_annual = (
        SELECT
            CASE
                WHEN fc.is_oews = 1 AND fc.new_floor IS NOT NULL AND fc.eval_wage_annual IS NOT NULL THEN
                    CASE WHEN fc.eval_wage_annual < fc.new_floor
                         THEN ROUND(fc.new_floor - fc.eval_wage_annual, 2)
                         ELSE 0.0
                    END
                ELSE NULL
            END
        FROM floor_calc fc
        WHERE fc.worksite_id = lca_worksites.worksite_id
    );
"""

POPULATE_EVALUATION_SQL = """
DELETE FROM lca_evaluation;

INSERT INTO lca_evaluation (
    case_number,
    fiscal_year,
    total_worker_positions,
    worksite_count,
    is_multi_worksite,
    is_oews,
    eval_status,
    fails_primary_worksite,
    fails_any_worksite,
    fails_secondary_only,
    failed_worksite_count,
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
    GROUP BY case_number
)
SELECT
    c.case_number,
    c.fiscal_year,
    c.total_worker_positions,
    COALESCE(a.worksite_count, 0) AS worksite_count,
    CASE WHEN COALESCE(a.worksite_count, 0) > 1 THEN 1 ELSE 0 END AS is_multi_worksite,
    c.is_oews,
    CASE
        WHEN c.is_oews = 0 AND COALESCE(a.any_ws_oews, 0) = 0 THEN 'excluded_non_oews'
        WHEN COALESCE(a.matched_ws_count, 0) > 0 THEN 'evaluated'
        ELSE 'unmatched_wage_data'
    END AS eval_status,
    a.fails_primary,
    a.fails_any,
    CASE
        WHEN a.fails_any = 1 AND COALESCE(a.fails_primary, 0) = 0 THEN 1
        WHEN a.fails_any IS NOT NULL THEN 0
        ELSE NULL
    END AS fails_secondary_only,
    COALESCE(a.failed_ws_count, 0),
    COALESCE(a.max_gap, 0.0)
FROM lca_cases c
LEFT JOIN ws_agg a ON a.case_number = c.case_number;
"""


def main() -> None:
    t0 = time.time()
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("PRAGMA temp_store = MEMORY;")
        conn.execute("PRAGMA cache_size = -64000;")

        print("Updating worksite-level floors and pass/fail flags...")
        with conn:
            conn.executescript(EVALUATE_WORKSITES_SQL)

        print("Populating case-level lca_evaluation rollup...")
        with conn:
            conn.executescript(POPULATE_EVALUATION_SQL)

        # Print quick diagnostics
        print("\n--- Worksite floor_lookup_status breakdown ---")
        for status, cnt in conn.execute(
            "SELECT floor_lookup_status, COUNT(*) FROM lca_worksites GROUP BY floor_lookup_status ORDER BY COUNT(*) DESC"
        ):
            print(f"  {status:26s}: {cnt:8,d}")

        print("\n--- Case-level lca_evaluation status breakdown ---")
        for status, cases, workers in conn.execute(
            """
            SELECT eval_status, COUNT(*), SUM(total_worker_positions)
            FROM lca_evaluation
            GROUP BY eval_status
            ORDER BY COUNT(*) DESC
            """
        ):
            print(f"  {status:22s}: {cases:8,d} cases | {workers:10,d} workers")

        mixed = conn.execute(
            """
            SELECT COUNT(*)
            FROM lca_cases c
            JOIN (
                SELECT case_number, MIN(is_oews) AS min_o, MAX(is_oews) AS max_o
                FROM lca_worksites GROUP BY case_number
            ) w ON w.case_number = c.case_number
            WHERE w.min_o != w.max_o
            """
        ).fetchone()[0]
        print(f"\nMulti-worksite cases mixing OEWS and non-OEWS worksites: {mixed:,}")

    finally:
        conn.close()

    print(f"\nStep 5 complete in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()

