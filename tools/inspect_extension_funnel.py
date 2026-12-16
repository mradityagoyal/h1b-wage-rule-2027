"""Inspect the exact FY 2026 H-1B filtering waterfall from 492,941 cases down to individual extensions."""

from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path("data/lca_analysis.db")


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    try:
        steps = [
            ("0. All rows in lca_cases (already H-1B Certified)", "1=1"),
            ("1. + OEWS leveled (is_oews = 1)", "is_oews = 1"),
            ("2. + Single worker (total_worker_positions = 1)", "is_oews = 1 AND total_worker_positions = 1"),
            ("3. + Extension (continued_employment > 0)", "is_oews = 1 AND total_worker_positions = 1 AND continued_employment > 0"),
            (
                "4. + Single location (total_worksite_locations = 1)",
                "is_oews = 1 AND total_worker_positions = 1 AND continued_employment > 0 AND total_worksite_locations = 1",
            ),
            (
                "5. + Pure ext & Full-Time (Y)",
                "is_oews = 1 AND total_worker_positions = 1 AND continued_employment = 1 "
                "AND new_employment = 0 AND change_previous_employment = 0 AND change_employer = 0 "
                "AND amended_petition = 0 AND new_concurrent_employment = 0 "
                "AND total_worksite_locations = 1 AND full_time_position = 'Y'",
            ),
            (
                "6. + FROM-only (TO blank)",
                "is_oews = 1 AND total_worker_positions = 1 AND continued_employment = 1 "
                "AND new_employment = 0 AND change_previous_employment = 0 AND change_employer = 0 "
                "AND amended_petition = 0 AND new_concurrent_employment = 0 "
                "AND total_worksite_locations = 1 AND full_time_position = 'Y' AND primary_wage_to_populated = 0",
            ),
        ]

        print("=== STEP-BY-STEP FUNNEL (lca_cases) ===")
        for lbl, cond in steps:
            cnt = conn.execute(f"SELECT COUNT(*) FROM lca_cases WHERE {cond}").fetchone()[0]
            print(f"  {lbl:55s}: {cnt:8,d}")

        print("\n=== ALL 492,941 CERTIFIED H-1B CASES BY FILING TYPE ===")
        for col in [
            "new_employment",
            "continued_employment",
            "change_previous_employment",
            "change_employer",
            "amended_petition",
            "new_concurrent_employment",
        ]:
            cnt = conn.execute(f"SELECT COUNT(*) FROM lca_cases WHERE {col} > 0").fetchone()[0]
            print(f"  {col:28s}: {cnt:8,d} cases ({cnt/492941*100:5.1f}%)")

        print("\n=== AMONG 1-WORKER OEWS EXTENSIONS (Step 3), MULTI-WORKSITE BREAKDOWN ===")
        q = """
        SELECT
            CASE WHEN w_cnt = 1 THEN '1 worksite'
                 WHEN area_cnt = 1 THEN '2+ worksites (SAME metro Area, e.g. hybrid home+office)'
                 ELSE '2+ worksites (DIFFERENT metro Areas)' END AS grp,
            COUNT(*) AS cases
        FROM (
            SELECT c.case_number, COUNT(w.worksite_id) AS w_cnt, COUNT(DISTINCT w.area_code) AS area_cnt
            FROM lca_cases c
            JOIN lca_worksites w ON w.case_number = c.case_number
            WHERE c.is_oews = 1 AND c.total_worker_positions = 1 AND c.continued_employment > 0
            GROUP BY c.case_number
        )
        GROUP BY grp
        ORDER BY cases DESC
        """
        for grp, cnt in conn.execute(q):
            print(f"  {grp:58s}: {cnt:8,d}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()

