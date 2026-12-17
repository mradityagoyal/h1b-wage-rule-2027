"""Unified PERM Disclosure Data ingestion for FY 2024, FY 2025, or FY 2026 into `perm_cases`.

Usage:
    python pipeline/ingest_perm.py --year 2024
    python pipeline/ingest_perm.py --year 2025
    python pipeline/ingest_perm.py --year 2026

Resolves PERM worksites to OFLC `area_code` via `(state, zip5)` and `(state, city)` lookups
built from `lca_worksites`, and evaluates offered wages (+3%/yr & +5%/yr over 3 years)
against official 2026-27 OFLC wage tables (+1 level shift).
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
from ingest_lca import (
    DATA_DIR,
    DB_PATH,
    annualize_wage,
    ensure_oflc_tables,
    format_date,
    init_db,
    norm_str,
    normalize_soc,
    to_float,
)

MERIT_3PCT_3YR = 1.03 ** 3
MERIT_5PCT_3YR = 1.05 ** 3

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

LEVEL_MAP = {
    "LEVEL I": "I",
    "LEVEL II": "II",
    "LEVEL III": "III",
    "LEVEL IV": "IV",
    "I": "I",
    "II": "II",
    "III": "III",
    "IV": "IV",
}

STATE_ABBR_TO_FULL = {
    "AL": "ALABAMA", "AK": "ALASKA", "AZ": "ARIZONA", "AR": "ARKANSAS", "CA": "CALIFORNIA",
    "CO": "COLORADO", "CT": "CONNECTICUT", "DE": "DELAWARE", "DC": "DISTRICT OF COLUMBIA",
    "FL": "FLORIDA", "GA": "GEORGIA", "HI": "HAWAII", "ID": "IDAHO", "IL": "ILLINOIS",
    "IN": "INDIANA", "IA": "IOWA", "KS": "KANSAS", "KY": "KENTUCKY", "LA": "LOUISIANA",
    "ME": "MAINE", "MD": "MARYLAND", "MA": "MASSACHUSETTS", "MI": "MICHIGAN", "MN": "MINNESOTA",
    "MS": "MISSISSIPPI", "MO": "MISSOURI", "MT": "MONTANA", "NE": "NEBRASKA", "NV": "NEVADA",
    "NH": "NEW HAMPSHIRE", "NJ": "NEW JERSEY", "NM": "NEW MEXICO", "NY": "NEW YORK",
    "NC": "NORTH CAROLINA", "ND": "NORTH DAKOTA", "OH": "OHIO", "OK": "OKLAHOMA", "OR": "OREGON",
    "PA": "PENNSYLVANIA", "PR": "PUERTO RICO", "RI": "RHODE ISLAND", "SC": "SOUTH CAROLINA",
    "SD": "SOUTH DAKOTA", "TN": "TENNESSEE", "TX": "TEXAS", "UT": "UTAH", "VT": "VERMONT",
    "VA": "VIRGINIA", "WA": "WASHINGTON", "WV": "WEST VIRGINIA", "WI": "WISCONSIN", "WY": "WYOMING",
    "GU": "GUAM", "VI": "VIRGIN ISLANDS",
}


def norm_state(raw: str) -> str:
    s = raw.upper().strip()
    return STATE_ABBR_TO_FULL.get(s, s)


def find_perm_file(year: int) -> Path:
    matches = sorted(DATA_DIR.rglob(f"PERM_Disclosure_Data_FY{year}_Q4.xlsx"))
    if not matches:
        raise FileNotFoundError(f"Could not find PERM_Disclosure_Data_FY{year}_Q4.xlsx under data/.")
    return matches[0]


def build_zip_city_lookups(
    conn: sqlite3.Connection,
) -> tuple[dict[tuple[str, str], str], dict[tuple[str, str], str]]:
    zip_counts: dict[tuple[str, str], Counter[str]] = {}
    city_counts: dict[tuple[str, str], Counter[str]] = {}

    for st, city, zp, area in conn.execute(
        """
        SELECT UPPER(TRIM(worksite_state_raw)), UPPER(TRIM(worksite_city)),
               SUBSTR(TRIM(worksite_postal_code), 1, 5), area_code
        FROM lca_worksites
        WHERE area_code IS NOT NULL
        """
    ):
        st_full = norm_state(st)
        if zp and len(zp) == 5 and zp.isdigit():
            c = zip_counts.setdefault((st_full, zp), Counter())
            c[area] += 1
        if city:
            c2 = city_counts.setdefault((st_full, city), Counter())
            c2[area] += 1

    zip_map = {k: cnt.most_common(1)[0][0] for k, cnt in zip_counts.items()}
    city_map = {k: cnt.most_common(1)[0][0] for k, cnt in city_counts.items()}
    print(f"Built PERM geo lookups: {len(zip_map):,} (state, zip5) keys | {len(city_map):,} (state, city) keys")
    return zip_map, city_map


def col_get(idx: dict[str, int], row: list, *candidates: str):
    for name in candidates:
        if name in idx:
            return row[idx[name]]
    return None


def ingest_perm_year(year: int) -> None:
    t0 = time.time()
    perm_path = find_perm_file(year)
    renewal_year = year + 3
    floor_infl = FLOOR_INFLATION[year]
    acwia_ratio = ACWIA_MIN_RATIO[year]

    init_db(DB_PATH)
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("PRAGMA synchronous = OFF;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA temp_store = MEMORY;")

        with conn:
            ensure_oflc_tables(conn)
        zip_map, city_map = build_zip_city_lookups(conn)

        with conn:
            conn.execute("DELETE FROM perm_cases WHERE fiscal_year = ?", (year,))

        print(f"  Reading {perm_path.name} ...", flush=True)
        wb = CalamineWorkbook.from_path(str(perm_path))
        rows_iter = iter(wb.get_sheet_by_name(wb.sheet_names[0]).to_python())
        hdr = [norm_str(c) for c in next(rows_iter)]
        idx = {c: i for i, c in enumerate(hdr)}

        insert_sql = """
            INSERT OR IGNORE INTO perm_cases (
                case_number, fiscal_year, renewal_year, case_status, received_date,
                decision_date, pw_determination_date, employer_name, soc_code_raw,
                soc_code, soc_title, pw_wage_level, pw_wage_source, is_oews,
                country_of_citizenship, class_of_admission, minimum_education,
                worksite_city, worksite_state, worksite_postal_code, area_code,
                area_match_method, wage_unit_of_pay, wage_from_annual, wage_to_annual,
                has_wage_to, eval_base_wage, current_pw_annual
            ) VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            )
        """

        batch: list[tuple] = []
        match_stats: Counter[str] = Counter()
        loaded = 0

        for row in rows_iter:
            cs = norm_str(col_get(idx, row, "CASE_STATUS"))
            if cs not in ("Certified", "Certified-Expired"):
                continue

            cn = norm_str(col_get(idx, row, "CASE_NUMBER"))
            soc_raw = norm_str(col_get(idx, row, "PW_SOC_CODE", "SOC_CODE"))
            soc_norm = normalize_soc(soc_raw)

            lvl_raw = norm_str(col_get(idx, row, "PW_SKILL_LEVEL", "PW_WAGE_LEVEL")).upper()
            pw_lvl = LEVEL_MAP.get(lvl_raw, "")
            pw_src = norm_str(col_get(idx, row, "PW_WAGE_SOURCE"))
            is_oews = 1 if pw_lvl in ("I", "II", "III", "IV") else 0

            st_full = norm_state(norm_str(col_get(idx, row, "WORKSITE_STATE")))
            city_raw = norm_str(col_get(idx, row, "WORKSITE_CITY"))
            zp_raw = norm_str(col_get(idx, row, "WORKSITE_POSTAL_CODE"))
            zp5 = zp_raw[:5] if len(zp_raw) >= 5 else zp_raw.zfill(5) if zp_raw.isdigit() else ""

            area_code = zip_map.get((st_full, zp5))
            if area_code:
                method = "zip5"
            else:
                area_code = city_map.get((st_full, city_raw.upper()))
                method = "city" if area_code else "unmatched"
            match_stats[method] += 1

            w_unit = norm_str(col_get(idx, row, "WAGE_OFFER_UNIT_OF_PAY"))
            w_from_raw = to_float(col_get(idx, row, "WAGE_OFFER_FROM"))
            w_to_raw = to_float(col_get(idx, row, "WAGE_OFFER_TO"))
            w_from_a = annualize_wage(w_from_raw, w_unit)
            w_to_pop = 1 if (w_to_raw is not None and w_to_raw > 0) else 0
            w_to_a = annualize_wage(w_to_raw, w_unit) if w_to_pop else None
            if w_to_a is not None and w_from_a is not None and w_to_a < w_from_a:
                w_to_a = None
                w_to_pop = 0
            eval_w = w_to_a if w_to_a is not None else w_from_a

            pw_unit = norm_str(col_get(idx, row, "PW_UNIT_OF_PAY"))
            cur_pw_a = annualize_wage(to_float(col_get(idx, row, "PW_WAGE")), pw_unit)

            batch.append((
                cn, year, renewal_year, cs,
                format_date(col_get(idx, row, "RECEIVED_DATE")),
                format_date(col_get(idx, row, "DECISION_DATE")),
                format_date(col_get(idx, row, "PW_DETERMINATION_DATE")),
                norm_str(col_get(idx, row, "EMPLOYER_NAME")),
                soc_raw, soc_norm,
                norm_str(col_get(idx, row, "PW_SOC_TITLE", "SOC_TITLE")),
                pw_lvl, pw_src, is_oews,
                norm_str(col_get(idx, row, "COUNTRY_OF_CITIZENSHIP")).upper(),
                norm_str(col_get(idx, row, "CLASS_OF_ADMISSION")),
                norm_str(col_get(idx, row, "MINIMUM_EDUCATION")),
                city_raw, st_full, zp_raw, area_code, method,
                w_unit, w_from_a, w_to_a, w_to_pop, eval_w, cur_pw_a,
            ))
            loaded += 1
            if len(batch) >= 20_000:
                with conn:
                    conn.executemany(insert_sql, batch)
                batch.clear()
                print(f"    ... {loaded:,} PERM cases loaded ({time.time() - t0:.1f}s)", flush=True)

        if batch:
            with conn:
                conn.executemany(insert_sql, batch)
            batch.clear()

        print(f"Loaded FY {year} perm_cases: {loaded:,} Certified/Certified-Expired PERM cases")
        for m, cnt in match_stats.most_common():
            print(f"  {m:10s}: {cnt:7,d} ({cnt/loaded*100:5.2f}%)")

        # Indexed temp-table floor evaluation
        with conn:
            conn.executescript(
                f"""
                DROP TABLE IF EXISTS tmp_perm_floor;
                CREATE TEMP TABLE tmp_perm_floor (
                    case_number TEXT PRIMARY KEY,
                    floor_2027 REAL,
                    floor_renewal REAL,
                    lookup_status TEXT,
                    clean_eval INTEGER
                );

                INSERT INTO tmp_perm_floor (case_number, floor_2027, floor_renewal, lookup_status, clean_eval)
                SELECT
                    p.case_number,
                    nf.new_floor,
                    ROUND(nf.new_floor * {floor_infl:.10f}, 2),
                    CASE
                        WHEN p.is_oews = 0 THEN 'no_oews_level'
                        WHEN p.area_code IS NULL THEN 'unmatched_area'
                        WHEN nf.ow_matched IS NULL THEN 'unmatched_soc_area'
                        WHEN nf.new_floor IS NULL THEN 'no_leveled_wage_in_table'
                        ELSE 'matched'
                    END,
                    CASE
                        WHEN p.is_oews = 1
                         AND nf.new_floor IS NOT NULL
                         AND p.eval_base_wage BETWEEN 10000 AND 1000000
                         AND p.current_pw_annual >= {acwia_ratio} * nf.cur_floor
                        THEN 1 ELSE 0
                    END
                FROM perm_cases p
                LEFT JOIN (
                    SELECT
                        p2.case_number,
                        ow.area_code AS ow_matched,
                        CASE p2.pw_wage_level
                            WHEN 'I'   THEN ow.level1_annual
                            WHEN 'II'  THEN ow.level2_annual
                            WHEN 'III' THEN ow.level3_annual
                            WHEN 'IV'  THEN ow.level4_annual
                        END AS cur_floor,
                        CASE p2.pw_wage_level
                            WHEN 'I'   THEN ow.level2_annual
                            WHEN 'II'  THEN ow.level3_annual
                            WHEN 'III' THEN ow.level4_annual
                            WHEN 'IV'  THEN ow.level5_synthetic_annual
                        END AS new_floor
                    FROM perm_cases p2
                    LEFT JOIN oflc_wages ow
                           ON ow.area_code = p2.area_code
                          AND ow.soc_code  = p2.soc_code
                    WHERE p2.fiscal_year = {year}
                ) nf ON nf.case_number = p.case_number
                WHERE p.fiscal_year = {year};

                UPDATE perm_cases
                SET
                    floor_2027_annual    = (SELECT fc.floor_2027 FROM tmp_perm_floor fc WHERE fc.case_number = perm_cases.case_number),
                    floor_renewal_annual = (SELECT fc.floor_renewal FROM tmp_perm_floor fc WHERE fc.case_number = perm_cases.case_number),
                    floor_lookup_status  = (SELECT fc.lookup_status FROM tmp_perm_floor fc WHERE fc.case_number = perm_cases.case_number),
                    is_clean_eval        = (SELECT fc.clean_eval FROM tmp_perm_floor fc WHERE fc.case_number = perm_cases.case_number),
                    proj_wage_3pct       = ROUND(eval_base_wage * {MERIT_3PCT_3YR:.10f}, 2),
                    proj_wage_5pct       = ROUND(eval_base_wage * {MERIT_5PCT_3YR:.10f}, 2)
                WHERE fiscal_year = {year};

                DROP TABLE IF EXISTS tmp_perm_floor;

                UPDATE perm_cases
                SET
                    fails_renewal_flat            = CASE WHEN eval_base_wage < floor_renewal_annual THEN 1 ELSE 0 END,
                    fails_renewal_3pct_merit      = CASE WHEN proj_wage_3pct < floor_renewal_annual THEN 1 ELSE 0 END,
                    fails_renewal_5pct_merit      = CASE WHEN proj_wage_5pct < floor_renewal_annual THEN 1 ELSE 0 END,
                    fails_renewal_from_3pct_merit = CASE WHEN (wage_from_annual * {MERIT_3PCT_3YR:.10f}) < floor_renewal_annual THEN 1 ELSE 0 END,
                    fails_vs_2027_floor_3pct_merit = CASE WHEN proj_wage_3pct < floor_2027_annual THEN 1 ELSE 0 END,
                    total_raise_pct_needed        = CASE
                        WHEN eval_base_wage < floor_renewal_annual
                        THEN ROUND((floor_renewal_annual - eval_base_wage) * 100.0 / eval_base_wage, 2)
                        ELSE 0.0
                    END,
                    annual_cagr_pct_needed        = CASE
                        WHEN eval_base_wage < floor_renewal_annual
                        THEN ROUND((POWER(floor_renewal_annual / eval_base_wage, 1.0 / 3.0) - 1.0) * 100.0, 2)
                        ELSE 0.0
                    END
                WHERE fiscal_year = {year} AND is_clean_eval = 1;
                """
            )

        clean_n = conn.execute(
            "SELECT COUNT(*) FROM perm_cases WHERE fiscal_year = ? AND is_clean_eval = 1", (year,)
        ).fetchone()[0]
        print(f"Evaluated FY {year} perm_cases: {clean_n:,} clean OEWS PERM cases in {time.time() - t0:.1f}s")
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest PERM Disclosure Data for a fiscal year into unified perm_cases.")
    parser.add_argument("--year", type=int, required=True, choices=[2024, 2025, 2026])
    args = parser.parse_args()
    ingest_perm_year(args.year)


if __name__ == "__main__":
    main()
