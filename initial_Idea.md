# LCA & Prevailing Wage Impact Analysis — Project Brief

## 1. Objective & Core Question
Build a reproducible data pipeline in Python/pandas to measure how many certified H-1B Labor Condition Applications (LCAs) and EB-2/H-1B renewals will fail the new U.S. Department of Labor (DOL) prevailing wage floors taking effect **February 9, 2027**, when evaluated against each filing's occupation (`SOC_CODE`), worksite location (`Area` / county / MSA), wage level (`PW_WAGE_LEVEL`), and annualized base pay (`WAGE_RATE_OF_PAY_FROM`).

Secondary analytical goals:
- Identify **high-risk vs. lower-risk SOC occupation codes** and **employer cohorts** (IT consulting/outsourcing, banking/financial services, Big Tech/AI, and non-profit/healthcare).
- Model downstream effects on **2027 MS CS/AI graduates** (OPT-to-H-1B conversion and wage-weighted lottery tiers) and **EB-2 backlog holders** facing recurring 3-year H-1B renewals.

---

## 2. Regulatory & Compensation Rules to Encode
1. **DOL Final Rule (`91 FR 82032`, RIN `1205-AC30`, Docket `ETA-2026-0001`):**
   - Published December 11, 2026; **effective February 9, 2027**; amends `20 CFR § 655.731` (LCAs) and `20 CFR § 656.40` (PERM prevailing wage determinations).
   - Applies prospectively to LCAs filed on or after February 9, 2027 (where OEWS applies or no prior PWD governs) and PWD requests submitted on or after that date. Existing certified LCAs remain valid until expiration/extension/amendment/employer change.
   - Shifts OEWS percentile targets from roughly the **17th / 34th / 50th / 67th** percentiles up to:
     - **Level I:** **34th percentile**
     - **Level II:** **52nd percentile**
     - **Level III:** **70th percentile**
     - **Level IV:** **88th percentile**
   - Wage-level determination criteria (job zone, education, experience, special skills, supervision) remain unchanged.
2. **Base-Salary-Only Rule (`20 CFR § 655.731`):**
   - Only guaranteed, non-contingent W-2 base wages count toward prevailing wage compliance.
   - Equity (RSUs, stock options) and discretionary bonuses count as **$0** in wage-floor comparisons.
3. **Floor Comparison Rule:**
   - When an LCA specifies a wage range (`WAGE_RATE_OF_PAY_FROM` to `WAGE_RATE_OF_PAY_TO`), evaluate compliance against `WAGE_RATE_OF_PAY_FROM` (the minimum offered pay).

---

## 3. Data Sources & Join Keys
1. **DOL OFLC LCA Disclosure Files (`dol.gov/agencies/eta/foreign-labor/performance`):**
   - Quarterly `.xlsx` / `.csv` files (e.g., FY 2025 / FY 2026 Q1–Q4).
   - Filter to `VISA_CLASS == "H-1B"` and `CASE_STATUS == "Certified"`.
   - Key fields: `CASE_NUMBER`, `EMPLOYER_NAME`, `SOC_CODE`, `SOC_TITLE`, `PW_WAGE_LEVEL`, `PW_UNIT_OF_PAY`, `PREVAILING_WAGE`, `WAGE_RATE_OF_PAY_FROM`, `WAGE_RATE_OF_PAY_TO`, `WAGE_UNIT_OF_PAY`, `WORKSITE_COUNTY`, `WORKSITE_STATE`, `WORKSITE_POSTAL_CODE`, and `NEW_EMPLOYMENT` / `CONTINUED_EMPLOYMENT` / `CHANGE_PREVIOUS_EMPLOYMENT` / `AMENDED_PETITION` flags.
2. **DOL OFLC Wage Files (`flag.dol.gov/wage-data/wage-data-downloads` -> `OFLC_Wages_2026-27.zip`, wage year `7/2026 - 6/2027`):**
   - `Geography.csv`: Maps counties/towns and states to OFLC `Area` codes (530 areas; note `GeoLvl` indicates local vs. imputed geographies).
   - `ALC_Export.csv`: ~449,440 rows keyed by `(Area, SocCode)` with `Level1`, `Level2`, `Level3`, `Level4`, and `Average`.
   - `oes_soc_occs.csv`: 2018 SOC occupation reference table.
3. **BLS OEWS Metro/Area Files (`bls.gov/oes/tables.htm` -> `oesm25ma.zip`):**
   - Provides annual percentile columns (`A_PCT10`, `A_PCT25`, `A_PCT50`, `A_PCT75`, `A_PCT90`) by metro area and `OCC_CODE` to interpolate the 88th percentile (`New_Level_4`), with ratio fallbacks where top-coding (`#`) occurs.

---

## 4. Mathematical & Pipeline Approach

### Step A: Normalize Wages & Geographies
- Annualize `WAGE_RATE_OF_PAY_FROM` using standard multipliers: `Year: 1`, `Month: 12`, `Bi-Weekly: 26`, `Week: 52`, `Hour: 2080`.
- Clean county names and states (`WORKSITE_COUNTY`, `WORKSITE_STATE`) and join to `Geography.csv` to obtain OFLC `Area`, then join to `ALC_Export.csv` on `(Area, SocCode)`. (Handle multi-worksite / secondary worksite rows explicitly so filings aren't double-counted or dropped silently.)

### Step B: Derive February 9, 2027 Wage Levels
- **New Level I (34th pct):** Equals prior **Level II** (`Level2` in `ALC_Export.csv`, which sat at ~34th percentile).
- **New Level IV (88th pct):** Interpolate between BLS OEWS 75th and 90th percentiles:
  $$\text{New\_L4} = \text{A\_PCT75} + \frac{88 - 75}{90 - 75} \times (\text{A\_PCT90} - \text{A\_PCT75})$$
  Use a documented fallback ratio where `A_PCT90` is top-coded/suppressed (`#`).
- **New Level II (52nd pct) & New Level III (70th pct):** Divide the interval between `New_L1` and `New_L4` into three equal steps:
  $$\text{Step} = \frac{\text{New\_L4} - \text{New\_L1}}{3}, \quad \text{New\_L2} = \text{New\_L1} + \text{Step}, \quad \text{New\_L3} = \text{New\_L1} + 2 \times \text{Step}$$

### Step C: Evaluate Failure Rates & Cohort Risk
- Flag `FAILS_2027 = ANNUAL_WAGE_FROM < REQUIRED_NEW_FLOOR` for each row's `PW_WAGE_LEVEL`.
- Aggregate shortfall (`REQUIRED_NEW_FLOOR - ANNUAL_WAGE_FROM`) and failure rates across:
  1. **SOC codes** (e.g., `15-1252` Software Developers, `15-1211` Computer Systems Analysts, `15-2051` Data Scientists, `13-2051` Financial Analysts vs. `11-3021` CIS Managers or ACWIA higher-ed/research roles).
  2. **Key metros** (Bay Area / South Bay, Manhattan / NYC metro, Austin, Philadelphia, Columbus, Charlotte).
  3. **Employer segments** (IT consulting/outsourcing, large banks, Big Tech/AI, and extensions vs. new employments).
- Optionally project **2028–2029 drift** by applying an annual OEWS wage growth assumption (e.g., ~3%/yr) to stress-test multi-year H-1B renewal cycles.

---

## 5. Suggested Workspace Structure in Antigravity IDE
- `data/raw/` — DOL LCA disclosure `.xlsx`/`.csv`, `OFLC_Wages_2026-27.zip` extracts, BLS OEWS metro workbook.
- `data/processed/` — Cleaned join tables, computed 2027 wage schedules, summary CSV/Parquet outputs.
- `src/load_and_normalize.py` — LCA filtering, wage annualization, county-to-MSA/Area mapping.
- `src/compute_2027_floors.py` — Percentile interpolation and Level I–IV step calculation.
- `src/analyze_failures.py` — Failure rate & shortfall aggregations by SOC code, employer cohort, and metro.
- `tests/` — Unit tests for annualization, county join edge cases, BLS `#` top-code fallback, and boundary comparisons.