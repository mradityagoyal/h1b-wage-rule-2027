# H-1B LCA Prevailing Wage Impact Analysis (2027–2029)

# H-1B & PERM Prevailing Wage Impact Analysis (2027–2029)

A reproducible SQLite data pipeline and validation repository measuring how many **FY 2026 Certified H-1B Labor Condition Applications (LCAs)** would fail under the U.S. Department of Labor's **February 9, 2027** prevailing wage overhaul (`91 FR 82032`, RIN `1205-AC30`) — and how much base-salary growth workers need over the next 3 years to clear their **2029 H-1B renewal**.
A reproducible SQLite data pipeline and validation repository measuring how many **FY 2024–FY 2026 Certified H-1B Labor Condition Applications (LCAs)** and **FY 2024 Certified PERM green-card applications** fail under the U.S. Department of Labor's **February 9, 2027** prevailing wage overhaul (`91 FR 82032`, RIN `1205-AC30`).

![2029 H-1B Wage Gap by Shortfall Quartile](charts/03_2029_quartiles_3pct_merit.png)
Across **1,050,020** clean individual H-1B renewals spanning three consecutive fiscal years (**2027, 2028, and 2029 renewal waves**), **58.3%–63.1%** fail under a conservative `WAGE_TO` model — and **67.0%–70.3%** fail among exact-salary filings.

---

![Multi-Year H-1B Renewal Wave Comparison](charts/06_multi_year_renewal_comparison.png)

## Most Imminent Impact: The 2027 Renewal Cliff (FY 2024 → 2027)

## Headline Findings (FY 2026 Clean Individual H-1B Cohort)

The first wave hits workers whose 3-year H-1B approvals from **FY 2024** expire on or after **February 9, 2027** (**302,811** clean individual workers; **84,424** pure extensions):

From **492,941** Certified FY 2026 H-1B LCAs, we isolate **360,301** clean individual workers (**1 employee**, **full-time**, **OEWS-leveled**, **single metro Area** including same-metro hybrid home+office filings, excluding ACWIA higher-ed/teaching-hospital mismatches and obvious hourly-unit typos):
![2027 H-1B Renewal Wage Gap by Shortfall Quartile](charts/03_fy2024_2027_quartiles.png)

- **Even assuming every worker receives a flat 3%/yr merit raise (2026 → 2029):**
  - **63.05%** of all individual H-1B workers (**227,183 / 360,301**) still **fail** the projected 2029 prevailing wage floor.
  - **59.92%** of pure H-1B extensions (`CONTINUED_EMPLOYMENT`, **55,764 / 93,063**) still **fail**.
  - Even with **5%/yr raises every single year for 3 years (+15.8%)**, **52.41%** of all individuals (**47.13%** of pure extensions) still fail.
- **How big a 3-year raise is needed?** Dividing the failing workers into 4 equal quartiles (25% each, smallest gap → largest gap):
- **Zero future inflation guesswork:** Compounding FY 2024 base salaries forward 3 years at **+3%/yr (+9.3%)** and comparing directly against the **official 2026–27 OFLC wage tables** (`+1` level shift):
  - **58.75%** of all FY 2024 → 2027 renewals (**177,892 / 302,811**) fail at `WAGE_TO` (**67.36%** of exact-salary filings; **73.63%** at `WAGE_FROM`).
  - **50.47%** of pure extensions (`CONTINUED_EMPLOYMENT`, **42,605 / 84,424**) fail at `WAGE_TO` (**66.2%** at `WAGE_FROM`).
  - Even with **5%/yr raises every year for 3 years (+15.8%)**, **48.29%** of all FY 2024 renewals (**37.06%** of pure extensions) still fail.
- **Early-filing escape window closes after August 9, 2027:** Employers can file H-1B extensions up to 6 months before expiration, so workers expiring between Feb 9 and Aug 9, 2027 may try to file *before* February 9, 2027 to kick the can down the road by 3 years. Workers expiring **after August 9, 2027** legally cannot file early — and **61.55%** of that unavoidable FY 2024 cohort fail even after 3%/yr raises.

| Shortfall Quartile (25% of failing each)      |  All Failing Individuals (`n = 227,183`) |   Failing Pure Extensions (`n = 55,764`) |
| --------------------------------------------- | -----------------------------------------: | -----------------------------------------: |
| **Q1** (Smallest gap)                   |  **14.1%** total (**4.5%/yr**) |  **13.2%** total (**4.2%/yr**) |
| **Q2** (Moderate gap)                   |  **23.1%** total (**7.2%/yr**) |  **20.4%** total (**6.4%/yr**) |
| **Q3** (Large gap)                      |  **31.2%** total (**9.5%/yr**) |  **27.7%** total (**8.5%/yr**) |
| **Q4** (Largest gap)                    | **41.5%** total (**12.3%/yr**) | **37.1%** total (**11.1%/yr**) |
| 2027 Shortfall Quartile (25% of failing each) |   All Failing 2024→2027 (`n = 177,892`) |   Failing Pure Extensions (`n = 42,605`) |
| ---                                           |                                       ---: |                                       ---: |
| **Q1** (Smallest gap)                   |  **13.8%** total (**4.4%/yr**) |  **12.4%** total (**4.0%/yr**) |
| **Q2** (Moderate gap)                   |  **22.7%** total (**7.1%/yr**) |  **18.5%** total (**5.8%/yr**) |
| **Q3** (Large gap)                      |  **32.0%** total (**9.7%/yr**) |  **25.4%** total (**7.8%/yr**) |
| **Q4** (Largest gap)                    | **44.1%** total (**13.0%/yr**) | **36.4%** total (**10.9%/yr**) |

---

## Multi-Year Renewal Waves: FY 2024 → 2027, FY 2025 → 2028, and FY 2026 → 2029

## Multi-Year Renewal Waves: 2027, 2028, and 2029

## Most Imminent Impact: The 2027 Renewal Cliff (FY 2024 Filings)

Extending the exact same clean-cohort methodology across **three full DOL fiscal years** (**1,050,020** clean individual H-1B filings expiring on or after February 9, 2027) shows the shortfall persists across all three consecutive renewal waves (**58.3%–63.1%** at `WAGE_TO`; **67.0%–70.3%** on exact-salary filings):

Extending the exact same clean-cohort methodology across **three full DOL fiscal years** (**1,050,020** clean individual H-1B filings expiring on or after February 9, 2027) shows the shortfall is not a one-year artifact — it hits all three consecutive renewal waves:
The earliest wave hits workers whose 3-year H-1B approvals from **FY 2024** expire on or after **February 9, 2027** (**302,811** clean individual workers; **84,424** pure extensions):

![Multi-Year H-1B Renewal Wave Comparison](charts/06_multi_year_renewal_comparison.png)

- **No future inflation guesswork required:** Compounding FY 2024 base salaries forward 3 years at **+3%/yr (+9.3%)** and comparing directly against the **official 2026–27 OFLC wage tables** (`+1` level shift):
  - **58.75%** of all FY 2024 → 2027 renewals (**67.36%** of exact-salary filings; **73.63%** at `WAGE_FROM`) fail the 2027 floor.
  - **50.47%** of pure extensions (`CONTINUED_EMPLOYMENT`) fail at `WAGE_TO` (**66.2%** at `WAGE_FROM`).
- **Early-filing escape window closes after August 9, 2027:** Because employers can file H-1B extensions up to 6 months before expiration, workers expiring between Feb 9 and Aug 9, 2027 may try to file *before* February 9, 2027 to kick the can down the road by 3 years. Workers expiring **after August 9, 2027** legally cannot file early — and **61.55%** of that unavoidable FY 2024 cohort fail even after 3%/yr raises.| Renewal Wave                                           | Clean Individuals | All (`+3%/yr`, `WAGE_TO`) | All (`+5%/yr`, `WAGE_TO`) |     Pure Extensions (`+3%/yr`) | Exact-Salary Only (`+3%/yr`) | All (`+3%/yr`, `WAGE_FROM`) |
  | ------------------------------------------------------ | ----------------: | ----------------------------: | ----------------------------: | -------------------------------: | -----------------------------: | ------------------------------: |
  | **FY 2024 → 2027** (`end_date >= 2027-02-09`) |           302,811 |              **58.75%** |                        48.29% |  **50.47%** (`n=84,424`) |               **67.36%** |                **73.63%** |
  | **FY 2025 → 2028** (`end_date >= 2027-02-09`) |           386,917 |              **58.27%** |                        46.78% | **51.67%** (`n=103,076`) |               **67.01%** |                **73.41%** |
  | **FY 2026 → 2029** (All clean filings)          |           360,292 |              **63.05%** |                        52.41% |  **59.91%** (`n=93,063`) |               **70.34%** |                **75.67%** |

| Renewal Wave                                           | Clean Individuals | All (`+3%/yr`, `WAGE_TO`) | All (`+5%/yr`, `WAGE_TO`) |     Pure Extensions (`+3%/yr`) | Exact-Salary Only (`+3%/yr`) | All (`+3%/yr`, `WAGE_FROM`) |
| ------------------------------------------------------ | ----------------: | ----------------------------: | ----------------------------: | -------------------------------: | -----------------------------: | ------------------------------: |
| **FY 2024 → 2027** (`end_date >= 2027-02-09`) |           302,811 |              **58.75%** |                        48.29% |  **50.47%** (`n=84,424`) |               **67.36%** |                **73.63%** |
| **FY 2025 → 2028** (`end_date >= 2027-02-09`) |           386,917 |              **58.27%** |                        46.78% | **51.67%** (`n=103,076`) |               **67.01%** |                **73.41%** |
| **FY 2026 → 2029** (All clean filings)          |           360,292 |              **63.05%** |                        52.41% |  **59.91%** (`n=93,063`) |               **70.34%** |                **75.67%** |

- **FY 2024 → 2027 requires zero future inflation projection:** 2024 base salaries are compounded `+3%/yr` for 3 years (`× 1.0927`) and compared directly against the **official 2026–27 OFLC wage tables** (`+1` level shift). Even among the FY 2024 workers expiring after **August 9, 2027** (who legally cannot beat the Feb 9 deadline via the 6-month early-filing window), **61.55%** fail at `WAGE_TO`.
- **FY 2025 → 2028:** Compounds 2025 base salaries `+3%/yr` for 3 years against the 2026–27 wage tables plus 1 year of 3% wage-floor inflation (`58.27%` fail; even against *uninflated* 2026–27 tables, `52.59%` fail, and `61.27%` of exact-salary filings fail).
- **2028 Wave (FY 2025 → 2028):** Compounds 2025 base salaries `+3%/yr` for 3 years against the 2026–27 wage tables plus 1 year of 3% wage-floor inflation (**58.27%** fail; even against *uninflated* 2026–27 tables, **52.59%** fail, and **61.27%** of exact-salary filings fail).
- **FY 2025 Q4 data-quality fix:** DOL's `LCA_Worksites_FY2025_Q4.xlsx` omits `WORKSITE_COUNTY` on 137,609 Q4 rows while preserving 5-digit ZIP codes; [ingest_lca.py](pipeline/ingest_lca.py) deterministically backfills missing areas via `(state, zip5)` from matched Q1–Q3 worksites, reducing unmatched FY 2025 worksites from 18.43% to **0.45%**.

---

## How Big a Raise Is Needed? (FY 2026 → 2029 Shortfall Quartiles)

## 2029 Renewal Wave Shortfall Quartiles (FY 2026 → 2029)

![2029 H-1B Wage Gap by Shortfall Quartile](charts/03_2029_quartiles_3pct_merit.png)

From **492,941** Certified FY 2026 H-1B LCAs, isolating **360,292** clean individual workers (**93,063** pure extensions):

- Even assuming every worker receives a flat **3%/yr merit raise (2026 → 2029)**, **63.05%** of all individual workers (**59.91%** of pure extensions) fail the projected 2029 prevailing wage floor.
- Even with **5%/yr raises every year for 3 years (+15.8%)**, **52.41%** of all individuals (**47.13%** of pure extensions) still fail.
- Dividing the failing workers into 4 equal quartiles (25% each, smallest gap → largest gap):

| Shortfall Quartile (25% of failing each) |  All Failing Individuals (`n = 227,174`) |   Failing Pure Extensions (`n = 55,758`) |
| ---------------------------------------- | -----------------------------------------: | -----------------------------------------: |
| **Q1** (Smallest gap)              |  **14.1%** total (**4.5%/yr**) |  **13.2%** total (**4.2%/yr**) |
| **Q2** (Moderate gap)              |  **23.1%** total (**7.2%/yr**) |  **20.4%** total (**6.4%/yr**) |
| **Q3** (Large gap)                 |  **31.2%** total (**9.5%/yr**) |  **27.7%** total (**8.5%/yr**) |
| **Q4** (Largest gap)               | **41.5%** total (**12.3%/yr**) | **37.1%** total (**11.1%/yr**) |

---

## Green-Card Queue Impact: FY 2024 PERM Disclosure Data (India & China H-1B)

Unlike H-1B LCA files, DOL's **FY 2024 PERM Disclosure Data** (`PERM_Disclosure_Data_FY2024_Q4.xlsx` — the latest full fiscal year before DOL's FY 2025 FLAG migration removed citizenship, visa class, and wage level from the main PERM Q4 spreadsheet) explicitly includes `COUNTRY_OF_CITIZENSHIP`, `CLASS_OF_ADMISSION`, and `PW_SKILL_LEVEL`.

Evaluating **68,115** clean OEWS-leveled FY 2024 Certified/Certified-Expired PERM cases (**33,643** India & China H-1B beneficiaries) by compounding 2024 offered wages `+3%/yr` over 3 years against official 2026–27 OFLC tables (`+1` level shift):

![FY 2024 PERM Green-Card Queue Impact](charts/07_perm_backlog_2027_impact.png)

| Cohort (`perm_cases`, FY 2024)                  | Workers | Flat (0%) | **+3%/yr (`WAGE_TO`)** | +5%/yr (`WAGE_TO`) | **+3%/yr (`WAGE_FROM`)** |
| ------------------------------------------------- | ------: | --------: | -----------------------------: | -------------------: | -------------------------------: |
| **All Clean OEWS PERM (FY 2024)**           |  68,115 |    74.12% |               **64.16%** |               57.03% |                 **78.58%** |
| **India H-1B (EB-2/EB-3 Queue)**            |  28,493 |    72.59% |               **62.35%** |               54.85% |                 **81.55%** |
| **China H-1B (EB-2/EB-3 Queue)**            |   5,150 |    54.80% |               **44.93%** |               37.53% |                 **69.75%** |
| **India + China H-1B Combined**             |  33,643 |    69.87% |               **59.69%** |               52.20% |                 **79.74%** |
| └─ **Exact-Salary Only** (no `WAGE_TO`) |  18,142 |    87.12% |               **80.70%** |               74.57% |                 **80.70%** |
| └─ **Level IV Only** (43.4% of queue)     |  14,612 |    76.69% |               **65.90%** |               57.99% |                 **87.50%** |

*Caveat:* PERM `WAGE_OFFER_FROM` is legally the prospective wage offered upon green-card approval (often pegged to the prevailing wage floor at filing) rather than guaranteed current W-2 base pay, and `COUNTRY_OF_CITIZENSHIP` is a close proxy for USCIS country-of-birth chargeability.
*Visa Bulletin & DOL Transparency Note:*

- **Why India and China are both exposed (December 2026 Visa Bulletin):** India's Final Action Dates are **Nov 1, 2013 (EB-2)** and **Jan 22, 2014 (EB-3)** (~13-year wait — requiring 4+ consecutive H-1B renewals), while China's are **Oct 1, 2021 (EB-2)** and **Jan 22, 2022 (EB-3)** (~5-year wait — still requiring at least one H-1B renewal before becoming current).
- **DOL FY 2025+ PERM Data Blocker:** Starting in FY 2025 (with DOL's migration to the FLAG ETA-9089 system), DOL stopped publishing `COUNTRY_OF_CITIZENSHIP`, `CLASS_OF_ADMISSION`, and `PW_SKILL_LEVEL` in the public PERM Q4 disclosure spreadsheets. That prevents extending this exact nationality-and-level PERM analysis to FY 2025 or FY 2026 without speculative extrapolation, which we intentionally avoid.
- **Offered Wage Caveat:** PERM `WAGE_OFFER_FROM` is legally the prospective wage offered upon green-card approval (often pegged to the prevailing wage floor at filing) rather than guaranteed current W-2 base pay, and `COUNTRY_OF_CITIZENSHIP` is a close proxy for USCIS country-of-birth chargeability.

---

## Failure Rates by Employer & Occupation (FY 2026 Individual Cohort)

### Employers (`n >= 500` individual filings; 46 qualifying employers)

![H-1B Prevailing Wage Failure Rates by Employer](charts/04_employer_failure_rates.png)

- **Highest exposure:** Large IT staffing and consulting firms experience the highest failure rates — led by **Cognizant (98.8%, n=7,031)**, **GP Technologies (97.1%)**, **Randstad Digital (93.7%)**, **Infinite Computer Solutions (93.5%)**, **Compunnel (91.9%)**, and **LTIMindtree (89.6%)**.
- **Lowest exposure & `WAGE_TO` caveat:** Employers marked with `*` post salary ranges (`WAGE_FROM`–`WAGE_TO`) on `>=80%` of their LCAs (e.g., **Capital One 1.0%**, **Apple 2.2%**, **NVIDIA 5.6%**, **Intel 7.7%**, **Tata Consultancy Services 24.4%**). Because this model conservatively evaluates ranged LCAs at `WAGE_TO`, wide posted salary bands can lower observed failure rates compared to employers filing single exact salaries (such as **Meta 32.1%** or **ByteDance 27.5%**).

### Occupations (`n >= 1,000` individual filings; 48 qualifying occupations)

![H-1B Prevailing Wage Failure Rates by Occupation](charts/05_occupation_failure_rates.png)

- **Highest exposure:** **Computer Occupations, All Other (85.4%)**, **Architects (85.2%)**, **Computer Programmers (79.8%, n=12,243)**, **Molecular & Cellular Biologists (78.0%)**, and **Computer Systems Engineers/Architects (77.5%, n=13,876)** face the steepest shortfalls.
- **Lowest exposure:** **Financial Quantitative Analysts (23.1%)**, **Medical & Clinical Lab Technologists (32.6%)**, **Materials Engineers (35.6%)**, **Electronics Engineers (37.4%)**, and **Operations Research Analysts (38.9%)** have the lowest failure rates — though even the lowest-failing major occupations still see roughly a quarter to over a third of workers below the projected floor.

---

## Full-Cohort Raise Distribution & Robustness Stress Tests

Across the broader FY 2026 evaluated cohort (**492,941 cases / 959,188 worker positions**, before restricting to single-worker single-metro filings):

![Immediate Base-Salary Raise Distribution](charts/01_raise_needed_distribution.png)

![Failure Rate by Wage Level and Stress Tests](charts/02_pass_fail_stress_test.png)

---

## Methodology & Conservative Assumptions

This analysis is deliberately structured as a **conservative lower bound**:

1. **+1 Wage-Level Shift:** Maps `Level I → II`, `Level II → III`, `Level III → IV`, and `Level IV → Synthetic Level V` (`Level4 + (Level4 - Level3)`). This approximates roughly the 34th/50th/67th/84th percentiles — slightly *below* the final rule's 34th/52nd/70th/88th percentile floors.
2. **Conservative Salary Comparison (`WAGE_TO`):** When an LCA lists a salary range (`FROM`–`TO`), we assume the worker earns at the **top (`WAGE_TO`)** rather than the minimum (`WAGE_FROM`). When `TO` is blank (~72% of individual filings), we use exact `WAGE_FROM`.
3. **3-Year Wage Inflation & Merit Raise Assumption (2026 → 2029):** Applies **3%/yr** annual wage-floor inflation compounded 3 years (`× 1.092727`) to the 2027 floor, and evaluates 2029 pass/fail assuming every worker also receives a **3%/yr** annual merit raise (`+9.3%` over 3 years) — with a **5%/yr** (`+15.8%`) sensitivity check reported above.
4. **Key Caveats:**
   - **Base salary only (`20 CFR § 655.731`):** RSUs and discretionary bonuses count as \$0 toward LCA prevailing wage compliance.
   - **Private wage surveys excluded:** ~13.8% of FY 2026 H-1B worker positions (52,755 cases / 132,288 workers) use non-OEWS sources (private surveys like Radford/WTW or CBAs) and are excluded from the pass/fail denominator.
   - **EB-2/EB-3 proxy:** Public DOL LCA data does not include nationality or I-140 status; `CONTINUED_EMPLOYMENT` (pure extensions) serves as the public proxy for renewal exposure.

---

## Limitations, Sensitivity Checks & Counterarguments

To stress-test the **63.05%** headline finding against the strongest critiques, we ran the following sensitivity checks on the `360,301` clean individual cohort:

| Stress Test                                                         | Workers | Fail (`WAGE_TO`) | Fail (`WAGE_FROM`) |
| ------------------------------------------------------------------- | ------: | -----------------: | -------------------: |
| **All Clean Individuals**                                     | 360,301 |   **63.05%** |     **75.66%** |
| **Pure Extensions (`CONTINUED_EMPLOYMENT`)**                |  93,063 |   **59.92%** |     **73.19%** |
| **Exact-Salary Filings Only** (no range; 71.7% of cohort)     | 258,272 |   **70.34%** |     **70.34%** |
| **Ranged-Salary Filings Only** (has `WAGE_TO`)              | 102,029 |   **44.62%** |     **89.15%** |
| **Levels I–III Only** (zero synthetic Level V extrapolation) | 282,514 |   **67.03%** |     **77.65%** |
| **Q4 Only** (Jul–Sep 2026; exact same 2026–27 wage tables)  |  75,674 |   **61.23%** |     **74.34%** |

**Where this analysis is weakest (and what it cannot model):**

1. **Static wages & employer behavioral responses:** Employers will not sit still. Large employers can shift from OEWS to qualifying private wage surveys (`20 CFR § 656.40(g)` — already **45.3%** of San Jose/South Bay H-1B filings), convert RSUs/bonuses into guaranteed base salary, re-level roles, or relocate positions to lower-wage metros.
2. **Unobserved actual pay inside salary ranges:** For the 28.3% of individual LCAs that list a `WAGE_FROM`–`WAGE_TO` band, public data does not disclose where the worker sits inside the band. Evaluating at `WAGE_TO` produces a conservative lower bound (**63.05%** vs. **75.66%** at `WAGE_FROM`), and explains why wide-band filers (e.g., Apple: `2.2%` at `WAGE_TO` vs. `86.4%` at `WAGE_FROM`; NVIDIA: `5.6%` vs. `88.8%`; TCS: `24.4%` vs. `97.2%`) appear much lower in the `WAGE_TO` ranking than exact-salary filers.
3. **Synthetic Level V extrapolation:** For current Level IV workers (21.6% of the cohort), the `+1` step uses a linear extrapolation (`Level4 + (Level4 - Level3)`, ~84th percentile rather than the final rule's 88th percentile). Excluding Level IV entirely — relying strictly on official DOL Level II–IV tables — yields an even higher **67.03%** failure rate (**63.73%** for pure extensions).
4. **Cross-year wage-table drift (Q1–Q3):** FY 2026 Q1–Q3 LCAs were certified against 2025–26 wage tables and evaluated here against 2026–27 tables. Restricting strictly to **Q4** (July–September 2026, exact same wage-table year) still yields **61.23%** overall (**59.34%** for pure extensions).
5. **LCAs are certified petitions, not live headcount:** A single worker can have multiple LCAs in a fiscal year (amendments, job changes), and not every certified LCA results in an approved petition or active employee. Public DOL data also lacks nationality and I-140 status.
6. **Why 3%/yr raises do not reduce the 2027 failure rate:** When both the prevailing wage floor and base salary compound at 3%/yr, the two 3% factors cancel (`wage × 1.03³ < floor × 1.03³` ⇔ `wage < floor`). Standard 3% merit raises only keep pace with annual wage-floor inflation; they do not close the 2027 structural jump.

---

## Reproduce the SQLite Database Locally (One Command)

Raw DOL `.xlsx` files (~425 MB) and the generated SQLite database (~328 MB) are excluded from Git. You can recreate the exact database locally in ~3 minutes.

### Option A: One-Command Automatic Download + Build (Default: All Years)

Requires Python 3.10+. By default, `python run_pipeline.py` automatically downloads any missing official DOL files for **all three fiscal years (FY 2024–2026 LCA + FY 2024 PERM + OFLC 2026–27 wage tables)** into `data/`, sets up `.venv`, installs dependencies, builds the unified `data/lca_analysis.db`, regenerates all charts, and prints the summary reports:

```bash
# Default: downloads all missing files and runs FY 2024, FY 2025, FY 2026 (LCA + PERM) + all charts
python run_pipeline.py

# Run a single fiscal year only (auto-downloads missing files for that year)
python run_pipeline.py --year 2024   # FY 2024 LCA + FY 2024 PERM
python run_pipeline.py --year 2025   # FY 2025 LCA
python run_pipeline.py --year 2026   # FY 2026 LCA

# Skip downloading if files are already in data/
python run_pipeline.py --no-download
```

### Option B: Download the 6 Official DOL Files Yourself, Then Run

Download the following official public files directly into the `data/` folder:

**1. FY 2026 LCA Disclosure & Worksites Files** ([DOL OFLC Performance Data](https://www.dol.gov/agencies/eta/foreign-labor/performance)):

```bash
mkdir -p data
curl -L -o data/LCA_Disclosure_Data_FY2026_Q1.xlsx "https://www.dol.gov/media/LCA_Disclosure_Data_FY2026_Q1.xlsx"
curl -L -o data/LCA_Disclosure_Data_FY2026_Q2.xlsx "https://www.dol.gov/media/LCA_Disclosure_Data_FY2026_Q2.xlsx"
curl -L -o data/LCA_Disclosure_Data_FY2026_Q3.xlsx "https://www.dol.gov/media/LCA_Disclosure_Data_FY2026_Q3.xlsx"
curl -L -o data/LCA_Disclosure_Data_FY2026_Q4.xlsx "https://www.dol.gov/media/LCA_Disclosure_Data_FY2026_Q4.xlsx"
curl -L -o data/LCA_Worksites_FY2026_Q4.xlsx        "https://www.dol.gov/media/LCA_Worksites_FY2026_Q4.xlsx"
```

**2. OFLC 2026–2027 Prevailing Wage Tables** ([FLAG Wage Data Downloads](https://flag.dol.gov/wage-data/wage-data-downloads)):

```bash
curl -L -o data/OFLC_Wages_2026-27.zip "https://flag.dol.gov/sites/default/files/wages/OFLC_Wages_2026-27.zip"
```

**3. Build the SQLite database & run the analysis:**

```bash
python run_pipeline.py
```

---

## Verify Results Yourself (SQL & Python)

Once `data/lca_analysis.db` is built:

- **Run SQL directly:** Open `data/lca_analysis.db` in `sqlite3`, DB Browser for SQLite, or DBeaver and run any of the ready-to-use queries in **[SQL_QUERIES.md](SQL_QUERIES.md)**.
- **Run additional Python reports:**
  - `python analysis/analyze_2029_quartiles.py` — FY 2026 → 2029 4-quartile breakdown & chart (`03`)
  - `python analysis/employer_occupation_analysis.py` — Highest & lowest failure-rate employers and occupations (`04`, `05`)
- **Run additional Python reports (all support `--year 2024|2025|2026`):**
  - `python analysis/analyze_quartiles.py --year 2026` — 4-quartile shortfall breakdown & chart (`2024`, `2025`, or `2026`)
  - `python analysis/employer_occupation_analysis.py --year 2026` — Highest & lowest failure-rate employers and occupations (`2024`, `2025`, `2026`, or `all`)
  - `python analysis/analyze_multi_year.py` — Multi-year renewal wave comparison across FY 2024, FY 2025, and FY 2026 (`06`)
  - `python analysis/analyze_perm_backlog.py` — FY 2024 PERM green-card queue impact for India & China H-1B (`07`)
  - `python analysis/generate_charts.py` — Full-cohort raise distribution & stress-test charts (`01`, `02`)
  - `python analysis/metro_analysis.py` — Metro-area failure rates (NYC, Bay Area, DFW, Austin, DC, Philadelphia)
  - `python analysis/metro_analysis.py --year 2026` — Metro-area failure rates (NYC, Bay Area, DFW, Austin, DC, Philadelphia)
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
├── README.md                  # Overview, download links, and reproduction instructions
├── run_pipeline.py            # Single-command runner (--year 2024|2025|2026|all, --download)
├── SQL_QUERIES.md             # Copy-pasteable SQL queries to verify every claim
├── requirements.txt           # Minimal Python dependencies (python-calamine, matplotlib)
├── charts/                    # Publication-ready PNG charts (01–07)
├── pipeline/                  # Unified SQLite database build scripts
│   ├── init_db.py             # 7-table unified schema (auto-upgrades legacy DBs)
│   ├── ingest_lca.py          # Unified LCA + worksites ingestion (--year 2024|2025|2026)
│   ├── evaluate_wages.py      # Worksite & case-level +1 floor evaluation (--year ...)
│   ├── build_individuals.py   # Clean individual renewal cohorts (--year ...)
│   └── ingest_perm.py         # PERM disclosure ingestion & evaluation (--year 2024)
├── analysis/                  # Reporting and charting scripts
│   ├── analyze_2029_quartiles.py
│   ├── analyze_quartiles.py   # Generalized 4-quartile analysis (--year 2024|2025|2026)
│   ├── analyze_multi_year.py
│   ├── analyze_perm_backlog.py
│   ├── employer_occupation_analysis.py
│   ├── baseline_report.py
│   ├── metro_analysis.py
│   └── generate_charts.py
└── tools/                     # Misc data inspection and validation scripts
```
