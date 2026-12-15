"""Step 3: Initialize the local SQLite database schema for LCA prevailing wage analysis."""

from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path("data/lca_analysis.db")

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS lca_evaluation;
DROP TABLE IF EXISTS lca_worksites;
DROP TABLE IF EXISTS lca_cases;
DROP TABLE IF EXISTS oflc_wages;
DROP TABLE IF EXISTS oflc_geographies;

CREATE TABLE oflc_geographies (
    area_code TEXT NOT NULL,
    area_name TEXT NOT NULL,
    state_abbr TEXT NOT NULL,
    state_name TEXT NOT NULL,
    county_town_name TEXT NOT NULL,
    county_clean TEXT NOT NULL,
    PRIMARY KEY (state_abbr, county_town_name)
);

CREATE INDEX idx_geo_state_clean ON oflc_geographies (state_name, county_clean);
CREATE INDEX idx_geo_abbr_clean ON oflc_geographies (state_abbr, county_clean);

CREATE TABLE oflc_wages (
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

CREATE TABLE lca_cases (
    case_number TEXT PRIMARY KEY,
    fiscal_year INTEGER NOT NULL,
    quarter TEXT NOT NULL,
    received_date TEXT,
    decision_date TEXT,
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

CREATE INDEX idx_cases_fy_oews ON lca_cases (fiscal_year, is_oews);
CREATE INDEX idx_cases_soc ON lca_cases (soc_code);
CREATE INDEX idx_cases_employer ON lca_cases (employer_name);
CREATE INDEX idx_cases_pw_level ON lca_cases (primary_pw_wage_level);

CREATE TABLE lca_worksites (
    worksite_id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_number TEXT NOT NULL REFERENCES lca_cases(case_number),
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

CREATE INDEX idx_ws_case ON lca_worksites (case_number);
CREATE INDEX idx_ws_area_level ON lca_worksites (area_code, pw_wage_level);
CREATE INDEX idx_ws_eval ON lca_worksites (is_oews, fails_new_floor);

CREATE TABLE lca_evaluation (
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

CREATE INDEX idx_eval_status ON lca_evaluation (eval_status, fails_any_worksite);
CREATE INDEX idx_eval_multi ON lca_evaluation (is_multi_worksite, fails_secondary_only);
"""


def init_db(db_path: Path = DB_PATH) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.executescript(SCHEMA_SQL)
    print(f"Initialized SQLite database at: {db_path.resolve()}")


if __name__ == "__main__":
    init_db()

