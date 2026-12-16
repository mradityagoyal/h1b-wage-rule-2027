# H-1B Extension Renewal Analysis (2027–2029 Projection) — Plan & Thought Process

## 1. Objective & Rationale
Build a cleaner, higher-precision analysis focused **exclusively on individual H-1B extensions** by creating a dedicated table (`lca_extensions_2029`) inside `data/lca_analysis.db`.

### Why This Narrower Cohort Is Stronger
In our initial broad FY 2026 analysis, multi-worker blanket LCAs, multi-worksite filings, and wide salary ranges introduced unavoidable caveats. By isolating **single-employee, single-location, OEWS-based H-1B extensions**, we get a cohort where:
- **1 LCA = 1 real individual worker** renewing an existing H-1B with the same employer (either their first 3-year extension or a post-I-140 EB-2/EB-3 renewal).
- **1 worksite = 1 exact OFLC Area** (zero multi-worksite "any-location-fails" ambiguity).
- **75.0% of these filings (`45,132` of `60,195`) list ONLY `WAGE_RATE_OF_PAY_FROM`** (no range), representing the worker's exact guaranteed base salary at the time of extension.
- Because an H-1B extension is granted for **3 years**, an individual whose extension was certified in **FY 2026** will come up for their **next H-1B renewal in FY 2029** — after both the **Feb 9, 2027 prevailing wage overhaul** and **3 years of annual wage inflation** have taken effect.

---

## 2. Cohort Definition & Funnel (FY 2026 Base)
Starting from `lca_cases` (492,941 Certified H-1B cases in FY 2026):
1. **Exclude non-OEWS filings:** `is_oews = 1` (Levels `I`–`IV` only).
2. **Exclude multi-employee LCAs:** `total_worker_positions = 1`.
3. **Exclude multi-location LCAs:** `total_worksite_locations = 1`.
4. **Keep H-1B extensions only:** `continued_employment = 1` (pure extensions where all other filing-type flags = 0 represent **59,981** of the **60,195** cases = 99.6%).
5. **Optional hygiene filter (to confirm):** `full_time_position = 'Y'` to eliminate part-time annual-salary edge cases.

### Quick Cohort Check (from `data/lca_analysis.db`)
- Total single-worker, single-location, OEWS extensions in FY 2026: **60,195 cases**
  - **FROM-only (exact base salary, `TO` blank):** **45,132 cases (75.0%)**
  - **Range (`TO` populated):** **15,063 cases (25.0%)**

---

## 3. Projection Math (2027 Structural Shock → 2029 Renewal Floor)

For each extension in `lca_extensions_2029`:
1. **2026 Actual Base Salary (`base_wage_2026`):** Annualized `WAGE_RATE_OF_PAY_FROM` (or `COALESCE(TO, FROM)` depending on Open Question #1).
2. **2027 New Prevailing Wage Floor (`floor_2027`):**
   - Under the **+1 level shift** (using 2026–27 `oflc_wages`):
     - `Level I → Level II`, `Level II → Level III`, `Level III → Level IV`, `Level IV → Synthetic Level V`.
   - *(Alternatively, exact 34th/52nd/70th/88th percentiles if we bring in BLS OEWS data — Open Question #2.)*
3. **2029 Projected Prevailing Wage Floor (`floor_2029`):**
   - Apply **3% annual inflation compounded over 3 years** (2026→2027→2028→2029):
     $$\text{floor}_{2029} = \text{floor}_{2027} \times (1.03)^3 = \text{floor}_{2027} \times 1.092727$$
   - *(Confirm whether 3 years = `(1.03)^3` or 2 years from 2027→2029 = `(1.03)^2` — Open Question #3.)*
4. **Required 3-Year Salary Increase Metrics (2026 → 2029):**
   - **Total 3-year raise needed (%)** to clear `floor_2029` if salary stays flat:
     $$\text{total\_raise\_pct\_2029} = \frac{\text{floor}_{2029} - \text{base\_wage}_{2026}}{\text{base\_wage}_{2026}} \times 100$$
   - **Equivalent annual raise rate (CAGR %/yr)** needed each year for 3 years to reach `floor_2029`:
     $$\text{annual\_cagr\_needed} = \left(\left(\frac{\text{floor}_{2029}}{\text{base\_wage}_{2026}}\right)^{1/3} - 1\right) \times 100$$
   - **Pass/Fail under "Normal Merit Raises" scenario:** What if the worker receives a standard **3%/yr** (or **4%/yr**) merit raise for 3 years—how many *still* fail in 2029?

---

## 4. Proposed New SQLite Table (`lca_extensions_2029`)
Stored alongside existing tables in `data/lca_analysis.db` (non-destructive; all Phase 1 tables remain intact):
- `case_number` (PK)
- `quarter`, `decision_date`, `employer_name`, `soc_code`, `soc_title`, `full_time_position`
- `worksite_city`, `worksite_county`, `worksite_state`, `area_code`, `area_name`
- `pw_wage_level` (`I`–`IV`)
- `wage_from_annual`, `wage_to_annual`, `has_wage_to`, `eval_base_wage_2026`
- `current_pw_annual`
- `floor_2027_annual`, `floor_2029_annual`
- `fails_2027`, `fails_2029_flat`, `fails_2029_with_3pct_merit`
- `dollar_gap_2027`, `dollar_gap_2029_flat`
- `total_raise_pct_2029`, `annual_cagr_pct_2029`

---

## 5. Locked-In Decisions
1. **Cohort Scope:** Keep **all individual (1-worker), full-time (`Y`), OEWS-leveled, single-metro-Area** FY 2026 Certified H-1B LCAs — including extensions, new hires, job switches, and amendments (since all will face renewal in ~3 years), tagged by `filing_type` so pure extensions can be isolated cleanly. Same-metro hybrid (home + office) LCAs are **included**; multi-metro LCAs are **excluded**.
2. **Salary Ranges (`TO` populated):** Assume the worker earns at the top of the range (`COALESCE(WAGE_TO, WAGE_FROM)`) to keep estimates conservative, while storing `has_wage_to` for transparency.
3. **2027 Wage Floor Rule:** Stick with the **+1 level shift** (`L1→L2`, `L2→L3`, `L3→L4`, `L4→Syn. L5`).
4. **2029 Inflation Projection:** Compound **3% annual inflation over 3 years** (`(1.03)^3 = 1.092727`).
5. **Merit-Raise Scenarios:** Evaluate 2029 pass/fail under **0% (flat)**, **3%/yr merit raises**, and **5%/yr merit raises**, plus total 3-year raise % needed and equivalent annual raise CAGR (%/yr).
6. **Table Name:** `lca_individuals_2029` in `data/lca_analysis.db`.

---

## 6. Step-by-Step Execution Plan
- [x] **Step 1:** Lock in answers to Section 5 and update this plan.
- [x] **Step 2:** Create and populate `lca_individuals_2029` in `data/lca_analysis.db` via `src/build_individuals_2029.py`, logging the exact filtering funnel and match coverage.
- [x] **Step 3:** Run validation & stress tests on `lca_individuals_2029` (including Q4-only vs. full FY 2026, wage-level breakdown, and outlier/sanity checks).
- [x] **Step 4:** Compute 2027 & 2029 pass/fail rates, 4-quartile 3-year raise % breakdown (assuming 3%/yr merit raises), and required annual raise CAGR (%/yr).
- [x] **Step 5:** Generate simplified 2029 quartile chart + self-service SQL queries for `lca_individuals_2029` and commit to Git.

