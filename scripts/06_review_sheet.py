"""Step 6: Manual check of the AI's theme labels.

  make   -> writes data/ai/manual_review.xlsx with 50 random complaints from the sample.
            The AI's answers are NOT shown (blind review). Pick a theme for each row
            from the dropdown in the "my_theme" column, then save the file.
  score  -> compares your labels with the AI's and writes data/ai/review_results.csv,
            printing the agreement rate.

Run:  .venv/Scripts/python scripts/06_review_sheet.py make
      .venv/Scripts/python scripts/06_review_sheet.py score
"""
import json
import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module

THEMES = import_module("05_tag_themes").THEMES

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "ai" / "sample_500.csv"
TAGS = ROOT / "data" / "ai" / "tags.jsonl"
SHEET = ROOT / "data" / "ai" / "manual_review.xlsx"
RESULTS = ROOT / "data" / "ai" / "review_results.csv"
N_REVIEW = 50
LABELS = [f"{k} - {v}" for k, v in THEMES.items()]


def make() -> None:
    if SHEET.exists():
        sys.exit(f"{SHEET.name} already exists; delete it first if you want a fresh sheet.")
    rows = pd.read_csv(SAMPLE).sample(n=N_REVIEW, random_state=7)
    wb = Workbook()
    ws = wb.active
    ws.title = "review"
    ws.append(["complaint_id", "cfpb_issue", "narrative (first 220 words)", "my_theme"])
    for r in rows.itertuples():
        ws.append([r.complaint_id, f"{r.issue} / {r.sub_issue}", r.narrative, None])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F3A5F")
    ws.column_dimensions["A"].width = 12
    ws.column_dimensions["B"].width = 30
    ws.column_dimensions["C"].width = 110
    ws.column_dimensions["D"].width = 45
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    lists = wb.create_sheet("themes")
    for label in LABELS:
        lists.append([label])
    dv = DataValidation(type="list", formula1=f"=themes!$A$1:$A${len(LABELS)}", allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"D2:D{N_REVIEW + 1}")
    ws.freeze_panes = "A2"
    wb.save(SHEET)
    print(f"Wrote {SHEET}. Fill in the my_theme column (dropdown), save, then run: score")


def score() -> None:
    ws = load_workbook(SHEET)["review"]
    mine = pd.DataFrame(ws.iter_rows(min_row=2, values_only=True),
                        columns=["complaint_id", "cfpb_issue", "narrative", "my_theme"])
    mine = mine.dropna(subset=["my_theme"])
    mine["my_code"] = mine["my_theme"].str[:3]
    ai = pd.DataFrame([json.loads(line) for line in TAGS.read_text(encoding="utf-8").splitlines() if line])
    merged = mine.merge(ai[["complaint_id", "theme_code", "confidence"]], on="complaint_id")
    merged["agree"] = merged["my_code"] == merged["theme_code"]
    merged.to_csv(RESULTS, index=False)
    print(f"Reviewed and tagged by AI: {len(merged)}")
    print(f"Agreement: {merged['agree'].mean():.0%}")
    print(merged.groupby("confidence")["agree"].agg(["count", "mean"]).to_string())


if __name__ == "__main__":
    {"make": make, "score": score}[sys.argv[1] if len(sys.argv) > 1 else "make"]()
