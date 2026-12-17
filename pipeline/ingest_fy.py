"""Ingest FY 2024 or FY 2025 Certified H-1B LCAs and worksites into clean year-specific SQLite tables.

Usage:
    python pipeline/ingest_fy.py --year 2024
    python pipeline/ingest_fy.py --year 2025

Creates `lca_cases_fy{year}` and `lca_worksites_fy{year}` inside `data/lca_analysis.db`
without modifying any other fiscal year's tables. If `oflc_geographies` / `oflc_wages`
do not yet exist in the DB, initializes them from `OFLC_Wages_2026-27.zip`.
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
import time
from collections import Counter
from pathlib import Path

from python_calamine import CalamineWorkbook

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ingest_data import (
    DATA_DIR,
    DB_PATH,
    OEWS_LEVELS,
    annualize_wage,
    ensure_oflc_csvs,
    format_date,
    load_geographies,
    load_oflc_wages,
    norm_str,
    normalize_soc,
    resolve_area,
    to_float,
    to_int,
)

OFLC_TABLES_SQL = """
CREATE TABLE IF NOT EXISTS oflc_geographies (
    area_code TEXT NOT NULL,
    area_name TEXT NOT NULL,
    state_abbr TEXT NOT NULL,
    state_name TEXT NOT NULL,
    county_town_name TEXT NOT NULL,
    county_clean TEXT NOT NULL,
    PRIMARY KEY (state_abbr, county_town_name)
);
CREATE INDEX IF NOT EXISTS idx_geo_state_clean ON oflc_geographies (state_name, county_clean);
CREATE INDEX IF NOT EXISTS idx_geo_abbr_clean ON oflc_geographies (state_abbr, county_clean);

CREATE TABLE IF NOT EXISTS oflc_wages (
    area_code TEXT NOT NULL,
    soc_code TEXT NOT NULL,
    geo_lvl INTEGER,
    wage_label TEXT,
    level1_annual REAL,
    level2_annual REAL,
    level3_annual REAL,
    level4_annual REAL,
    level5_synthetic_annual REAL,
    average_annual REAL,
    PRIMARY KEY (area_code, soc_code)
);
"""


def fy_schema_sql(year: int) -> str:
    return f"""
DROP TABLE IF EXISTS lca_worksites_fy{year};
DROP TABLE IF EXISTS lca_cases_fy{year};

CREATE TABLE lca_cases_fy{year} (
    case_number TEXT PRIMARY KEY,
    fiscal_year INTEGER NOT NULL,
    quarter TEXT NOT NULL,
    received_date TEXT,
    decision_date TEXT,
    begin_date TEXT,
    end_date TEXT,
    visa_class TEXT NOT NULL,
    case_status TEXT NOT NULL,
    employer_name TEXT,
    employer_state TEXT,
    naics_code TEXT,
    job_title TEXT,
    soc_code_raw TEXT,
    soc_code TEXT,
    soc_title TEXT,
    full_time_position TEXT,
    total_worker_positions INTEGER NOT NULL,
    new_employment INTEGER DEFAULT 0,
    continued_employment INTEGER DEFAULT 0,
    change_previous_employment INTEGER DEFAULT 0,
    new_concurrent_employment INTEGER DEFAULT 0,
    change_employer INTEGER DEFAULT 0,
    amended_petition INTEGER DEFAULT 0,
    total_worksite_locations INTEGER DEFAULT 1,
    primary_pw_wage_level TEXT,
    primary_pw_other_source TEXT,
    primary_pw_tracking_number TEXT,
    is_oews INTEGER NOT NULL,
    primary_wage_from_annual REAL,
    primary_wage_to_annual REAL,
    primary_wage_to_populated INTEGER NOT NULL,
    primary_eval_wage_annual REAL,
    h1b_dependent TEXT
);

CREATE INDEX idx_c{year}_end_date ON lca_cases_fy{year} (end_date, is_oews);
CREATE INDEX idx_c{year}_soc ON lca_cases_fy{year} (soc_code);
CREATE INDEX idx_c{year}_employer ON lca_cases_fy{year} (employer_name);

CREATE TABLE lca_worksites_fy{year} (
    worksite_id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_number TEXT NOT NULL REFERENCES lca_cases_fy{year}(case_number),
    worksite_seq INTEGER NOT NULL,
    is_primary INTEGER NOT NULL,
    worksite_workers INTEGER,
    worksite_city TEXT,
    worksite_county_raw TEXT,
    worksite_state_raw TEXT,
    worksite_postal_code TEXT,
    area_code TEXT,
    area_match_method TEXT,
    pw_wage_level TEXT,
    pw_other_source TEXT,
    is_oews INTEGER NOT NULL,
    wage_unit_of_pay TEXT,
    wage_from_raw REAL,
    wage_to_raw REAL,
    wage_from_annual REAL,
    wage_to_annual REAL,
    wage_to_populated INTEGER NOT NULL,
    eval_wage_annual REAL,
    current_pw_annual REAL,
    new_required_floor_annual REAL,
    floor_lookup_status TEXT
);

CREATE INDEX idx_ws{year}_case ON lca_worksites_fy{year} (case_number);
CREATE INDEX idx_ws{year}_area_level ON lca_worksites_fy{year} (area_code, pw_wage_level);
"""


def backfill_zip_sql(year: int) -> str:
    """Backfill missing area_code (e.g. blank WORKSITE_COUNTY in FY25 Q4) via indexed (state, zip5) temp table."""
    return f"""
DROP TABLE IF EXISTS tmp_zip_best;
CREATE TEMP TABLE tmp_zip_best (
    st TEXT NOT NULL,
    zip5 TEXT NOT NULL,
    area_code TEXT NOT NULL,
    PRIMARY KEY (st, zip5)
);

WITH zip_counts AS (
    SELECT
        UPPER(TRIM(worksite_state_raw)) AS st,
        SUBSTR(TRIM(worksite_postal_code), 1, 5) AS zip5,
        area_code,
        COUNT(*) AS cnt
    FROM lca_worksites_fy{year}
    WHERE area_code IS NOT NULL
      AND LENGTH(TRIM(worksite_postal_code)) >= 5
    GROUP BY st, zip5, area_code
)
INSERT INTO tmp_zip_best (st, zip5, area_code)
SELECT st, zip5, area_code
FROM (
    SELECT st, zip5, area_code,
           ROW_NUMBER() OVER (PARTITION BY st, zip5 ORDER BY cnt DESC) AS rn
    FROM zip_counts
)
WHERE rn = 1;

UPDATE lca_worksites_fy{year}
SET
    area_code = (
        SELECT zb.area_code FROM tmp_zip_best zb
        WHERE zb.st = UPPER(TRIM(lca_worksites_fy{year}.worksite_state_raw))
          AND zb.zip5 = SUBSTR(TRIM(lca_worksites_fy{year}.worksite_postal_code), 1, 5)
    ),
    area_match_method = 'zip_backfill'
WHERE area_code IS NULL
  AND LENGTH(TRIM(worksite_postal_code)) >= 5
  AND EXISTS (
      SELECT 1 FROM tmp_zip_best zb
      WHERE zb.st = UPPER(TRIM(lca_worksites_fy{year}.worksite_state_raw))
        AND zb.zip5 = SUBSTR(TRIM(lca_worksites_fy{year}.worksite_postal_code), 1, 5)
  );

DROP TABLE IF EXISTS tmp_zip_best;
"""


def evaluate_ws_sql(year: int) -> str:
    return f"""
WITH floor_calc AS (
    SELECT
        w.worksite_id,
        w.is_oews,
        w.area_code,
        ow.area_code AS ow_matched,
        CASE w.pw_wage_level
            WHEN 'I'   THEN ow.level2_annual
            WHEN 'II'  THEN ow.level3_annual
            WHEN 'III' THEN ow.level4_annual
            WHEN 'IV'  THEN ow.level5_synthetic_annual
            ELSE NULL
        END AS new_floor
    FROM lca_worksites_fy{year} w
    JOIN lca_cases_fy{year} c ON c.case_number = w.case_number
    LEFT JOIN oflc_wages ow
           ON ow.area_code = w.area_code
          AND ow.soc_code  = c.soc_code
)
UPDATE lca_worksites_fy{year}
SET
    new_required_floor_annual = (
        SELECT fc.new_floor FROM floor_calc fc WHERE fc.worksite_id = lca_worksites_fy{year}.worksite_id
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
        WHERE fc.worksite_id = lca_worksites_fy{year}.worksite_id
    );
"""


def find_fy_files(year: int) -> tuple[list[Path], Path]:
    lca_files = sorted(DATA_DIR.rglob(f"LCA_Disclosure_Data_FY{year}_Q*.xlsx"))
    if len(lca_files) < 4:
        raise FileNotFoundError(
            f"Expected 4 quarterly files LCA_Disclosure_Data_FY{year}_Q1..Q4.xlsx under data/, found {len(lca_files)}."
        )
    ws_matches = sorted(DATA_DIR.rglob(f"LCA_Worksites_FY{year}_Q4.xlsx"))
    if not ws_matches:
        raise FileNotFoundError(f"Could not find LCA_Worksites_FY{year}_Q4.xlsx under data/.")
    return lca_files, ws_matches[0]


def ensure_oflc_tables(conn: sqlite3.Connection) -> tuple[dict[tuple[str, str], str], dict[tuple[str, str], str]]:
    conn.executescript(OFLC_TABLES_SQL)
    geo_cnt = conn.execute("SELECT COUNT(*) FROM oflc_geographies").fetchone()[0]
    wage_cnt = conn.execute("SELECT COUNT(*) FROM oflc_wages").fetchone()[0]
    if geo_cnt == 0 or wage_cnt == 0:
        geo_path, alc_path = ensure_oflc_csvs()
        if geo_cnt == 0:
            load_geographies(conn, geo_path)
        if wage_cnt == 0:
            load_oflc_wages(conn, alc_path)

    geo_exact: dict[tuple[str, str], str] = {}
    geo_clean: dict[tuple[str, str], str] = {}
    for area, st_ab, st_full, ct_raw, ct_clean in conn.execute(
        "SELECT area_code, state_abbr, state_name, county_town_name, county_clean FROM oflc_geographies"
    ):
        for st in (st_ab.upper(), st_full.upper()):
            geo_exact[(st, ct_raw.upper())] = area
            geo_clean[(st, ct_clean.upper())] = area
    print(f"Loaded geography lookups from DB: {len(geo_exact):,} exact keys")
    return geo_exact, geo_clean


def load_fy_cases(conn: sqlite3.Connection, year: int, lca_files: list[Path]) -> set[str]:
    loaded_cases: set[str] = set()
    batch: list[tuple] = []
    batch_size = 20_000

    insert_sql = f"""
        INSERT OR IGNORE INTO lca_cases_fy{year} (
            case_number, fiscal_year, quarter, received_date, decision_date,
            begin_date, end_date, visa_class, case_status, employer_name,
            employer_state, naics_code, job_title, soc_code_raw, soc_code,
            soc_title, full_time_position, total_worker_positions,
            new_employment, continued_employment, change_previous_employment,
            new_concurrent_employment, change_employer, amended_petition,
            total_worksite_locations, primary_pw_wage_level, primary_pw_other_source,
            primary_pw_tracking_number, is_oews, primary_wage_from_annual,
            primary_wage_to_annual, primary_wage_to_populated,
            primary_eval_wage_annual, h1b_dependent
        ) VALUES (
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
        )
    """

    for path in lca_files:
        q_label = path.stem.split("_")[-1]
        wb = CalamineWorkbook.from_path(str(path))
        rows_iter = iter(wb.get_sheet_by_name(wb.sheet_names[0]).to_python())
        header = [norm_str(c) for c in next(rows_iter)]
        idx = {c: i for i, c in enumerate(header)}
        h1b_dep_idx = idx.get("H_1B_DEPENDENT", idx.get("H-1B_DEPENDENT"))

        q_loaded = 0
        for row in rows_iter:
            vc = norm_str(row[idx["VISA_CLASS"]])
            cs = norm_str(row[idx["CASE_STATUS"]])
            if vc != "H-1B" or cs != "Certified":
                continue

            cn = norm_str(row[idx["CASE_NUMBER"]])
            if cn in loaded_cases:
                continue

            soc_raw = norm_str(row[idx["SOC_CODE"]])
            soc_norm = normalize_soc(soc_raw)

            pw_lvl = norm_str(row[idx["PW_WAGE_LEVEL"]])
            is_oews = 1 if pw_lvl in OEWS_LEVELS else 0

            w_unit = norm_str(row[idx["WAGE_UNIT_OF_PAY"]])
            w_from_a = annualize_wage(to_float(row[idx["WAGE_RATE_OF_PAY_FROM"]]), w_unit)
            w_to_raw = to_float(row[idx["WAGE_RATE_OF_PAY_TO"]])
            w_to_pop = 1 if w_to_raw is not None else 0
            w_to_a = annualize_wage(w_to_raw, w_unit) if w_to_pop else None
            eval_w = w_to_a if w_to_a is not None else w_from_a

            batch.append((
                cn,
                year,
                q_label,
                format_date(row[idx["RECEIVED_DATE"]]),
                format_date(row[idx["DECISION_DATE"]]),
                format_date(row[idx["BEGIN_DATE"]]),
                format_date(row[idx["END_DATE"]]),
                vc,
                cs,
                norm_str(row[idx["EMPLOYER_NAME"]]),
                norm_str(row[idx["EMPLOYER_STATE"]]),
                norm_str(row[idx["NAICS_CODE"]]),
                norm_str(row[idx["JOB_TITLE"]]),
                soc_raw,
                soc_norm,
                norm_str(row[idx["SOC_TITLE"]]),
                norm_str(row[idx["FULL_TIME_POSITION"]]),
                to_int(row[idx["TOTAL_WORKER_POSITIONS"]]),
                to_int(row[idx["NEW_EMPLOYMENT"]]),
                to_int(row[idx["CONTINUED_EMPLOYMENT"]]),
                to_int(row[idx["CHANGE_PREVIOUS_EMPLOYMENT"]]),
                to_int(row[idx["NEW_CONCURRENT_EMPLOYMENT"]]),
                to_int(row[idx["CHANGE_EMPLOYER"]]),
                to_int(row[idx["AMENDED_PETITION"]]),
                to_int(row[idx["TOTAL_WORKSITE_LOCATIONS"]]),
                pw_lvl,
                norm_str(row[idx["PW_OTHER_SOURCE"]]),
                norm_str(row[idx["PW_TRACKING_NUMBER"]]),
                is_oews,
                w_from_a,
                w_to_a,
                w_to_pop,
                eval_w,
                norm_str(row[h1b_dep_idx]) if h1b_dep_idx is not None else "",
            ))
            loaded_cases.add(cn)
            q_loaded += 1

            if len(batch) >= batch_size:
                conn.executemany(insert_sql, batch)
                batch.clear()

        print(f"  {path.name}: loaded {q_loaded:,} Certified H-1B cases")

    if batch:
        conn.executemany(insert_sql, batch)
        batch.clear()

    print(f"Loaded lca_cases_fy{year} total: {len(loaded_cases):,} rows")
    return loaded_cases


def load_fy_worksites(
    conn: sqlite3.Connection,
    year: int,
    ws_path: Path,
    valid_cases: set[str],
    geo_exact: dict[tuple[str, str], str],
    geo_clean: dict[tuple[str, str], str],
) -> None:
    insert_sql = f"""
        INSERT INTO lca_worksites_fy{year} (
            case_number, worksite_seq, is_primary, worksite_workers,
            worksite_city, worksite_county_raw, worksite_state_raw, worksite_postal_code,
            area_code, area_match_method, pw_wage_level, pw_other_source, is_oews,
            wage_unit_of_pay, wage_from_raw, wage_to_raw,
            wage_from_annual, wage_to_annual, wage_to_populated,
            eval_wage_annual, current_pw_annual
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """

    wb = CalamineWorkbook.from_path(str(ws_path))
    rows_iter = iter(wb.get_sheet_by_name(wb.sheet_names[0]).to_python())
    header = [norm_str(c) for c in next(rows_iter)]
    idx = {c: i for i, c in enumerate(header)}

    seq_counter: Counter[str] = Counter()
    match_stats: Counter[str] = Counter()
    batch: list[tuple] = []
    batch_size = 25_000
    total_loaded = 0

    for row in rows_iter:
        cn = norm_str(row[idx["CASE_NUMBER"]])
        if cn not in valid_cases:
            continue

        seq_counter[cn] += 1
        seq = seq_counter[cn]
        is_primary = 1 if seq == 1 else 0

        st_raw = norm_str(row[idx["WORKSITE_STATE"]])
        ct_raw = norm_str(row[idx["WORKSITE_COUNTY"]])
        area_code, match_method = resolve_area(st_raw, ct_raw, geo_exact, geo_clean)
        match_stats[match_method] += 1

        pw_lvl = norm_str(row[idx["PW_WAGE_LEVEL"]])
        is_oews = 1 if pw_lvl in OEWS_LEVELS else 0

        w_unit = norm_str(row[idx["WAGE_UNIT_OF_PAY"]])
        w_from_raw = to_float(row[idx["WAGE_RATE_OF_PAY_FROM"]])
        w_to_raw = to_float(row[idx["WAGE_RATE_OF_PAY_TO"]])
        w_from_a = annualize_wage(w_from_raw, w_unit)
        w_to_pop = 1 if w_to_raw is not None else 0
        w_to_a = annualize_wage(w_to_raw, w_unit) if w_to_pop else None
        eval_w = w_to_a if w_to_a is not None else w_from_a

        pw_unit = norm_str(row[idx["PW_UNIT_OF_PAY"]])
        cur_pw_a = annualize_wage(to_float(row[idx["PREVAILING_WAGE"]]), pw_unit)

        batch.append((
            cn,
            seq,
            is_primary,
            to_int(row[idx["WORKSITE_WORKERS"]]),
            norm_str(row[idx["WORKSITE_CITY"]]),
            ct_raw,
            st_raw,
            norm_str(row[idx["WORKSITE_POSTAL_CODE"]]),
            area_code,
            match_method,
            pw_lvl,
            norm_str(row[idx["PW_OTHER_SOURCE"]]),
            is_oews,
            w_unit,
            w_from_raw,
            w_to_raw,
            w_from_a,
            w_to_a,
            w_to_pop,
            eval_w,
            cur_pw_a,
        ))
        total_loaded += 1

        if len(batch) >= batch_size:
            conn.executemany(insert_sql, batch)
            batch.clear()

    if batch:
        conn.executemany(insert_sql, batch)
        batch.clear()

    print(f"Loaded lca_worksites_fy{year}: {total_loaded:,} rows across {len(seq_counter):,} cases")
    for method, cnt in match_stats.most_common():
        print(f"  {method:10s}: {cnt:8,d} ({cnt/total_loaded*100:5.2f}%)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest FY 2024 or FY 2025 H-1B LCAs into SQLite.")
    parser.add_argument("--year", type=int, required=True, choices=[2024, 2025], help="Fiscal year to ingest.")
    args = parser.parse_args()
    year = args.year

    t0 = time.time()
    lca_files, ws_path = find_fy_files(year)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("PRAGMA synchronous = OFF;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA temp_store = MEMORY;")
        conn.execute("PRAGMA cache_size = -64000;")

        with conn:
            geo_exact, geo_clean = ensure_oflc_tables(conn)
            conn.executescript(fy_schema_sql(year))
            valid_cases = load_fy_cases(conn, year, lca_files)
            load_fy_worksites(conn, year, ws_path, valid_cases, geo_exact, geo_clean)

        print(f"Backfilling blank counties via (state, zip5) on lca_worksites_fy{year}...")
        with conn:
            conn.executescript(backfill_zip_sql(year))

        print(f"Evaluating 2027 prevailing wage floors on lca_worksites_fy{year}...")
        with conn:
            conn.executescript(evaluate_ws_sql(year))

        print(f"\n--- lca_worksites_fy{year} floor_lookup_status ---")
        for status, cnt in conn.execute(
            f"SELECT floor_lookup_status, COUNT(*) FROM lca_worksites_fy{year} GROUP BY floor_lookup_status ORDER BY COUNT(*) DESC"
        ):
            print(f"  {status:26s}: {cnt:8,d}")
    finally:
        conn.close()

    print(f"\nFY {year} ingest + floor evaluation complete in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
