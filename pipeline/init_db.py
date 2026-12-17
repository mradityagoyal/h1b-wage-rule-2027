"""Initialize the unified multi-year SQLite database schema (FY 2024-2026 LCA + PERM)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path("data/lca_analysis.db")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS oflc_geographies (
    area_code TEXT NOT NULL,
    area_name TEXT NOT NULL,
    state_abbr TEXT NOT NULL,
    state_name TEXT NOT NULL,
    county_town_name TEXT NOT NULL,
    county_clean TEXT NOT NULL,
    PRIMARY KEY (state_abbr, county_town_name)
);
CREATE INDEX IF NOT EXISTS idx_geo_state_clean ON oflc_geographies (state_name, county_clean);
CREATE INDEX IF NOT EXISTS idx_geo_abbr_clean ON oflc_geographies (state_abbr, county_clean);

CREATE TABLE IF NOT EXISTS oflc_wages (
    area_code TEXT NOT NULL,
    soc_code TEXT NOT NULL,
    geo_lvl INTEGER,
    wage_label TEXT,
    level1_annual REAL,
    level2_annual REAL,
    level3_annual REAL,
    level4_annual REAL,
    level5_synthetic_annual REAL,
    average_annual REAL,
    PRIMARY KEY (area_code, soc_code)
);

CREATE TABLE IF NOT EXISTS lca_cases (
    case_number TEXT PRIMARY KEY,
    fiscal_year INTEGER NOT NULL,
    quarter TEXT NOT NULL,
    received_date TEXT,
    decision_date TEXT,
    begin_date TEXT,
    end_date TEXT,
    visa_class TEXT NOT NULL,
    case_status TEXT NOT NULL,
    employer_name TEXT,
    employer_state TEXT,
    naics_code TEXT,
    job_title TEXT,
    soc_code_raw TEXT,
    soc_code TEXT,
    soc_title TEXT,
    full_time_position TEXT,
    total_worker_positions INTEGER NOT NULL,
    new_employment INTEGER DEFAULT 0,
    continued_employment INTEGER DEFAULT 0,
    change_previous_employment INTEGER DEFAULT 0,
    new_concurrent_employment INTEGER DEFAULT 0,
    change_employer INTEGER DEFAULT 0,
    amended_petition INTEGER DEFAULT 0,
    total_worksite_locations INTEGER DEFAULT 1,
    primary_pw_wage_level TEXT,
    primary_pw_other_source TEXT,
    primary_pw_tracking_number TEXT,
    is_oews INTEGER NOT NULL,
    primary_wage_from_annual REAL,
    primary_wage_to_annual REAL,
    primary_wage_to_populated INTEGER NOT NULL,
    primary_eval_wage_annual REAL,
    h1b_dependent TEXT
);
CREATE INDEX IF NOT EXISTS idx_cases_fy_oews ON lca_cases (fiscal_year, is_oews);
CREATE INDEX IF NOT EXISTS idx_cases_end_date ON lca_cases (fiscal_year, end_date);
CREATE INDEX IF NOT EXISTS idx_cases_soc ON lca_cases (soc_code);
CREATE INDEX IF NOT EXISTS idx_cases_employer ON lca_cases (employer_name);
CREATE INDEX IF NOT EXISTS idx_cases_pw_level ON lca_cases (primary_pw_wage_level);

CREATE TABLE IF NOT EXISTS lca_worksites (
    worksite_id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_number TEXT NOT NULL REFERENCES lca_cases(case_number),
    fiscal_year INTEGER NOT NULL,
    worksite_seq INTEGER NOT NULL,
    is_primary INTEGER NOT NULL,
    worksite_workers INTEGER,
    worksite_city TEXT,
    worksite_county_raw TEXT,
    worksite_state_raw TEXT,
    worksite_postal_code TEXT,
    area_code TEXT,
    area_match_method TEXT,
    pw_wage_level TEXT,
    pw_other_source TEXT,
    is_oews INTEGER NOT NULL,
    wage_unit_of_pay TEXT,
    wage_from_raw REAL,
    wage_to_raw REAL,
    wage_from_annual REAL,
    wage_to_annual REAL,
    wage_to_populated INTEGER NOT NULL,
    eval_wage_annual REAL,
    current_pw_annual REAL,
    new_required_floor_annual REAL,
    floor_lookup_status TEXT,
    fails_new_floor INTEGER,
    wage_gap_annual REAL
);
CREATE INDEX IF NOT EXISTS idx_ws_case ON lca_worksites (case_number);
CREATE INDEX IF NOT EXISTS idx_ws_fy ON lca_worksites (fiscal_year, floor_lookup_status);
CREATE INDEX IF NOT EXISTS idx_ws_area_level ON lca_worksites (area_code, pw_wage_level);

CREATE TABLE IF NOT EXISTS lca_evaluation (
    case_number TEXT PRIMARY KEY REFERENCES lca_cases(case_number),
    fiscal_year INTEGER NOT NULL,
    total_worker_positions INTEGER NOT NULL,
    worksite_count INTEGER NOT NULL,
    is_multi_worksite INTEGER NOT NULL,
    is_oews INTEGER NOT NULL,
    eval_status TEXT NOT NULL,
    fails_primary_worksite INTEGER,
    fails_any_worksite INTEGER,
    fails_secondary_only INTEGER,
    failed_worksite_count INTEGER DEFAULT 0,
    max_wage_gap_annual REAL DEFAULT 0.0
);
CREATE INDEX IF NOT EXISTS idx_eval_fy_status ON lca_evaluation (fiscal_year, eval_status, fails_any_worksite);

CREATE TABLE IF NOT EXISTS lca_individuals (
    case_number TEXT PRIMARY KEY REFERENCES lca_cases(case_number),
    fiscal_year INTEGER NOT NULL,
    renewal_year INTEGER NOT NULL,
    quarter TEXT NOT NULL,
    decision_date TEXT,
    begin_date TEXT,
    end_date TEXT,
    renews_after_feb2027 INTEGER NOT NULL,
    is_unavoidable_rule INTEGER NOT NULL,
    employer_name TEXT,
    soc_code TEXT,
    soc_title TEXT,
    filing_type TEXT NOT NULL,
    is_pure_extension INTEGER NOT NULL,
    worksite_count INTEGER NOT NULL,
    is_hybrid_same_metro INTEGER NOT NULL,
    worksite_city TEXT,
    worksite_county TEXT,
    worksite_state TEXT,
    area_code TEXT NOT NULL,
    area_name TEXT,
    pw_wage_level TEXT NOT NULL,
    wage_from_annual REAL NOT NULL,
    wage_to_annual REAL,
    has_wage_to INTEGER NOT NULL,
    eval_base_wage REAL NOT NULL,
    proj_wage_3pct REAL NOT NULL,
    proj_wage_5pct REAL NOT NULL,
    current_pw_annual REAL,
    floor_2027_annual REAL NOT NULL,
    floor_renewal_annual REAL NOT NULL,
    fails_2027 INTEGER NOT NULL,
    fails_renewal_flat INTEGER NOT NULL,
    fails_renewal_3pct_merit INTEGER NOT NULL,
    fails_renewal_5pct_merit INTEGER NOT NULL,
    fails_renewal_from_3pct_merit INTEGER NOT NULL,
    fails_vs_2027_floor_3pct_merit INTEGER NOT NULL,
    dollar_gap_after_3pct REAL NOT NULL,
    total_raise_pct_needed REAL NOT NULL,
    annual_cagr_pct_needed REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ind_fy_ext ON lca_individuals (fiscal_year, is_pure_extension, fails_renewal_3pct_merit);
CREATE INDEX IF NOT EXISTS idx_ind_fy_renew ON lca_individuals (fiscal_year, renews_after_feb2027, is_unavoidable_rule);
CREATE INDEX IF NOT EXISTS idx_ind_fy_area ON lca_individuals (fiscal_year, area_code);
CREATE INDEX IF NOT EXISTS idx_ind_fy_level ON lca_individuals (fiscal_year, pw_wage_level);

CREATE TABLE IF NOT EXISTS perm_cases (
    case_number TEXT PRIMARY KEY,
    fiscal_year INTEGER NOT NULL,
    renewal_year INTEGER NOT NULL,
    case_status TEXT NOT NULL,
    received_date TEXT,
    decision_date TEXT,
    pw_determination_date TEXT,
    employer_name TEXT,
    soc_code_raw TEXT,
    soc_code TEXT,
    soc_title TEXT,
    pw_wage_level TEXT,
    pw_wage_source TEXT,
    is_oews INTEGER NOT NULL,
    country_of_citizenship TEXT,
    class_of_admission TEXT,
    minimum_education TEXT,
    worksite_city TEXT,
    worksite_state TEXT,
    worksite_postal_code TEXT,
    area_code TEXT,
    area_match_method TEXT,
    wage_unit_of_pay TEXT,
    wage_from_annual REAL,
    wage_to_annual REAL,
    has_wage_to INTEGER NOT NULL,
    eval_base_wage REAL,
    current_pw_annual REAL,
    floor_2027_annual REAL,
    floor_renewal_annual REAL,
    floor_lookup_status TEXT,
    is_clean_eval INTEGER NOT NULL DEFAULT 0,
    proj_wage_3pct REAL,
    proj_wage_5pct REAL,
    fails_renewal_flat INTEGER,
    fails_renewal_3pct_merit INTEGER,
    fails_renewal_5pct_merit INTEGER,
    fails_renewal_from_3pct_merit INTEGER,
    fails_vs_2027_floor_3pct_merit INTEGER,
    total_raise_pct_needed REAL,
    annual_cagr_pct_needed REAL
);
CREATE INDEX IF NOT EXISTS idx_perm_fy_cit ON perm_cases (fiscal_year, is_clean_eval, class_of_admission, country_of_citizenship);
CREATE INDEX IF NOT EXISTS idx_perm_fy_lvl ON perm_cases (fiscal_year, is_clean_eval, pw_wage_level);
CREATE INDEX IF NOT EXISTS idx_perm_emp ON perm_cases (employer_name);
"""


def init_db(db_path: Path = DB_PATH, reset: bool = False) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if reset and db_path.exists():
        db_path.unlink()
    with sqlite3.connect(db_path) as conn:
        # Auto-upgrade if an older pre-unified schema exists (e.g. lca_cases missing end_date)
        cols = {r[1] for r in conn.execute("PRAGMA table_info(lca_cases)")}
        if cols and "end_date" not in cols:
            print("Detected legacy SQLite schema — dropping old tables to upgrade to unified schema...")
            conn.executescript(
                """
                PRAGMA foreign_keys = OFF;
                DROP TABLE IF EXISTS lca_individuals_2029;
                DROP TABLE IF EXISTS lca_individuals_fy2024;
                DROP TABLE IF EXISTS lca_individuals_fy2025;
                DROP TABLE IF EXISTS lca_worksites_fy2024;
                DROP TABLE IF EXISTS lca_worksites_fy2025;
                DROP TABLE IF EXISTS lca_cases_fy2024;
                DROP TABLE IF EXISTS lca_cases_fy2025;
                DROP TABLE IF EXISTS perm_cases_fy2024;
                DROP TABLE IF EXISTS lca_individuals;
                DROP TABLE IF EXISTS lca_evaluation;
                DROP TABLE IF EXISTS lca_worksites;
                DROP TABLE IF EXISTS lca_cases;
                DROP TABLE IF EXISTS perm_cases;
                PRAGMA foreign_keys = ON;
                """
            )
        conn.executescript(SCHEMA_SQL)
    print(f"Ensured unified SQLite schema at: {db_path.resolve()}")


if __name__ == "__main__":
    init_db()
