# Self-Service SQL Queries (`data/lca_analysis.db`)

Run any of these queries against `data/lca_analysis.db` using `sqlite3`, DB Browser for SQLite, DBeaver, or Python's `sqlite3` module.

```powershell
# Example using Python one-liner from the repo root:
.venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('data/lca_analysis.db'); print(c.execute('SELECT COUNT(*) FROM lca_cases').fetchall())"
```

---

## 1. Dataset Funnel (Evaluated vs. Excluded Non-OEWS vs. Unmatched)

```sql
SELECT
    eval_status,
    COUNT(*) AS cases,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM lca_evaluation), 2) AS pct_cases,
    SUM(total_worker_positions) AS workers,
    ROUND(SUM(total_worker_positions) * 100.0 / (SELECT SUM(total_worker_positions) FROM lca_evaluation), 2) AS pct_workers
FROM lca_evaluation
GROUP BY eval_status
ORDER BY workers DESC;
```

---

## 2. Headline Pass / Fail Rate (Workers & Cases)

Evaluated on the +1 wage-level shift using `COALESCE(WAGE_RATE_OF_PAY_TO, WAGE_RATE_OF_PAY_FROM)` and marking an LCA as failing if any listed worksite fails.

```sql
SELECT
    COUNT(*) AS eval_cases,
    SUM(total_worker_positions) AS eval_workers,
    SUM(CASE WHEN fails_any_worksite = 1 THEN 1 ELSE 0 END) AS fail_cases,
    ROUND(SUM(CASE WHEN fails_any_worksite = 1 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS fail_cases_pct,
    SUM(CASE WHEN fails_any_worksite = 1 THEN total_worker_positions ELSE 0 END) AS fail_workers,
    ROUND(SUM(CASE WHEN fails_any_worksite = 1 THEN total_worker_positions ELSE 0 END) * 100.0 / SUM(total_worker_positions), 2) AS fail_workers_pct
FROM lca_evaluation
WHERE eval_status = 'evaluated';
```

---

## 3. Multi-Worksite Audit (Primary-Only vs. Any-Worksite-Fails)

Measures how much the "any single worksite fails" rule adds compared to evaluating only the primary worksite.

```sql
SELECT
    SUM(CASE WHEN fails_primary_worksite = 1 THEN total_worker_positions ELSE 0 END) AS fail_primary_workers,
    ROUND(SUM(CASE WHEN fails_primary_worksite = 1 THEN total_worker_positions ELSE 0 END) * 100.0 / SUM(total_worker_positions), 2) AS fail_primary_pct,
    SUM(CASE WHEN fails_any_worksite = 1 THEN total_worker_positions ELSE 0 END) AS fail_any_workers,
    ROUND(SUM(CASE WHEN fails_any_worksite = 1 THEN total_worker_positions ELSE 0 END) * 100.0 / SUM(total_worker_positions), 2) AS fail_any_pct,
    SUM(CASE WHEN fails_secondary_only = 1 THEN total_worker_positions ELSE 0 END) AS fail_secondary_only_workers,
    ROUND(SUM(CASE WHEN fails_secondary_only = 1 THEN total_worker_positions ELSE 0 END) * 100.0 / SUM(total_worker_positions), 2) AS added_pct_points
FROM lca_evaluation
WHERE eval_status = 'evaluated';
```

---

## 4. Pass / Fail Breakdown by Current Wage Level (`I`–`IV`)

```sql
SELECT
    c.primary_pw_wage_level AS current_level,
    COUNT(*) AS eval_cases,
    SUM(e.total_worker_positions) AS eval_workers,
    SUM(CASE WHEN e.fails_any_worksite = 1 THEN e.total_worker_positions ELSE 0 END) AS fail_workers,
    ROUND(
        SUM(CASE WHEN e.fails_any_worksite = 1 THEN e.total_worker_positions ELSE 0 END) * 100.0
        / SUM(e.total_worker_positions), 2
    ) AS fail_workers_pct,
    ROUND(AVG(CASE WHEN e.fails_any_worksite = 1 THEN e.max_wage_gap_annual END), 0) AS avg_dollar_gap
FROM lca_evaluation e
JOIN lca_cases c ON c.case_number = e.case_number
WHERE e.eval_status = 'evaluated'
  AND c.primary_pw_wage_level IN ('I', 'II', 'III', 'IV')
GROUP BY c.primary_pw_wage_level
ORDER BY CASE c.primary_pw_wage_level WHEN 'I' THEN 1 WHEN 'II' THEN 2 WHEN 'III' THEN 3 WHEN 'IV' THEN 4 END;
```

---

## 5. Extensions (`CONTINUED_EMPLOYMENT`) vs. Other Filing Types

```sql
SELECT 'New Employment (7a)' AS filing_type,
       SUM(c.new_employment) AS eval_workers,
       SUM(CASE WHEN e.fails_any_worksite = 1 THEN c.new_employment ELSE 0 END) AS fail_workers,
       ROUND(SUM(CASE WHEN e.fails_any_worksite = 1 THEN c.new_employment ELSE 0 END) * 100.0 / SUM(c.new_employment), 2) AS fail_pct
FROM lca_evaluation e JOIN lca_cases c ON c.case_number = e.case_number WHERE e.eval_status = 'evaluated'
UNION ALL
SELECT 'Continued / Extension (7b)',
       SUM(c.continued_employment),
       SUM(CASE WHEN e.fails_any_worksite = 1 THEN c.continued_employment ELSE 0 END),
       ROUND(SUM(CASE WHEN e.fails_any_worksite = 1 THEN c.continued_employment ELSE 0 END) * 100.0 / SUM(c.continued_employment), 2)
FROM lca_evaluation e JOIN lca_cases c ON c.case_number = e.case_number WHERE e.eval_status = 'evaluated'
UNION ALL
SELECT 'Change Employer (7e)',
       SUM(c.change_employer),
       SUM(CASE WHEN e.fails_any_worksite = 1 THEN c.change_employer ELSE 0 END),
       ROUND(SUM(CASE WHEN e.fails_any_worksite = 1 THEN c.change_employer ELSE 0 END) * 100.0 / SUM(c.change_employer), 2)
FROM lca_evaluation e JOIN lca_cases c ON c.case_number = e.case_number WHERE e.eval_status = 'evaluated'
UNION ALL
SELECT 'Amended Petition (7f)',
       SUM(c.amended_petition),
       SUM(CASE WHEN e.fails_any_worksite = 1 THEN c.amended_petition ELSE 0 END),
       ROUND(SUM(CASE WHEN e.fails_any_worksite = 1 THEN c.amended_petition ELSE 0 END) * 100.0 / SUM(c.amended_petition), 2)
FROM lca_evaluation e JOIN lca_cases c ON c.case_number = e.case_number WHERE e.eval_status = 'evaluated';
```

---

## 6. Quarter-by-Quarter Validation (Isolating Q4 Exact Wage-Year Match)

```sql
SELECT
    c.quarter,
    SUM(e.total_worker_positions) AS eval_workers,
    ROUND(SUM(CASE WHEN e.fails_any_worksite = 1 THEN e.total_worker_positions ELSE 0 END) * 100.0 / SUM(e.total_worker_positions), 2) AS all_fail_pct,
    SUM(c.continued_employment) AS ext_workers,
    ROUND(SUM(CASE WHEN e.fails_any_worksite = 1 THEN c.continued_employment ELSE 0 END) * 100.0 / SUM(c.continued_employment), 2) AS ext_fail_pct
FROM lca_evaluation e
JOIN lca_cases c ON c.case_number = e.case_number
WHERE e.eval_status = 'evaluated'
GROUP BY c.quarter
ORDER BY c.quarter;
```

---

## 7. Required Base-Salary Increase (%) Buckets Among Failing Workers

```sql
WITH case_raise AS (
    SELECT
        e.case_number,
        e.total_worker_positions AS workers,
        c.continued_employment AS ext_workers,
        MAX((w.new_required_floor_annual - w.eval_wage_annual) * 100.0 / w.eval_wage_annual) AS pct_raise
    FROM lca_evaluation e
    JOIN lca_cases c ON c.case_number = e.case_number
    JOIN lca_worksites w ON w.case_number = e.case_number
    WHERE e.eval_status = 'evaluated'
      AND e.fails_any_worksite = 1
      AND w.fails_new_floor = 1
      AND w.eval_wage_annual >= 10000
    GROUP BY e.case_number
)
SELECT
    CASE
        WHEN pct_raise < 5  THEN '01: 0% - 5%'
        WHEN pct_raise < 10 THEN '02: 5% - 10%'
        WHEN pct_raise < 15 THEN '03: 10% - 15%'
        WHEN pct_raise < 20 THEN '04: 15% - 20%'
        WHEN pct_raise < 30 THEN '05: 20% - 30%'
        WHEN pct_raise < 50 THEN '06: 30% - 50%'
        ELSE                     '07: 50%+'
    END AS raise_bucket,
    SUM(workers) AS failing_workers,
    ROUND(SUM(workers) * 100.0 / (SELECT SUM(workers) FROM case_raise), 2) AS pct_of_failing,
    SUM(ext_workers) AS failing_ext_workers,
    ROUND(SUM(ext_workers) * 100.0 / (SELECT SUM(ext_workers) FROM case_raise), 2) AS pct_of_ext_failing
FROM case_raise
GROUP BY raise_bucket
ORDER BY raise_bucket;
```

---

## 8. Bonus: Top 15 SOC Occupations by Failing Workers

```sql
SELECT
    c.soc_code,
    MAX(c.soc_title) AS soc_title,
    SUM(e.total_worker_positions) AS eval_workers,
    SUM(CASE WHEN e.fails_any_worksite = 1 THEN e.total_worker_positions ELSE 0 END) AS fail_workers,
    ROUND(
        SUM(CASE WHEN e.fails_any_worksite = 1 THEN e.total_worker_positions ELSE 0 END) * 100.0
        / SUM(e.total_worker_positions), 2
    ) AS fail_pct
FROM lca_evaluation e
JOIN lca_cases c ON c.case_number = e.case_number
WHERE e.eval_status = 'evaluated'
GROUP BY c.soc_code
ORDER BY fail_workers DESC
LIMIT 15;
```

---

## 9. Clean Individual H-1B Cohort (`lca_individuals`, FY 2026): 2027 & 2029 Pass / Fail by Filing Type
Single-worker, full-time, OEWS-leveled, single-metro-Area FY 2026 Certified H-1B workers (`n = 360,292`), with 3%/yr DOL wage inflation compounded over 3 years (`+9.27%`) and conservative `WAGE_TO` evaluation.

```sql
SELECT
    filing_type,
    COUNT(*) AS workers,
    ROUND(SUM(fails_2027) * 100.0 / COUNT(*), 2) AS fail_2027_pct,
    ROUND(SUM(fails_renewal_flat) * 100.0 / COUNT(*), 2) AS fail_2029_flat_pct,
    ROUND(SUM(fails_renewal_3pct_merit) * 100.0 / COUNT(*), 2) AS fail_2029_3pct_merit_pct,
    ROUND(SUM(fails_renewal_5pct_merit) * 100.0 / COUNT(*), 2) AS fail_2029_5pct_merit_pct
FROM lca_individuals
WHERE fiscal_year = 2026
GROUP BY filing_type
ORDER BY workers DESC;
```

---

## 10. 2029 Failing Workers Broken into 4 Shortfall Quartiles (Assuming 3%/yr Merit Raises)
Add `AND is_pure_extension = 1` inside `WHERE` to isolate pure H-1B extensions.

```sql
WITH ranked AS (
    SELECT
        total_raise_pct_needed,
        annual_cagr_pct_needed,
        dollar_gap_after_3pct,
        NTILE(4) OVER (ORDER BY total_raise_pct_needed) AS quartile
    FROM lca_individuals
    WHERE fiscal_year = 2026
      AND fails_renewal_3pct_merit = 1
),
numbered AS (
    SELECT
        quartile,
        total_raise_pct_needed,
        annual_cagr_pct_needed,
        dollar_gap_after_3pct,
        ROW_NUMBER() OVER (PARTITION BY quartile ORDER BY total_raise_pct_needed) AS rn,
        COUNT(*) OVER (PARTITION BY quartile) AS cnt
    FROM ranked
)
SELECT
    quartile,
    COUNT(*) AS workers,
    ROUND(MIN(total_raise_pct_needed), 1) AS min_3yr_raise_pct,
    ROUND(MAX(total_raise_pct_needed), 1) AS max_3yr_raise_pct,
    MAX(CASE WHEN rn = (cnt + 1) / 2 THEN total_raise_pct_needed END) AS median_3yr_raise_pct,
    MAX(CASE WHEN rn = (cnt + 1) / 2 THEN annual_cagr_pct_needed END) AS median_annual_cagr_pct,
    ROUND(MAX(CASE WHEN rn = (cnt + 1) / 2 THEN dollar_gap_after_3pct END), 0) AS median_2029_dollar_gap
FROM numbered
GROUP BY quartile
ORDER BY quartile;
```

---

## 11. Multi-Year Renewal Wave Comparison (FY 2024 → 2027, FY 2025 → 2028, FY 2026 → 2029)

```sql
SELECT
    fiscal_year,
    renewal_year,
    COUNT(*) AS workers,
    ROUND(AVG(fails_renewal_3pct_merit) * 100.0, 2) AS fail_3pct_wage_to,
    ROUND(AVG(fails_renewal_from_3pct_merit) * 100.0, 2) AS fail_3pct_wage_from,
    ROUND(AVG(CASE WHEN has_wage_to = 0 THEN fails_renewal_3pct_merit END) * 100.0, 2) AS fail_exact_salary_only,
    ROUND(AVG(CASE WHEN is_pure_extension = 1 THEN fails_renewal_3pct_merit END) * 100.0, 2) AS fail_pure_extensions
FROM lca_individuals
WHERE fiscal_year = 2026 OR renews_after_feb2027 = 1
GROUP BY fiscal_year, renewal_year
ORDER BY fiscal_year;
```

---

## 12. FY 2024 PERM Green-Card Queue Impact (India & China H-1B Beneficiaries)

```sql
SELECT
    CASE
        WHEN class_of_admission = 'H-1B' AND country_of_citizenship = 'INDIA' THEN 'India H-1B (EB-2/EB-3 Queue)'
        WHEN class_of_admission = 'H-1B' AND country_of_citizenship = 'CHINA' THEN 'China H-1B (EB-2/EB-3 Queue)'
        WHEN class_of_admission = 'H-1B' THEN 'Rest of World H-1B'
        ELSE 'Non-H-1B PERM'
    END AS cohort,
    COUNT(*) AS workers,
    ROUND(AVG(fails_renewal_3pct_merit) * 100.0, 2) AS fail_3pct_wage_to,
    ROUND(AVG(fails_renewal_from_3pct_merit) * 100.0, 2) AS fail_3pct_wage_from,
    ROUND(AVG(CASE WHEN has_wage_to = 0 THEN fails_renewal_3pct_merit END) * 100.0, 2) AS fail_exact_salary_only
FROM perm_cases
WHERE fiscal_year = 2024 AND is_clean_eval = 1
GROUP BY cohort
ORDER BY workers DESC;
```
