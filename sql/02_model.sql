-- Step 2: Build the reporting model from the raw complaints table.
-- Run by scripts/02_export_model.py against data/cfpb_cards.db.
--
-- Scope decisions (documented in README):
--   * Credit cards only: general-purpose and store cards (prepaid, gift, payroll cards excluded)
--   * 8 large US card issuers as a peer group (credit bureaus excluded: they are not issuers)
--   * Discover is reported together with Capital One: Capital One acquired Discover in 2025
--     and Discover complaints stop after Mar 2026 while Capital One's jump from Apr 2026,
--     so keeping them apart would distort both issuers' trends.
--   * Complaints received 2022-01-01 to 2026-11-30 (last complete month)

DROP TABLE IF EXISTS dim_issuer;
DROP TABLE IF EXISTS map_company_issuer;
CREATE TABLE map_company_issuer (
    company      TEXT PRIMARY KEY,   -- exact name used by CFPB
    issuer       TEXT NOT NULL,      -- display name (several companies can map to one issuer)
    issuer_type  TEXT NOT NULL       -- business model, useful when comparing peers
);
INSERT INTO map_company_issuer VALUES
    ('AMERICAN EXPRESS COMPANY',              'American Express', 'Network + issuer'),
    ('CAPITAL ONE FINANCIAL CORPORATION',     'Capital One (incl. Discover)', 'Bank + network'),
    ('CITIBANK, N.A.',                        'Citi',             'Bank issuer'),
    ('JPMORGAN CHASE & CO.',                  'Chase',            'Bank issuer'),
    ('BANK OF AMERICA, NATIONAL ASSOCIATION', 'Bank of America',  'Bank issuer'),
    ('WELLS FARGO & COMPANY',                 'Wells Fargo',      'Bank issuer'),
    ('DISCOVER BANK',                         'Capital One (incl. Discover)', 'Bank + network'),
    ('SYNCHRONY FINANCIAL',                   'Synchrony',        'Store-card issuer');

-- Issuer dimension: one row per issuer, with the CFPB company names it covers
CREATE TABLE dim_issuer AS
SELECT issuer, issuer_type, GROUP_CONCAT(company, ' + ') AS cfpb_companies
FROM map_company_issuer
GROUP BY issuer, issuer_type;

-- Map CFPB issue names to risk categories.
-- The CFPB renamed some issues in Aug 2023 (e.g. "Problem with a credit reporting
-- company's investigation..." -> "Problem with a company's investigation..."),
-- so both old and new names map to the same category.
DROP TABLE IF EXISTS map_risk_category;
CREATE TABLE map_risk_category (issue TEXT PRIMARY KEY, risk_category TEXT NOT NULL);
INSERT INTO map_risk_category VALUES
    ('Problem with a purchase shown on your statement',                                 'Billing & transaction disputes'),
    ('Getting a credit card',                                                          'Account acquisition & approval'),
    ('Fees or interest',                                                               'Fees, interest & pricing'),
    ('Problem with a company''s investigation into an existing problem',               'Complaint & dispute handling'),
    ('Problem with a credit reporting company''s investigation into an existing problem','Complaint & dispute handling'),
    ('Closing your account',                                                           'Account closure & debanking'),
    ('Debanking',                                                                      'Account closure & debanking'),
    ('Problem when making payments',                                                   'Payments & collections'),
    ('Struggling to pay your bill',                                                    'Payments & collections'),
    ('Advertising and marketing, including promotional offers',                        'Marketing & disclosures'),
    ('Incorrect information on your report',                                           'Credit reporting accuracy'),
    ('Improper use of your report',                                                    'Credit reporting accuracy'),
    ('Unable to get your credit report or credit score',                               'Credit reporting accuracy'),
    ('Credit monitoring or identity theft protection services',                        'Credit reporting accuracy'),
    ('Problem with fraud alerts or security freezes',                                  'Credit reporting accuracy'),
    ('Trouble using your card',                                                        'Card usage & servicing'),
    ('Other features, terms, or problems',                                             'Card usage & servicing');

-- Issue dimension: one row per issue + sub-issue pair
DROP TABLE IF EXISTS dim_issue;
CREATE TABLE dim_issue AS
SELECT
    ROW_NUMBER() OVER (ORDER BY m.risk_category, p.issue, p.sub_issue) AS issue_key,
    COALESCE(m.risk_category, 'Other')  AS risk_category,
    p.issue,
    p.sub_issue
FROM (
    SELECT DISTINCT issue, COALESCE(sub_issue, '(none)') AS sub_issue
    FROM complaints
    WHERE sub_product IN ('General-purpose credit card or charge card', 'Store credit card')
) p
LEFT JOIN map_risk_category m ON m.issue = p.issue;

-- Fact table: one row per complaint
DROP VIEW IF EXISTS fact_complaints;
CREATE VIEW fact_complaints AS
SELECT
    CAST(c.complaint_id AS INTEGER)                                   AS complaint_id,
    c.date_received,
    c.date_sent,
    CAST(julianday(c.date_sent) - julianday(c.date_received) AS INTEGER) AS days_to_company,
    i.issuer,
    d.issue_key,
    CASE WHEN c.sub_product = 'Store credit card' THEN 'Store card' ELSE 'General-purpose card' END AS card_type,
    COALESCE(c.state, 'Unknown')                                      AS state,
    c.channel,
    c.company_response,
    CASE WHEN c.timely_response = 'Yes' THEN 1 ELSE 0 END             AS is_timely,
    CASE WHEN c.company_response LIKE 'Closed with%relief' THEN 1 ELSE 0 END AS is_relief,
    CASE WHEN c.company_response = 'Closed with monetary relief' THEN 1 ELSE 0 END AS is_monetary_relief,
    CASE WHEN c.company_response = 'In progress' THEN 1 ELSE 0 END    AS is_in_progress,
    CASE WHEN c.tags LIKE '%Older American%' THEN 1 ELSE 0 END        AS is_older_american,
    CASE WHEN c.tags LIKE '%Servicemember%' THEN 1 ELSE 0 END         AS is_servicemember
FROM complaints c
JOIN map_company_issuer i ON i.company = c.company
JOIN dim_issue  d ON d.issue = c.issue AND d.sub_issue = COALESCE(c.sub_issue, '(none)')
WHERE c.sub_product IN ('General-purpose credit card or charge card', 'Store credit card')
  AND c.date_received BETWEEN '2022-01-01' AND '2026-11-30';

-- ---------------------------------------------------------------------------
-- Analysis views (used to write the findings; the dashboard computes the same in DAX)
-- ---------------------------------------------------------------------------

-- Key risk indicators by issuer
DROP VIEW IF EXISTS v_issuer_kri;
CREATE VIEW v_issuer_kri AS
SELECT
    issuer,
    COUNT(*)                                       AS complaints,
    ROUND(100.0 * AVG(is_timely), 2)               AS pct_timely,
    ROUND(100.0 * AVG(is_relief), 1)               AS pct_relief,
    ROUND(100.0 * AVG(is_monetary_relief), 1)      AS pct_monetary_relief,
    ROUND(100.0 * AVG(is_older_american OR is_servicemember), 1) AS pct_vulnerable
FROM fact_complaints
GROUP BY issuer;

-- Emerging risks: sub-issues growing fastest, last 6 months vs the same 6 months a year earlier
DROP VIEW IF EXISTS v_emerging_risks;
CREATE VIEW v_emerging_risks AS
WITH windows AS (
    SELECT d.risk_category, d.issue, d.sub_issue,
           SUM(CASE WHEN f.date_received BETWEEN '2026-06-01' AND '2026-11-30' THEN 1 ELSE 0 END) AS last_6m,
           SUM(CASE WHEN f.date_received BETWEEN '2025-06-01' AND '2025-11-30' THEN 1 ELSE 0 END) AS prior_year_6m
    FROM fact_complaints f
    JOIN dim_issue d USING (issue_key)
    GROUP BY 1, 2, 3
)
SELECT *, last_6m - prior_year_6m AS change,
       ROUND(100.0 * (last_6m - prior_year_6m) / NULLIF(prior_year_6m, 0), 1) AS pct_change
FROM windows
WHERE prior_year_6m >= 100
ORDER BY change DESC;
