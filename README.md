# H-1B LCA Prevailing Wage Impact Analysis (2027–2029)

A reproducible SQLite data pipeline and validation repository measuring how many **FY 2026 Certified H-1B Labor Condition Applications (LCAs)** would fail under the U.S. Department of Labor's **February 9, 2027** prevailing wage overhaul (`91 FR 82032`, RIN `1205-AC30`) — and how much base-salary growth workers need over the next 3 years to clear their **2029 H-1B renewal**.

![2029 H-1B Wage Gap by Shortfall Quartile](charts/03_2029_quartiles_3pct_merit.png)

---

## Headline Findings (FY 2026 Clean Individual H-1B Cohort)

From **492,941** Certified FY 2026 H-1B LCAs, we isolate **360,301** clean individual workers (**1 employee**, **full-time**, **OEWS-leveled**, **single metro Area** including same-metro hybrid home+office filings, excluding ACWIA higher-ed/teaching-hospital mismatches and obvious hourly-unit typos):

- **Even assuming every worker receives a flat 3%/yr merit raise (2026 → 2029):**
  - **63.05%** of all individual H-1B workers (**227,183 / 360,301**) still **fail** the projected 2029 prevailing wage floor.
  - **59.92%** of pure H-1B extensions (`CONTINUED_EMPLOYMENT`, **55,764 / 93,063**) still **fail**.
  - Even with **5%/yr raises every single year for 3 years (+15.8%)**, **52.41%** of all individuals (**47.13%** of pure extensions) still fail.
- **How big a 3-year raise is needed?** Dividing the failing workers into 4 equal quartiles (25% each, smallest gap → largest gap):

| Shortfall Quartile (25% of failing each) | All Failing Individuals (`n = 227,183`) | Failing Pure Extensions (`n = 55,764`) |
|---|---:|---:|
| **Q1** (Smallest gap) | **14.1%** total (**4.5%/yr**) | **13.2%** total (**4.2%/yr**) |
| **Q2** (Moderate gap) | **23.1%** total (**7.2%/yr**) | **20.4%** total (**6.4%/yr**) |
| **Q3** (Large gap) | **31.2%** total (**9.5%/yr**) | **27.7%** total (**8.5%/yr**) |
| **Q4** (Largest gap) | **41.5%** total (**12.3%/yr**) | **37.1%** total (**11.1%/yr**) |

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
   - **Private wage surveys excluded:** ~13.6% of FY 2026 H-1B workers use non-OEWS sources (private surveys like Radford/WTW or CBAs) and are excluded from the pass/fail denominator.
   - **EB-2/EB-3 proxy:** Public DOL LCA data does not include nationality or I-140 status; `CONTINUED_EMPLOYMENT` (pure extensions) serves as the public proxy for renewal exposure.

---

## Reproduce the SQLite Database Locally (One Command)

Raw DOL `.xlsx` files (~425 MB) and the generated SQLite database (~328 MB) are excluded from Git. You can recreate the exact database locally in ~3 minutes.

### Option A: One-Command Automatic Download + Build
Requires Python 3.10+. This downloads the 6 official DOL files into `data/`, sets up `.venv`, installs dependencies, builds `data/lca_analysis.db`, regenerates all 5 charts in `charts/`, and prints the summary reports:

```bash
python run_pipeline.py --download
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
  - `python analysis/analyze_2029_quartiles.py` — 2029 4-quartile breakdown & chart (`03`)
  - `python analysis/employer_occupation_analysis.py` — Highest & lowest failure-rate employers and occupations (`04`, `05`)
  - `python analysis/generate_charts.py` — Full-cohort raise distribution & stress-test charts (`01`, `02`)
  - `python analysis/metro_analysis.py` — Metro-area failure rates (NYC, Bay Area, DFW, Austin, DC, Philadelphia)
  - `python analysis/baseline_report.py` — Full FY 2026 all-worker baseline & multi-worksite audit

---

## Repository Structure

```text
├── README.md                  # Overview, download links, and reproduction instructions
├── run_pipeline.py            # Single-command setup, ingestion, evaluation, and charting runner
├── SQL_QUERIES.md             # Copy-pasteable SQL queries to verify every claim
├── requirements.txt           # Minimal Python dependencies (python-calamine, matplotlib)
├── charts/                    # Publication-ready PNG charts (01–05)
├── pipeline/                  # Core SQLite database build scripts
│   ├── init_db.py
│   ├── ingest_data.py
│   ├── evaluate_wages.py
│   └── build_individuals_2029.py
├── analysis/                  # Reporting and charting scripts
│   ├── analyze_2029_quartiles.py
│   ├── employer_occupation_analysis.py
│   ├── baseline_report.py
│   ├── metro_analysis.py
│   └── generate_charts.py
└── tools/                     # Misc data inspection and validation scripts
```
