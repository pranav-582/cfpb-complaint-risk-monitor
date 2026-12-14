"""Step 3: Generate the Power BI project (PBIP) for the dashboard.

Writes powerbi/CFPB Complaint Risk Monitor.pbip with:
  * a semantic model in TMDL (tables, relationships, DAX measures)
  * a report in PBIR (pages and visuals as JSON)

Open the .pbip file in Power BI Desktop and click Refresh to load the CSVs
from data/model/ (made by 02_export_model.py).

Run:  .venv/Scripts/python scripts/03_build_pbip.py
"""
import json
import shutil
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "CFPB Complaint Risk Monitor"
OUT = ROOT / "powerbi"
SM = OUT / f"{NAME}.SemanticModel"
RP = OUT / f"{NAME}.Report"
DATA_FOLDER = str(ROOT / "data" / "model") + "\\"
PBI_BIN = Path(r"C:\Program Files\Microsoft Power BI Desktop\bin")
BASE_THEME = "Fluent2-CY26SU11"

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/"
S_VISUAL = SCHEMA + "item/report/definition/visualContainer/2.15.0/schema.json"
S_PAGE = SCHEMA + "item/report/definition/page/2.1.0/schema.json"
S_PAGES = SCHEMA + "item/report/definition/pagesMetadata/1.1.0/schema.json"
S_REPORT = SCHEMA + "item/report/definition/report/3.4.0/schema.json"
S_VERSION = SCHEMA + "item/report/definition/versionMetadata/1.0.0/schema.json"

NAVY = "#1F3A5F"
FACT = "fact_complaints"


def tag(*parts: str) -> str:
    """Stable lineage tag, so regenerating doesn't create new IDs."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "cfpb/" + "/".join(parts)))


def write(path: Path, content) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not isinstance(content, str):
        content = json.dumps(content, indent=2)
    path.write_text(content, encoding="utf-8", newline="\n")


# =============================================================================
# Semantic model (TMDL)
# =============================================================================
T = "\t"

# name, dataType, extra properties
FACT_COLUMNS = [
    ("complaint_id", "int64", {"formatString": "0", "summarizeBy": "none"}),
    ("date_received", "dateTime", {"formatString": "yyyy-mm-dd", "summarizeBy": "none"}),
    ("date_sent", "dateTime", {"formatString": "yyyy-mm-dd", "summarizeBy": "none"}),
    ("days_to_company", "int64", {"formatString": "0", "summarizeBy": "none"}),
    ("issuer", "string", {"summarizeBy": "none", "isHidden": True}),
    ("issue_key", "int64", {"formatString": "0", "summarizeBy": "none", "isHidden": True}),
    ("card_type", "string", {"summarizeBy": "none"}),
    ("state", "string", {"summarizeBy": "none"}),
    ("channel", "string", {"summarizeBy": "none"}),
    ("company_response", "string", {"summarizeBy": "none"}),
    ("is_timely", "int64", {"formatString": "0", "summarizeBy": "sum", "isHidden": True}),
    ("is_relief", "int64", {"formatString": "0", "summarizeBy": "sum", "isHidden": True}),
    ("is_monetary_relief", "int64", {"formatString": "0", "summarizeBy": "sum", "isHidden": True}),
    ("is_in_progress", "int64", {"formatString": "0", "summarizeBy": "sum", "isHidden": True}),
    ("is_older_american", "int64", {"formatString": "0", "summarizeBy": "sum", "isHidden": True}),
    ("is_servicemember", "int64", {"formatString": "0", "summarizeBy": "sum", "isHidden": True}),
]
ISSUER_COLUMNS = [
    ("issuer", "string", {"summarizeBy": "none"}),
    ("issuer_type", "string", {"summarizeBy": "none"}),
    ("cfpb_companies", "string", {"summarizeBy": "none"}),
]
ISSUE_COLUMNS = [
    ("issue_key", "int64", {"formatString": "0", "summarizeBy": "none", "isHidden": True}),
    ("risk_category", "string", {"summarizeBy": "none"}),
    ("issue", "string", {"summarizeBy": "none"}),
    ("sub_issue", "string", {"summarizeBy": "none"}),
]
MODEL_DIR = ROOT / "data" / "model"
HAS_AI = (MODEL_DIR / "ai_themes.csv").exists()
HAS_REVIEW = (MODEL_DIR / "ai_review.csv").exists()
AI = "ai_themes"
AI_COLUMNS = [
    ("complaint_id", "int64", {"formatString": "0", "summarizeBy": "none"}),
    ("issuer", "string", {"summarizeBy": "none", "isHidden": True}),
    ("risk_category", "string", {"summarizeBy": "none"}),
    ("issue", "string", {"summarizeBy": "none"}),
    ("sub_issue", "string", {"summarizeBy": "none"}),
    ("theme_code", "string", {"summarizeBy": "none"}),
    ("theme_short", "string", {"summarizeBy": "none", "sortByColumn": "theme_code"}),
    ("theme", "string", {"summarizeBy": "none"}),
    ("confidence", "string", {"summarizeBy": "none"}),
    ("excerpt", "string", {"summarizeBy": "none"}),
]
AI_REVIEW_COLUMNS = [
    ("complaint_id", "int64", {"formatString": "0", "summarizeBy": "none"}),
    ("agree", "int64", {"formatString": "0", "summarizeBy": "none"}),
]
AI_MEASURES = [
    ("AI Tagged Complaints", "AI themes", "#,0", "COUNTROWS ( ai_themes )"),
    ("AI Themes Found", "AI themes", "0", "DISTINCTCOUNT ( ai_themes[theme_code] )"),
    ("AI Theme Share %", "AI themes", "0.0%", """
DIVIDE (
    [AI Tagged Complaints],
    CALCULATE ( [AI Tagged Complaints], REMOVEFILTERS ( ai_themes[theme_code], ai_themes[theme_short], ai_themes[theme] ) )
)"""),
    ("AI High Confidence %", "AI themes", "0%",
     "DIVIDE ( CALCULATE ( [AI Tagged Complaints], ai_themes[confidence] = \"high\" ), [AI Tagged Complaints] )"),
]
if HAS_REVIEW:
    AI_MEASURES.append(("AI Review Agreement %", "AI themes", "0%", "AVERAGE ( ai_review[agree] )"))

M_TYPES = {"int64": "Int64.Type", "dateTime": "type date", "string": "type text"}

# (name, folder, format, DAX)
MEASURES = [
    ("Complaints", "Volume", "#,0", "COUNTROWS ( fact_complaints )"),
    ("Data End Date", "Volume", "d mmm yyyy", "CALCULATE ( MAX ( dim_date[Date] ), REMOVEFILTERS ( dim_date ) )"),
    ("Complaints L12M", "Volume", "#,0", """
VAR EndDate = [Data End Date]
RETURN
    CALCULATE ( [Complaints], DATESBETWEEN ( dim_date[Date], EOMONTH ( EndDate, -12 ) + 1, EndDate ) )"""),
    ("Complaints Prior 12M", "Volume", "#,0", """
VAR EndDate = [Data End Date]
RETURN
    CALCULATE ( [Complaints], DATESBETWEEN ( dim_date[Date], EOMONTH ( EndDate, -24 ) + 1, EOMONTH ( EndDate, -12 ) ) )"""),
    ("L12M YoY %", "Volume", "+0.0%;-0.0%;0.0%",
     "DIVIDE ( [Complaints L12M] - [Complaints Prior 12M], [Complaints Prior 12M] )"),
    ("Share of Peer Complaints %", "Volume", "0.0%",
     "DIVIDE ( [Complaints], CALCULATE ( [Complaints], REMOVEFILTERS ( dim_issuer ) ) )"),

    ("Timely Response %", "Response quality", "0.00%", "DIVIDE ( SUM ( fact_complaints[is_timely] ), [Complaints] )"),
    ("Untimely Responses", "Response quality", "#,0", "[Complaints] - SUM ( fact_complaints[is_timely] )"),
    ("Relief Rate %", "Response quality", "0.0%", "DIVIDE ( SUM ( fact_complaints[is_relief] ), [Complaints] )"),
    ("Monetary Relief Rate %", "Response quality", "0.0%",
     "DIVIDE ( SUM ( fact_complaints[is_monetary_relief] ), [Complaints] )"),
    ("Peer Avg Relief Rate %", "Response quality", "0.0%", "CALCULATE ( [Relief Rate %], REMOVEFILTERS ( dim_issuer ) )"),
    ("Relief Gap vs Peers", "Response quality", "+0.0%;-0.0%;0.0%", "[Relief Rate %] - [Peer Avg Relief Rate %]"),
    ("Vulnerable Customer %", "Conduct risk", "0.0%", """
DIVIDE (
    CALCULATE (
        [Complaints],
        KEEPFILTERS (
            FILTER (
                ALL ( fact_complaints[is_older_american], fact_complaints[is_servicemember] ),
                fact_complaints[is_older_american] = 1 || fact_complaints[is_servicemember] = 1
            )
        )
    ),
    [Complaints]
)"""),

    ("Complaints L6M", "Emerging risk", "#,0", """
VAR EndDate = [Data End Date]
RETURN
    CALCULATE ( [Complaints], DATESBETWEEN ( dim_date[Date], EOMONTH ( EndDate, -6 ) + 1, EndDate ) )"""),
    ("Complaints L6M Prior Year", "Emerging risk", "#,0", """
VAR EndDate = [Data End Date]
RETURN
    CALCULATE ( [Complaints], DATESBETWEEN ( dim_date[Date], EOMONTH ( EndDate, -18 ) + 1, EOMONTH ( EndDate, -12 ) ) )"""),
    ("6M Change", "Emerging risk", "+#,0;-#,0;0", "[Complaints L6M] - [Complaints L6M Prior Year]"),
    ("6M Change %", "Emerging risk", "+0.0%;-0.0%;0.0%", "DIVIDE ( [6M Change], [Complaints L6M Prior Year] )"),

    ("Pareto Cumulative %", "Root cause", "0%", """
VAR CurrentCount = [Complaints]
VAR AllIssues =
    ADDCOLUMNS ( ALLSELECTED ( dim_issue[risk_category] ), "@count", [Complaints] )
VAR RunningTotal =
    SUMX ( FILTER ( AllIssues, [@count] >= CurrentCount ), [@count] )
RETURN
    DIVIDE ( RunningTotal, SUMX ( AllIssues, [@count] ) )"""),

    ("Executive Narrative", "Narrative", None, """
VAR TopCategory =
    MAXX (
        TOPN ( 1, ADDCOLUMNS ( VALUES ( dim_issue[risk_category] ), "@chg", [6M Change] ), [@chg], DESC ),
        dim_issue[risk_category]
    )
VAR TopSubIssue =
    MAXX (
        TOPN (
            1,
            ADDCOLUMNS ( FILTER ( VALUES ( dim_issue[sub_issue] ), dim_issue[sub_issue] <> "(none)" ), "@chg", [6M Change] ),
            [@chg], DESC
        ),
        dim_issue[sub_issue]
    )
VAR NL = UNICHAR ( 10 )
RETURN
    "• " & FORMAT ( [Complaints L12M], "#,0" ) & " complaints in the last 12 months ("
        & FORMAT ( [L12M YoY %], "+0%;-0%" ) & " vs the prior 12 months)." & NL
    & "• Fastest-growing risk area (last 6 months vs a year earlier): " & TopCategory & "." & NL
    & "• Biggest single driver: " & TopSubIssue & "." & NL
    & "• " & FORMAT ( [Relief Rate %], "0%" ) & " of complaints closed with relief; "
        & FORMAT ( [Timely Response %], "0.0%" ) & " answered on time.\""""),
    ("Data Through Label", "Narrative", None, "\"Data through \" & FORMAT ( [Data End Date], \"d mmm yyyy\" )"),
]


def column_tmdl(name, dtype, props, calculated=False):
    lines = [f"{T}column {name}", f"{T*2}dataType: {dtype}"]
    for k, v in props.items():
        if v is True:
            lines.append(f"{T*2}{k}")
        else:
            lines.append(f"{T*2}{k}: {v}")
    lines.append(f"{T*2}lineageTag: {tag('col', name, dtype)}")
    if calculated:
        lines.append(f"{T*2}isNameInferred")
        lines.append(f"{T*2}sourceColumn: [{name}]")
    else:
        lines.append(f"{T*2}sourceColumn: {name}")
    return "\n".join(lines) + "\n"


def csv_partition(table, columns):
    types = ", ".join(f'{{"{c}", {M_TYPES[t]}}}' for c, t, _ in columns)
    m = [
        "let",
        f'    Source = Csv.Document(File.Contents(DataFolder & "{table}.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
        "    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
        f"    Typed = Table.TransformColumnTypes(Promoted, {{{types}}})",
        "in",
        "    Typed",
    ]
    body = "\n".join(f"{T*4}{line}" for line in m)
    return f"{T}partition {table} = m\n{T*2}mode: import\n{T*2}source =\n{body}\n"


def quote(name):
    return "'" + name.replace("'", "''") + "'"


def measure_tmdl(name, folder, fmt, dax):
    dax = dax.strip("\n")
    if "\n" in dax:
        body = "\n".join(f"{T*3}{line}" for line in dax.split("\n"))
        head = f"{T}measure {quote(name)} = ```\n{body}\n{T*3}```\n"
    else:
        head = f"{T}measure {quote(name)} = {dax}\n"
    lines = [head.rstrip("\n")]
    if fmt:
        lines.append(f"{T*2}formatString: {fmt}")
    lines.append(f"{T*2}displayFolder: {folder}")
    lines.append(f"{T*2}lineageTag: {tag('measure', name)}")
    return "\n".join(lines) + "\n"


def build_model():
    d = SM / "definition"
    write(SM / "definition.pbism", {
        "$schema": SCHEMA + "item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2",
        "settings": {},
    })
    write(d / "database.tmdl", "database\n\tcompatibilityLevel: 1600\n")
    write(d / "model.tmdl", "\n".join([
        "model Model",
        "\tculture: en-US",
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tsourceQueryCulture: en-US",
        "\tdataAccessOptions",
        "\t\tlegacyRedirects",
        "\t\treturnErrorValuesAsNull",
        "",
        "annotation __PBI_TimeIntelligenceEnabled = 0",
        "",
        'annotation PBI_QueryOrder = ["DataFolder","fact_complaints","dim_issuer","dim_issue"'
        + (',"ai_themes"' if HAS_AI else "") + (',"ai_review"' if HAS_REVIEW else "") + ']',
        "",
        "ref table fact_complaints",
        "ref table dim_issuer",
        "ref table dim_issue",
        "ref table dim_date",
        *(["ref table ai_themes"] if HAS_AI else []),
        *(["ref table ai_review"] if HAS_REVIEW else []),
        "",
        "ref cultureInfo en-US",
        "",
    ]))
    write(d / "cultures" / "en-US.tmdl", "cultureInfo en-US\n")
    write(d / "expressions.tmdl",
          f'expression DataFolder = "{DATA_FOLDER}" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]\n'
          f"\tlineageTag: {tag('expr', 'DataFolder')}\n\n"
          "\tannotation PBI_ResultType = Text\n")

    # Fact table with all measures
    parts = [f"table {FACT}\n\tlineageTag: {tag('table', FACT)}\n"]
    parts += [measure_tmdl(*m) for m in MEASURES]
    parts += [column_tmdl(*c) for c in FACT_COLUMNS]
    parts.append(csv_partition(FACT, FACT_COLUMNS))
    write(d / "tables" / f"{FACT}.tmdl", "\n".join(parts))

    for table, cols in [("dim_issuer", ISSUER_COLUMNS), ("dim_issue", ISSUE_COLUMNS)]:
        parts = [f"table {table}\n\tlineageTag: {tag('table', table)}\n"]
        parts += [column_tmdl(*c).replace(tag("col", c[0], c[1]), tag("col", table, c[0])) for c in cols]
        parts.append(csv_partition(table, cols))
        write(d / "tables" / f"{table}.tmdl", "\n".join(parts))

    # Date table, built in DAX from the range of the fact data
    date_dax = """ADDCOLUMNS (
    CALENDAR ( DATE ( YEAR ( MIN ( fact_complaints[date_received] ) ), 1, 1 ), EOMONTH ( MAX ( fact_complaints[date_received] ), 0 ) ),
    "Year", YEAR ( [Date] ),
    "Month Start", DATE ( YEAR ( [Date] ), MONTH ( [Date] ), 1 ),
    "Month", FORMAT ( [Date], "mmm yyyy" ),
    "Quarter", "Q" & QUARTER ( [Date] ) & " " & YEAR ( [Date] )
)"""
    date_cols = [
        ("Date", "dateTime", {"isKey": True, "formatString": "yyyy-mm-dd", "summarizeBy": "none"}),
        ("Year", "int64", {"formatString": "0", "summarizeBy": "none"}),
        ("'Month Start'", "dateTime", {"formatString": "mmm yyyy", "summarizeBy": "none"}),
        ("Month", "string", {"summarizeBy": "none", "sortByColumn": "'Month Start'"}),
        ("Quarter", "string", {"summarizeBy": "none"}),
    ]
    parts = [f"table dim_date\n\tdataCategory: Time\n\tlineageTag: {tag('table', 'dim_date')}\n"]
    for name, dtype, props in date_cols:
        col = column_tmdl(name, dtype, props, calculated=True)
        col = col.replace("sourceColumn: ['Month Start']", "sourceColumn: [Month Start]")
        parts.append(col)
    body = "\n".join(f"{T*3}{line}" for line in date_dax.split("\n"))
    parts.append(f"\tpartition dim_date = calculated\n\t\tmode: import\n\t\tsource = ```\n{body}\n\t\t\t```\n")
    write(d / "tables" / "dim_date.tmdl", "\n".join(parts))

    if HAS_AI:
        parts = [f"table {AI}\n\tlineageTag: {tag('table', AI)}\n"]
        parts += [measure_tmdl(*m) for m in AI_MEASURES]
        parts += [column_tmdl(*c).replace(tag("col", c[0], c[1]), tag("col", AI, c[0])) for c in AI_COLUMNS]
        parts.append(csv_partition(AI, AI_COLUMNS))
        write(d / "tables" / f"{AI}.tmdl", "\n".join(parts))
    if HAS_REVIEW:
        parts = [f"table ai_review\n\tlineageTag: {tag('table', 'ai_review')}\n"]
        parts += [column_tmdl(*c).replace(tag("col", c[0], c[1]), tag("col", "ai_review", c[0])) for c in AI_REVIEW_COLUMNS]
        parts.append(csv_partition("ai_review", AI_REVIEW_COLUMNS))
        write(d / "tables" / "ai_review.tmdl", "\n".join(parts))

    rels = [
        ("fact_complaints.date_received", "dim_date.Date"),
        ("fact_complaints.issuer", "dim_issuer.issuer"),
        ("fact_complaints.issue_key", "dim_issue.issue_key"),
    ]
    if HAS_AI:
        rels.append(("ai_themes.issuer", "dim_issuer.issuer"))
    write(d / "relationships.tmdl", "\n".join(
        f"relationship {tag('rel', a, b)}\n\tfromColumn: {a}\n\ttoColumn: {b}\n" for a, b in rels))


# =============================================================================
# Report (PBIR)
# =============================================================================
def lit(v):
    if isinstance(v, bool):
        return {"expr": {"Literal": {"Value": "true" if v else "false"}}}
    if isinstance(v, (int, float)):
        return {"expr": {"Literal": {"Value": f"{v}D"}}}
    return {"expr": {"Literal": {"Value": "'" + str(v).replace("'", "''") + "'"}}}


def color(hex_):
    return {"solid": {"color": lit(hex_)}}


def props(**kw):
    return {k: (v if isinstance(v, dict) and ("solid" in v or "expr" in v) else lit(v)) for k, v in kw.items()}


def fld(entity, prop, measure=False):
    kind = "Measure" if measure else "Column"
    return {kind: {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def M(prop, label=None):
    return ("m", FACT, prop, label)


def MA(prop, label=None):
    return ("m", AI, prop, label)


def C(entity, prop, label=None):
    return ("c", entity, prop, label)


def proj(f):
    kind, entity, prop, label = f
    p = {"field": fld(entity, prop, kind == "m"), "queryRef": f"{entity}.{prop}", "nativeQueryRef": label or prop}
    if label:
        p["displayName"] = label
    return p


class Page:
    def __init__(self, name, display, height=720):
        self.name, self.display, self.visuals, self.height = name, display, [], height

    def add(self, name, vtype, x, y, w, h, roles=None, title=None, sort=None, objects=None, container=None):
        z = (len(self.visuals) + 1) * 1000
        visual = {"visualType": vtype, "drillFilterOtherVisuals": True}
        if roles:
            visual["query"] = {"queryState": {r: {"projections": [proj(f) for f in fs]} for r, fs in roles.items()}}
            if sort:
                f, direction = sort
                visual["query"]["sortDefinition"] = {
                    "sort": [{"field": fld(f[1], f[2], f[0] == "m"), "direction": direction}],
                    "isDefaultSort": True,
                }
        if objects:
            visual["objects"] = objects
        vco = dict(container or {})
        if title:
            vco["title"] = [{"properties": props(show=True, text=title, fontSize=11, bold=True)}]
        elif "title" not in vco:
            vco["title"] = [{"properties": props(show=False)}]
        vco.setdefault("subTitle", [{"properties": props(show=False)}])
        visual["visualContainerObjects"] = vco
        self.visuals.append({
            "$schema": S_VISUAL,
            "name": name,
            "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z},
            "visual": visual,
        })


def text_box(page, name, x, y, w, h, runs, bg=None):
    """runs: list of paragraphs, each a list of (text, style dict)."""
    paragraphs = [{"textRuns": [{"value": t, "textStyle": s} for t, s in para]} for para in runs]
    container = {}
    if bg:
        container["background"] = [{"properties": props(show=True, color=color(bg), transparency=0)}]
        container["border"] = [{"properties": props(show=False)}]
    page.add(name, "textbox", x, y, w, h,
             objects={"general": [{"properties": {"paragraphs": paragraphs}}]}, container=container)


def header(page, title, subtitle):
    text_box(page, "header", 0, 0, 1280, 64, [
        [(title, {"fontWeight": "bold", "fontSize": "18pt", "color": "#FFFFFF"})],
        [(subtitle, {"fontSize": "10pt", "color": "#D6E0EE"})],
    ], bg=NAVY)


def slicer(page, name, x, y, w, field, label):
    page.add(name, "slicer", x, y, w, 56, roles={"Values": [field]},
             objects={"data": [{"properties": props(mode="Dropdown")}],
                      "header": [{"properties": props(show=True, text=label, fontSize=9)}]})


def kpi(page, name, x, y, w, measure, label, size=22):
    page.add(name, "card", x, y, w, 90, roles={"Values": [M(measure, label)]},
             objects={"labels": [{"properties": props(fontSize=size, color=color(NAVY))}],
                      "categoryLabels": [{"properties": props(show=True, fontSize=10)}]})


def bar(page, name, vtype, x, y, w, h, category, values, title, series=None, sort_by=None, desc=True,
        labels=True, units=0):
    roles = {"Category": [category], "Y": values}
    if series:
        roles["Series"] = [series]
    objects = {"categoryAxis": [{"properties": props(fontSize=8)}]}
    if labels:
        objects["labels"] = [{"properties": props(show=True, fontSize=8, labelDisplayUnits=units)}]
        objects["valueAxis"] = [{"properties": props(show=False)}]
    sort = (sort_by, "Descending" if desc else "Ascending") if sort_by else None
    page.add(name, vtype, x, y, w, h, roles=roles, title=title, sort=sort, objects=objects)


ISSUER = C("dim_issuer", "issuer", "Issuer")
CATEGORY = C("dim_issue", "risk_category", "Risk category")
SUBTITLE = ("CFPB Consumer Complaint Database · credit card complaints against 7 large US card issuers "
            "(Discover reported with Capital One) · Jan 2022 – Nov 2026")


def build_pages():
    pages = []

    # ---------------- Page 1: Executive summary ----------------
    p = Page("executive_summary", "Executive Summary")
    header(p, "Card Issuer Complaint Risk Monitor — Executive Summary", SUBTITLE)
    slicer(p, "slicer_issuer", 20, 72, 240, ISSUER, "Issuer")
    slicer(p, "slicer_cardtype", 272, 72, 220, C(FACT, "card_type", "Card type"), "Card type")
    p.add("data_through", "card", 1040, 72, 220, 56, roles={"Values": [M("Data Through Label")]},
          objects={"labels": [{"properties": props(fontSize=10, color=color("#605E5C"))}],
                   "categoryLabels": [{"properties": props(show=False)}]})
    cards = [
        ("Complaints L12M", "Complaints (last 12 months)"),
        ("L12M YoY %", "Change vs prior 12 months"),
        ("Timely Response %", "Answered on time"),
        ("Relief Rate %", "Closed with relief"),
        ("Monetary Relief Rate %", "Closed with monetary relief"),
        ("Vulnerable Customer %", "Older Americans & servicemembers"),
    ]
    for i, (m, label) in enumerate(cards):
        kpi(p, f"kpi_{i + 1}", 20 + i * 208, 136, 200, m, label)
    p.add("trend_monthly", "lineChart", 20, 236, 700, 210,
          roles={"Category": [C("dim_date", "Month Start", "Month")], "Y": [M("Complaints")]},
          title="Monthly complaints")
    p.add("narrative", "card", 732, 236, 528, 210, roles={"Values": [M("Executive Narrative", "Key takeaways")]},
          title="Key takeaways (generated from the data)",
          objects={"labels": [{"properties": props(fontSize=10, color=color("#252423"), wordWrap=True)}],
                   "categoryLabels": [{"properties": props(show=False)}]})
    bar(p, "bar_category_l12m", "clusteredBarChart", 20, 456, 620, 254, CATEGORY,
        [M("Complaints L12M", "Complaints (last 12 months)")], "Complaints by risk category — last 12 months",
        sort_by=M("Complaints L12M"))
    bar(p, "bar_category_change", "clusteredBarChart", 652, 456, 608, 254, CATEGORY,
        [M("6M Change %", "Change")], "Growth by risk category — last 6 months vs same period a year earlier",
        sort_by=M("6M Change %"))
    pages.append(p)

    # ---------------- Page 2: Trends & emerging risks ----------------
    p = Page("trends_emerging_risks", "Trends & Emerging Risks")
    header(p, "Trends & Emerging Risks", "Which complaint themes are growing fastest? Last 6 months (Jun–Nov 2026) vs the same months in 2025")
    slicer(p, "slicer_issuer", 20, 72, 240, ISSUER, "Issuer")
    slicer(p, "slicer_category", 272, 72, 260, CATEGORY, "Risk category")
    p.add("trend_by_category", "lineChart", 20, 138, 1240, 220,
          roles={"Category": [C("dim_date", "Month Start", "Month")], "Y": [M("Complaints")], "Series": [CATEGORY]},
          title="Monthly complaints by risk category")
    p.add("table_emerging", "tableEx", 20, 370, 820, 340,
          roles={"Values": [
              C("dim_issue", "sub_issue", "Sub-issue"),
              M("Complaints L6M", "Last 6 months"), M("Complaints L6M Prior Year", "Same 6 months last year"),
              M("6M Change", "Change"), M("6M Change %", "Change %")]},
          title="Emerging risks — sub-issues ranked by growth", sort=(M("6M Change"), "Descending"),
          objects={"columnWidth": [{"properties": props(value=360), "selector": {"metadata": "dim_issue.sub_issue"}}],
                   "values": [{"properties": props(wordWrap=True)}]})
    bar(p, "bar_issuer_change", "clusteredBarChart", 852, 370, 408, 340, ISSUER,
        [M("6M Change %", "Change")], "Growth by issuer — last 6 months vs a year earlier", sort_by=M("6M Change %"))
    pages.append(p)

    # ---------------- Page 3: Root cause ----------------
    p = Page("root_cause", "Root Cause Analysis")
    header(p, "Root Cause Analysis", "What drives complaints? Issues ranked by volume, with the cumulative share (Pareto)")
    slicer(p, "slicer_issuer", 20, 72, 240, ISSUER, "Issuer")
    slicer(p, "slicer_year", 272, 72, 160, C("dim_date", "Year"), "Year")
    p.add("pareto_category", "lineClusteredColumnComboChart", 20, 138, 760, 300,
          roles={"Category": [CATEGORY], "Y": [M("Complaints")],
                 "Y2": [M("Pareto Cumulative %", "Cumulative %")]},
          title="Pareto of risk categories — a few categories drive most complaints",
          sort=(M("Complaints"), "Descending"))
    p.add("matrix_drill", "pivotTable", 792, 138, 468, 572,
          roles={"Rows": [CATEGORY, C("dim_issue", "issue", "Issue"), C("dim_issue", "sub_issue", "Sub-issue")],
                 "Values": [M("Complaints"), M("Relief Rate %", "Relief rate")]},
          title="Drill down: risk category → issue → sub-issue", sort=(M("Complaints"), "Descending"))
    bar(p, "bar_response", "clusteredBarChart", 20, 450, 370, 260,
        C(FACT, "company_response", "Company response"), [M("Complaints")], "How complaints were closed",
        sort_by=M("Complaints"), units=1)
    bar(p, "bar_state", "clusteredBarChart", 402, 450, 378, 260, C(FACT, "state", "State"),
        [M("Complaints")], "Complaints by state", sort_by=M("Complaints"), labels=False)
    pages.append(p)

    # ---------------- Page 4: Peer benchmark ----------------
    p = Page("peer_benchmark", "Peer Benchmark", height=780)
    header(p, "Peer Benchmark", "Key risk indicators by issuer. Counts are not adjusted for portfolio size, so compare rates rather than volumes")
    slicer(p, "slicer_year", 20, 72, 160, C("dim_date", "Year"), "Year")
    slicer(p, "slicer_category", 192, 72, 260, CATEGORY, "Risk category")
    p.add("table_kri", "tableEx", 20, 134, 1240, 352,
          roles={"Values": [
              ISSUER, C("dim_issuer", "issuer_type", "Type"),
              M("Complaints"), M("Share of Peer Complaints %", "Share of peer complaints"),
              M("L12M YoY %", "Last 12M vs prior"), M("Timely Response %", "On time"),
              M("Relief Rate %", "Relief rate"), M("Relief Gap vs Peers", "Relief vs peer avg"),
              M("Monetary Relief Rate %", "Monetary relief"), M("Vulnerable Customer %", "Vulnerable customers")]},
          title="Key risk indicators by issuer", sort=(M("Complaints"), "Descending"))
    bar(p, "bar_relief_vs_peer", "clusteredBarChart", 20, 498, 610, 266, ISSUER,
        [M("Relief Gap vs Peers", "Relief rate vs peer average")],
        "Relief rate vs peer average (percentage points)", sort_by=M("Relief Gap vs Peers"))
    bar(p, "bar_response_mix", "hundredPercentStackedBarChart", 642, 498, 618, 266, ISSUER,
        [M("Complaints")], "Response mix by issuer", series=C(FACT, "company_response", "Company response"),
        labels=False)
    p.visuals[-1]["visual"]["objects"]["valueAxis"] = [{"properties": props(show=False)}]
    p.visuals[-1]["visual"]["objects"]["legend"] = [{"properties": props(position="Top", fontSize=8)}]
    pages.append(p)

    if HAS_AI:
        pages.append(ai_page())
    return pages


def heatmap_rule(measure_field):
    """Matrix cell background: white -> blue gradient on the given measure."""
    return [{
        "properties": {"backColor": {"solid": {"color": {"expr": {"FillRule": {
            "Input": measure_field,
            "FillRule": {"linearGradient2": {
                "min": {"color": {"Literal": {"Value": "'#FFFFFF'"}}},
                "max": {"color": {"Literal": {"Value": "'#5B8DB8'"}}},
                "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'asZero'"}}},
            }},
        }}}}}},
        "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": f"{AI}.AI Tagged Complaints"},
    }]


def ai_page():
    p = Page("ai_themes", "AI Theme Analysis")
    header(p, "AI Theme Analysis — what customers actually wrote",
           "500 random July 2026 complaint narratives, each tagged with a root-cause theme by an LLM "
           "(gpt-oss-120b on Groq) · 7 issuers")
    slicer(p, "slicer_issuer", 20, 72, 240, ISSUER, "Issuer")
    cards = [("AI Tagged Complaints", "Complaints tagged by AI"), ("AI Themes Found", "Root-cause themes found"),
             ("AI High Confidence %", "Tagged with high confidence")]
    if HAS_REVIEW:
        cards.append(("AI Review Agreement %", "Agreement with manual review"))
    w = (1260 - 272) // len(cards) - 8
    for i, (m, label) in enumerate(cards):
        p.add(f"kpi_{i + 1}", "card", 272 + i * (w + 8), 72, w, 84, roles={"Values": [MA(m, label)]},
              objects={"labels": [{"properties": props(fontSize=20, color=color(NAVY))}],
                       "categoryLabels": [{"properties": props(show=True, fontSize=10)}]})
    bar(p, "bar_themes", "clusteredBarChart", 20, 168, 360, 330, C(AI, "theme_short", "AI theme"),
        [MA("AI Tagged Complaints", "Complaints")], "Root causes found by the AI", sort_by=MA("AI Tagged Complaints"))
    tagged = fld(AI, "AI Tagged Complaints", True)
    p.add("heatmap", "pivotTable", 392, 168, 868, 330,
          roles={"Rows": [C(AI, "theme_short", "AI theme")],
                 "Columns": [C(AI, "risk_category", "CFPB risk category")],
                 "Values": [MA("AI Tagged Complaints", "Complaints")]},
          title="Where AI themes hide inside CFPB categories (darker = more complaints)",
          objects={"values": heatmap_rule(tagged),
                   "columnHeaders": [{"properties": props(wordWrap=True, fontSize=8, autoSizeColumnWidth=False)}],
                   "columnWidth": [{"properties": props(value=74),
                                    "selector": {"metadata": f"{AI}.AI Tagged Complaints"}}],
                   "rowHeaders": [{"properties": props(fontSize=8)}],
                   "subTotals": [{"properties": props(rowSubtotals=False, columnSubtotals=False)}]})
    p.add("examples", "tableEx", 20, 510, 1240, 200,
          roles={"Values": [C(AI, "theme_short", "AI theme"), ISSUER, C(AI, "issue", "CFPB issue"),
                            C(AI, "confidence", "Confidence"), C(AI, "excerpt", "What the customer wrote")]},
          title="Example complaints — click a bar or cell above to filter",
          objects={"columnWidth": [
              {"properties": props(value=190), "selector": {"metadata": f"{AI}.theme_short"}},
              {"properties": props(value=170), "selector": {"metadata": "dim_issuer.issuer"}},
              {"properties": props(value=210), "selector": {"metadata": f"{AI}.issue"}},
              {"properties": props(value=80), "selector": {"metadata": f"{AI}.confidence"}},
              {"properties": props(value=540), "selector": {"metadata": f"{AI}.excerpt"}}],
              "values": [{"properties": props(wordWrap=True, fontSize=9)}]})
    return p


def build_report():
    d = RP / "definition"
    write(RP / "definition.pbir", {
        "$schema": SCHEMA + "item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0",
        "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}},
    })
    write(d / "version.json", {"$schema": S_VERSION, "version": "2.0.0"})

    # Themes: Power BI's own base theme + a small custom theme on top
    base_src = PBI_BIN / "WebView2Resources" / "minerva" / "sharedresources" / "BaseThemes" / f"{BASE_THEME}.json"
    base_dst = RP / "StaticResources" / "SharedResources" / "BaseThemes" / f"{BASE_THEME}.json"
    base_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(base_src, base_dst)
    write(RP / "StaticResources" / "RegisteredResources" / "RiskMonitorTheme.json", {
        "name": "Risk Monitor",
        "dataColors": ["#1F3A5F", "#2E86C1", "#F39C12", "#C0392B", "#27AE60", "#8E44AD", "#16A085",
                       "#7F8C8D", "#D35400", "#5D6D7E"],
        "background": "#FFFFFF", "foreground": "#252423", "tableAccent": NAVY,
        "good": "#27AE60", "bad": "#C0392B", "neutral": "#F39C12",
        "visualStyles": {
            "*": {"*": {
                "border": [{"show": True, "color": {"solid": {"color": "#E1E4E8"}}, "radius": 6}],
                "background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
            }},
            "page": {"*": {"background": [{"color": {"solid": {"color": "#F3F5F8"}}, "transparency": 0}]}},
        },
    })
    version = {"visual": "2.15.0", "report": "3.4.0", "page": "2.1.0"}
    write(d / "report.json", {
        "$schema": S_REPORT,
        "themeCollection": {
            "baseTheme": {"name": BASE_THEME, "reportVersionAtImport": version, "type": "SharedResources"},
            "customTheme": {"name": "RiskMonitorTheme.json", "reportVersionAtImport": version,
                            "type": "RegisteredResources"},
        },
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources",
             "items": [{"name": BASE_THEME, "path": f"BaseThemes/{BASE_THEME}.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources",
             "items": [{"name": "RiskMonitorTheme.json", "path": "RiskMonitorTheme.json", "type": "CustomTheme"}]},
        ],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True},
    })

    pages = build_pages()
    write(d / "pages" / "pages.json", {
        "$schema": S_PAGES, "pageOrder": [p.name for p in pages], "activePageName": pages[0].name})
    for p in pages:
        write(d / "pages" / p.name / "page.json", {
            "$schema": S_PAGE, "name": p.name, "displayName": p.display,
            "displayOption": "FitToPage", "height": p.height, "width": 1280})
        for v in p.visuals:
            write(d / "pages" / p.name / "visuals" / v["name"] / "visual.json", v)


def main():
    if OUT.exists():
        # keep Desktop's local cache/settings out of the regenerated definition
        for sub in [SM / "definition", RP / "definition", RP / "StaticResources"]:
            shutil.rmtree(sub, ignore_errors=True)
    build_model()
    build_report()
    write(OUT / f"{NAME}.pbip", {
        "$schema": SCHEMA + "pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0",
        "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
        "settings": {"enableAutoRecovery": True},
    })
    print(f"Wrote {OUT / (NAME + '.pbip')}")


if __name__ == "__main__":
    main()
