# Product Requirements Document (PRD): H-1B LCA Prevailing Wage Impact Analysis

## 1. Overview & Objective
Build a clean, queryable local database from public U.S. Department of Labor (DOL) LCA disclosure data and OFLC prevailing wage tables to measure **how many previously certified H-1B workers would fail LCA certification** under the updated prevailing wage level rules if offered the same wage.

The immediate goal (Phase 1) is to produce a reliable **baseline pass/fail percentage** (measured by total worker positions) along with transparent audit metrics on exclusions and edge cases. Once the dataset is validated, it will serve as the foundation for deeper analytical queries—such as estimating the impact on H-1B extensions for workers in the EB-2 green card backlog with approved I-140s—and may later be expanded to multi-year data, hosted in the cloud, or published as a public GitHub dataset.

---

## 2. Scope

### In Scope (Phase 1 — MVP)
- **Time Window:** FY 2026 DOL LCA disclosure data.
- **Visa Class & Status:** `H-1B` filings with `CASE_STATUS = 'Certified'`.
- **Wage Floor Rule:** Simplified **+1 wage-level shift** using the DOL OFLC wage table (`Level I → Level II`, `Level II → Level III`, `Level III → Level IV`; see Section 3.1 for Level IV handling).
- **Local Queryable Database:** A persistent local **SQLite** database (file-based rather than purely in-memory so data persists across sessions, while remaining easy to migrate to PostgreSQL later).
- **Baseline Output:** Core SQL queries reporting overall pass/fail counts and percentages (by total workers and by LCA cases), plus audit breakdowns for non-OEWS exclusions and multi-worksite effects.

### Out of Scope for Phase 1 (Planned for Later Phases)
- Expanding to the last 3 fiscal years (FY 2024–FY 2026).
- Exact 34th/52nd/70th/88th percentile interpolation from BLS OEWS tables.
- Advanced reports/dashboards by SOC code, metro area, employer cohort, or 2028–2029 wage drift.
- Cloud database hosting (e.g., managed Postgres) and public GitHub dataset publishing.

---

## 3. Core Definitions & Business Rules

### 3.1 Wage Floor Rule (+1 Level Shift)
Each OEWS-based LCA filing has an assigned `PW_WAGE_LEVEL` (`Level I`, `Level II`, `Level III`, or `Level IV`). Under the simplified +1 shift model:
- **Level I** → evaluated against current **Level II** wage for `(Area, SocCode)`
- **Level II** → evaluated against current **Level III** wage for `(Area, SocCode)`
- **Level III** → evaluated against current **Level IV** wage for `(Area, SocCode)`
- **Level IV** → evaluated against a **synthetic Level V** extrapolated using the existing OEWS linear step size: `Level4 + (Level4 - Level3)` (we will also retain the raw `PW_WAGE_LEVEL` so Level IV impact can be isolated in queries).

### 3.2 Unit of Counting
- **Primary metric:** Total worker positions (`TOTAL_WORKER_POSITIONS`), since a single LCA can cover multiple H-1B workers.
- **Secondary metric:** Unique LCA cases (`CASE_NUMBER`), kept alongside worker counts for transparency.

### 3.3 Non-OEWS Filings
- LCAs that do not use standard OEWS wage levels (e.g., private wage surveys, CBAs, ACWIA schedules, or missing `PW_WAGE_LEVEL`) are **excluded** from the pass/fail denominator in Phase 1.
- **Audit requirement:** Track and report the exact count and percentage of certified H-1B cases and workers that are non-OEWS so the scope of exclusion is transparent.

### 3.4 Offered Wage Comparison (Salary Ranges)
- All wages are normalized to **annualized USD** (`Year: ×1`, `Month: ×12`, `Bi-Weekly: ×26`, `Week: ×52`, `Hour: ×2080`).
- **Evaluation target:** Compare the new required floor against **`WAGE_RATE_OF_PAY_TO`** (conservative bound: if even the top of the offered pay range falls short, the LCA definitely fails).
- **Blank `TO` fallback:** When an LCA offers a single fixed wage and leaves `WAGE_RATE_OF_PAY_TO` blank, fall back to `WAGE_RATE_OF_PAY_FROM`. Store both `FROM` and `TO` (plus a flag for whether `TO` was populated) in the database so alternative comparisons (`FROM` vs. `TO`) can be queried later without reprocessing.

### 3.5 Multi-Worksite LCAs
- An LCA may list multiple worksite locations (each potentially in a different OFLC `Area` with a different prevailing wage).
- **Rule:** Mark an LCA as **failing if ANY listed worksite fails** the +1 wage floor.
- **Audit requirement:** Explicitly track:
  - Total multi-worksite cases and workers.
  - How many fail at the **primary worksite** vs. fail **only because of a secondary worksite** (to quantify how the "any-location-fails" rule affects the headline rate).

### 3.6 Data Boundaries (Important for Downstream Claims)
- Public DOL LCA data **does not** contain worker nationality, green card category (EB-2/EB-3), or I-140 approval status.
- It **does** contain filing-type indicators (`NEW_EMPLOYMENT`, `CONTINUED_EMPLOYMENT`, `CHANGE_PREVIOUS_EMPLOYMENT`, `AMENDED_PETITION`, etc.). Preserving these fields in the database will allow Phase 2 analysis to isolate **extensions/continuations** and combine them with external USCIS/backlog statistics when making broader claims about EB-2/I-140 holders.

---

## 4. Target Database Architecture (Conceptual)
Start with a **local file-based SQLite database** (`data/lca_analysis.db`) designed with clean relational tables so it can be queried directly with SQL and later migrated to PostgreSQL with minimal changes:

1. **`lca_cases`** — One row per certified H-1B LCA (`CASE_NUMBER`), storing employer, SOC code/title, wage level, OEWS flag, `FROM`/`TO` annualized wages, worker count, and employment-type flags (new, continuation/extension, amendment, etc.).
2. **`lca_worksites`** — One row per worksite per LCA (primary + secondary worksites), storing county, state, postal code, mapped OFLC `Area` code, and per-worksite pass/fail evaluation.
3. **`oflc_geographies`** — Lookup mapping `(county, state)` to OFLC `Area` code (from `Geography.csv`).
4. **`oflc_wages`** — Prevailing wage schedule keyed by `(Area, SocCode)` with Levels I–IV (from `ALC_Export.csv`).
5. **`lca_evaluation`** (or SQL view/table) — Case-level rollups combining `lca_cases` and `lca_worksites` with:
   - `is_oews` (included vs. excluded)
   - `fails_primary_worksite`
   - `fails_any_worksite`
   - `fails_secondary_only`
   - `wage_gap_max` (largest dollar shortfall across worksites)

---

## 5. Phase 1 Success Metrics (Baseline Outputs)
Phase 1 is complete when we can run repeatable SQL queries against the local database to answer:
1. **Dataset Funnel:** Total FY 2026 rows → Certified H-1B cases & workers → OEWS vs. Non-OEWS (% excluded) → Successfully matched to OFLC wage table (% unmatched, if any).
2. **Headline Failure Rate:** Count and % of OEWS-covered certified H-1B **workers** (and **cases**) that fail under the +1 level shift (evaluated on `TO`, fallback `FROM`).
3. **Multi-Worksite Audit:** % of workers on multi-worksite LCAs, and how much the failure rate changes under "any worksite fails" vs. "primary worksite only."
4. **Initial Breakdowns:** Failure rate split by current `PW_WAGE_LEVEL` (`I`–`IV`) and by filing type (e.g., `CONTINUED_EMPLOYMENT` / extensions vs. `NEW_EMPLOYMENT`).

---

## 6. Step-by-Step Execution Plan

We will execute the project sequentially, validating each step before moving to the next:

- [x] **Step 1: Acquire & Inspect Raw FY 2026 Data**
  - Identify and download the FY 2026 DOL LCA disclosure files and the matching OFLC Wage Data zip (`Geography.csv`, `ALC_Export.csv`).
  - Inspect exact file formats, column names, row counts, how multi-worksite data is structured (separate columns vs. separate worksite addendum file), and how non-OEWS filings are encoded.
- [x] **Step 2: Finalize Edge-Case & Mapping Rules**
  - Confirm the exact rule for **Level IV** filings under the +1 shift.
  - Verify `WAGE_RATE_OF_PAY_TO` blank rates, wage unit values, and SOC code formatting (`XX-XXXX` vs. `XX-XXXX.XX`).
  - Check county/state name normalization needed to reliably join LCA worksites to `Geography.csv`.
- [x] **Step 3: Design & Initialize Local SQLite Database**
  - Create the SQLite schema (`lca_cases`, `lca_worksites`, `oflc_geographies`, `oflc_wages`, `lca_evaluation`) and basic indexes for fast querying.
- [x] **Step 4: Build Data Ingestion & Normalization Pipeline**
  - Load OFLC geography and wage tables into SQLite.
  - Load and filter FY 2026 Certified H-1B LCAs, annualize wages, map worksites to OFLC `Area` codes, and report join/match coverage (flagging any unmatched counties or SOC codes).
- [x] **Step 5: Run +1 Shift Evaluation & Multi-Worksite Rollup**
  - Evaluate pass/fail at the worksite level using the +1 shift and `TO` (fallback `FROM`) wage.
  - Roll up worksite results to the case level with multi-worksite audit flags (`fails_primary_worksite`, `fails_any_worksite`, `fails_secondary_only`).
- [x] **Step 6: Validate Results & Generate Baseline Pass/Fail Report**
  - Spot-check sample passing, failing, multi-worksite, and edge-case filings against raw DOL records.
  - Run the Phase 1 SQL queries to produce the baseline pass/fail percentages, non-OEWS exclusion %, and multi-worksite impact summary.
- [ ] **Step 7 (Phase 2 — Future): Expand Dataset & Advanced Analysis**
  - Ingest FY 2024 and FY 2025 data for a 3-year view.
  - Build targeted queries for extensions, SOC codes, metros, and employer cohorts.
  - Optionally migrate to PostgreSQL / cloud hosting and prepare a clean public GitHub dataset.

