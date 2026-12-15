# Initial Data Validation Findings (Steps 1–2)

This document records the schema, completeness, and edge-case checks performed on the raw FY 2026 DOL LCA disclosure files and 2026–2027 OFLC prevailing wage tables prior to database ingestion.

---

## 1. FY 2026 LCA Disclosure Files (`Q1`–`Q4`)
Source: `data/raw/lca_fy2026/LCA_Disclosure_Data_FY2026_Q{1..4}.xlsx`

| File | Rows | Columns | `DECISION_DATE` Range |
|---|---:|---:|---|
| `LCA_Disclosure_Data_FY2026_Q1.xlsx` | 82,477 | 98 | 2025-10-01 to 2025-12-31 |
| `LCA_Disclosure_Data_FY2026_Q2.xlsx` | 121,912 | 98 | 2026-01-01 to 2026-03-31 |
| `LCA_Disclosure_Data_FY2026_Q3.xlsx` | 230,263 | 98 | 2026-04-01 to 2026-06-30 |
| `LCA_Disclosure_Data_FY2026_Q4.xlsx` | 119,207 | 98 | 2026-07-01 to 2026-09-30 |
| **Total (FY 2026)** | **553,859** | **98** | **2025-10-01 to 2026-09-30** |

- **Schema & Deduplication:** All four quarterly files share an identical 98-column header and are strictly disjoint (**0 duplicate `CASE_NUMBER`s** across all 553,859 rows).
- **Target Scope (`VISA_CLASS = 'H-1B'` and `CASE_STATUS = 'Certified'`):**
  - **492,941 cases** covering **959,188 worker positions**.
  - *(Note: An additional 35,324 H-1B cases / 38,831 workers have status `Certified - Withdrawn` and are excluded under the `Certified`-only filter.)*

### OEWS vs. Non-OEWS Breakdown (H-1B Certified)
| Category | Cases | % of Cases | Workers | % of Workers |
|---|---:|---:|---:|---:|
| **OEWS Level I** | 80,518 | 16.33% | 196,159 | 20.45% |
| **OEWS Level II** | 176,451 | 35.80% | 306,280 | 31.93% |
| **OEWS Level III** | 89,418 | 18.14% | 173,082 | 18.04% |
| **OEWS Level IV** | 93,799 | 19.03% | 151,379 | 15.78% |
| **Subtotal — Included (OEWS I–IV)** | **440,186** | **89.30%** | **826,900** | **86.21%** |
| Excluded — Private Survey (`PW_OTHER_SOURCE = 'Survey'`) | 43,994 | 8.92% | — | — |
| Excluded — CBA | 6,052 | 1.23% | — | — |
| Excluded — `PW_WAGE_LEVEL = 'N/A'` (unleveled OES) | 2,246 | 0.46% | 2,415 | 0.25% |
| Excluded — PWD Tracking Number only (no level) | 417 | 0.08% | — | — |
| Excluded — SCA / DBA | 46 | 0.01% | — | — |
| **Subtotal — Excluded (Non-OEWS / Unassigned)** | **52,755** | **10.70%** | **132,288** | **13.79%** |
| **Total H-1B Certified** | **492,941** | **100.00%** | **959,188** | **100.00%** |

### Key Field Distributions (H-1B Certified)
- **`WAGE_RATE_OF_PAY_TO`:** Populated on **151,366 cases (30.7%)**; blank on **341,575 cases (69.3%)** → confirms the need to evaluate against `COALESCE(WAGE_RATE_OF_PAY_TO, WAGE_RATE_OF_PAY_FROM)`.
- **`WAGE_UNIT_OF_PAY`:** `Year` (456,053), `Hour` (36,070), `Month` (574), `Week` (128), `Bi-Weekly` (116).
- **`SOC_CODE` Format:** 489,574 rows use 8-digit O*NET format (`XX-XXXX.XX`), 3,357 use 6-digit (`XX-XXXX`), and 10 have trailing text or spacing anomalies → normalized via regex extraction of `(\d{2}-\d{4})` to match OFLC's 6-digit `SocCode`.
- **Multi-Worksite Prevalence:**
  - Single worksite (`1` location): **290,753 cases (58.98%)** | **624,468 workers (65.10%)**
  - Multi-worksite (`2+` locations): **202,188 cases (41.02%)** | **334,720 workers (34.90%)**
- **Employment-Type Worker Counts (ETA-9035 Section B, Items 7a–7f):**
  - `NEW_EMPLOYMENT`: 294,375 · `CONTINUED_EMPLOYMENT`: 212,329 · `CHANGE_EMPLOYER`: 172,182 · `AMENDED_PETITION`: 170,519 · `CHANGE_PREVIOUS_EMPLOYMENT`: 108,715 · `NEW_CONCURRENT_EMPLOYMENT`: 2,926.

---

## 2. Worksites File (`LCA_Worksites_FY2026_Q4.xlsx`)
- **Cumulative Coverage:** Contains **832,878 rows** across **553,859 unique `CASE_NUMBER`s** — matching **100%** of cases across Q1 (82,477), Q2 (121,912), Q3 (230,263), and Q4 (119,207).
- **Includes Primary + Secondary Worksites:** For 202,131 of 202,188 multi-worksite H-1B Certified cases (99.97%), the number of rows in `LCA_Worksites_FY2026_Q4.xlsx` equals `TOTAL_WORKSITE_LOCATIONS` exactly (0 multi-worksite cases missing). This means `LCA_Worksites_FY2026_Q4.xlsx` serves as the complete worksite table without double-counting the primary worksite from the main file.

---

## 3. OFLC Prevailing Wage Files (`OFLC_Wages_2026-27.zip`, Wage Year 7/2026–6/2027)
- **`ALC_Export.csv`:** 449,440 rows, 100% unique on `(Area, SocCode)`.
  - `Label = ''` (410,620 rows): **Hourly** wages → multiply by `2,080` to annualize.
  - `Label = 'Annual Wage'` (32,299 rows): **Already annual** → multiply by `1`.
  - `Label = 'High Wage'` (5,866 rows) & `'No Leveled Wage'` (655 rows): `Level1`–`Level4` are blank; only `Average` is provided.
  - **Synthetic Level V:** Computed as `Level4 + (Level4 - Level3)` for all leveled rows.
- **`Geography.csv`:** 3,275 rows, 530 unique OFLC `Area` codes, **0 duplicate `(StateAb, CountyTownName)` pairs**, and **0 ambiguous cleaned county mappings**.

---

## 4. County-to-Area Join Coverage Validation
- **Important finding:** `LCA_Worksites_FY2026_Q4.xlsx` stores **full state names** (e.g., `CALIFORNIA`, `TEXAS`), whereas `Geography.csv` provides both `StateAb` (`CA`) and `State` (`California`).
- Matching on `(State OR StateAb, CountyTownName)` with standard suffix stripping (`County`, `Parish`, `Borough`, `Municipio`, `Census Area`, etc.) across all 832,878 worksite rows:
  - **Exact match:** 801,291 rows (**96.21%**)
  - **Cleaned match:** 29,162 rows (**3.50%**)
  - **Combined automatic match:** **99.71%**
  - **Remaining unmatched:** 2,425 rows (**0.29%**) across 205 unique pairs — predominantly legacy New England city/town names (e.g., `BOSTON CITY`, `CAMBRIDGE CITY`, `FAIRFIELD`, `NEW HAVEN CITY`, `HARTFORD CITY`), plus `SAIPAN` (CNMI) and `MIAMI-DADE (OLD DEF)`. A small explicit alias table in Step 4 will resolve the largest of these to push coverage above **99.85%**.

