"""Step 2: Inspect county/state normalization against Geography.csv and worksite-level edge cases."""

from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path

from python_calamine import CalamineWorkbook

RAW_LCA_DIR = Path("data/raw/lca_fy2026")
RAW_WAGE_DIR = Path("data/raw/oflc_wages_2026_27")


def norm_str(val) -> str:
    return "" if val is None else str(val).strip()


def clean_county(name: str) -> str:
    """Normalize county/town names for matching."""
    s = name.upper().strip()
    s = s.replace(".", " ").replace("'", "").replace("-", " ").replace(",", " ")
    # Strip common administrative suffixes at the end
    s = re.sub(
        r"\b(COUNTY|PARISH|BOROUGH|CENSUS AREA|MUNICIPIO|MUNICIPALITY|CITY AND BOROUGH|ISLAND|DISTRICT)\s*$",
        "",
        s,
    ).strip()
    s = re.sub(r"\s+", " ", s)
    return s


def main() -> None:
    # 1. Load Geography.csv lookup tables (index by both StateAb and full State name)
    geo_exact: dict[tuple[str, str], str] = {}
    geo_clean: dict[tuple[str, str], list[tuple[str, str]]] = {}
    with open(RAW_WAGE_DIR / "Geography.csv", "r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            st_ab = row["StateAb"].strip().upper()
            st_full = row["State"].strip().upper()
            ct = row["CountyTownName"].strip().upper()
            area = row["Area"].strip()
            for st in (st_ab, st_full):
                geo_exact[(st, ct)] = area
                ck = (st, clean_county(ct))
                geo_clean.setdefault(ck, []).append((ct, area))

    ambiguous_clean = {k: v for k, v in geo_clean.items() if len(set(a for _, a in v)) > 1}
    print(f"Geography.csv: {len(geo_exact):,} exact pairs | {len(geo_clean):,} cleaned pairs | {len(ambiguous_clean)} ambiguous cleaned pairs (different Areas)")
    for k, v in list(ambiguous_clean.items())[:10]:
        print(f"  Ambiguous cleaned key {k}: {v}")

    # 2. Scan LCA_Worksites_FY2026_Q4.xlsx
    ws_path = RAW_LCA_DIR / "LCA_Worksites_FY2026_Q4.xlsx"
    wb = CalamineWorkbook.from_path(str(ws_path))
    ws_iter = iter(wb.get_sheet_by_name(wb.sheet_names[0]).to_python())
    hdr = [norm_str(c) for c in next(ws_iter)]
    idx = {c: i for i, c in enumerate(hdr)}

    total_rows = 0
    matched_exact = 0
    matched_clean = 0
    unmatched_pairs = Counter()
    ws_pw_levels = Counter()
    ws_wage_units = Counter()
    ws_to_blank = 0
    ws_to_pop = 0

    for row in ws_iter:
        total_rows += 1
        st = norm_str(row[idx["WORKSITE_STATE"]]).upper()
        ct = norm_str(row[idx["WORKSITE_COUNTY"]]).upper()
        ws_pw_levels[norm_str(row[idx["PW_WAGE_LEVEL"]])] += 1
        ws_wage_units[norm_str(row[idx["WAGE_UNIT_OF_PAY"]])] += 1
        w_to = row[idx["WAGE_RATE_OF_PAY_TO"]]
        if w_to is None or str(w_to).strip() == "":
            ws_to_blank += 1
        else:
            ws_to_pop += 1

        if (st, ct) in geo_exact:
            matched_exact += 1
        elif (st, clean_county(ct)) in geo_clean:
            matched_clean += 1
        else:
            unmatched_pairs[(st, ct)] += 1

    unmatched_total = sum(unmatched_pairs.values())
    print(f"\nWorksites total rows: {total_rows:,}")
    print(f"  Matched exact:   {matched_exact:8,d} ({matched_exact/total_rows*100:.2f}%)")
    print(f"  Matched cleaned: {matched_clean:8,d} ({matched_clean/total_rows*100:.2f}%)")
    print(f"  Unmatched:       {unmatched_total:8,d} ({unmatched_total/total_rows*100:.2f}%) across {len(unmatched_pairs):,} unique (state, county) pairs")
    print("\nTop 40 unmatched (WORKSITE_STATE, WORKSITE_COUNTY) pairs:")
    for (st, ct), cnt in unmatched_pairs.most_common(40):
        print(f"  ({st!r}, {ct!r}): {cnt:,}")

    print("\nWorksite PW_WAGE_LEVEL distribution (all rows):", dict(ws_pw_levels))
    print("Worksite WAGE_UNIT_OF_PAY distribution (all rows):", dict(ws_wage_units))
    print(f"Worksite WAGE_RATE_OF_PAY_TO: populated={ws_to_pop:,} ({ws_to_pop/total_rows*100:.1f}%) | blank={ws_to_blank:,} ({ws_to_blank/total_rows*100:.1f}%)")


if __name__ == "__main__":
    main()

