# Interview notes: Card Issuer Complaint Risk Monitor

## 30-second pitch
"I built a complaint risk monitoring dashboard on the CFPB's public complaint database, covering about 193,000 credit card complaints against 7 large US issuers from 2022 to November 2026. I used Python to process the 6 GB raw file, SQL to build a star schema with a risk-category mapping, and Power BI with DAX for the KPIs, trend analysis, root-cause Pareto and peer benchmarking. The headline finding: complaints rose 48% year on year, driven mainly by card companies not resolving purchase disputes, which grew 83%. That points to a dispute-handling process risk rather than a product issue."

## Resume bullets (pick 2)
- Built a 4-page Power BI risk dashboard on 193K CFPB credit card complaints (Python, SQL, DAX) with KPI tracking, emerging-risk detection, root-cause Pareto and peer benchmarking across 7 issuers
- Identified a 48% YoY rise in complaints driven by unresolved purchase disputes (+83%); the top 3 of 9 risk categories accounted for 61% of volume
- Resolved data-quality issues in regulator data (a 2023 category rename, the 2026 Discover/Capital One consolidation, incomplete recent periods) so trends and peer comparisons are like-for-like
- Automated executive commentary using dynamic DAX narratives that update with filters and data refreshes
- Classified 500 complaint narratives into 12 root-cause themes with an LLM (gpt-oss-120b, Groq API), showing that one CFPB category hid three distinct problems; validated with a blind manual review

## Questions you may be asked

**Why this dataset?**
Complaints are a key risk indicator for conduct and compliance risk, and regulators watch them directly. The data is real, public and current, so the findings can be defended. It's the same kind of signal a risk team tracks alongside Issues, OREs and RCSA results.

**How did you define "emerging risk"?**
Last 6 months vs the same 6 months a year earlier (`6M Change %`). Comparing the same months removes seasonality. Ranking by absolute change (not only %) stops small sub-issues with big percentages from dominating.

**Why does Discover show under Capital One?**
In the data, Discover's complaints stop in March 2026 and Capital One's jump in April 2026, consistent with Capital One's acquisition of Discover. Kept separate, Capital One would show a false spike and Discover a false −100%. I combined them so the trend is like-for-like, and labelled it clearly.

**Is American Express doing badly? Its relief rate is lowest.**
Not necessarily. Relief rate depends on the complaint mix and on whether a complaint had grounds for relief. Volumes also aren't normalized by portfolio size, because the data has no account counts. I'd treat it as a question to investigate (filter the dashboard to Amex and look at relief by category), not a conclusion. Timeliness is 99.6%, in line with peers.

**How does the "Key takeaways" text work?**
It's a DAX measure. `TOPN` finds the risk category and sub-issue with the largest 6-month increase, `FORMAT` turns the KPIs into text, and the measure joins them with line breaks. It recalculates with every filter, so selecting one issuer gives that issuer's takeaways.

**Explain one DAX measure in detail.** (Peer gap)
`Peer Avg Relief Rate % = CALCULATE([Relief Rate %], REMOVEFILTERS(dim_issuer))`. `REMOVEFILTERS` drops the issuer filter coming from the table row, so each row shows the all-issuer average. `Relief Gap vs Peers` is the issuer's rate minus that average.

**How would you take this further at Amex?**
1. Connect to internal Issues, OREs and RCSA data and link complaint themes to control failures
2. Normalize complaints by accounts or spend
3. Use an LLM to classify complaint narratives into root-cause themes
4. Set thresholds on emerging-risk growth and alert owners automatically

**How does the AI theme page work?**
The CFPB's categories say *what* a complaint is about, not *why* the customer is unhappy. I took a random sample of 500 complaint narratives and sent them to an LLM (gpt-oss-120b on Groq's free tier) in batches of 15, asking it to pick one of 12 fixed root-cause themes and give a confidence level. Temperature 0 and a fixed theme list keep it consistent. The script saves after every batch so it can resume if it hits a rate limit. It used about 145K tokens.

**How do you know the AI is right?**
I reviewed 50 complaints myself without seeing the AI's answers, then compared. [Fill in your agreement % here after scoring.] 90% of labels were high confidence; the disagreements were mostly borderline cases, e.g. an account restriction that could be "account frozen" or "poor customer service".

**Why only 500, and why July 2026?**
The CFPB stopped publishing narratives in its main download; the August 2026 archive has text for only 1 of 667,140 complaints, so July is the last full month. 500 fits in the free tier's daily limit and is enough to show the method; scaling up is a cost decision, not a technical one.

**Data quality: how did you know what to fix?**
I profiled the data before building anything: value counts per issue over time showed the 2023 rename, monthly counts per issuer showed the Discover cut-off, and the publication rules explained why recent weeks were incomplete.

## Numbers to remember
- 193,182 complaints · 7 issuers · Jan 2022 – Nov 2026
- 64,630 in the last 12 months, **+48%**
- Billing disputes: largest category, **+75%** (6-month growth)
- Unresolved purchase disputes: 5,330 → 9,776 (**+83%**)
- Top 3 categories = **61%** of complaints
- On time: **99.6%** · Relief: **30%** · Vulnerable customers: **18%**
- AI page: 500 narratives · 12 themes · top theme **fraud claim denied (81)** · billing disputes split 61 / 49 / 20
