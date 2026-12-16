"""Single-command runner: sets up .venv, optionally downloads DOL files, builds SQLite DB, and runs 2029 analysis.

Usage:
    python run_pipeline.py              # Uses files already placed anywhere under data/
    python run_pipeline.py --download   # Downloads the 6 official DOL files into data/ first
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
VENV_DIR = ROOT / ".venv"

DOL_FILES: list[tuple[str, str]] = [
    ("LCA_Disclosure_Data_FY2026_Q1.xlsx", "https://www.dol.gov/media/LCA_Disclosure_Data_FY2026_Q1.xlsx"),
    ("LCA_Disclosure_Data_FY2026_Q2.xlsx", "https://www.dol.gov/media/LCA_Disclosure_Data_FY2026_Q2.xlsx"),
    ("LCA_Disclosure_Data_FY2026_Q3.xlsx", "https://www.dol.gov/media/LCA_Disclosure_Data_FY2026_Q3.xlsx"),
    ("LCA_Disclosure_Data_FY2026_Q4.xlsx", "https://www.dol.gov/media/LCA_Disclosure_Data_FY2026_Q4.xlsx"),
    ("LCA_Worksites_FY2026_Q4.xlsx", "https://www.dol.gov/media/LCA_Worksites_FY2026_Q4.xlsx"),
    ("OFLC_Wages_2026-27.zip", "https://flag.dol.gov/sites/default/files/wages/OFLC_Wages_2026-27.zip"),
]


def venv_python() -> Path:
    if os.name == "nt":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def ensure_venv() -> Path:
    py = venv_python()
    if not py.exists():
        print("Creating virtual environment (.venv)...")
        subprocess.run([sys.executable, "-m", "venv", str(VENV_DIR)], check=True)
    print("Ensuring Python dependencies from requirements.txt are installed...")
    subprocess.run([str(py), "-m", "pip", "install", "-q", "-r", str(ROOT / "requirements.txt")], check=True)
    return py


def find_existing(filename: str) -> Path | None:
    if filename == "OFLC_Wages_2026-27.zip":
        if next(DATA_DIR.rglob("Geography.csv"), None) and next(DATA_DIR.rglob("ALC_Export.csv"), None):
            return next(DATA_DIR.rglob("ALC_Export.csv"))
    return next(DATA_DIR.rglob(filename), None)


def download_missing_files() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for fname, url in DOL_FILES:
        if find_existing(fname):
            print(f"  [OK] {fname} already present")
            continue
        dest = DATA_DIR / fname
        print(f"  [Downloading] {fname} ...")
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req) as resp, open(dest, "wb") as out:
            while True:
                chunk = resp.read(1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
        print(f"  [Saved] {dest} ({dest.stat().st_size / (1024 * 1024):.1f} MB)")


def verify_raw_files() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    missing = [(fname, url) for fname, url in DOL_FILES if not find_existing(fname)]
    if missing:
        print("\nMissing required DOL data files under data/:")
        for fname, url in missing:
            print(f"  - {fname}")
            print(f"    curl -L -o data/{fname} \"{url}\"")
        print("\nDownload these files into data/ (or re-run with: python run_pipeline.py --download)")
        sys.exit(1)


def run_step(py: Path, script: str) -> None:
    print(f"\n{'=' * 80}\nRunning {script} ...\n{'=' * 80}")
    subprocess.run([str(py), "-u", str(ROOT / script)], cwd=str(ROOT), check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the FY 2026 H-1B LCA SQLite database and run 2029 analysis.")
    parser.add_argument("--download", action="store_true", help="Download official DOL FY 2026 files into data/ first.")
    args = parser.parse_args()

    if args.download:
        download_missing_files()
    verify_raw_files()

    py = ensure_venv()
    for script in [
        "pipeline/ingest_data.py",
        "pipeline/evaluate_wages.py",
        "pipeline/build_individuals_2029.py",
        "analysis/generate_charts.py",
        "analysis/analyze_2029_quartiles.py",
        "analysis/employer_occupation_analysis.py",
    ]:
        run_step(py, script)

    print("\n" + "=" * 80)
    print("DONE! Local SQLite database built at: data/lca_analysis.db")
    print("Run your own verification queries from: SQL_QUERIES.md")
    print("=" * 80)


if __name__ == "__main__":
    main()
