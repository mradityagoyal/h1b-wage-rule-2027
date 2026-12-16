"""Step 4: Ingest FY 2026 Certified H-1B LCAs, worksites, and OFLC wage tables into SQLite."""

from __future__ import annotations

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

# Allow running directly as `python pipeline/ingest_data.py` from repo root
sys.path.insert(0, str(Path(__file__).resolve().parent))
from init_db import DB_PATH, init_db

DATA_DIR = Path("data")


def find_lca_files() -> list[Path]:
    files = sorted(DATA_DIR.rglob("LCA_Disclosure_Data_FY2026_Q*.xlsx"))
    if not files:
        raise FileNotFoundError(
            "Could not find LCA_Disclosure_Data_FY2026_Q1..Q4.xlsx anywhere under data/. "
            "See README.md for download links."
        )
    return files


def find_worksites_file() -> Path:
    matches = sorted(DATA_DIR.rglob("LCA_Worksites_FY2026_Q4.xlsx"))
    if not matches:
        raise FileNotFoundError(
            "Could not find LCA_Worksites_FY2026_Q4.xlsx anywhere under data/. "
            "See README.md for download links."
        )
    return matches[0]


def ensure_oflc_csvs() -> tuple[Path, Path]:
    """Locate Geography.csv and ALC_Export.csv under data/, auto-unzipping OFLC_Wages_2026-27.zip if needed."""
    geo = next(DATA_DIR.rglob("Geography.csv"), None)
    alc = next(DATA_DIR.rglob("ALC_Export.csv"), None)
    if geo and alc:
        return geo, alc

    zips = sorted(DATA_DIR.rglob("OFLC_Wages_2026-27.zip"))
    if not zips:
        raise FileNotFoundError(
            "Could not find Geography.csv / ALC_Export.csv or OFLC_Wages_2026-27.zip under data/. "
            "See README.md for download links."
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

OEWS_LEVELS = {"I", "II", "III", "IV"}

UNIT_MULTIPLIERS = {
    "YEAR": 1.0,
    "MONTH": 12.0,
    "BI-WEEKLY": 26.0,
    "WEEK": 52.0,
    "HOUR": 2080.0,
}

# Explicit aliases for common legacy New England city/county names and minor DOL quirks
# Maps (STATE_FULL_UPPER, CLEANED_COUNTY_UPPER) -> (STATE_ABBR, TARGET_COUNTY_CLEAN_UPPER)
COUNTY_ALIASES: dict[tuple[str, str], tuple[str, str]] = {
    # Massachusetts cities/towns (legacy NECTA names)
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
    # Connecticut legacy counties & cities -> 2024+ Planning Regions
    ("CONNECTICUT", "FAIRFIELD"): ("CT", "WESTERN CONNECTICUT PLANNING REGION"),
    ("CONNECTICUT", "STAMFORD CITY"): ("CT", "WESTERN CONNECTICUT PLANNING REGION"),
    ("CONNECTICUT", "GREENWICH"): ("CT", "WESTERN CONNECTICUT PLANNING REGION"),
    ("CONNECTICUT", "NEW HAVEN CITY"): ("CT", "SOUTH CENTRAL CONNECTICUT PLANNING REGION"),
    ("CONNECTICUT", "NEW HAVEN"): ("CT", "SOUTH CENTRAL CONNECTICUT PLANNING REGION"),
    ("CONNECTICUT", "HARTFORD CITY"): ("CT", "CAPITOL PLANNING REGION"),
    ("CONNECTICUT", "HARTFORD"): ("CT", "CAPITOL PLANNING REGION"),
    ("CONNECTICUT", "FARMINGTON"): ("CT", "CAPITOL PLANNING REGION"),
    ("CONNECTICUT", "TOLLAND"): ("CT", "CAPITOL PLANNING REGION"),
    # Other New England cities
    ("RHODE ISLAND", "PROVIDENCE CITY"): ("RI", "PROVIDENCE"),
    ("NEW HAMPSHIRE", "MANCHESTER CITY"): ("NH", "HILLSBOROUGH"),
    ("NEW HAMPSHIRE", "HANOVER"): ("NH", "GRAFTON"),
    ("NEW HAMPSHIRE", "LEBANON CITY"): ("NH", "GRAFTON"),
    ("MAINE", "BANGOR CITY"): ("ME", "PENOBSCOT"),
    ("MAINE", "PORTLAND CITY"): ("ME", "CUMBERLAND"),
    ("VERMONT", "BURLINGTON CITY"): ("VT", "CHITTENDEN"),
    # Florida old definition quirk
    ("FLORIDA", "MIAMI DADE (OLD DEF)"): ("FL", "MIAMI DADE"),
    ("FLORIDA", "MIAMI-DADE  (OLD DEF)"): ("FL", "MIAMI DADE"),
    # Illinois spacing / suffix quirks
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
    s = re.sub(r"\s+", " ", s)
    return s


def annualize_wage(amount: float | None, unit: str) -> float | None:
    if amount is None:
        return None
    mult = UNIT_MULTIPLIERS.get(unit.strip().upper())
    if mult is None:
        return None
    return round(amount * mult, 2)


def load_geographies(
    conn: sqlite3.Connection, geo_path: Path
) -> tuple[dict[tuple[str, str], str], dict[tuple[str, str], str]]:
    geo_exact: dict[tuple[str, str], str] = {}
    geo_clean: dict[tuple[str, str], str] = {}
    rows_to_insert = []

    with open(geo_path, "r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            area = row["Area"].strip()
            area_name = row["AreaName"].strip()
            st_ab = row["StateAb"].strip().upper()
            st_full = row["State"].strip().upper()
            ct_raw = row["CountyTownName"].strip()
            ct_up = ct_raw.upper()
            ct_clean = clean_county(ct_raw)

            rows_to_insert.append((area, area_name, st_ab, st_full, ct_raw, ct_clean))
            for st in (st_ab, st_full):
                geo_exact[(st, ct_up)] = area
                geo_clean[(st, ct_clean)] = area

    conn.executemany(
        """
        INSERT INTO oflc_geographies
            (area_code, area_name, state_abbr, state_name, county_town_name, county_clean)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        rows_to_insert,
    )
    print(f"Loaded oflc_geographies: {len(rows_to_insert):,} rows")
    return geo_exact, geo_clean


def load_oflc_wages(conn: sqlite3.Connection, alc_path: Path) -> None:
    rows_to_insert = []
    with open(alc_path, "r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            area = row["Area"].strip()
            soc = row["SocCode"].strip()
            geo_lvl = to_int(row["GeoLvl"])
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

            if l3_a is not None and l4_a is not None:
                l5_a = round(l4_a + (l4_a - l3_a), 2)
            else:
                l5_a = None

            rows_to_insert.append((area, soc, geo_lvl, lbl, l1_a, l2_a, l3_a, l4_a, l5_a, avg_a))

    conn.executemany(
        """
        INSERT INTO oflc_wages
            (area_code, soc_code, geo_lvl, wage_label,
             level1_annual, level2_annual, level3_annual, level4_annual,
             level5_synthetic_annual, average_annual)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows_to_insert,
    )
    print(f"Loaded oflc_wages:       {len(rows_to_insert):,} rows")


def load_lca_cases(conn: sqlite3.Connection, lca_files: list[Path]) -> set[str]:
    loaded_cases: set[str] = set()
    batch: list[tuple] = []
    batch_size = 20_000

    insert_sql = """
        INSERT INTO lca_cases (
            case_number, fiscal_year, quarter, received_date, decision_date,
            visa_class, case_status, employer_name, employer_state, naics_code,
            job_title, soc_code_raw, soc_code, soc_title, full_time_position,
            total_worker_positions, new_employment, continued_employment,
            change_previous_employment, new_concurrent_employment,
            change_employer, amended_petition, total_worksite_locations,
            primary_pw_wage_level, primary_pw_other_source, primary_pw_tracking_number,
            is_oews, primary_wage_from_annual, primary_wage_to_annual,
            primary_wage_to_populated, primary_eval_wage_annual, h1b_dependent
        ) VALUES (
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
        )
    """

    for path in lca_files:
        q_name = path.stem.split("_")[-1]
        wb = CalamineWorkbook.from_path(str(path))
        rows_iter = iter(wb.get_sheet_by_name(wb.sheet_names[0]).to_python())
        header = [norm_str(c) for c in next(rows_iter)]
        idx = {c: i for i, c in enumerate(header)}

        q_loaded = 0
        for row in rows_iter:
            vc = norm_str(row[idx["VISA_CLASS"]])
            cs = norm_str(row[idx["CASE_STATUS"]])
            if vc != "H-1B" or cs != "Certified":
                continue

            cn = norm_str(row[idx["CASE_NUMBER"]])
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
                2026,
                q_name,
                format_date(row[idx["RECEIVED_DATE"]]),
                format_date(row[idx["DECISION_DATE"]]),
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
                norm_str(row[idx["H_1B_DEPENDENT"]]),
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

    print(f"Loaded lca_cases total:  {len(loaded_cases):,} rows")
    return loaded_cases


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


def load_lca_worksites(
    conn: sqlite3.Connection,
    ws_path: Path,
    valid_cases: set[str],
    geo_exact: dict[tuple[str, str], str],
    geo_clean: dict[tuple[str, str], str],
) -> None:
    wb = CalamineWorkbook.from_path(str(ws_path))
    rows_iter = iter(wb.get_sheet_by_name(wb.sheet_names[0]).to_python())
    header = [norm_str(c) for c in next(rows_iter)]
    idx = {c: i for i, c in enumerate(header)}

    insert_sql = """
        INSERT INTO lca_worksites (
            case_number, worksite_seq, is_primary, worksite_workers,
            worksite_city, worksite_county_raw, worksite_state_raw, worksite_postal_code,
            area_code, area_match_method, pw_wage_level, pw_other_source, is_oews,
            wage_unit_of_pay, wage_from_raw, wage_to_raw,
            wage_from_annual, wage_to_annual, wage_to_populated,
            eval_wage_annual, current_pw_annual
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """

    seq_counter: Counter[str] = Counter()
    match_stats: Counter[str] = Counter()
    unmatched_top: Counter[tuple[str, str]] = Counter()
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
        if area_code is None:
            unmatched_top[(st_raw.upper(), ct_raw.upper())] += 1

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

    print(f"Loaded lca_worksites:    {total_loaded:,} rows across {len(seq_counter):,} cases")
    print("  Area match breakdown:")
    for method, cnt in match_stats.most_common():
        print(f"    {method:10s}: {cnt:8,d} ({cnt/total_loaded*100:5.2f}%)")
    if unmatched_top:
        print("  Top 10 remaining unmatched (state, county):")
        for pair, cnt in unmatched_top.most_common(10):
            print(f"    {pair}: {cnt:,}")


def main() -> None:
    t0 = time.time()
    geo_path, alc_path = ensure_oflc_csvs()
    lca_files = find_lca_files()
    ws_path = find_worksites_file()

    init_db(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("PRAGMA synchronous = OFF;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA temp_store = MEMORY;")

        with conn:
            geo_exact, geo_clean = load_geographies(conn, geo_path)
            load_oflc_wages(conn, alc_path)
            valid_cases = load_lca_cases(conn, lca_files)
            load_lca_worksites(conn, ws_path, valid_cases, geo_exact, geo_clean)
    finally:
        conn.close()

    elapsed = time.time() - t0
    db_mb = DB_PATH.stat().st_size / (1024 * 1024)
    print(f"\nStep 4 complete in {elapsed:.1f}s | SQLite DB size: {db_mb:.1f} MB")


if __name__ == "__main__":
    main()

