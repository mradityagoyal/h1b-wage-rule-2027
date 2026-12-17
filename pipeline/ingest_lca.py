"""Unified LCA ingestion for FY 2024, FY 2025, or FY 2026 into `lca_cases` and `lca_worksites`.

Usage:
    python pipeline/ingest_lca.py --year 2026
    python pipeline/ingest_lca.py --year 2024
    python pipeline/ingest_lca.py --year 2025

Idempotent per fiscal year: deletes only existing rows for `--year` before inserting,
leaving all other fiscal years untouched. Automatically initializes `oflc_geographies`
and `oflc_wages` from `OFLC_Wages_2026-27.zip` if not yet populated.
"""

from __future__ import annotations

import argparse
import csv
import re
import sqlite3
import sys
import time
import zipfile
from collections import Counter
from datetime import date, datetime
from pathlib import Path

from python_calamine import CalamineWorkbook

sys.path.insert(0, str(Path(__file__).resolve().parent))
from init_db import DB_PATH, init_db

DATA_DIR = Path("data")
OEWS_LEVELS = {"I", "II", "III", "IV"}

UNIT_MULTIPLIERS = {
    "YEAR": 1.0,
    "MONTH": 12.0,
    "BI-WEEKLY": 26.0,
    "WEEK": 52.0,
    "HOUR": 2080.0,
}

# Explicit aliases for common legacy New England city/county names and minor DOL quirks
COUNTY_ALIASES: dict[tuple[str, str], tuple[str, str]] = {
    ("MASSACHUSETTS", "BOSTON CITY"): ("MA", "SUFFOLK"),
    ("MASSACHUSETTS", "BOSTON"): ("MA", "SUFFOLK"),
    ("MASSACHUSETTS", "CAMBRIDGE CITY"): ("MA", "MIDDLESEX"),
    ("MASSACHUSETTS", "WALTHAM CITY"): ("MA", "MIDDLESEX"),
    ("MASSACHUSETTS", "LOWELL CITY"): ("MA", "MIDDLESEX"),
    ("MASSACHUSETTS", "SOMERVILLE CITY"): ("MA", "MIDDLESEX"),
    ("MASSACHUSETTS", "MEDFORD CITY"): ("MA", "MIDDLESEX"),
    ("MASSACHUSETTS", "WOBURN CITY"): ("MA", "MIDDLESEX"),
    ("MASSACHUSETTS", "NEWTON CITY"): ("MA", "MIDDLESEX"),
    ("MASSACHUSETTS", "WATERTOWN CITY"): ("MA", "MIDDLESEX"),
    ("MASSACHUSETTS", "BURLINGTON"): ("MA", "MIDDLESEX"),
    ("MASSACHUSETTS", "FRAMINGHAM"): ("MA", "MIDDLESEX"),
    ("MASSACHUSETTS", "BILLERICA"): ("MA", "MIDDLESEX"),
    ("MASSACHUSETTS", "BEDFORD"): ("MA", "MIDDLESEX"),
    ("MASSACHUSETTS", "LEXINGTON"): ("MA", "MIDDLESEX"),
    ("MASSACHUSETTS", "CHELMSFORD"): ("MA", "MIDDLESEX"),
    ("MASSACHUSETTS", "WORCESTER CITY"): ("MA", "WORCESTER"),
    ("MASSACHUSETTS", "WESTBOROUGH"): ("MA", "WORCESTER"),
    ("MASSACHUSETTS", "QUINCY CITY"): ("MA", "NORFOLK"),
    ("MASSACHUSETTS", "BROOKLINE"): ("MA", "NORFOLK"),
    ("MASSACHUSETTS", "HINGHAM"): ("MA", "PLYMOUTH"),
    ("MASSACHUSETTS", "ATTLEBORO CITY"): ("MA", "BRISTOL"),
    ("MASSACHUSETTS", "AMHERST"): ("MA", "HAMPSHIRE"),
    ("MASSACHUSETTS", "SANDWICH"): ("MA", "BARNSTABLE"),
    ("CONNECTICUT", "FAIRFIELD"): ("CT", "WESTERN CONNECTICUT PLANNING REGION"),
    ("CONNECTICUT", "STAMFORD CITY"): ("CT", "WESTERN CONNECTICUT PLANNING REGION"),
    ("CONNECTICUT", "GREENWICH"): ("CT", "WESTERN CONNECTICUT PLANNING REGION"),
    ("CONNECTICUT", "NEW HAVEN CITY"): ("CT", "SOUTH CENTRAL CONNECTICUT PLANNING REGION"),
    ("CONNECTICUT", "NEW HAVEN"): ("CT", "SOUTH CENTRAL CONNECTICUT PLANNING REGION"),
    ("CONNECTICUT", "HARTFORD CITY"): ("CT", "CAPITOL PLANNING REGION"),
    ("CONNECTICUT", "HARTFORD"): ("CT", "CAPITOL PLANNING REGION"),
    ("CONNECTICUT", "FARMINGTON"): ("CT", "CAPITOL PLANNING REGION"),
    ("CONNECTICUT", "TOLLAND"): ("CT", "CAPITOL PLANNING REGION"),
    ("RHODE ISLAND", "PROVIDENCE CITY"): ("RI", "PROVIDENCE"),
    ("NEW HAMPSHIRE", "MANCHESTER CITY"): ("NH", "HILLSBOROUGH"),
    ("NEW HAMPSHIRE", "HANOVER"): ("NH", "GRAFTON"),
    ("NEW HAMPSHIRE", "LEBANON CITY"): ("NH", "GRAFTON"),
    ("MAINE", "BANGOR CITY"): ("ME", "PENOBSCOT"),
    ("MAINE", "PORTLAND CITY"): ("ME", "CUMBERLAND"),
    ("VERMONT", "BURLINGTON CITY"): ("VT", "CHITTENDEN"),
    ("FLORIDA", "MIAMI DADE (OLD DEF)"): ("FL", "MIAMI DADE"),
    ("FLORIDA", "MIAMI-DADE  (OLD DEF)"): ("FL", "MIAMI DADE"),
    ("ILLINOIS", "ROCK ISLAND"): ("IL", "ROCK ISLAND"),
}


def norm_str(val) -> str:
    return "" if val is None else str(val).strip()


def to_int(val) -> int:
    if val is None or val == "":
        return 0
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return 0


def to_float(val) -> float | None:
    if val is None or val == "":
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def format_date(val) -> str | None:
    if val is None or val == "":
        return None
    if isinstance(val, (datetime, date)):
        return val.strftime("%Y-%m-%d")
    s = str(val).strip()
    return s[:10] if s else None


def normalize_soc(raw: str) -> str | None:
    m = re.search(r"(\d{2}-\d{4})", raw)
    return m.group(1) if m else None


def clean_county(name: str) -> str:
    s = name.upper().strip()
    s = s.replace(".", " ").replace("'", "").replace("-", " ").replace(",", " ")
    s = re.sub(
        r"\b(COUNTY|PARISH|BOROUGH|CENSUS AREA|MUNICIPIO|MUNICIPALITY|CITY AND BOROUGH|ISLAND|DISTRICT)\s*$",
        "",
        s,
    ).strip()
    return re.sub(r"\s+", " ", s)


def annualize_wage(amount: float | None, unit: str) -> float | None:
    if amount is None:
        return None
    mult = UNIT_MULTIPLIERS.get(unit.strip().upper())
    if mult is None:
        return None
    return round(amount * mult, 2)


def ensure_oflc_csvs() -> tuple[Path, Path]:
    geo = next(DATA_DIR.rglob("Geography.csv"), None)
    alc = next(DATA_DIR.rglob("ALC_Export.csv"), None)
    if geo and alc:
        return geo, alc

    zips = sorted(DATA_DIR.rglob("OFLC_Wages_2026-27.zip"))
    if not zips:
        raise FileNotFoundError(
            "Could not find Geography.csv / ALC_Export.csv or OFLC_Wages_2026-27.zip under data/."
        )
    extract_dir = zips[0].parent / "oflc_wages_extracted"
    extract_dir.mkdir(parents=True, exist_ok=True)
    print(f"Extracting {zips[0]} -> {extract_dir} ...")
    with zipfile.ZipFile(zips[0], "r") as zf:
        zf.extractall(extract_dir)
    geo = next(extract_dir.rglob("Geography.csv"), None)
    alc = next(extract_dir.rglob("ALC_Export.csv"), None)
    if not (geo and alc):
        raise FileNotFoundError("Geography.csv or ALC_Export.csv missing inside OFLC_Wages_2026-27.zip")
    return geo, alc


def ensure_oflc_tables(conn: sqlite3.Connection) -> tuple[dict[tuple[str, str], str], dict[tuple[str, str], str]]:
    geo_cnt = conn.execute("SELECT COUNT(*) FROM oflc_geographies").fetchone()[0]
    wage_cnt = conn.execute("SELECT COUNT(*) FROM oflc_wages").fetchone()[0]
    if geo_cnt == 0 or wage_cnt == 0:
        geo_path, alc_path = ensure_oflc_csvs()
        if geo_cnt == 0:
            rows = []
            with open(geo_path, "r", encoding="utf-8-sig", newline="") as f:
                for row in csv.DictReader(f):
                    rows.append((
                        row["Area"].strip(),
                        row["AreaName"].strip(),
                        row["StateAb"].strip().upper(),
                        row["State"].strip().upper(),
                        row["CountyTownName"].strip(),
                        clean_county(row["CountyTownName"].strip()),
                    ))
            conn.executemany(
                "INSERT OR IGNORE INTO oflc_geographies VALUES (?, ?, ?, ?, ?, ?)", rows
            )
            print(f"Loaded oflc_geographies: {len(rows):,} rows")

        if wage_cnt == 0:
            rows = []
            with open(alc_path, "r", encoding="utf-8-sig", newline="") as f:
                for row in csv.DictReader(f):
                    lbl = row["Label"].strip()
                    mult = 1.0 if lbl == "Annual Wage" else 2080.0
                    l1 = to_float(row["Level1"])
                    l2 = to_float(row["Level2"])
                    l3 = to_float(row["Level3"])
                    l4 = to_float(row["Level4"])
                    avg = to_float(row["Average"])
                    l1_a = round(l1 * mult, 2) if l1 is not None else None
                    l2_a = round(l2 * mult, 2) if l2 is not None else None
                    l3_a = round(l3 * mult, 2) if l3 is not None else None
                    l4_a = round(l4 * mult, 2) if l4 is not None else None
                    avg_a = round(avg * mult, 2) if avg is not None else None
                    l5_a = round(l4_a + (l4_a - l3_a), 2) if (l3_a is not None and l4_a is not None) else None
                    rows.append((
                        row["Area"].strip(), row["SocCode"].strip(), to_int(row["GeoLvl"]),
                        lbl, l1_a, l2_a, l3_a, l4_a, l5_a, avg_a,
                    ))
            conn.executemany(
                "INSERT OR IGNORE INTO oflc_wages VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows
            )
            print(f"Loaded oflc_wages:       {len(rows):,} rows")

    geo_exact: dict[tuple[str, str], str] = {}
    geo_clean: dict[tuple[str, str], str] = {}
    for area, st_ab, st_full, ct_raw, ct_clean in conn.execute(
        "SELECT area_code, state_abbr, state_name, county_town_name, county_clean FROM oflc_geographies"
    ):
        for st in (st_ab.upper(), st_full.upper()):
            geo_exact[(st, ct_raw.upper())] = area
            geo_clean[(st, ct_clean.upper())] = area
    return geo_exact, geo_clean


def resolve_area(
    state_raw: str,
    county_raw: str,
    geo_exact: dict[tuple[str, str], str],
    geo_clean: dict[tuple[str, str], str],
) -> tuple[str | None, str]:
    st = state_raw.upper().strip()
    ct = county_raw.upper().strip()
    if (st, ct) in geo_exact:
        return geo_exact[(st, ct)], "exact"
    ct_clean = clean_county(ct)
    if (st, ct_clean) in geo_clean:
        return geo_clean[(st, ct_clean)], "cleaned"
    alias = COUNTY_ALIASES.get((st, ct_clean)) or COUNTY_ALIASES.get((st, ct))
    if alias and alias in geo_clean:
        return geo_clean[alias], "alias"
    return None, "unmatched"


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


def backfill_zip_for_year(conn: sqlite3.Connection, year: int) -> None:
    """Backfill blank WORKSITE_COUNTY rows (e.g. FY25 Q4) via indexed (state, zip5) temp table."""
    conn.executescript(
        f"""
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
            FROM lca_worksites
            WHERE fiscal_year = {year}
              AND area_code IS NOT NULL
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

        UPDATE lca_worksites
        SET
            area_code = (
                SELECT zb.area_code FROM tmp_zip_best zb
                WHERE zb.st = UPPER(TRIM(lca_worksites.worksite_state_raw))
                  AND zb.zip5 = SUBSTR(TRIM(lca_worksites.worksite_postal_code), 1, 5)
            ),
            area_match_method = 'zip_backfill'
        WHERE fiscal_year = {year}
          AND area_code IS NULL
          AND LENGTH(TRIM(worksite_postal_code)) >= 5
          AND EXISTS (
              SELECT 1 FROM tmp_zip_best zb
              WHERE zb.st = UPPER(TRIM(lca_worksites.worksite_state_raw))
                AND zb.zip5 = SUBSTR(TRIM(lca_worksites.worksite_postal_code), 1, 5)
          );

        DROP TABLE IF EXISTS tmp_zip_best;
        """
    )


def ingest_year(year: int) -> None:
    t0 = time.time()
    lca_files, ws_path = find_fy_files(year)
    init_db(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("PRAGMA synchronous = OFF;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA temp_store = MEMORY;")
        conn.execute("PRAGMA cache_size = -64000;")

        with conn:
            geo_exact, geo_clean = ensure_oflc_tables(conn)
            # Idempotent cleanup for this fiscal year only
            conn.execute("DELETE FROM lca_individuals WHERE fiscal_year = ?", (year,))
            conn.execute("DELETE FROM lca_evaluation WHERE fiscal_year = ?", (year,))
            conn.execute("DELETE FROM lca_worksites WHERE fiscal_year = ?", (year,))
            conn.execute("DELETE FROM lca_cases WHERE fiscal_year = ?", (year,))

            # Load cases
            loaded_cases: set[str] = set()
            batch: list[tuple] = []
            insert_case_sql = """
                INSERT OR IGNORE INTO lca_cases (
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
                t_file = time.time()
                print(f"  Reading {path.name} ...", flush=True)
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
                    pw_lvl = norm_str(row[idx["PW_WAGE_LEVEL"]])
                    w_unit = norm_str(row[idx["WAGE_UNIT_OF_PAY"]])
                    w_from_a = annualize_wage(to_float(row[idx["WAGE_RATE_OF_PAY_FROM"]]), w_unit)
                    w_to_raw = to_float(row[idx["WAGE_RATE_OF_PAY_TO"]])
                    w_to_pop = 1 if w_to_raw is not None else 0
                    w_to_a = annualize_wage(w_to_raw, w_unit) if w_to_pop else None
                    eval_w = w_to_a if w_to_a is not None else w_from_a

                    batch.append((
                        cn, year, q_label,
                        format_date(row[idx["RECEIVED_DATE"]]),
                        format_date(row[idx["DECISION_DATE"]]),
                        format_date(row[idx["BEGIN_DATE"]]),
                        format_date(row[idx["END_DATE"]]),
                        vc, cs,
                        norm_str(row[idx["EMPLOYER_NAME"]]),
                        norm_str(row[idx["EMPLOYER_STATE"]]),
                        norm_str(row[idx["NAICS_CODE"]]),
                        norm_str(row[idx["JOB_TITLE"]]),
                        soc_raw, normalize_soc(soc_raw),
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
                        1 if pw_lvl in OEWS_LEVELS else 0,
                        w_from_a, w_to_a, w_to_pop, eval_w,
                        norm_str(row[h1b_dep_idx]) if h1b_dep_idx is not None else "",
                    ))
                    loaded_cases.add(cn)
                    q_loaded += 1
                    if len(batch) >= 20_000:
                        conn.executemany(insert_case_sql, batch)
                        batch.clear()
                    if q_loaded % 50_000 == 0:
                        print(f"    ... {q_loaded:,} Certified H-1B cases ({time.time() - t_file:.1f}s)", flush=True)
                print(f"  {path.name}: loaded {q_loaded:,} Certified H-1B cases ({time.time() - t_file:.1f}s)", flush=True)

            if batch:
                conn.executemany(insert_case_sql, batch)
                batch.clear()
            print(f"Loaded FY {year} lca_cases: {len(loaded_cases):,} rows", flush=True)

            # Load worksites
            t_ws = time.time()
            print(f"  Reading {ws_path.name} ...", flush=True)
            wb = CalamineWorkbook.from_path(str(ws_path))
            rows_iter = iter(wb.get_sheet_by_name(wb.sheet_names[0]).to_python())
            header = [norm_str(c) for c in next(rows_iter)]
            idx = {c: i for i, c in enumerate(header)}

            insert_ws_sql = """
                INSERT INTO lca_worksites (
                    case_number, fiscal_year, worksite_seq, is_primary, worksite_workers,
                    worksite_city, worksite_county_raw, worksite_state_raw, worksite_postal_code,
                    area_code, area_match_method, pw_wage_level, pw_other_source, is_oews,
                    wage_unit_of_pay, wage_from_raw, wage_to_raw,
                    wage_from_annual, wage_to_annual, wage_to_populated,
                    eval_wage_annual, current_pw_annual
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            seq_counter: Counter[str] = Counter()
            ws_batch: list[tuple] = []
            ws_total = 0

            for row in rows_iter:
                cn = norm_str(row[idx["CASE_NUMBER"]])
                if cn not in loaded_cases:
                    continue
                seq_counter[cn] += 1
                seq = seq_counter[cn]

                st_raw = norm_str(row[idx["WORKSITE_STATE"]])
                ct_raw = norm_str(row[idx["WORKSITE_COUNTY"]])
                area_code, match_method = resolve_area(st_raw, ct_raw, geo_exact, geo_clean)
                pw_lvl = norm_str(row[idx["PW_WAGE_LEVEL"]])
                w_unit = norm_str(row[idx["WAGE_UNIT_OF_PAY"]])
                w_from_raw = to_float(row[idx["WAGE_RATE_OF_PAY_FROM"]])
                w_to_raw = to_float(row[idx["WAGE_RATE_OF_PAY_TO"]])
                w_from_a = annualize_wage(w_from_raw, w_unit)
                w_to_pop = 1 if w_to_raw is not None else 0
                w_to_a = annualize_wage(w_to_raw, w_unit) if w_to_pop else None
                eval_w = w_to_a if w_to_a is not None else w_from_a
                pw_unit = norm_str(row[idx["PW_UNIT_OF_PAY"]])
                cur_pw_a = annualize_wage(to_float(row[idx["PREVAILING_WAGE"]]), pw_unit)

                ws_batch.append((
                    cn, year, seq, 1 if seq == 1 else 0,
                    to_int(row[idx["WORKSITE_WORKERS"]]),
                    norm_str(row[idx["WORKSITE_CITY"]]), ct_raw, st_raw,
                    norm_str(row[idx["WORKSITE_POSTAL_CODE"]]),
                    area_code, match_method, pw_lvl,
                    norm_str(row[idx["PW_OTHER_SOURCE"]]),
                    1 if pw_lvl in OEWS_LEVELS else 0,
                    w_unit, w_from_raw, w_to_raw, w_from_a, w_to_a, w_to_pop, eval_w, cur_pw_a,
                ))
                ws_total += 1
                if len(ws_batch) >= 25_000:
                    conn.executemany(insert_ws_sql, ws_batch)
                    ws_batch.clear()
                if ws_total % 150_000 == 0:
                    print(f"    ... {ws_total:,} worksites loaded ({time.time() - t_ws:.1f}s)", flush=True)

            if ws_batch:
                conn.executemany(insert_ws_sql, ws_batch)
                ws_batch.clear()

            print(f"  Running (state, zip5) backfill for blank counties in FY {year} ...", flush=True)
            backfill_zip_for_year(conn, year)

        print(f"Loaded FY {year} lca_worksites: {ws_total:,} rows across {len(seq_counter):,} cases")
        for method, cnt in conn.execute(
            "SELECT area_match_method, COUNT(*) FROM lca_worksites WHERE fiscal_year = ? GROUP BY area_match_method ORDER BY COUNT(*) DESC",
            (year,),
        ):
            print(f"  {method:14s}: {cnt:8,d} ({cnt/ws_total*100:5.2f}%)")
    finally:
        conn.close()

    print(f"FY {year} LCA ingestion complete in {time.time() - t0:.1f}s")


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest Certified H-1B LCAs for a fiscal year into unified SQLite tables.")
    parser.add_argument("--year", type=int, required=True, choices=[2024, 2025, 2026])
    args = parser.parse_args()
    ingest_year(args.year)


if __name__ == "__main__":
    main()
