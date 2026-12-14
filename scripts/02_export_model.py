"""Step 2: Run sql/02_model.sql and export the model tables as CSV for Power BI.

Outputs go to data/model/: fact_complaints.csv, dim_issuer.csv, dim_issue.csv

Run:  .venv/Scripts/python scripts/02_export_model.py
"""
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "cfpb_cards.db"
SQL_PATH = ROOT / "sql" / "02_model.sql"
OUT_DIR = ROOT / "data" / "model"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.executescript(SQL_PATH.read_text(encoding="utf-8"))

    for table in ["fact_complaints", "dim_issuer", "dim_issue"]:
        df = pd.read_sql(f"SELECT * FROM {table}", con)
        df.to_csv(OUT_DIR / f"{table}.csv", index=False, encoding="utf-8")
        print(f"{table}: {len(df):,} rows")

    # Quick checks so problems show up here, not in Power BI
    unmapped = pd.read_sql("SELECT DISTINCT issue FROM dim_issue WHERE risk_category = 'Other'", con)
    if len(unmapped):
        print("WARNING: issues without a risk category:", unmapped["issue"].tolist())
    print("\nKRIs by issuer:\n", pd.read_sql("SELECT * FROM v_issuer_kri ORDER BY complaints DESC", con).to_string(index=False))
    print("\nTop emerging risks:\n", pd.read_sql("SELECT * FROM v_emerging_risks LIMIT 10", con).to_string(index=False))
    con.close()


if __name__ == "__main__":
    main()
