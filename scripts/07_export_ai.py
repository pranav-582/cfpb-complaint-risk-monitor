"""Step 7: Combine the sample and the AI tags into model tables for Power BI.

Outputs to data/model/:
  ai_themes.csv  one row per tagged complaint (issuer, CFPB risk category, AI theme, excerpt)
  ai_review.csv  your manual review vs the AI (only if you ran 06_review_sheet.py score)

Run:  .venv/Scripts/python scripts/07_export_ai.py
"""
import json
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
AI = ROOT / "data" / "ai"
OUT = ROOT / "data" / "model"
DB_PATH = ROOT / "data" / "cfpb_cards.db"

SHORT = {
    "T01": "Dispute reversed, no explanation",
    "T02": "Dispute slow or unresolved",
    "T03": "Fraud claim denied",
    "T04": "Rewards problem",
    "T05": "Promo terms not honoured",
    "T06": "Unexpected fees or interest",
    "T07": "Account closed or limit cut",
    "T08": "Payment processing",
    "T09": "Wrong credit reporting",
    "T10": "Application or ID check",
    "T11": "Poor customer service",
    "T12": "Other or unclear",
}


def main() -> None:
    sample = pd.read_csv(AI / "sample_500.csv")
    tags = pd.DataFrame([json.loads(line) for line in (AI / "tags.jsonl").read_text(encoding="utf-8").splitlines()
                         if line]).drop_duplicates("complaint_id", keep="last")
    categories = pd.read_sql("SELECT issue, risk_category FROM map_risk_category", sqlite3.connect(DB_PATH))

    df = sample.merge(tags, on="complaint_id").merge(categories, on="issue", how="left")
    df["risk_category"] = df["risk_category"].fillna("Other")
    df["theme_short"] = df["theme_code"].map(SHORT)
    df["excerpt"] = df["narrative"].str.split().str[:45].str.join(" ") + " …"
    cols = ["complaint_id", "issuer", "risk_category", "issue", "sub_issue", "theme_code", "theme_short",
            "theme", "confidence", "excerpt"]
    df[cols].to_csv(OUT / "ai_themes.csv", index=False, encoding="utf-8")
    print(f"ai_themes: {len(df)} rows")
    print(df["theme_short"].value_counts().to_string())

    review = AI / "review_results.csv"
    if review.exists():
        r = pd.read_csv(review)[["complaint_id", "agree"]]
        r["agree"] = r["agree"].astype(int)
        r.to_csv(OUT / "ai_review.csv", index=False)
        print(f"ai_review: {len(r)} rows, agreement {r['agree'].mean():.0%}")
    else:
        print("No manual review yet: the agreement card will show (Blank) until you run 06_review_sheet.py score")


if __name__ == "__main__":
    main()
