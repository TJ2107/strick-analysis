"""
Simple migration script to find existing Strick_Analysis_V1.0.csv files,
backup them and move into the project's data/ directory.

Usage:
    python scripts/migrate_csv.py

This script is safe to run multiple times; it will create backups with timestamps
and will not overwrite an existing target file unless forced.
"""
from pathlib import Path
import shutil
import datetime
import argparse
import sys

ROOT = Path(__file__).parent.parent
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)
CSV_NAME = "Strick_Analysis_V1.0.csv"
TARGET = DATA_DIR / CSV_NAME


def find_candidates(root: Path):
    # Common places to look
    places = [root, Path.cwd(), root / "exports", root / "results"]
    seen = set()
    for p in places:
        candidate = p / CSV_NAME
        if candidate.exists() and candidate.resolve() not in seen:
            seen.add(candidate.resolve())
            yield candidate


def backup_and_move(src: Path, dest: Path):
    ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    backup = src.with_name(f"{src.stem}.backup.{ts}{src.suffix}")
    try:
        # create a backup copy first
        shutil.copy2(src, backup)
        print(f"Backup created: {backup}")
    except Exception as e:
        print(f"Warning: failed to create backup for {src}: {e}")

    try:
        # If dest exists, do not overwrite; create an additional backup
        if dest.exists():
            dest_backup = dest.with_name(f"{dest.stem}.existing.backup.{ts}{dest.suffix}")
            shutil.copy2(dest, dest_backup)
            print(f"Existing target backed up: {dest_backup}")
        shutil.move(str(src), str(dest))
        print(f"Moved {src} -> {dest}")
        return True
    except Exception as e:
        print(f"Error moving {src} to {dest}: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Migrate Strick CSV files into data/")
    parser.add_argument("--force-create", action="store_true", help="Create an empty CSV in data/ if none found")
    args = parser.parse_args()

    found = False
    for cand in find_candidates(ROOT):
        found = True
        if cand.resolve() == TARGET.resolve():
            print(f"Target already in place: {TARGET}")
            continue
        ok = backup_and_move(cand, TARGET)
        if not ok:
            print("Failed to migrate " + str(cand))

    if not found:
        if TARGET.exists():
            print(f"Target already exists: {TARGET}")
            return
        if args.force_create:
            headers = [
                "home_team","away_team","match_date","match_time","season","league",
                "prob_under_2_5","prob_over_2_5","prob_btts","confidence","bet","analysis_status"
            ]
            try:
                with open(TARGET, 'w', encoding='utf-8', newline='') as f:
                    f.write(','.join(headers) + '\n')
                print(f"Created empty CSV at {TARGET}")
            except Exception as e:
                print(f"Failed to create CSV at {TARGET}: {e}")
                sys.exit(2)
        else:
            print("No CSV candidates found. Use --force-create to create an empty CSV in data/.")


if __name__ == '__main__':
    main()
