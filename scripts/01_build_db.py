"""Step 1: Load the CFPB complaint CSV (inside the ZIP) and keep credit card complaints.

Reads the file in chunks so it never loads all ~10M rows into memory, keeps
complaints about credit cards received from 2022-01-01 onward, and saves them
to a SQLite database at data/cfpb_cards.db (table: complaints).

Run:  .venv/Scripts/python scripts/01_build_db.py
"""
import sqlite3
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ZIP_PATH = ROOT / "data" / "raw" / "complaints.csv.zip"
DB_PATH = ROOT / "data" / "cfpb_cards.db"
START_DATE = "2022-01-01"

# CFPB column name -> our snake_case name
COLUMNS = {
    "Complaint ID": "complaint_id",
    "Date received": "date_received",
    "Date sent to company": "date_sent",
    "Product": "product",
    "Sub-product": "sub_product",
    "Issue": "issue",
    "Sub-issue": "sub_issue",
    "Consumer complaint narrative": "narrative",
    "Company": "company",
    "State": "state",
    "Tags": "tags",
    "Submitted via": "channel",
    "Company response to consumer": "company_response",
    "Timely response?": "timely_response",
    "Consumer disputed?": "consumer_disputed",
}


def main() -> None:
    with zipfile.ZipFile(ZIP_PATH) as zf:
        csv_name = [n for n in zf.namelist() if n.endswith(".csv")][0]
        with zf.open(csv_name) as f:
            header = pd.read_csv(f, nrows=0).columns.tolist()
        print("Columns in file:", header)
        usecols = [c for c in COLUMNS if c in header]
        missing = [c for c in COLUMNS if c not in header]
        if missing:
            print("Not in file (skipped):", missing)

        if DB_PATH.exists():
            DB_PATH.unlink()
        con = sqlite3.connect(DB_PATH)
        total = kept = 0
        with zf.open(csv_name) as f:
            for chunk in pd.read_csv(f, usecols=usecols, dtype=str, chunksize=250_000):
                total += len(chunk)
                is_card = chunk["Product"].str.contains("credit card", case=False, na=False)
                recent = chunk["Date received"] >= START_DATE  # ISO dates compare as text
                part = chunk[is_card & recent].rename(columns=COLUMNS)
                if len(part):
                    part.to_sql("complaints", con, if_exists="append", index=False)
                    kept += len(part)
                print(f"  read {total:,} rows, kept {kept:,}", end="\r")
        con.execute("CREATE INDEX idx_company ON complaints(company)")
        con.execute("CREATE INDEX idx_date ON complaints(date_received)")
        con.commit()
        con.close()
    print(f"\nDone: {kept:,} credit card complaints since {START_DATE} out of {total:,} rows -> {DB_PATH}")


if __name__ == "__main__":
    main()
