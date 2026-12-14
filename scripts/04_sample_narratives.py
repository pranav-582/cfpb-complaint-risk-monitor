"""Step 4: Draw a random sample of 500 complaint narratives for AI theme tagging.

Source: CFPB narratives archive, July 2026 export (the last month in which the CFPB
still published narratives in volume; the August 2026 export has almost none).
Keeps credit card complaints against the 7 peer issuers, then samples 500 at random
(fixed seed, so the sample is reproducible).

Output: data/ai/sample_500.csv

Run:  .venv/Scripts/python scripts/04_sample_narratives.py
"""
import sqlite3
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "data" / "raw" / "narratives" / "CCDB_Export_20_July_2026.zip"
DB_PATH = ROOT / "data" / "cfpb_cards.db"
OUT = ROOT / "data" / "ai" / "sample_500.csv"
SAMPLE_SIZE = 500
MAX_WORDS = 220  # long narratives are cut to keep within the free-tier token budget
SEED = 42


def main() -> None:
    with zipfile.ZipFile(ARCHIVE) as zf:
        df = pd.read_csv(zf.open(zf.namelist()[0]), dtype=str)

    issuers = pd.read_sql("SELECT company, issuer FROM map_company_issuer", sqlite3.connect(DB_PATH))
    cards = df[
        df["Sub-product"].isin(["General-purpose credit card or charge card", "Store credit card"])
        & df["Consumer complaint narrative"].notna()
    ].merge(issuers, left_on="Company", right_on="company")
    print(f"Eligible complaints with narratives: {len(cards):,}")

    sample = cards.sample(n=SAMPLE_SIZE, random_state=SEED)
    words = sample["Consumer complaint narrative"].str.split()
    sample = pd.DataFrame({
        "complaint_id": sample["Complaint ID"].astype(int),
        "date_received": sample["Date received"],
        "issuer": sample["issuer"],
        "issue": sample["Issue"],
        "sub_issue": sample["Sub-issue"].fillna("(none)"),
        "narrative": words.str[:MAX_WORDS].str.join(" "),
        "was_truncated": words.str.len() > MAX_WORDS,
    })
    OUT.parent.mkdir(parents=True, exist_ok=True)
    sample.to_csv(OUT, index=False, encoding="utf-8")
    print(f"Wrote {len(sample)} complaints to {OUT}")
    print(sample["issuer"].value_counts().to_string())
    print(f"Truncated to {MAX_WORDS} words: {sample['was_truncated'].mean():.0%}")


if __name__ == "__main__":
    main()
