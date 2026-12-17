# H-1B & PERM Prevailing Wage Impact Analysis (2027–2029)

A reproducible SQLite data pipeline and validation repository measuring how many **FY 2024–FY 2026 Certified H-1B Labor Condition Applications (LCAs)** and **FY 2024 Certified PERM green-card applications** fail under the U.S. Department of Labor's **February 9, 2027** prevailing wage overhaul (`91 FR 82032`, RIN `1205-AC30`).

> [!IMPORTANT]
> **Key Definitions Used Throughout This Analysis**
> - **What "Fail" Means:** A filing **fails** when the worker's projected guaranteed base salary falls below the new DOL prevailing wage floor for their occupation, wage level, and metro area. Because DOL will not certify an H-1B **Labor Condition Application (LCA)** below the prevailing wage (`20 CFR § 655.731`), **the worker cannot obtain an H-1B extension, renewal, amendment, or employer transfer** unless the employer grants a large base-salary raise to clear the floor (or qualifies under an approved private wage survey).
> - **What `WAGE_FROM` vs. `WAGE_TO` Means:** On an LCA, employers must report `WAGE_FROM` (the minimum guaranteed base pay) and may optionally report `WAGE_TO` (the top of a salary band; populated on ~28% of individual filings). Our headline numbers conservatively evaluate ranged filings at **`WAGE_TO`** (assuming the worker earns the very top of their band), while **`WAGE_FROM`** shows the lower-pay bound. For the ~72% of filings with no range (`WAGE_TO` blank), both equal the worker's exact base salary.
> - **Base Salary Only:** Under `20 CFR § 655.731`, RSUs, stock options, and discretionary bonuses count as **\$0** toward LCA prevailing wage compliance.

---

## Most Imminent Impact: The 2027 Renewal Cliff & 2027–2029 Waves

Across **1,050,020** clean individual H-1B renewals spanning three consecutive fiscal years (**2027, 2028, and 2029 renewal waves**), **60.05%** (**630,488 / 1,050,020**) fail under a conservative `WAGE_TO` model — even assuming every worker receives **3%/yr** base-salary raises. Among exact-salary filings (no salary range posted), **67.0%–70.3%** fail across every single wave.

![Multi-Year H-1B Renewal Wave Comparison](charts/01_multi_year_renewal_waves.png)

| Renewal Wave | Clean Individuals | All (`+3%/yr`, `WAGE_TO`) | All (`+5%/yr`, `WAGE_TO`) | Pure Extensions (`+3%/yr`) | Exact-Salary Only (`+3%/yr`) | All (`+3%/yr`, `WAGE_FROM`) |
|---|---:|---:|---:|---:|---:|---:|
| **2027 Cliff (FY 2024 → 2027)** (`end_date >= 2027-02-09`) | 302,811 | **58.75%** | 48.29% | **50.47%** (`n=84,424`) | **67.36%** | **73.63%** |
| **2028 Wave (FY 2025 → 2028)** (`end_date >= 2027-02-09`) | 386,917 | **58.27%** | 46.78% | **51.67%** (`n=103,076`) | **67.01%** | **73.41%** |
| **2029 Wave (FY 2026 → 2029)** (All clean filings) | 360,292 | **63.05%** | 52.41% | **59.91%** (`n=93,063`) | **70.34%** | **75.67%** |
| **All 3 Waves Pooled (FY 2024–2026)** | **1,050,020** | **60.05%** | **49.14%** | **54.04%** (`n=280,563`) | **68.29%** | **74.24%** |

- **Why the 2027 Cliff (FY 2024 → 2027) is most imminent:** It requires **zero future wage-inflation projection** — FY 2024 base salaries are compounded `+3%/yr` for 3 years (`+9.3%`) and tested directly against the **official 2026–27 OFLC wage tables** (`+1` level shift). Workers expiring between **Feb 9 and Aug 9, 2027** may try to file extensions up to 6 months early *before* Feb 9, 2027 to kick the can down the road; workers expiring **after August 9, 2027** legally cannot — and **61.55%** of that unavoidable FY 2024 cohort fail.
- **2028 Wave (FY 2025 → 2028):** Compounds 2025 base salaries `+3%/yr` against 2026–27 tables plus 1 year of 3% floor inflation (**58.27%** fail; even against *uninflated* 2026–27 tables, **52.59%** fail). *(Note: DOL's `LCA_Worksites_FY2025_Q4.xlsx` omits `WORKSITE_COUNTY` on 137,609 Q4 rows; [ingest_lca.py](pipeline/ingest_lca.py) deterministically backfills via `(state, zip5)` from matched Q1–Q3 worksites, cutting unmatched FY 2025 worksites from 18.43% to **0.45%**.)*

---

## How Big a Raise Is Needed? (FY 2024–2026 Shortfall Quartiles)

Dividing the **630,488** failing individual renewals (**151,625** failing pure extensions) across FY 2024–2026 into 4 equal quartiles (25% each, smallest gap → largest gap):

![H-1B Renewal Wage Gap by Shortfall Quartile](charts/02_renewal_shortfall_quartiles.png)

| Shortfall Quartile (25% of failing each) | All Failing Individuals (`n = 630,488`) | Failing Pure Extensions (`n = 151,625`) |
|---|---:|---:|
| **Q1** (Smallest gap) | **13.8%** total (**4.4%/yr**) | **12.6%** total (**4.0%/yr**) |
| **Q2** (Moderate gap) | **22.4%** total (**7.0%/yr**) | **19.0%** total (**6.0%/yr**) |
| **Q3** (Large gap) | **30.9%** total (**9.4%/yr**) | **26.1%** total (**8.1%/yr**) |
| **Q4** (Largest gap) | **42.5%** total (**12.5%/yr**) | **36.3%** total (**10.9%/yr**) |

---

## Green-Card Queue Impact: FY 2024 PERM Disclosure Data (India & China H-1B)

Unlike H-1B LCA files, DOL's **FY 2024 PERM Disclosure Data** (`PERM_Disclosure_Data_FY2024_Q4.xlsx`, cumulative across all 12 months of FY 2024) explicitly includes `COUNTRY_OF_CITIZENSHIP`, `CLASS_OF_ADMISSION`, and `PW_SKILL_LEVEL`.

Evaluating **68,115** clean OEWS-leveled FY 2024 Certified/Certified-Expired PERM cases (**33,643** India & China H-1B beneficiaries) by compounding 2024 offered wages `+3%/yr` over 3 years against official 2026–27 OFLC tables (`+1` level shift):

![FY 2024 PERM Green-Card Queue Impact](charts/03_perm_backlog_2027_impact.png)

| Cohort (`perm_cases`, FY 2024) | Workers | Flat (0%) | **+3%/yr (`WAGE_TO`)** | +5%/yr (`WAGE_TO`) | **+3%/yr (`WAGE_FROM`)** |
|---|---:|---:|---:|---:|---:|
| **All Clean OEWS PERM (FY 2024)** | 68,115 | 74.12% | **64.16%** | 57.03% | **78.58%** |
| **India H-1B (EB-2/EB-3 Queue)** | 28,493 | 72.59% | **62.35%** | 54.85% | **81.55%** |
| **China H-1B (EB-2/EB-3 Queue)** | 5,150 | 54.80% | **44.93%** | 37.53% | **69.75%** |
| **India + China H-1B Combined** | 33,643 | 69.87% | **59.69%** | 52.20% | **79.74%** |
| └─ **Exact-Salary Only** (no `WAGE_TO`) | 18,142 | 87.12% | **80.70%** | 74.57% | **80.70%** |
| └─ **Level IV Only** (43.4% of queue) | 14,612 | 76.69% | **65.90%** | 57.99% | **87.50%** |

*Visa Bulletin & DOL Transparency Note:*
- **Why India and China are both exposed (December 2026 Visa Bulletin):** India's Final Action Dates are **Nov 1, 2013 (EB-2)** and **Jan 22, 2014 (EB-3)** (~13-year wait — requiring 4+ consecutive H-1B renewals), while China's are **Oct 1, 2021 (EB-2)** and **Jan 22, 2022 (EB-3)** (~5-year wait — still requiring at least one H-1B renewal before becoming current).
- **DOL FY 2025+ PERM Data Blocker:** Starting in FY 2025 (with DOL's migration to the FLAG ETA-9089 system), DOL stopped publishing `COUNTRY_OF_CITIZENSHIP`, `CLASS_OF_ADMISSION`, and `PW_SKILL_LEVEL` in the public PERM Q4 disclosure spreadsheets. That prevents extending this exact nationality-and-level PERM analysis to FY 2025 or FY 2026 without speculative extrapolation, which we intentionally avoid.
- **Offered Wage Caveat:** PERM `WAGE_OFFER_FROM` is legally the prospective wage offered upon green-card approval (often pegged to the prevailing wage floor at filing) rather than guaranteed current W-2 base pay, and `COUNTRY_OF_CITIZENSHIP` is a close proxy for USCIS country-of-birth chargeability.

---

## Failure Rates by Employer & Occupation (FY 2024–2026 Pooled)

### Employers (`n >= 1,500` individual renewals across FY 2024–2026; 43 qualifying employers)

![H-1B Prevailing Wage Failure Rates by Employer](charts/04_employer_failure_rates.png)

- **Highest exposure:** Large IT staffing and consulting firms lead across all three years — **Cognizant (96.3%, n=27,138)**, **Tech Mahindra (85.3%)**, **HCL America (80.8%, n=7,039)**, **Wipro (79.5%)**, **Deloitte & Touche (77.0%)**, **Compunnel (75.7%)**, and **Infosys (73.3%, n=9,723)**.
- **Lowest exposure & `WAGE_TO` caveat:** Employers marked with `*` post wide salary ranges (`WAGE_FROM`–`WAGE_TO`) on `>=80%` of their LCAs (e.g., **Capital One 0.5%**, **NVIDIA 4.1%**, **Apple 5.3%**, **Qualcomm 7.7%**, **Intel 13.7%**, **Tata Consultancy Services 17.3%**). Because this model conservatively evaluates ranged LCAs at `WAGE_TO`, wide posted bands lower observed failure rates compared to exact-salary filers.

### Occupations (`n >= 3,000` individual renewals across FY 2024–2026; 48 qualifying occupations)

![H-1B Prevailing Wage Failure Rates by Occupation](charts/05_occupation_failure_rates.png)

- **Highest exposure:** **Architects (84.1%)**, **Computer Occupations, All Other (83.3%)**, **Molecular & Cellular Biologists (73.6%)**, **Medical Scientists (72.2%)**, **Computer Systems Engineers/Architects (70.9%, n=57,746)**, and **Computer Programmers (70.0%, n=31,579)** face the steepest shortfalls.
- **Lowest exposure:** **Financial Quantitative Analysts (25.3%)**, **Medical & Clinical Lab Technologists (29.0%)**, **Materials Engineers (31.1%)**, **Operations Research Analysts (31.1%)**, and **Electronics Engineers (35.5%)** have the lowest failure rates — though even the lowest-failing major occupations still see 25%–42% below floor.

---

## Wage-Level Exposure & Robustness Stress Tests (FY 2024–2026 Pooled)

![Wage-Level Exposure and Stress Tests](charts/06_wage_level_and_stress_tests.png)

**Where this analysis is weakest (and what it cannot model):**

1. **Static wages & employer behavioral responses (and why common workarounds carry serious risks):** Employers will not sit still — large firms can adopt qualifying private wage surveys (`20 CFR § 656.40(g)` — already **45.3%** of San Jose/South Bay H-1B filings) or shift compensation from RSUs/bonuses into guaranteed base salary. However, two frequently suggested workarounds are largely **not feasible in practice**:
   - **Downgrading the wage level (e.g., Level III → Level II):** Wage levels are tied to objective job requirements (degree, years of experience, autonomy, and duties). Artificially lowering a senior worker's wage level on an extension without genuinely reducing their role contradicts prior H-1B/PERM records, triggers USCIS RFEs/denials, and can jeopardize pending green-card filings.
   - **Changing the worksite to a lower-wage metro:** Prevailing wages are legally tied to the worker's **actual physical worksite** (including a remote worker's home address). Listing a lower-cost metro while the employee stays in a high-cost metro is a serious LCA violation — exposing the **employer** to DOL back-wage liability, civil fines, and H-1B program debarment, and exposing the **employee** to status revocation, extension/green-card denials, and misrepresentation findings. Even a genuine relocation requires uprooting families, schools, and H-4 EAD spousal employment.
2. **Unobserved actual pay inside salary ranges:** For the ~28% of individual LCAs that list a `WAGE_FROM`–`WAGE_TO` band, public data does not disclose where the worker sits inside the band. Across all 3 years, evaluating at `WAGE_TO` yields **60.05%** vs. **74.24%** at `WAGE_FROM` (with exact-salary filings alone at **68.29%**).
3. **Synthetic Level V extrapolation:** For current Level IV workers, the `+1` step uses a linear extrapolation (`Level4 + (Level4 - Level3)`, ~84th percentile rather than the final rule's 88th percentile). Excluding Level IV entirely — relying strictly on official DOL Level II–IV tables — yields an even higher **63.7%** failure rate across FY 2024–2026.
4. **Base salary only (`20 CFR § 655.731`):** RSUs and discretionary bonuses count as \$0 toward LCA prevailing wage compliance.
5. **LCAs are certified petitions, not live headcount:** A single worker can have multiple LCAs in a fiscal year (amendments, job changes), and not every certified LCA results in an approved petition or active employee.

---

## Reproduce the SQLite Database & All 6 Charts Locally (One Command)

Raw DOL `.xlsx` files (~1.4 GB across FY 2024–2026) and the generated SQLite database are excluded from Git.

### One-Command Automatic Download + Build (Default: All Years)

Requires Python 3.10+. By default, `python run_pipeline.py` automatically downloads any missing official DOL files for **all three fiscal years (FY 2024–2026 LCA + FY 2024 PERM + OFLC 2026–27 wage tables)** into `data/`, sets up `.venv`, installs dependencies, builds the unified `data/lca_analysis.db`, regenerates all 6 charts, and prints the summary reports:

```bash
# Default: downloads all missing files and runs FY 2024, FY 2025, FY 2026 (LCA + PERM) + all 6 charts
python run_pipeline.py

# Run a single fiscal year only (auto-downloads missing files for that year)
python run_pipeline.py --year 2024   # FY 2024 LCA + FY 2024 PERM
python run_pipeline.py --year 2025   # FY 2025 LCA
python run_pipeline.py --year 2026   # FY 2026 LCA

# Skip downloading if files are already in data/
python run_pipeline.py --no-download
```

### Official Public Data Sources

All 17 raw DOL files are fetched directly from official U.S. Department of Labor portals by `run_pipeline.py`:
- **FY 2024–FY 2026 LCA Disclosure & Worksites Files + FY 2024 PERM Disclosure File:** [DOL OFLC Performance Data](https://www.dol.gov/agencies/eta/foreign-labor/performance)
- **OFLC 2026–2027 Prevailing Wage Tables (`OFLC_Wages_2026-27.zip`):** [FLAG Wage Data Downloads](https://flag.dol.gov/wage-data/wage-data-downloads)

*(If you prefer manual downloads, run `python run_pipeline.py --no-download` to print the exact `curl` commands for any missing files.)*

---

## Verify Results Yourself (SQL & Python)

Once `data/lca_analysis.db` is built:

- **Run SQL directly:** Open `data/lca_analysis.db` in `sqlite3`, DB Browser for SQLite, or DBeaver and run any of the ready-to-use queries in **[SQL_QUERIES.md](SQL_QUERIES.md)**.
- **Run any chart/report script standalone (all support `--year 2024|2025|2026|all`, default `all`):**
  - `python analysis/analyze_multi_year.py` — 2027/2028/2029 renewal wave comparison (`01`)
  - `python analysis/analyze_quartiles.py --year all` — 4-quartile shortfall breakdown & chart (`02`)
  - `python analysis/analyze_perm_backlog.py` — FY 2024 PERM green-card queue impact for India & China H-1B (`03`)
  - `python analysis/employer_occupation_analysis.py --year all` — Highest & lowest failure-rate employers and occupations (`04`, `05`)
  - `python analysis/analyze_stress_tests.py --year all` — Wage-level breakdown & 7 robustness stress tests (`06`)
  - `python analysis/metro_analysis.py --year 2026` — Metro-area failure rates (`2024`, `2025`, or `2026`)
  - `python analysis/baseline_report.py` — Full FY 2026 all-worker baseline & multi-worksite audit

---

## Unified SQLite Schema (`data/lca_analysis.db`)

All fiscal years live in a single normalized 7-table schema keyed by `fiscal_year`:

- `oflc_geographies`, `oflc_wages` — Official OFLC 2026–27 county/metro and wage-level tables
- `lca_cases`, `lca_worksites`, `lca_evaluation` — Certified H-1B LCAs across FY 2024, FY 2025, and FY 2026
- `lca_individuals` — Clean single-worker, full-time, OEWS, single-metro renewal cohorts (`fiscal_year` = 2024, 2025, 2026)
- `perm_cases` — FY 2024 Certified/Certified-Expired PERM applications with `country_of_citizenship` and `class_of_admission`

---

## Repository Structure

```text
├── README.md                  # Overview, charts, and one-command reproduction instructions
├── run_pipeline.py            # Single-command runner (default: --year all with auto-download)
├── SQL_QUERIES.md             # Copy-pasteable SQL queries to verify every claim
├── requirements.txt           # Minimal Python dependencies (python-calamine, matplotlib)
├── charts/                    # Publication-ready multi-year PNG charts (01–06)
├── pipeline/                  # Unified SQLite database build scripts
│   ├── init_db.py             # 7-table unified schema (auto-upgrades legacy DBs)
│   ├── ingest_lca.py          # Unified LCA + worksites ingestion (--year 2024|2025|2026)
│   ├── evaluate_wages.py      # Worksite & case-level +1 floor evaluation (--year ...)
│   ├── build_individuals.py   # Clean individual renewal cohorts (--year ...)
│   └── ingest_perm.py         # PERM disclosure ingestion & evaluation (--year 2024)
├── analysis/                  # Multi-year reporting and charting scripts (--year 2024|2025|2026|all)
│   ├── analyze_multi_year.py
│   ├── analyze_quartiles.py
│   ├── analyze_perm_backlog.py
│   ├── employer_occupation_analysis.py
│   ├── analyze_stress_tests.py
│   ├── metro_analysis.py
│   └── baseline_report.py
└── tools/                     # Misc data inspection and validation scripts
```
