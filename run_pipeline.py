"""Single-command runner: sets up .venv, downloads any missing DOL LCA + PERM files, builds unified SQLite DB, and generates all charts.

Usage:
    python run_pipeline.py                  # Default: download missing files and run ALL years (FY 2024-2026 LCA + FY 2024 PERM)
    python run_pipeline.py --year 2024      # Download (if missing) & run FY 2024 LCA + FY 2024 PERM only
    python run_pipeline.py --year 2025      # Download (if missing) & run FY 2025 LCA only
    python run_pipeline.py --year 2026      # Download (if missing) & run FY 2026 LCA only
    python run_pipeline.py --no-download    # Use files already placed under data/ without downloading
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

OFLC_FILE: tuple[str, str, str] = (
    "",
    "OFLC_Wages_2026-27.zip",
    "https://flag.dol.gov/sites/default/files/wages/OFLC_Wages_2026-27.zip",
)

# Maps fiscal year -> list of (subdir_under_data, filename, url) for both LCA and PERM
FY_FILES: dict[int, list[tuple[str, str, str]]] = {
    2024: [
        ("fy2024", f"LCA_Disclosure_Data_FY2024_Q{q}.xlsx", f"https://www.dol.gov/sites/dolgov/files/ETA/oflc/pdfs/LCA_Disclosure_Data_FY2024_Q{q}.xlsx")
        for q in (1, 2, 3, 4)
    ] + [
        ("fy2024", "LCA_Worksites_FY2024_Q4.xlsx", "https://www.dol.gov/sites/dolgov/files/ETA/oflc/pdfs/LCA_Worksites_FY2024_Q4.xlsx"),
        ("fy2024", "PERM_Disclosure_Data_FY2024_Q4.xlsx", "https://www.dol.gov/sites/dolgov/files/ETA/oflc/pdfs/PERM_Disclosure_Data_FY2024_Q4.xlsx"),
    ],
    2025: [
        ("fy2025", f"LCA_Disclosure_Data_FY2025_Q{q}.xlsx", f"https://www.dol.gov/sites/dolgov/files/ETA/oflc/pdfs/LCA_Disclosure_Data_FY2025_Q{q}.xlsx")
        for q in (1, 2, 3, 4)
    ] + [
        ("fy2025", "LCA_Worksites_FY2025_Q4.xlsx", "https://www.dol.gov/sites/dolgov/files/ETA/oflc/pdfs/LCA_Worksites_FY2025_Q4.xlsx"),
    ],
    2026: [
        ("fy2026", f"LCA_Disclosure_Data_FY2026_Q{q}.xlsx", f"https://www.dol.gov/media/LCA_Disclosure_Data_FY2026_Q{q}.xlsx")
        for q in (1, 2, 3, 4)
    ] + [
        ("fy2026", "LCA_Worksites_FY2026_Q4.xlsx", "https://www.dol.gov/media/LCA_Worksites_FY2026_Q4.xlsx"),
    ],
}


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


def required_files_for_years(years: list[int]) -> list[tuple[str, str, str]]:
    files: list[tuple[str, str, str]] = [OFLC_FILE]
    for y in years:
        files.extend(FY_FILES[y])
    return files


def download_missing_files(years: list[int]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for subdir, fname, url in required_files_for_years(years):
        if find_existing(fname):
            print(f"  [OK] {fname} already present")
            continue
        target_dir = DATA_DIR / subdir if subdir else DATA_DIR
        target_dir.mkdir(parents=True, exist_ok=True)
        dest = target_dir / fname
        tmp = target_dir / f"{fname}.part"
        print(f"  [Downloading] {fname} ...")
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req) as resp, open(tmp, "wb") as out:
            while True:
                chunk = resp.read(1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
        tmp.replace(dest)
        print(f"  [Saved] {dest} ({dest.stat().st_size / (1024 * 1024):.1f} MB)")


def verify_raw_files(years: list[int]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    missing = [(subdir, fname, url) for subdir, fname, url in required_files_for_years(years) if not find_existing(fname)]
    if missing:
        print("\nMissing required DOL data files under data/:")
        for subdir, fname, url in missing:
            rel = f"data/{subdir}/{fname}" if subdir else f"data/{fname}"
            print(f"  - {fname}")
            print(f"    curl -L -o {rel} \"{url}\"")
        yr_arg = "all" if len(years) > 1 else str(years[0])
        print(f"\nDownload these files into data/ (or re-run with: python run_pipeline.py --year {yr_arg} --download)")
        sys.exit(1)


def run_step(py: Path, script: str, extra_args: list[str] | None = None) -> None:
    cmd = [str(py), "-u", str(ROOT / script)] + (extra_args or [])
    display = f"{script} {' '.join(extra_args)}" if extra_args else script
    print(f"\n{'=' * 80}\nRunning {display} ...\n{'=' * 80}")
    subprocess.run(cmd, cwd=str(ROOT), check=True)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build the unified H-1B LCA + PERM SQLite database and generate all charts."
    )
    parser.add_argument(
        "--year",
        choices=["2024", "2025", "2026", "all"],
        default="all",
        help="Fiscal year pipeline to run (2024, 2025, 2026, or all). Default: all.",
    )
    parser.add_argument(
        "--download",
        action="store_true",
        default=True,
        help="Download missing official DOL files into data/ before running (enabled by default).",
    )
    parser.add_argument(
        "--no-download",
        dest="download",
        action="store_false",
        help="Skip downloading; require all needed DOL files to already exist under data/.",
    )
    args = parser.parse_args()

    years = [2024, 2025, 2026] if args.year == "all" else [int(args.year)]

    if args.download:
        download_missing_files(years)
    verify_raw_files(years)

    py = ensure_venv()

    # 1. Ingest & evaluate LCA for each selected fiscal year
    for fy in years:
        run_step(py, "pipeline/ingest_lca.py", ["--year", str(fy)])
        run_step(py, "pipeline/evaluate_wages.py", ["--year", str(fy)])
        run_step(py, "pipeline/build_individuals.py", ["--year", str(fy)])

    # 2. Ingest & evaluate FY 2024 PERM (latest full year with citizenship, visa class, and wage level)
    if 2024 in years:
        run_step(py, "pipeline/ingest_perm.py", ["--year", "2024"])

    # 3. Generate charts & summary reports
    for fy in years:
        run_step(py, "analysis/analyze_quartiles.py", ["--year", str(fy)])
    if 2026 in years:
        run_step(py, "analysis/generate_charts.py")
        run_step(py, "analysis/employer_occupation_analysis.py", ["--year", "2026"])
    else:
        run_step(py, "analysis/employer_occupation_analysis.py", ["--year", str(years[-1])])

    run_step(py, "analysis/analyze_multi_year.py")
    if 2024 in years:
        run_step(py, "analysis/analyze_perm_backlog.py")

    print("\n" + "=" * 80)
    print("DONE! Unified SQLite database built at: data/lca_analysis.db")
    print("Charts regenerated in: charts/")
    print("Run your own verification queries from: SQL_QUERIES.md")
    print("=" * 80)


if __name__ == "__main__":
    main()
