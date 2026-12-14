# Card Issuer Complaint Risk Monitor

A Power BI dashboard that tracks **consumer complaint risk** across 7 large US credit card issuers, built on public regulator data from the **CFPB Consumer Complaint Database** (Jan 2022 – Nov 2026, 193,182 complaints).

It answers the questions a risk or compliance reporting team asks every month:

- How is complaint volume trending, and how fast is it growing?
- Which risk themes are **emerging** (growing fastest)?
- What are the **root causes**, and which few categories drive most complaints?
- How does each issuer compare to its **peers** on key risk indicators (KRIs)?
- What do customers **actually write** in their complaints, beyond the CFPB's categories? (LLM theme tagging)

**Tools:** Python (pandas) · SQL (SQLite) · LLM classification (gpt-oss-120b via Groq API) · Power BI (DAX, Power Query, star-schema model) · Power BI Project format (PBIP/TMDL), so the whole report is version-controlled as text.

---

## Pages

| Page | What it shows |
|---|---|
| **1. Executive Summary** | 6 KPI cards, monthly trend, auto-generated "Key takeaways" written in DAX, volume and growth by risk category |
| **2. Trends & Emerging Risks** | Monthly trend by risk category; sub-issues ranked by growth (last 6 months vs the same months a year earlier); growth by issuer |
| **3. Root Cause Analysis** | Pareto of risk categories; drill-down matrix (category → issue → sub-issue); how complaints were closed; complaints by state |
| **4. Peer Benchmark** | KRI table by issuer; relief rate vs peer average; response mix by issuer |
| **5. AI Theme Analysis** | 500 complaint narratives tagged by an LLM with a root-cause theme; themes vs CFPB categories heatmap; example complaints |

![Executive summary](docs/screenshots/1_executive_summary.jpg)
![Trends & emerging risks](docs/screenshots/2_trends_emerging_risks.jpg)
![Root cause analysis](docs/screenshots/3_root_cause.jpg)
![Peer benchmark](docs/screenshots/4_peer_benchmark.jpg)
![AI theme analysis](docs/screenshots/5_ai_themes.jpg)

---

## Key findings (data through 30 Nov 2026)

1. **Complaint volume is rising fast.** 64,630 complaints in the last 12 months, **+48%** vs the prior 12 months. The monthly trend roughly tripled between 2022 and late 2026.
2. **Billing disputes are the main and fastest-growing risk.** *Billing & transaction disputes* is the largest category (59,625 complaints) and grew **+75%** in Jun–Nov 2026 vs Jun–Nov 2025.
3. **The single biggest driver is unresolved purchase disputes.** "Credit card company isn't resolving a dispute about a purchase on your statement" rose from 5,330 to 9,776 complaints (**+83%**). That points to dispute-handling capacity or process, not new product issues.
4. **Two newer themes to watch:** problems with **rewards** (+111%) and **not receiving advertised promotional terms** (+82%), both conduct and disclosure risks.
5. **Concentration:** the top 3 of 9 risk categories account for **~61%** of all complaints (Pareto), so fixing a few processes would address most of the volume.
6. **Response quality varies more than timeliness does.** Every issuer answers ~98–100% of complaints on time, but relief rates range from **23% to 46%**. Citi (+16.0 pts) and Bank of America (+11.8 pts) close far more complaints with relief than the peer average. American Express (−7.3 pts) and Chase (−7.2 pts) are lowest.
7. **Vulnerable customers:** 18% of complaints are tagged Older American or Servicemember, a conduct-risk KRI regulators watch closely.

### AI theme analysis (500 narratives, July 2026)

8. **One CFPB category hides three different problems.** Inside *Billing & transaction disputes*, the LLM separated disputes **reversed with no explanation** (61), **fraud claims denied** (49) and disputes **slow or unresolved** (20). Each needs a different fix: communication, fraud review, or capacity.
9. **Denied fraud claims are the most common root cause** (81 of 500, 16%), and the top theme for Chase, Bank of America and Wells Fargo.
10. **Synchrony stands out:** its top theme is **unexpected fees or interest**, consistent with a store-card business.

> **Reading these numbers responsibly:** counts are **not adjusted for portfolio size** (the CFPB data has no account counts), so compare **rates**, not volumes. A lower relief rate is not automatically worse: it can reflect a different complaint mix, or complaints that had no basis for relief.

---

## Data quality decisions

Real data needed cleaning before it could be trusted. Each of these was found during analysis:

| Issue found | Decision |
|---|---|
| **The CFPB renamed complaint categories in Aug 2023** (e.g. *"Problem with a credit reporting company's investigation…"* became *"Problem with a company's investigation…"*) | Mapped old and new names to the same **risk category** (`sql/02_model.sql`), so trends don't break at the rename |
| **Discover's complaints stop in Mar 2026 while Capital One's jump from Apr 2026**, consistent with Capital One's acquisition of Discover | Reported together as **"Capital One (incl. Discover)"**. Kept apart, Capital One looked like it had a sudden spike and Discover showed a false −100% |
| **Recent complaints are incomplete.** The CFPB publishes a complaint after the company responds or after 15 days | Cut the data at **30 Nov 2026**, the last complete month |
| **Prepaid, gift and payroll cards share the "credit card" product label** | Kept only general-purpose and store credit cards |
| **Credit bureaus (Equifax, TransUnion, Experian) appear in credit card complaints** | Excluded: they are not card issuers |
| **Consumer complaint narratives are no longer in the public download.** The CFPB moved them to an archive, and the Aug 2026 archive file has text for only 1 of 667,140 complaints | Used the **July 2026** archive file, the last month with narratives in volume (1,222 for our 7 issuers), and took a fixed random sample of 500 |
| **LLM labels can be wrong** | Fixed list of 12 themes, temperature 0, a confidence score per label, and a blind 50-complaint manual review (`scripts/06_review_sheet.py`) to measure agreement |

---

## Data model

Star schema, built in SQL and loaded into Power BI as CSV:

```
                 dim_date (DAX calendar)
                        │
dim_issuer ──── fact_complaints ──── dim_issue
 (7 issuers)    (193,182 rows)      (63 issue/sub-issue pairs → 9 risk categories)
```

- **fact_complaints:** one row per complaint, with 0/1 flags (`is_timely`, `is_relief`, `is_monetary_relief`, `is_older_american`, `is_servicemember`) so rates are simple averages
- **dim_issue:** CFPB issue and sub-issue mapped to a **risk category**
- **dim_issuer:** display name, business type, and which CFPB company names it covers
- **dim_date:** calculated in DAX from the fact table's date range and marked as the date table

### Key DAX measures

| Measure | What it does |
|---|---|
| `Complaints L12M` / `L12M YoY %` | Last 12 complete months vs the 12 before, anchored to the last date in the data (`EOMONTH` + `DATESBETWEEN`), so it doesn't depend on today's date |
| `Complaints L6M` / `6M Change %` | Last 6 months vs **the same 6 months a year earlier**, which removes seasonality from the "emerging risk" ranking |
| `Relief Rate %`, `Timely Response %` | `DIVIDE(SUM(flag), [Complaints])`: share of complaints with that outcome |
| `Peer Avg Relief Rate %` / `Relief Gap vs Peers` | `REMOVEFILTERS(dim_issuer)` gives the peer average in any filter context, and the gap is the issuer minus peers |
| `Vulnerable Customer %` | `KEEPFILTERS` + `FILTER` over the two tag flags (Older American **or** Servicemember) |
| `Pareto Cumulative %` | Ranks categories by volume within `ALLSELECTED` and sums everything at or above the current one |
| `Executive Narrative` | Builds the "Key takeaways" text from other measures (`TOPN` finds the fastest-growing category and sub-issue), so the story updates when filters or data change |

---

## Project structure

```
data/raw/complaints.csv.zip      CFPB download (not committed: 378 MB)
data/cfpb_cards.db               SQLite: credit card complaints since 2022 (not committed)
data/model/*.csv                 model tables loaded by Power BI (not committed)
scripts/01_build_db.py           Reads the 6 GB CSV in chunks → filters credit card complaints → SQLite
sql/02_model.sql                 Scope rules, risk-category mapping, star schema, analysis views
scripts/02_export_model.py       Runs the SQL, exports model tables, prints KRI and emerging-risk checks
scripts/03_build_pbip.py         Generates the Power BI project (TMDL model + PBIR report pages)
scripts/04_sample_narratives.py  Samples 500 narratives from the CFPB July 2026 archive
scripts/05_tag_themes.py         Tags each narrative with a root-cause theme (Groq API, resumable, free tier)
scripts/06_review_sheet.py       Blind manual-review sheet, then scores agreement with the AI
scripts/07_export_ai.py          Exports AI tables for Power BI
data/ai/                         Sample, AI tags (tags.jsonl) and review sheet
powerbi/CFPB Complaint Risk Monitor.pbip   ← open this in Power BI Desktop
docs/screenshots/                Page screenshots
```

## How to rebuild from scratch

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
curl.exe -o data\raw\complaints.csv.zip https://files.consumerfinance.gov/ccdb/complaints.csv.zip
.venv\Scripts\python scripts\01_build_db.py
.venv\Scripts\python scripts\02_export_model.py
.venv\Scripts\python scripts\07_export_ai.py
.venv\Scripts\python scripts\03_build_pbip.py
```

The AI tags are committed in `data/ai/tags.jsonl`, so you don't need an API key to rebuild. To re-tag from scratch, download the [July 2026 narratives archive](https://files.consumerfinance.gov/f/documents/CCDB_Export_20_July_2026.zip) into `data\raw\narratives\`, set a free Groq key (`setx GROQ_API_KEY "..."`), then run `04_sample_narratives.py` and `05_tag_themes.py` before `07_export_ai.py`.

Then open `powerbi\CFPB Complaint Risk Monitor.pbip` and click **Refresh**. If the project folder has moved, update the `DataFolder` parameter (Transform data → Manage parameters) to point at `data\model\`.

## Next steps

- **Scale the AI tagging** from 500 to all archived narratives, and track theme trends over time
- **Normalize by portfolio size:** complaints per $1B of card receivables, using issuers' public filings
- **Alerting:** flag any sub-issue whose month-on-month growth exceeds a set threshold

*Source: [CFPB Consumer Complaint Database](https://www.consumerfinance.gov/data-research/consumer-complaints/). Complaints are not verified by the CFPB, and the database is not a statistical sample.*
