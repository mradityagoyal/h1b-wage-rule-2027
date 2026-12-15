"""Step 1: Inspect raw FY 2026 DOL LCA disclosure files, worksites file, and OFLC wage CSVs."""

from __future__ import annotations

import csv
import os
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

from python_calamine import CalamineWorkbook

RAW_LCA_DIR = Path("data/raw/lca_fy2026")
RAW_WAGE_DIR = Path("data/raw/oflc_wages_2026_27")


def norm_str(val) -> str:
    if val is None:
        return ""
    return str(val).strip()


def to_int(val) -> int:
    if val is None or val == "":
        return 0
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return 0


def format_date(val) -> str:
    if isinstance(val, (datetime, date)):
        return val.strftime("%Y-%m-%d")
    return norm_str(val)[:10]


def inspect_oflc_wages() -> None:
    print("=" * 80)
    print("1. OFLC WAGE FILES (7/2026 - 6/2027)")
    print("=" * 80)

    alc_path = RAW_WAGE_DIR / "ALC_Export.csv"
    labels = Counter()
    geolvls = Counter()
    missing_levels = Counter()
    keys = set()
    total_alc = 0
    sample_by_label: dict[str, list[str]] = {}

    with open(alc_path, "r", encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        for row in r:
            total_alc += 1
            lbl = row["Label"].strip()
            labels[lbl] += 1
            geolvls[row["GeoLvl"].strip()] += 1
            keys.add((row["Area"].strip(), row["SocCode"].strip()))
            if lbl not in sample_by_label:
                sample_by_label[lbl] = [
                    row["Area"], row["SocCode"], row["Level1"], row["Level2"],
                    row["Level3"], row["Level4"], row["Average"], lbl,
                ]
            for lv in ("Level1", "Level2", "Level3", "Level4"):
                if not row[lv].strip():
                    missing_levels[lv] += 1

    print(f"ALC_Export.csv: {total_alc:,} rows | unique (Area, SocCode): {len(keys):,}")
    print("  Label distribution:", dict(labels))
    print("  GeoLvl distribution:", dict(geolvls))
    print("  Blank level counts:", dict(missing_levels))
    print("  Sample row per Label:")
    for lbl, sample in sample_by_label.items():
        print(f"    {lbl!r}: {sample}")

    geo_path = RAW_WAGE_DIR / "Geography.csv"
    areas = set()
    state_county = Counter()
    total_geo = 0
    suffixes = Counter()
    with open(geo_path, "r", encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        for row in r:
            total_geo += 1
            areas.add(row["Area"].strip())
            sc = (row["StateAb"].strip().upper(), row["CountyTownName"].strip().upper())
            state_county[sc] += 1
            words = row["CountyTownName"].strip().split()
            if words:
                suffixes[words[-1]] += 1

    dup_sc = {k: v for k, v in state_county.items() if v > 1}
    print(f"\nGeography.csv: {total_geo:,} rows | unique Areas: {len(areas):,} | unique (StateAb, CountyTown): {len(state_county):,}")
    print(f"  Duplicate (StateAb, CountyTownName) pairs: {len(dup_sc)}")
    if dup_sc:
        print("  Sample duplicates:", list(dup_sc.items())[:5])
    print("  Top 10 last words in CountyTownName:", suffixes.most_common(10))


def inspect_lca_files() -> None:
    print("\n" + "=" * 80)
    print("2. FY 2026 LCA DISCLOSURE FILES (Q1 - Q4)")
    print("=" * 80)

    lca_files = sorted(RAW_LCA_DIR.glob("LCA_Disclosure_Data_FY2026_Q*.xlsx"))
    headers_by_file: dict[str, list[str]] = {}
    cases_by_quarter: dict[str, set[str]] = {}
    all_case_numbers: Counter[str] = Counter()

    visa_status_rows = Counter()
    visa_status_workers = Counter()

    # Stats for H-1B + Certified
    h1b_cert_cases = 0
    h1b_cert_workers = 0
    pw_level_cases = Counter()
    pw_level_workers = Counter()
    pw_source_combo = Counter()
    wage_unit_cases = Counter()
    pw_unit_cases = Counter()
    to_populated_cases = 0
    to_blank_cases = 0
    worksite_loc_dist = Counter()
    worksite_loc_workers = Counter()
    soc_pattern = Counter()
    emp_type_workers = Counter()
    h1b_cert_case_to_wlocs: dict[str, int] = {}

    for path in lca_files:
        q_name = path.stem.split("_")[-1]
        wb = CalamineWorkbook.from_path(str(path))
        sheet_name = wb.sheet_names[0]
        rows_iter = iter(wb.get_sheet_by_name(sheet_name).to_python())
        header = [norm_str(c) for c in next(rows_iter)]
        headers_by_file[q_name] = header
        idx = {col: i for i, col in enumerate(header)}

        q_cases: set[str] = set()
        row_cnt = 0
        min_dec, max_dec = None, None

        for row in rows_iter:
            row_cnt += 1
            cn = norm_str(row[idx["CASE_NUMBER"]])
            q_cases.add(cn)
            all_case_numbers[cn] += 1

            dec = format_date(row[idx["DECISION_DATE"]])
            if dec:
                if min_dec is None or dec < min_dec:
                    min_dec = dec
                if max_dec is None or dec > max_dec:
                    max_dec = dec

            vc = norm_str(row[idx["VISA_CLASS"]])
            cs = norm_str(row[idx["CASE_STATUS"]])
            workers = to_int(row[idx["TOTAL_WORKER_POSITIONS"]])
            visa_status_rows[(vc, cs)] += 1
            visa_status_workers[(vc, cs)] += workers

            if vc == "H-1B" and cs == "Certified":
                h1b_cert_cases += 1
                h1b_cert_workers += workers

                pw_lvl = norm_str(row[idx["PW_WAGE_LEVEL"]])
                pw_oes_yr = norm_str(row[idx["PW_OES_YEAR"]])
                pw_other = norm_str(row[idx["PW_OTHER_SOURCE"]])
                pw_trk = "HAS_PWD" if norm_str(row[idx["PW_TRACKING_NUMBER"]]) else "NO_PWD"

                pw_level_cases[pw_lvl] += 1
                pw_level_workers[pw_lvl] += workers
                pw_source_combo[(pw_lvl or "<BLANK>", bool(pw_oes_yr), pw_other or "<BLANK>", pw_trk)] += 1

                wage_unit_cases[norm_str(row[idx["WAGE_UNIT_OF_PAY"]])] += 1
                pw_unit_cases[norm_str(row[idx["PW_UNIT_OF_PAY"]])] += 1

                w_to = row[idx["WAGE_RATE_OF_PAY_TO"]]
                if w_to is None or str(w_to).strip() == "":
                    to_blank_cases += 1
                else:
                    to_populated_cases += 1

                twl = to_int(row[idx["TOTAL_WORKSITE_LOCATIONS"]])
                worksite_loc_dist[twl if twl <= 5 else "6+"] += 1
                worksite_loc_workers[twl if twl <= 5 else "6+"] += workers
                h1b_cert_case_to_wlocs[cn] = twl

                soc = norm_str(row[idx["SOC_CODE"]])
                if re.fullmatch(r"\d{2}-\d{4}", soc):
                    soc_pattern["XX-XXXX"] += 1
                elif re.fullmatch(r"\d{2}-\d{4}\.\d{2}", soc):
                    soc_pattern["XX-XXXX.XX"] += 1
                else:
                    soc_pattern[f"OTHER:{soc[:15]}"] += 1

                for col in (
                    "NEW_EMPLOYMENT",
                    "CONTINUED_EMPLOYMENT",
                    "CHANGE_PREVIOUS_EMPLOYMENT",
                    "NEW_CONCURRENT_EMPLOYMENT",
                    "CHANGE_EMPLOYER",
                    "AMENDED_PETITION",
                ):
                    emp_type_workers[col] += to_int(row[idx[col]])

        cases_by_quarter[q_name] = q_cases
        print(f"  {path.name}: {row_cnt:,} rows | {len(header)} cols | DECISION_DATE: {min_dec} .. {max_dec}")

    # Header consistency
    unique_headers = {tuple(h) for h in headers_by_file.values()}
    print(f"\nHeader consistency across Q1-Q4: {'IDENTICAL' if len(unique_headers) == 1 else f'DIFFERS ({len(unique_headers)} variants)'}")

    # Duplicate CASE_NUMBER check
    dup_cases = sum(1 for v in all_case_numbers.values() if v > 1)
    print(f"Total unique CASE_NUMBERs across Q1-Q4: {len(all_case_numbers):,} | Duplicate CASE_NUMBERs: {dup_cases:,}")

    print("\n--- VISA_CLASS x CASE_STATUS (All FY2026) ---")
    for (vc, cs), cnt in visa_status_rows.most_common():
        print(f"  {vc:15s} | {cs:20s} | {cnt:8,d} cases | {visa_status_workers[(vc, cs)]:10,d} workers")

    print(f"\n--- H-1B + Certified Summary ({h1b_cert_cases:,} cases | {h1b_cert_workers:,} workers) ---")
    print("  PW_WAGE_LEVEL breakdown:")
    for lvl, cnt in pw_level_cases.most_common():
        w = pw_level_workers[lvl]
        print(f"    {lvl or '<BLANK>':10s}: {cnt:8,d} cases ({cnt/h1b_cert_cases*100:5.2f}%) | {w:10,d} workers ({w/h1b_cert_workers*100:5.2f}%)")

    print("\n  Top 12 (PW_WAGE_LEVEL, has_OES_YEAR, PW_OTHER_SOURCE, PWD_TRACKING) combos:")
    for combo, cnt in pw_source_combo.most_common(12):
        print(f"    {combo}: {cnt:,}")

    print("\n  WAGE_UNIT_OF_PAY:", dict(wage_unit_cases))
    print("  PW_UNIT_OF_PAY:", dict(pw_unit_cases))
    print(f"  WAGE_RATE_OF_PAY_TO: populated={to_populated_cases:,} ({to_populated_cases/h1b_cert_cases*100:.1f}%) | blank={to_blank_cases:,} ({to_blank_cases/h1b_cert_cases*100:.1f}%)")
    print("  SOC_CODE format patterns:", soc_pattern.most_common(10))

    print("\n  TOTAL_WORKSITE_LOCATIONS distribution (H-1B Certified):")
    for k in [0, 1, 2, 3, 4, 5, "6+"]:
        if k in worksite_loc_dist:
            c = worksite_loc_dist[k]
            w = worksite_loc_workers[k]
            print(f"    {str(k):4s} locations: {c:8,d} cases ({c/h1b_cert_cases*100:5.2f}%) | {w:10,d} workers ({w/h1b_cert_workers*100:5.2f}%)")

    print("\n  Employment type worker sums (from Form ETA-9035 Section B Item 7a-7f):")
    for col, w in emp_type_workers.items():
        print(f"    {col:28s}: {w:10,d} workers")

    # Inspect Worksites file
    print("\n" + "=" * 80)
    print("3. LCA WORKSITES FILE (LCA_Worksites_FY2026_Q4.xlsx)")
    print("=" * 80)
    ws_path = RAW_LCA_DIR / "LCA_Worksites_FY2026_Q4.xlsx"
    wb = CalamineWorkbook.from_path(str(ws_path))
    ws_sheet = wb.sheet_names[0]
    ws_iter = iter(wb.get_sheet_by_name(ws_sheet).to_python())
    ws_header = [norm_str(c) for c in next(ws_iter)]
    ws_idx = {c: i for i, c in enumerate(ws_header)}

    ws_row_cnt = 0
    ws_case_counts: Counter[str] = Counter()
    for row in ws_iter:
        ws_row_cnt += 1
        ws_case_counts[norm_str(row[ws_idx["CASE_NUMBER"]])] += 1

    print(f"  {ws_path.name}: {ws_row_cnt:,} rows | {len(ws_header)} cols | unique CASE_NUMBERs: {len(ws_case_counts):,}")
    print("  Overlap with Q1-Q4 main disclosure files:")
    for q_name, q_cases in sorted(cases_by_quarter.items()):
        overlap = len(q_cases.intersection(ws_case_counts.keys()))
        print(f"    {q_name}: {overlap:,} matching cases")

    # Compare TOTAL_WORKSITE_LOCATIONS vs row count in Worksites file for H-1B Certified multi-worksite cases
    diff_counter = Counter()
    multi_missing_from_ws = 0
    for cn, twl in h1b_cert_case_to_wlocs.items():
        ws_n = ws_case_counts.get(cn, 0)
        if twl > 1:
            if ws_n == 0:
                multi_missing_from_ws += 1
            else:
                diff_counter[twl - ws_n] += 1
    print(f"  For H-1B Certified cases with TOTAL_WORKSITE_LOCATIONS > 1:")
    print(f"    Missing from Worksites file: {multi_missing_from_ws:,}")
    print(f"    (TOTAL_WORKSITE_LOCATIONS - worksites_file_rows) distribution: {dict(diff_counter.most_common(10))}")
    print("    (If difference == 1, Worksites file contains ONLY secondary worksites #2..#N; if 0, it includes primary too.)")


if __name__ == "__main__":
    inspect_oflc_wages()
    inspect_lca_files()

