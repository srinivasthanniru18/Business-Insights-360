"""
Generator for BusinessInsights360.pbip (Native TMDL Semantic Model + 6-Page PBIR Report)
Author:  Thanniru Srinivas (independent rebuild)
Credits: Case by Codebasics; reference layout inspected from Abhilash17br/Project-Business-Insights-360

Target: Power BI Desktop 2.161.851.0 (compatibilityLevel 1606, PBIR report 3.5.0, page 2.2.0)
Safety:
  - Preserves existing .pbip, definition.pbir, definition.pbism, database.tmdl, .platform, cultures/
  - Never touches raw gdb041 or SQL scripts
  - Never stores or hardcodes database passwords
  - Never fabricates missing GDB056 financial data
  - Removes stale empty cache.abf ONLY from active SemanticModel/.pbi/ (original backed up in local/pbip_backup_orig/)
"""

import json
import os
import shutil
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PBI_ROOT = os.path.join(ROOT, "powerbi")
SM_DIR = os.path.join(PBI_ROOT, "BusinessInsights360.SemanticModel")
SM_DEF = os.path.join(SM_DIR, "definition")
TABLES_DIR = os.path.join(SM_DEF, "tables")
RP_DIR = os.path.join(PBI_ROOT, "BusinessInsights360.Report")
RP_DEF = os.path.join(RP_DIR, "definition")
PAGES_DIR = os.path.join(RP_DEF, "pages")
BOOKMARKS_DIR = os.path.join(RP_DEF, "bookmarks")
REG_RES_DIR = os.path.join(RP_DIR, "StaticResources", "RegisteredResources")
THEME_SRC = os.path.join(PBI_ROOT, "theme", "atliq-bi360-light.json")
EXCEL_FOLDER = os.path.join(ROOT, "reference", "upstream", "DataSet")

NS = uuid.UUID("7b3c9d12-4e5a-4f8b-9c2d-1a2b3c4d5e6f")


def det_uuid(key):
    return str(uuid.uuid5(NS, key))


def det_id(key, length=20):
    return uuid.uuid5(NS, key).hex[:length]


def write_text(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def quote_tmdl_name(name):
    if all(ch.isalnum() or ch == "_" for ch in name) and not name[0].isdigit():
        return name
    return "'" + name.replace("'", "''") + "'"


def fmt_m_block(m_code, indent="\t\t\t"):
    lines = m_code.strip("\n").splitlines()
    return "\n".join((indent + ln) if ln.strip() else "" for ln in lines)


def build_column(name, dtype, source_col=None, summarize="none", is_hidden=False,
                 is_key=False, sort_by=None, format_str=None, key_prefix="",
                 is_calculated=False, calc_expr=None):
    qname = quote_tmdl_name(name)
    out = []
    if is_calculated:
        out.append(f"\tcolumn {qname} = {calc_expr}")
    else:
        out.append(f"\tcolumn {qname}")
    out.append(f"\t\tdataType: {dtype}")
    if is_hidden:
        out.append("\t\tisHidden")
    if is_key:
        out.append("\t\tisKey")
    if format_str:
        out.append(f"\t\tformatString: {format_str}")
    out.append(f"\t\tlineageTag: {det_uuid(f'col:{key_prefix}.{name}')}")
    out.append(f"\t\tsummarizeBy: {summarize}")
    if not is_calculated:
        sc = source_col if source_col is not None else name
        out.append(f"\t\tsourceColumn: {quote_tmdl_name(sc)}")
    if sort_by:
        out.append(f"\t\tsortByColumn: {quote_tmdl_name(sort_by)}")
    out.append("")
    return "\n".join(out)


def build_m_table(name, columns, m_source, data_category=None, hierarchies=None,
                  is_hidden=False, description=None):
    lines = []
    if description:
        lines.append(f"/// {description}")
    lines.append(f"table {quote_tmdl_name(name)}")
    if is_hidden:
        lines.append("\tisHidden")
    if data_category:
        lines.append(f"\tdataCategory: {data_category}")
    lines.append(f"\tlineageTag: {det_uuid(f'tbl:{name}')}")
    lines.append("")
    for col in columns:
        lines.append(build_column(**col, key_prefix=name))
    if hierarchies:
        for h in hierarchies:
            hname = h["name"]
            lines.append(f"\thierarchy {quote_tmdl_name(hname)}")
            lines.append(f"\t\tlineageTag: {det_uuid(f'hier:{name}.{hname}')}")
            lines.append("")
            for lvl in h["levels"]:
                lines.append(f"\t\tlevel {quote_tmdl_name(lvl)}")
                lines.append(f"\t\t\tlineageTag: {det_uuid(f'lvl:{name}.{hname}.{lvl}')}")
                lines.append(f"\t\t\tcolumn: {quote_tmdl_name(lvl)}")
                lines.append("")
    lines.append(f"\tpartition {quote_tmdl_name(name)} = m")
    lines.append("\t\tmode: import")
    lines.append("\t\tsource =")
    lines.append(fmt_m_block(m_source, "\t\t\t"))
    lines.append("")
    return "\n".join(lines)


def build_calc_table(name, columns, dax_expr, description=None):
    lines = []
    if description:
        lines.append(f"/// {description}")
    lines.append(f"table {quote_tmdl_name(name)}")
    lines.append(f"\tlineageTag: {det_uuid(f'tbl:{name}')}")
    lines.append("")
    for col in columns:
        lines.append(build_column(**col, key_prefix=name))
    lines.append(f"\tpartition {quote_tmdl_name(name)} = calculated")
    lines.append("\t\tmode: import")
    lines.append(f"\t\tsource = {dax_expr}")
    lines.append("")
    return "\n".join(lines)


def build_measures_table(measures):
    lines = [
        "/// Dedicated measures table (Base Mode — zero fabricated GDB056 financials).",
        "table _Measures",
        f"\tlineageTag: {det_uuid('tbl:_Measures')}",
        "",
    ]
    for m in measures:
        if m.get("desc"):
            lines.append(f"\t/// {m['desc']}")
        qname = quote_tmdl_name(m["name"])
        expr_lines = m["expr"].strip("\n").splitlines()
        if len(expr_lines) == 1:
            lines.append(f"\tmeasure {qname} = {expr_lines[0]}")
        else:
            lines.append(f"\tmeasure {qname} =")
            for el in expr_lines:
                lines.append(("\t\t\t" + el) if el.strip() else "")
        if m.get("fmt"):
            lines.append(f"\t\tformatString: {m['fmt']}")
        lines.append(f"\t\tdisplayFolder: {quote_tmdl_name(m['folder'])}")
        lines.append(f"\t\tlineageTag: {det_uuid('msr:' + m['name'])}")
        lines.append("")
    lines.append("\tcolumn Placeholder")
    lines.append("\t\tdataType: int64")
    lines.append("\t\tisHidden")
    lines.append(f"\t\tlineageTag: {det_uuid('col:_Measures.Placeholder')}")
    lines.append("\t\tsummarizeBy: none")
    lines.append("\t\tsourceColumn: Placeholder")
    lines.append("")
    lines.append("\tpartition _Measures = m")
    lines.append("\t\tmode: import")
    lines.append("\t\tsource =")
    lines.append("\t\t\tlet")
    lines.append('\t\t\t    Source = Table.FromRows(Json.Document(Binary.Decompress(Binary.FromText("i45WMlSKjQUA", BinaryEncoding.Base64), Compression.Deflate)), let _t = ((type nullable text) meta [Serialized.Text = true]) in type table [Placeholder = _t]),')
    lines.append('\t\t\t    Typed = Table.TransformColumnTypes(Source,{{"Placeholder", Int64.Type}})')
    lines.append("\t\t\tin")
    lines.append("\t\t\t    Typed")
    lines.append("")
    return "\n".join(lines)


def generate_semantic_model():
    # Remove old tables if re-running generator
    if os.path.isdir(TABLES_DIR):
        shutil.rmtree(TABLES_DIR)
    os.makedirs(TABLES_DIR, exist_ok=True)

    # Remove empty cache.abf so Desktop reads new TMDL cleanly (backup preserved in local/)
    cache_path = os.path.join(SM_DIR, ".pbi", "cache.abf")
    if os.path.exists(cache_path):
        os.remove(cache_path)

    excel_esc = EXCEL_FOLDER.replace("\\", "\\\\")

    # 1. expressions.tmdl (shared M parameters — NO passwords!)
    expressions_tmdl = f'''expression pServer = "localhost:3306" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]
\tlineageTag: {det_uuid("expr:pServer")}

expression pRawDatabase = "gdb041" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]
\tlineageTag: {det_uuid("expr:pRawDatabase")}

expression pReportingDatabase = "bi360" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]
\tlineageTag: {det_uuid("expr:pReportingDatabase")}

expression pExcelFolder = "{excel_esc}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]
\tlineageTag: {det_uuid("expr:pExcelFolder")}
'''
    write_text(os.path.join(SM_DEF, "expressions.tmdl"), expressions_tmdl)

    # 2. M Tables (exact column names matching sql/01, sql/03 & Excel headers)
    table_names = []

    def add_m(name, columns, m_code, **kwargs):
        write_text(os.path.join(TABLES_DIR, f"{name}.tmdl"),
                   build_m_table(name, columns, m_code, **kwargs))
        table_names.append(name)

    def add_calc(name, columns, dax_expr, **kwargs):
        write_text(os.path.join(TABLES_DIR, f"{name}.tmdl"),
                   build_calc_table(name, columns, dax_expr, **kwargs))
        table_names.append(name)

    # etl_metadata
    add_m(
        "etl_metadata",
        [
            {"name": "metadata_key", "dtype": "string"},
            {"name": "metadata_value", "dtype": "string"},
            {"name": "updated_at_utc", "dtype": "dateTime", "format_str": "General Date"},
        ],
        '''let
    Source = MySQL.Database(pServer, pReportingDatabase, [ReturnSingleDatabase=true]),
    Nav = Source{[Schema=pReportingDatabase, Item="etl_metadata"]}[Data],
    Typed = Table.TransformColumnTypes(Nav, {
        {"metadata_key", type text},
        {"metadata_value", type text},
        {"updated_at_utc", type datetime}
    })
in
    Typed''',
        description="ETL metadata from bi360.etl_metadata (last_actual_month, build_mode).",
    )

    # LastRefresh
    add_m(
        "LastRefresh",
        [
            {"name": "last_refresh_ist", "dtype": "dateTime", "format_str": "dd MMM yyyy HH:mm"},
            {"name": "last_refresh_label", "dtype": "string"},
        ],
        '''let
    NowLocal = DateTimeZone.SwitchZone(DateTimeZone.UtcNow(), 5, 30),
    Tbl = #table(
        type table [last_refresh_ist = datetime, last_refresh_label = text],
        {{DateTimeZone.RemoveZone(NowLocal), "Refreshed: " & DateTimeZone.ToText(NowLocal, "dd MMM yyyy HH:mm") & " IST"}}
    )
in
    Tbl''',
        description="Captures local IST refresh timestamp on every Power BI refresh.",
    )

    # dim_market
    add_m(
        "dim_market",
        [
            {"name": "market", "dtype": "string", "is_key": True},
            {"name": "sub_zone", "dtype": "string"},
            {"name": "region", "dtype": "string"},
        ],
        '''let
    Source = MySQL.Database(pServer, pReportingDatabase, [ReturnSingleDatabase=true]),
    Nav = Source{[Schema=pReportingDatabase, Item="dim_market"]}[Data],
    Typed = Table.TransformColumnTypes(Nav, {
        {"market", type text},
        {"sub_zone", type text},
        {"region", type text}
    }),
    Trimmed = Table.TransformColumns(Typed, {
        {"market", Text.Trim, type text},
        {"sub_zone", Text.Trim, type text},
        {"region", Text.Trim, type text}
    }),
    Distinct = Table.Distinct(Trimmed, {"market"})
in
    Distinct''',
        hierarchies=[{"name": "Geography Hierarchy", "levels": ["region", "sub_zone", "market"]}],
        description="Cleaned market dimension from bi360.dim_market (Canada & USA fixed from 'nan' to 'NA').",
    )

    # dim_customer
    add_m(
        "dim_customer",
        [
            {"name": "customer_code", "dtype": "string", "is_key": True},
            {"name": "customer", "dtype": "string"},
            {"name": "platform", "dtype": "string"},
            {"name": "channel", "dtype": "string"},
            {"name": "market", "dtype": "string"},
            {"name": "sub_zone", "dtype": "string"},
            {"name": "region", "dtype": "string"},
        ],
        '''let
    Source = MySQL.Database(pServer, pReportingDatabase, [ReturnSingleDatabase=true]),
    Nav = Source{[Schema=pReportingDatabase, Item="dim_customer"]}[Data],
    Typed = Table.TransformColumnTypes(Nav, {
        {"customer_code", type text},
        {"customer", type text},
        {"platform", type text},
        {"channel", type text},
        {"market", type text},
        {"sub_zone", type text},
        {"region", type text}
    }),
    Trimmed = Table.TransformColumns(Typed, {
        {"customer_code", Text.Trim, type text},
        {"customer", Text.Trim, type text},
        {"market", Text.Trim, type text}
    }),
    Distinct = Table.Distinct(Trimmed, {"customer_code"})
in
    Distinct''',
        description="Customer dimension from bi360.dim_customer (customer_code preserved strictly as text).",
    )

    # dim_product
    add_m(
        "dim_product",
        [
            {"name": "product_code", "dtype": "string", "is_key": True},
            {"name": "division", "dtype": "string"},
            {"name": "segment", "dtype": "string"},
            {"name": "category", "dtype": "string"},
            {"name": "product", "dtype": "string"},
            {"name": "variant", "dtype": "string"},
        ],
        '''let
    Source = MySQL.Database(pServer, pReportingDatabase, [ReturnSingleDatabase=true]),
    Nav = Source{[Schema=pReportingDatabase, Item="dim_product"]}[Data],
    Typed = Table.TransformColumnTypes(Nav, {
        {"product_code", type text},
        {"division", type text},
        {"segment", type text},
        {"category", type text},
        {"product", type text},
        {"variant", type text}
    }),
    Trimmed = Table.TransformColumns(Typed, {
        {"product_code", Text.Trim, type text},
        {"product", Text.Trim, type text},
        {"variant", Text.Trim, type text}
    }),
    Distinct = Table.Distinct(Trimmed, {"product_code"})
in
    Distinct''',
        hierarchies=[{"name": "Product Hierarchy", "levels": ["division", "segment", "category", "product", "variant"]}],
        description="Product dimension from bi360.dim_product with full 5-level drill-down hierarchy.",
    )

    # dim_sub_zone (conformed bridge — references dim_market)
    add_m(
        "dim_sub_zone",
        [
            {"name": "sub_zone", "dtype": "string", "is_key": True},
            {"name": "region", "dtype": "string"},
        ],
        '''let
    Source = Table.SelectColumns(dim_market, {"sub_zone", "region"}),
    Unique = Table.Distinct(Source, {"sub_zone"}),
    Sorted = Table.Sort(Unique, {{"region", Order.Ascending}, {"sub_zone", Order.Ascending}})
in
    Sorted''',
        description="Conformed sub-zone dimension connecting dim_market and marketshare tables cleanly.",
    )

    # dim_category (conformed bridge — references dim_product)
    add_m(
        "dim_category",
        [
            {"name": "category", "dtype": "string", "is_key": True},
            {"name": "segment", "dtype": "string"},
            {"name": "division", "dtype": "string"},
        ],
        '''let
    Source = Table.SelectColumns(dim_product, {"category", "segment", "division"}),
    Unique = Table.Distinct(Source, {"category"}),
    Sorted = Table.Sort(Unique, {{"division", Order.Ascending}, {"segment", Order.Ascending}, {"category", Order.Ascending}})
in
    Sorted''',
        description="Conformed category dimension connecting dim_product and marketshare tables cleanly.",
    )

    # dim_date (pure contiguous daily M table — zero firewall issues!)
    add_m(
        "dim_date",
        [
            {"name": "Date", "dtype": "dateTime", "is_key": True, "format_str": "yyyy-mm-dd"},
            {"name": "month_start", "dtype": "dateTime", "format_str": "yyyy-mm-dd"},
            {"name": "calendar_year", "dtype": "int64", "format_str": "0"},
            {"name": "calendar_month_num", "dtype": "int64", "format_str": "0"},
            {"name": "month_name_short", "dtype": "string", "sort_by": "fiscal_month_num"},
            {"name": "month_year_label", "dtype": "string", "sort_by": "month_start"},
            {"name": "fiscal_year", "dtype": "int64", "format_str": "0"},
            {"name": "fiscal_year_label", "dtype": "string", "sort_by": "fiscal_year"},
            {"name": "fiscal_month_num", "dtype": "int64", "format_str": "0"},
            {"name": "fiscal_quarter_num", "dtype": "int64", "format_str": "0"},
            {"name": "fiscal_quarter", "dtype": "string", "sort_by": "fiscal_quarter_num"},
            {"name": "fiscal_half", "dtype": "string"},
            {"name": "is_elapsed_month", "dtype": "boolean"},
            {"name": "ytd_ytg_flag", "dtype": "string"},
        ],
        '''let
    StartDate = #date(2017, 9, 1),
    EndDate = #date(2023, 8, 31),
    DayCount = Duration.Days(EndDate - StartDate) + 1,
    DateList = List.Dates(StartDate, DayCount, #duration(1, 0, 0, 0)),
    ToTable = Table.FromList(DateList, Splitter.SplitByNothing(), {"Date"}, null, ExtraValues.Error),
    SetDate = Table.TransformColumnTypes(ToTable, {{"Date", type date}}),
    AddMonthStart = Table.AddColumn(SetDate, "month_start", each Date.StartOfMonth([Date]), type date),
    AddCalYear = Table.AddColumn(AddMonthStart, "calendar_year", each Date.Year([Date]), Int64.Type),
    AddCalMonth = Table.AddColumn(AddCalYear, "calendar_month_num", each Date.Month([Date]), Int64.Type),
    AddMonShort = Table.AddColumn(AddCalMonth, "month_name_short", each Date.ToText([Date], "MMM"), type text),
    AddMonYear = Table.AddColumn(AddMonShort, "month_year_label", each Date.ToText([Date], "MMM yyyy"), type text),
    AddFYDate = Table.AddColumn(AddMonYear, "fy_shift_date", each Date.AddMonths([Date], 4), type date),
    AddFY = Table.AddColumn(AddFYDate, "fiscal_year", each Date.Year([fy_shift_date]), Int64.Type),
    AddFYLabel = Table.AddColumn(AddFY, "fiscal_year_label", each "FY" & Text.From([fiscal_year]), type text),
    AddFMNum = Table.AddColumn(AddFYLabel, "fiscal_month_num", each Date.Month([fy_shift_date]), Int64.Type),
    AddFQNum = Table.AddColumn(AddFMNum, "fiscal_quarter_num", each Date.QuarterOfYear([fy_shift_date]), Int64.Type),
    AddFQ = Table.AddColumn(AddFQNum, "fiscal_quarter", each "Q" & Text.From([fiscal_quarter_num]), type text),
    AddHalf = Table.AddColumn(AddFQ, "fiscal_half", each if [fiscal_quarter_num] <= 2 then "H1" else "H2", type text),
    DropHelper = Table.RemoveColumns(AddHalf, {"fy_shift_date"}),
    AddElapsed = Table.AddColumn(DropHelper, "is_elapsed_month", each [month_start] <= #date(2021, 12, 1), type logical),
    AddPeriodType = Table.AddColumn(AddElapsed, "ytd_ytg_flag", each if [is_elapsed_month] then "YTD" else "YTG", type text)
in
    AddPeriodType''',
        data_category="Time",
        hierarchies=[{"name": "Fiscal Calendar", "levels": ["fiscal_year_label", "fiscal_quarter", "month_name_short"]}],
        description="Contiguous daily fiscal calendar (Sep-Aug). Cutoff 2021-12-01 matches gdb041; DAX also reads dynamic etl_metadata.",
    )

    # dim_fiscal_year (annual grain — disconnected from dim_date to prevent ambiguous paths!)
    add_m(
        "dim_fiscal_year",
        [
            {"name": "fiscal_year", "dtype": "int64", "is_key": True, "format_str": "0"},
            {"name": "fiscal_year_label", "dtype": "string", "sort_by": "fiscal_year"},
        ],
        '''let
    Years = List.Sort(List.Distinct(List.Combine({dim_date[fiscal_year], fact_market_total[fiscal_year]}))),
    ToTbl = Table.FromList(Years, Splitter.SplitByNothing(), {"fiscal_year"}, null, ExtraValues.Error),
    Typed = Table.TransformColumnTypes(ToTbl, {{"fiscal_year", Int64.Type}}),
    AddLbl = Table.AddColumn(Typed, "fiscal_year_label", each "FY" & Text.From([fiscal_year]), type text)
in
    AddLbl''',
        description="Annual fiscal-year dimension for Market Share and OpEx rates (kept separate from dim_date to prevent parallel active paths).",
    )

    # fact_act_est (13 exact columns matching sql/03_build_fact_act_est.sql)
    add_m(
        "fact_act_est",
        [
            {"name": "month_start", "dtype": "dateTime", "format_str": "yyyy-mm-dd"},
            {"name": "fiscal_year", "dtype": "int64", "format_str": "0"},
            {"name": "product_code", "dtype": "string"},
            {"name": "customer_code", "dtype": "string"},
            {"name": "sold_quantity", "dtype": "int64", "summarize": "sum", "format_str": "#,##0"},
            {"name": "forecast_quantity", "dtype": "int64", "summarize": "sum", "format_str": "#,##0"},
            {"name": "has_actual", "dtype": "int64", "format_str": "0"},
            {"name": "has_forecast", "dtype": "int64", "format_str": "0"},
            {"name": "is_elapsed_month", "dtype": "int64", "format_str": "0"},
            {"name": "is_future_forecast_only", "dtype": "int64", "format_str": "0"},
            {"name": "elapsed_sold_qty_for_fa", "dtype": "int64", "summarize": "sum", "format_str": "#,##0"},
            {"name": "elapsed_fc_qty_for_fa", "dtype": "int64", "summarize": "sum", "format_str": "#,##0"},
            {"name": "effective_est_qty", "dtype": "int64", "summarize": "sum", "format_str": "#,##0"},
        ],
        '''let
    Source = MySQL.Database(pServer, pReportingDatabase, [ReturnSingleDatabase=true]),
    Nav = Source{[Schema=pReportingDatabase, Item="fact_act_est"]}[Data],
    Typed = Table.TransformColumnTypes(Nav, {
        {"month_start", type date},
        {"fiscal_year", Int64.Type},
        {"product_code", type text},
        {"customer_code", type text},
        {"sold_quantity", Int64.Type},
        {"forecast_quantity", Int64.Type},
        {"has_actual", Int64.Type},
        {"has_forecast", Int64.Type},
        {"is_elapsed_month", Int64.Type},
        {"is_future_forecast_only", Int64.Type},
        {"elapsed_sold_qty_for_fa", Int64.Type},
        {"elapsed_fc_qty_for_fa", Int64.Type},
        {"effective_est_qty", Int64.Type}
    })
in
    Typed''',
        description="Aligned actual-vs-forecast fact from bi360.fact_act_est (1,920,810 keys; future months kept unscored).",
    )

    # fact_target_market (targets.xlsx -> NsGmTarget)
    add_m(
        "fact_target_market",
        [
            {"name": "market", "dtype": "string"},
            {"name": "month_start", "dtype": "dateTime", "format_str": "yyyy-mm-dd"},
            {"name": "ns_target", "dtype": "double", "summarize": "sum", "format_str": "#,##0.00"},
            {"name": "gm_target", "dtype": "double", "summarize": "sum", "format_str": "#,##0.00"},
            {"name": "np_target", "dtype": "double", "summarize": "sum", "format_str": "#,##0.00"},
            {"name": "fiscal_year", "dtype": "int64", "format_str": "0"},
        ],
        '''let
    FilePath = pExcelFolder & "\\targets.xlsx",
    Source = Excel.Workbook(File.Contents(FilePath), null, true),
    Sheet = Source{[Item="NsGmTarget", Kind="Sheet"]}[Data],
    Promoted = Table.PromoteHeaders(Sheet, [PromoteAllScalars=true]),
    NonEmpty = Table.SelectRows(Promoted, each [market] <> null and Text.Trim(Text.From([market])) <> ""),
    Renamed = Table.RenameColumns(NonEmpty, {{"month", "month_start"}}),
    Typed = Table.TransformColumnTypes(Renamed, {
        {"market", type text},
        {"month_start", type date},
        {"ns_target", type number},
        {"gm_target", type number},
        {"np_target", type number}
    }),
    Trimmed = Table.TransformColumns(Typed, {{"market", Text.Trim, type text}}),
    NormDate = Table.TransformColumns(Trimmed, {{"month_start", Date.StartOfMonth, type date}}),
    AddFY = Table.AddColumn(NormDate, "fiscal_year", each Date.Year(Date.AddMonths([month_start], 4)), Int64.Type),
    Grouped = Table.Group(AddFY, {"market", "month_start"}, {{"dup_count", each Table.RowCount(_), Int64.Type}}),
    MergeDup = Table.NestedJoin(AddFY, {"market", "month_start"}, Grouped, {"market", "month_start"}, "dup", JoinKind.LeftOuter),
    ExpDup = Table.ExpandTableColumn(MergeDup, "dup", {"dup_count"}, {"dup_key_count"}),
    FinalChk = if List.Max(ExpDup[dup_key_count]) > 1 then error "Duplicate (market, month_start) found in targets.xlsx!" else Table.RemoveColumns(ExpDup, {"dup_key_count"})
in
    FinalChk''',
        description="FY2022 market-month targets from targets.xlsx (unallocated; verify INR vs USD formatting in source).",
    )

    # fact_opex_rates (operating-expenses-table.xlsx -> Sheet1)
    add_m(
        "fact_opex_rates",
        [
            {"name": "market", "dtype": "string"},
            {"name": "fiscal_year", "dtype": "int64", "format_str": "0"},
            {"name": "ads_promotions_pct", "dtype": "double", "format_str": "0.00%"},
            {"name": "other_operational_expense_pct", "dtype": "double", "format_str": "0.00%"},
        ],
        '''let
    FilePath = pExcelFolder & "\\operating-expenses-table.xlsx",
    Source = Excel.Workbook(File.Contents(FilePath), null, true),
    Sheet = Source{[Item="Sheet1", Kind="Sheet"]}[Data],
    Promoted = Table.PromoteHeaders(Sheet, [PromoteAllScalars=true]),
    NonEmpty = Table.SelectRows(Promoted, each [market] <> null and Text.Trim(Text.From([market])) <> ""),
    Typed = Table.TransformColumnTypes(NonEmpty, {
        {"market", type text},
        {"fiscal_year", Int64.Type},
        {"ads_promotions_pct", type number},
        {"other_operational_expense_pct", type number}
    }),
    Trimmed = Table.TransformColumns(Typed, {{"market", Text.Trim, type text}}),
    MaxAds = List.Max(Trimmed[ads_promotions_pct]),
    MaxOth = List.Max(Trimmed[other_operational_expense_pct]),
    ScaleChk = if MaxAds > 1 or MaxOth > 1 then error "OpEx rate scale exceeds 1.0! Expected decimal ratios." else Trimmed,
    Grp = Table.Group(ScaleChk, {"market", "fiscal_year"}, {{"cnt", each Table.RowCount(_), Int64.Type}}),
    DupChk = if List.Max(Grp[cnt]) > 1 then error "Duplicate (market, fiscal_year) in operating-expenses-table.xlsx!" else ScaleChk
in
    DupChk''',
        description="Market-year operating expense rates (decimal ratios, verified as % of Net Sales).",
    )

    # fact_market_total (unduplicated total_market_sales_$M!)
    add_m(
        "fact_market_total",
        [
            {"name": "sub_zone", "dtype": "string"},
            {"name": "category", "dtype": "string"},
            {"name": "fiscal_year", "dtype": "int64", "format_str": "0"},
            {"name": "total_market_sales_usd_m", "dtype": "double", "summarize": "sum", "format_str": "$#,##0.00"},
        ],
        '''let
    FilePath = pExcelFolder & "\\marketshare-v2022.xlsx",
    Source = Excel.Workbook(File.Contents(FilePath), null, true),
    Sheet = Source{[Item="Sheet1", Kind="Sheet"]}[Data],
    Promoted = Table.PromoteHeaders(Sheet, [PromoteAllScalars=true]),
    NonEmpty = Table.SelectRows(Promoted, each [sub_zone] <> null and Text.Trim(Text.From([sub_zone])) <> ""),
    Renamed = Table.RenameColumns(NonEmpty, {
        {"fy_desc", "fiscal_year"},
        {"total_market_sales_$", "total_market_sales_usd_m"}
    }),
    Selected = Table.SelectColumns(Renamed, {"sub_zone", "category", "fiscal_year", "total_market_sales_usd_m"}),
    Typed = Table.TransformColumnTypes(Selected, {
        {"sub_zone", type text},
        {"category", type text},
        {"fiscal_year", Int64.Type},
        {"total_market_sales_usd_m", type number}
    }),
    Trimmed = Table.TransformColumns(Typed, {
        {"sub_zone", Text.Trim, type text},
        {"category", Text.Trim, type text}
    }),
    Grp = Table.Group(Trimmed, {"sub_zone", "category", "fiscal_year"}, {{"cnt", each Table.RowCount(_), Int64.Type}}),
    DupChk = if List.Max(Grp[cnt]) > 1 then error "Duplicate (sub_zone, category, fiscal_year) in marketshare-v2022.xlsx!" else Trimmed
in
    DupChk''',
        description="Unduplicated annual total market sales ($M) per sub_zone, category, fiscal_year.",
    )

    # fact_market_share (unpivoted 6 manufacturers, NO total column!)
    add_m(
        "fact_market_share",
        [
            {"name": "sub_zone", "dtype": "string"},
            {"name": "category", "dtype": "string"},
            {"name": "fiscal_year", "dtype": "int64", "format_str": "0"},
            {"name": "manufacturer", "dtype": "string"},
            {"name": "sales_usd_m", "dtype": "double", "summarize": "sum", "format_str": "$#,##0.00"},
        ],
        '''let
    FilePath = pExcelFolder & "\\marketshare-v2022.xlsx",
    Source = Excel.Workbook(File.Contents(FilePath), null, true),
    Sheet = Source{[Item="Sheet1", Kind="Sheet"]}[Data],
    Promoted = Table.PromoteHeaders(Sheet, [PromoteAllScalars=true]),
    NonEmpty = Table.SelectRows(Promoted, each [sub_zone] <> null and Text.Trim(Text.From([sub_zone])) <> ""),
    DropTot = Table.RemoveColumns(NonEmpty, {"total_market_sales_$"}),
    Renamed = Table.RenameColumns(DropTot, {
        {"fy_desc", "fiscal_year"},
        {"atliq_sales_$", "AtliQ"},
        {"dale_sales_$", "Dale"},
        {"innovo_sales_$", "Innovo"},
        {"pacer_sales_$", "Pacer"},
        {"bp_sales_$", "BP"},
        {"others_sales_$", "Others"}
    }),
    Unpivoted = Table.UnpivotOtherColumns(Renamed, {"sub_zone", "category", "fiscal_year"}, "manufacturer", "sales_usd_m"),
    Typed = Table.TransformColumnTypes(Unpivoted, {
        {"sub_zone", type text},
        {"category", type text},
        {"fiscal_year", Int64.Type},
        {"manufacturer", type text},
        {"sales_usd_m", type number}
    }),
    Trimmed = Table.TransformColumns(Typed, {
        {"sub_zone", Text.Trim, type text},
        {"category", Text.Trim, type text},
        {"manufacturer", Text.Trim, type text}
    })
in
    Trimmed''',
        description="Unpivoted manufacturer sales ($M) per sub_zone, category, fiscal_year (blank cells preserved as NULL).",
    )

    # Disconnected selector tables (Calculated DAX)
    add_calc(
        "BenchmarkSelector",
        [
            {"name": "Benchmark", "dtype": "string", "source_col": "Benchmark", "sort_by": "Sort"},
            {"name": "Sort", "dtype": "int64", "source_col": "Sort", "is_hidden": True},
        ],
        'DATATABLE("Benchmark", STRING, "Sort", INTEGER, {{"LY", 1}, {"Target", 2}})',
        description="Disconnected selector to switch benchmark between LY and Target.",
    )
    add_calc(
        "ProfitMetricToggle",
        [
            {"name": "Metric", "dtype": "string", "source_col": "Metric", "sort_by": "Sort"},
            {"name": "Sort", "dtype": "int64", "source_col": "Sort", "is_hidden": True},
        ],
        'DATATABLE("Metric", STRING, "Sort", INTEGER, {{"GM %", 1}, {"NP %", 2}})',
        description="Disconnected toggle for Marketing profitability metric (Natasha Rao request).",
    )
    add_calc(
        "TopBottomSelector",
        [
            {"name": "Mode", "dtype": "string", "source_col": "Mode", "sort_by": "Sort"},
            {"name": "Sort", "dtype": "int64", "source_col": "Sort", "is_hidden": True},
        ],
        'DATATABLE("Mode", STRING, "Sort", INTEGER, {{"Top 5", 1}, {"Bottom 5", 2}})',
        description="Disconnected selector for Top 5 vs Bottom 5 rankings.",
    )
    add_calc(
        "TolerancePP",
        [
            {"name": "Value", "dtype": "double", "source_col": "Value", "format_str": "0.0"},
        ],
        'GENERATESERIES(0, 20, 0.5)',
        description="Disconnected tolerance parameter in percentage points (Bruce Haryali request; active with GDB056).",
    )

    # 3. _Measures table (ALL verified Base Mode DAX measures!)
    measures = [
        # 00 Metadata & Labels
        {
            "name": "Last Refresh Label",
            "folder": "00 Metadata & Labels",
            "expr": 'COALESCE(MAX(LastRefresh[last_refresh_label]), "Refresh date unavailable")',
        },
        {
            "name": "Actual Cutoff Date",
            "folder": "00 Metadata & Labels",
            "fmt": "yyyy-mm-dd",
            "expr": '''VAR rawVal =
    CALCULATE(
        MAX(etl_metadata[metadata_value]),
        etl_metadata[metadata_key] = "last_actual_month"
    )
RETURN IF(NOT ISBLANK(rawVal), DATEVALUE(rawVal), BLANK())''',
        },
        {
            "name": "Actual Cutoff Label",
            "folder": "00 Metadata & Labels",
            "expr": '''VAR cDate = [Actual Cutoff Date]
RETURN
    IF(
        ISBLANK(cDate),
        "Actual cutoff unknown",
        "Actuals thru " & FORMAT(cDate, "MMM yyyy") & " | Est. uses Forecast for future months"
    )''',
        },
        {
            "name": "Data Mode Banner",
            "folder": "00 Metadata & Labels",
            "expr": '"BASE MODE: Quantities, Forecast Accuracy, Targets, OpEx Rates & Market Share are LIVE. Actual $, Gross Margin & Net Profit are PENDING authorized GDB056 tables."',
        },
        {
            "name": "Report Scope Subtitle",
            "folder": "00 Metadata & Labels",
            "expr": '[Last Refresh Label] & "  |  " & [Actual Cutoff Label] & "  |  Currency: USD ($M)  |  Volume: Units"',
        },
        # 01 Quantities
        {
            "name": "Actual Sold Qty",
            "folder": "01 Quantities",
            "fmt": "#,##0",
            "expr": "CALCULATE(SUM(fact_act_est[sold_quantity]), fact_act_est[has_actual] = 1)",
        },
        {
            "name": "Forecast Qty (All Months)",
            "folder": "01 Quantities",
            "fmt": "#,##0",
            "expr": "CALCULATE(SUM(fact_act_est[forecast_quantity]), fact_act_est[has_forecast] = 1)",
        },
        {
            "name": "Elapsed Actual Qty",
            "folder": "01 Quantities",
            "fmt": "#,##0",
            "expr": "CALCULATE(SUM(fact_act_est[elapsed_sold_qty_for_fa]), fact_act_est[is_elapsed_month] = 1)",
        },
        {
            "name": "Elapsed Forecast Qty",
            "folder": "01 Quantities",
            "fmt": "#,##0",
            "expr": "CALCULATE(SUM(fact_act_est[elapsed_fc_qty_for_fa]), fact_act_est[is_elapsed_month] = 1)",
        },
        {
            "name": "Future Forecast Qty",
            "folder": "01 Quantities",
            "fmt": "#,##0",
            "expr": "CALCULATE(SUM(fact_act_est[forecast_quantity]), fact_act_est[is_elapsed_month] = 0, fact_act_est[has_forecast] = 1)",
        },
        {
            "name": "Est Qty (Act + Future Fcst)",
            "folder": "01 Quantities",
            "fmt": "#,##0",
            "desc": "Actuals in elapsed months + Forecast in future months only (FY2022 = 90,296,019 for reference snapshot).",
            "expr": "SUM(fact_act_est[effective_est_qty])",
        },
        {
            "name": "Qty Period Label",
            "folder": "01 Quantities",
            "expr": '''VAR FutureRows = CALCULATE(COUNTROWS(fact_act_est), fact_act_est[is_future_forecast_only] = 1)
RETURN IF(FutureRows > 0, "Est. (Actual + Forecast)", "Actual")''',
        },
        {
            "name": "Actual Sold Qty PY",
            "folder": "01 Quantities",
            "fmt": "#,##0",
            "expr": "CALCULATE([Actual Sold Qty], SAMEPERIODLASTYEAR(dim_date[Date]))",
        },
        {
            "name": "Est Qty PY",
            "folder": "01 Quantities",
            "fmt": "#,##0",
            "expr": "CALCULATE([Est Qty (Act + Future Fcst)], SAMEPERIODLASTYEAR(dim_date[Date]))",
        },
        {
            "name": "Elapsed Actual Qty PY",
            "folder": "01 Quantities",
            "fmt": "#,##0",
            "expr": '''VAR ElapsedMonths =
    CALCULATETABLE(
        VALUES(dim_date[fiscal_month_num]),
        fact_act_est[is_elapsed_month] = 1
    )
VAR SelFY = MAX(dim_date[fiscal_year])
RETURN
    CALCULATE(
        [Actual Sold Qty],
        REMOVEFILTERS(dim_date),
        dim_date[fiscal_year] = SelFY - 1,
        dim_date[fiscal_month_num] IN ElapsedMonths
    )''',
        },
        {
            "name": "Qty YoY Change (Equal Coverage)",
            "folder": "01 Quantities",
            "fmt": "+#,##0;-#,##0;0",
            "expr": '''VAR Cur = [Elapsed Actual Qty]
VAR Pri = [Elapsed Actual Qty PY]
RETURN IF(NOT ISBLANK(Cur) && NOT ISBLANK(Pri), Cur - Pri, BLANK())''',
        },
        {
            "name": "Qty YoY % (Equal Coverage)",
            "folder": "01 Quantities",
            "fmt": "+0.0%;-0.0%;0.0%",
            "expr": "DIVIDE([Qty YoY Change (Equal Coverage)], [Elapsed Actual Qty PY], BLANK())",
        },
        {
            "name": "Qty Contribution %",
            "folder": "01 Quantities",
            "fmt": "0.0%",
            "expr": '''VAR TotalAll = CALCULATE([Actual Sold Qty], ALLSELECTED(dim_customer), ALLSELECTED(dim_market), ALLSELECTED(dim_product))
RETURN DIVIDE([Actual Sold Qty], TotalAll, BLANK())''',
        },
        # 02 Supply Chain
        {
            "name": "Net Error (Units)",
            "folder": "02 Supply Chain",
            "fmt": "+#,##0;-#,##0;0",
            "expr": '''SUMX(
    FILTER(fact_act_est, fact_act_est[is_elapsed_month] = 1),
    COALESCE(fact_act_est[elapsed_fc_qty_for_fa], 0) - COALESCE(fact_act_est[elapsed_sold_qty_for_fa], 0)
)''',
        },
        {
            "name": "Abs Error (Units)",
            "folder": "02 Supply Chain",
            "fmt": "#,##0",
            "expr": '''SUMX(
    FILTER(fact_act_est, fact_act_est[is_elapsed_month] = 1),
    ABS(COALESCE(fact_act_est[elapsed_fc_qty_for_fa], 0) - COALESCE(fact_act_est[elapsed_sold_qty_for_fa], 0))
)''',
        },
        {
            "name": "Net Error %",
            "folder": "02 Supply Chain",
            "fmt": "+0.0%;-0.0%;0.0%",
            "expr": "DIVIDE([Net Error (Units)], [Elapsed Forecast Qty], BLANK())",
        },
        {
            "name": "Abs Error %",
            "folder": "02 Supply Chain",
            "fmt": "0.0%",
            "expr": "DIVIDE([Abs Error (Units)], [Elapsed Forecast Qty], BLANK())",
        },
        {
            "name": "Forecast Accuracy %",
            "folder": "02 Supply Chain",
            "fmt": "0.0%",
            "desc": "MAX(0, 1 - AbsError/Forecast) over elapsed months only.",
            "expr": '''VAR FcQty = [Elapsed Forecast Qty]
VAR AbsErr = [Abs Error (Units)]
RETURN
    IF(
        ISBLANK(FcQty) || FcQty <= 0,
        BLANK(),
        MAX(0, 1 - DIVIDE(AbsErr, FcQty, BLANK()))
    )''',
        },
        {
            "name": "FA % Status Reason",
            "folder": "02 Supply Chain",
            "expr": '''VAR FcQty = [Elapsed Forecast Qty]
VAR FutureOnly = CALCULATE(COUNTROWS(fact_act_est), fact_act_est[is_elapsed_month] = 0)
RETURN
    SWITCH(
        TRUE(),
        ISBLANK(FcQty) && FutureOnly > 0, "Unscored (Future Forecast Month)",
        ISBLANK(FcQty) || FcQty = 0, "Unavailable (Zero/Missing Forecast)",
        "Scored (Elapsed Months Only)"
    )''',
        },
        {
            "name": "FA % PY",
            "folder": "02 Supply Chain",
            "fmt": "0.0%",
            "expr": "CALCULATE([Forecast Accuracy %], SAMEPERIODLASTYEAR(dim_date[Date]))",
        },
        {
            "name": "FA % YoY Change (pp)",
            "folder": "02 Supply Chain",
            "fmt": "+0.0%;-0.0%;0.0%",
            "expr": '''VAR Cur = [Forecast Accuracy %]
VAR Pri = [FA % PY]
RETURN IF(NOT ISBLANK(Cur) && NOT ISBLANK(Pri), Cur - Pri, BLANK())''',
        },
        {
            "name": "Bias Risk Flag",
            "folder": "02 Supply Chain",
            "expr": '''VAR Err = [Net Error (Units)]
VAR FcQty = [Elapsed Forecast Qty]
RETURN
    SWITCH(
        TRUE(),
        ISBLANK(FcQty) || FcQty <= 0, "N/A",
        Err > 0, "Excess Inventory (EI)",
        Err < 0, "Out of Stock (OOS)",
        "Balanced Bias"
    )''',
        },
        {
            "name": "Bias Risk Icon",
            "folder": "02 Supply Chain",
            "expr": '''VAR Err = [Net Error (Units)]
VAR FcQty = [Elapsed Forecast Qty]
RETURN
    SWITCH(
        TRUE(),
        ISBLANK(FcQty) || FcQty <= 0, "-",
        Err > 0, "▲ EI",
        Err < 0, "▼ OOS",
        "● Balanced"
    )''',
        },
        # 03 Independent Market Targets
        {
            "name": "Target NS (FY22 Market Grain)",
            "folder": "03 Market Targets (FY22)",
            "fmt": "#,##0.00",
            "expr": '''IF(
    ISFILTERED(dim_product[product]) || ISFILTERED(dim_product[product_code]),
    BLANK(),
    SUM(fact_target_market[ns_target])
)''',
        },
        {
            "name": "Target GM (FY22 Market Grain)",
            "folder": "03 Market Targets (FY22)",
            "fmt": "#,##0.00",
            "expr": '''IF(
    ISFILTERED(dim_product[product]) || ISFILTERED(dim_product[product_code]),
    BLANK(),
    SUM(fact_target_market[gm_target])
)''',
        },
        {
            "name": "Target NP (FY22 Market Grain)",
            "folder": "03 Market Targets (FY22)",
            "fmt": "#,##0.00",
            "expr": '''IF(
    ISFILTERED(dim_product[product]) || ISFILTERED(dim_product[product_code]),
    BLANK(),
    SUM(fact_target_market[np_target])
)''',
        },
        {
            "name": "Target GM %",
            "folder": "03 Market Targets (FY22)",
            "fmt": "0.0%",
            "expr": "DIVIDE([Target GM (FY22 Market Grain)], [Target NS (FY22 Market Grain)], BLANK())",
        },
        {
            "name": "Target NP %",
            "folder": "03 Market Targets (FY22)",
            "fmt": "0.0%",
            "expr": "DIVIDE([Target NP (FY22 Market Grain)], [Target NS (FY22 Market Grain)], BLANK())",
        },
        {
            "name": "Target Context Message",
            "folder": "03 Market Targets (FY22)",
            "expr": '''SWITCH(
    TRUE(),
    ISFILTERED(dim_product[product]) || ISFILTERED(dim_product[product_code]),
        "Targets unavailable at product grain (market-month only)",
    ISFILTERED(dim_customer[customer]) || ISFILTERED(dim_customer[customer_code]),
        "Parent market target shown as context (not allocated to customer)",
    ISBLANK([Target NS (FY22 Market Grain)]),
        "No target for selected period/market (FY2022 only; Columbia missing Dec/Apr/Aug)",
    "FY2022 market-month target (confirm INR vs USD source format)"
)''',
        },
        # 04 OpEx Rates
        {
            "name": "Ads & Promo Rate %",
            "folder": "04 OpEx Rates",
            "fmt": "0.00%",
            "expr": '''IF(
    ISFILTERED(dim_date[fiscal_year]) && NOT ISFILTERED(dim_fiscal_year[fiscal_year]),
    CALCULATE(
        AVERAGE(fact_opex_rates[ads_promotions_pct]),
        TREATAS(VALUES(dim_date[fiscal_year]), dim_fiscal_year[fiscal_year])
    ),
    AVERAGE(fact_opex_rates[ads_promotions_pct])
)''',
        },
        {
            "name": "Other OpEx Rate %",
            "folder": "04 OpEx Rates",
            "fmt": "0.00%",
            "expr": '''IF(
    ISFILTERED(dim_date[fiscal_year]) && NOT ISFILTERED(dim_fiscal_year[fiscal_year]),
    CALCULATE(
        AVERAGE(fact_opex_rates[other_operational_expense_pct]),
        TREATAS(VALUES(dim_date[fiscal_year]), dim_fiscal_year[fiscal_year])
    ),
    AVERAGE(fact_opex_rates[other_operational_expense_pct])
)''',
        },
        {
            "name": "OpEx Rates Loaded Count",
            "folder": "04 OpEx Rates",
            "fmt": "#,##0",
            "expr": "COUNTROWS(fact_opex_rates)",
        },
        # 05 Market Share (uses TREATAS when slicing by dim_date[fiscal_year] — zero ambiguous paths!)
        {
            "name": "Total Market Sales $M",
            "folder": "05 Market Share",
            "fmt": "$#,##0.0",
            "expr": '''IF(
    ISFILTERED(dim_date[month_name_short]) || ISFILTERED(dim_date[month_year_label]),
    BLANK(),
    IF(
        ISFILTERED(dim_date[fiscal_year]) && NOT ISFILTERED(dim_fiscal_year[fiscal_year]),
        CALCULATE(
            SUM(fact_market_total[total_market_sales_usd_m]),
            TREATAS(VALUES(dim_date[fiscal_year]), dim_fiscal_year[fiscal_year])
        ),
        SUM(fact_market_total[total_market_sales_usd_m])
    )
)''',
        },
        {
            "name": "Manufacturer Sales $M",
            "folder": "05 Market Share",
            "fmt": "$#,##0.0",
            "expr": '''IF(
    ISFILTERED(dim_date[month_name_short]) || ISFILTERED(dim_date[month_year_label]),
    BLANK(),
    IF(
        ISFILTERED(dim_date[fiscal_year]) && NOT ISFILTERED(dim_fiscal_year[fiscal_year]),
        CALCULATE(
            SUM(fact_market_share[sales_usd_m]),
            TREATAS(VALUES(dim_date[fiscal_year]), dim_fiscal_year[fiscal_year])
        ),
        SUM(fact_market_share[sales_usd_m])
    )
)''',
        },
        {
            "name": "Market Share %",
            "folder": "05 Market Share",
            "fmt": "0.0%",
            "expr": "DIVIDE([Manufacturer Sales $M], [Total Market Sales $M], BLANK())",
        },
        {
            "name": "AtliQ Market Share %",
            "folder": "05 Market Share",
            "fmt": "0.0%",
            "expr": '''VAR AtliqSales = CALCULATE([Manufacturer Sales $M], fact_market_share[manufacturer] = "AtliQ")
RETURN DIVIDE(AtliqSales, [Total Market Sales $M], BLANK())''',
        },
        {
            "name": "Market Share Coverage Check %",
            "folder": "05 Market Share",
            "fmt": "0.0%",
            "expr": '''VAR SumAll = CALCULATE([Manufacturer Sales $M], REMOVEFILTERS(fact_market_share[manufacturer]))
RETURN DIVIDE(SumAll, [Total Market Sales $M], BLANK())''',
        },
        {
            "name": "Market Share Scope Note",
            "folder": "05 Market Share",
            "expr": '''IF(
    ISFILTERED(dim_date[month_name_short]) || ISFILTERED(dim_date[month_year_label]),
    "Market share is annual FY data — clear month filter to display.",
    "Annual FY market share (USD $M). NE / Personal Desktop / FY2019 AtliQ cell is blank in source."
)''',
        },
        # 06 Selectors & Ranking
        {
            "name": "Selected Benchmark",
            "folder": "06 Selectors & Ranking",
            "expr": 'SELECTEDVALUE(BenchmarkSelector[Benchmark], "LY")',
        },
        {
            "name": "Selected Profit Metric",
            "folder": "06 Selectors & Ranking",
            "expr": 'SELECTEDVALUE(ProfitMetricToggle[Metric], "GM %")',
        },
        {
            "name": "Selected Tolerance (pp)",
            "folder": "06 Selectors & Ranking",
            "fmt": "0.0",
            "expr": "SELECTEDVALUE(TolerancePP[Value], 5.0)",
        },
        {
            "name": "Selected Top/Bottom Mode",
            "folder": "06 Selectors & Ranking",
            "expr": 'SELECTEDVALUE(TopBottomSelector[Mode], "Top 5")',
        },
        {
            "name": "Customer Qty Rank Top",
            "folder": "06 Selectors & Ranking",
            "fmt": "#,##0",
            "expr": "RANKX(ALLSELECTED(dim_customer[customer_code]), [Actual Sold Qty], , DESC, DENSE)",
        },
        {
            "name": "Product Qty Rank Top",
            "folder": "06 Selectors & Ranking",
            "fmt": "#,##0",
            "expr": "RANKX(ALLSELECTED(dim_product[product_code]), [Actual Sold Qty], , DESC, DENSE)",
        },
        # 07 Pending GDB056 Placeholders
        {
            "name": "Finance Pending Message",
            "folder": "07 Pending GDB056",
            "expr": '"Pending GDB056 (gross price, pre/post deductions, mfg & freight costs). No fabricated $ shown. See docs/data-gaps.md."',
        },
        {
            "name": "Marketing Metric Status",
            "folder": "07 Pending GDB056",
            "expr": '"Selected: " & [Selected Profit Metric] & " — actual profitability % pending GDB056. Showing verified Volume & OpEx Rate %."',
        },
    ]

    write_text(os.path.join(TABLES_DIR, "_Measures.tmdl"), build_measures_table(measures))
    table_names.append("_Measures")

    # 4. relationships.tmdl (single-direction many-to-one, ZERO parallel active paths!)
    rels = [
        ("dim_customer.market", "dim_market.market"),
        ("dim_market.sub_zone", "dim_sub_zone.sub_zone"),
        ("dim_product.category", "dim_category.category"),
        ("fact_act_est.customer_code", "dim_customer.customer_code"),
        ("fact_act_est.product_code", "dim_product.product_code"),
        ("fact_act_est.month_start", "dim_date.Date"),
        ("fact_target_market.month_start", "dim_date.Date"),
        ("fact_target_market.market", "dim_market.market"),
        ("fact_opex_rates.market", "dim_market.market"),
        ("fact_opex_rates.fiscal_year", "dim_fiscal_year.fiscal_year"),
        ("fact_market_total.fiscal_year", "dim_fiscal_year.fiscal_year"),
        ("fact_market_total.sub_zone", "dim_sub_zone.sub_zone"),
        ("fact_market_total.category", "dim_category.category"),
        ("fact_market_share.fiscal_year", "dim_fiscal_year.fiscal_year"),
        ("fact_market_share.sub_zone", "dim_sub_zone.sub_zone"),
        ("fact_market_share.category", "dim_category.category"),
    ]
    rel_lines = []
    for frm, to in rels:
        rel_lines.append(f"relationship {det_uuid('rel:' + frm + '->' + to)}")
        rel_lines.append(f"\tfromColumn: {frm}")
        rel_lines.append(f"\ttoColumn: {to}")
        rel_lines.append("")
    write_text(os.path.join(SM_DEF, "relationships.tmdl"), "\n".join(rel_lines))

    # 5. model.tmdl
    q_order = json.dumps(table_names + ["pServer", "pRawDatabase", "pReportingDatabase", "pExcelFolder"])
    model_lines = [
        "model Model",
        "\tculture: en-IN",
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tsourceQueryCulture: en-IN",
        "\tvalueFilterBehavior: independent",
        "\tdataAccessOptions",
        "\t\tlegacyRedirects",
        "\t\treturnErrorValuesAsNull",
        "",
        f"annotation PBI_QueryOrder = {q_order}",
        "",
        "annotation __PBI_TimeIntelligenceEnabled = 0",
        "",
        'annotation PBI_ProTooling = ["DevMode"]',
        "",
    ]
    for t in table_names:
        model_lines.append(f"ref table {quote_tmdl_name(t)}")
    model_lines.append("")
    model_lines.append("ref cultureInfo en-IN")
    model_lines.append("")
    write_text(os.path.join(SM_DEF, "model.tmdl"), "\n".join(model_lines))

    return table_names, [m["name"] for m in measures]


# ============================================================================
# PBIR REPORT GENERATION (6 Analytical Pages + 1 Tooltip Page + Bookmark)
# ============================================================================
VC_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.4.0/schema.json"
PAGE_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.2.0/schema.json"
PAGES_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json"
REPORT_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.5.0/schema.json"


def lit_str(val):
    return {"expr": {"Literal": {"Value": "'" + val.replace("'", "''") + "'"}}}


def lit_num(val):
    return {"expr": {"Literal": {"Value": f"{val}D"}}}


def lit_bool(val):
    return {"expr": {"Literal": {"Value": "true" if val else "false"}}}


def lit_color(hex_color):
    return {"solid": {"color": {"expr": {"Literal": {"Value": f"'{hex_color}'"}}}}}


def col_field(table, prop):
    return {
        "Column": {
            "Expression": {"SourceRef": {"Entity": table}},
            "Property": prop,
        }
    }


def msr_field(prop, table="_Measures"):
    return {
        "Measure": {
            "Expression": {"SourceRef": {"Entity": table}},
            "Property": prop,
        }
    }


def proj_col(table, prop, active=True):
    p = {"field": col_field(table, prop), "queryRef": f"{table}.{prop}"}
    if active:
        p["active"] = True
    return p


def proj_msr(prop, table="_Measures"):
    return {"field": msr_field(prop, table), "queryRef": f"{table}.{prop}"}


def make_vc_objects(title=None, bg="#FFFFFF", border="#E2E8F0", radius=6, show_title=None, title_color="#0F172A", title_size=10):
    objs = {}
    if title is not None or show_title is not None:
        st = True if show_title is None else show_title
        tp = {"show": lit_bool(st)}
        if title is not None:
            tp["text"] = lit_str(title)
            tp["fontColor"] = lit_color(title_color)
            tp["fontSize"] = lit_num(title_size)
            tp["fontFamily"] = lit_str("Segoe UI Semibold")
        objs["title"] = [{"properties": tp}]
    if bg is not None:
        objs["background"] = [{"properties": {"show": lit_bool(True), "color": lit_color(bg), "transparency": lit_num(0)}}]
    else:
        objs["background"] = [{"properties": {"show": lit_bool(False)}}]
    if border is not None:
        objs["border"] = [{"properties": {"show": lit_bool(True), "color": lit_color(border), "radius": lit_num(radius)}}]
    else:
        objs["border"] = [{"properties": {"show": lit_bool(False)}}]
    return objs


def make_visual(vid_key, x, y, w, h, z, visual_type, query_state=None, objects=None,
                vc_objects=None, drill_filter=True, sort_def=None):
    vis = {"visualType": visual_type}
    if query_state:
        q = {"queryState": query_state}
        if sort_def:
            q["sortDefinition"] = sort_def
        vis["query"] = q
    if objects:
        vis["objects"] = objects
    if vc_objects:
        vis["visualContainerObjects"] = vc_objects
    vis["drillFilterOtherVisuals"] = drill_filter
    return {
        "$schema": VC_SCHEMA,
        "name": det_id(vid_key),
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
        "visual": vis,
    }


def make_textbox(vid_key, x, y, w, h, z, text, font_size=12, color="#0F172A", bold=False,
                 bg=None, border=None, align="left"):
    objs = {
        "general": [{
            "properties": {
                "paragraphs": [{
                    "textRuns": [{
                        "value": text,
                        "textStyle": {
                            "fontFamily": "Segoe UI",
                            "fontSize": f"{font_size}pt",
                            "color": color,
                            "fontWeight": "bold" if bold else "normal",
                        },
                    }],
                    "horizontalTextAlignment": align,
                }]
            }
        }]
    }
    return make_visual(vid_key, x, y, w, h, z, "textbox", objects=objs,
                       vc_objects=make_vc_objects(bg=bg, border=border, show_title=False))


def make_nav_button(vid_key, x, y, w, h, z, label, target_page_id=None, is_active=False,
                    bookmark_id=None, fill_override=None, text_color_override=None):
    fill_c = fill_override if fill_override else ("#1D4ED8" if is_active else "#FFFFFF")
    txt_c = text_color_override if text_color_override else ("#FFFFFF" if is_active else "#1E293B")
    objs = {
        "text": [{
            "properties": {
                "show": lit_bool(True),
                "text": lit_str(label),
                "fontColor": lit_color(txt_c),
                "fontSize": lit_num(9),
                "fontFamily": lit_str("Segoe UI Semibold"),
            },
            "selector": {"id": "default"},
        }],
        "fill": [{
            "properties": {
                "show": lit_bool(True),
                "fillColor": lit_color(fill_c),
                "transparency": lit_num(0),
            },
            "selector": {"id": "default"},
        }],
        "outline": [{
            "properties": {
                "show": lit_bool(True),
                "lineColor": lit_color("#1D4ED8" if is_active else "#CBD5E1"),
                "weight": lit_num(1),
            },
            "selector": {"id": "default"},
        }],
    }
    vc_objs = make_vc_objects(bg=None, border=None, show_title=False)
    if target_page_id:
        vc_objs["visualLink"] = [{
            "properties": {
                "show": lit_bool(True),
                "type": lit_str("PageNavigation"),
                "navigationSection": lit_str(target_page_id),
            }
        }]
    elif bookmark_id:
        vc_objs["visualLink"] = [{
            "properties": {
                "show": lit_bool(True),
                "type": lit_str("Bookmark"),
                "bookmark": lit_str(bookmark_id),
            }
        }]
    return make_visual(vid_key, x, y, w, h, z, "actionButton", objects=objs, vc_objects=vc_objs)


def make_card(vid_key, x, y, w, h, z, title, measure_name):
    objs = {
        "labels": [{
            "properties": {
                "fontSize": lit_num(18),
                "color": lit_color("#0F172A"),
                "fontFamily": lit_str("Segoe UI Semibold"),
            }
        }],
        "categoryLabels": [{
            "properties": {"show": lit_bool(False)}
        }],
    }
    return make_visual(
        vid_key, x, y, w, h, z, "card",
        query_state={"Values": {"projections": [proj_msr(measure_name)]}},
        objects=objs,
        vc_objects=make_vc_objects(title=title, title_size=9, title_color="#475569"),
    )


def make_slicer(vid_key, x, y, w, h, z, title, table, prop, mode="Dropdown"):
    objs = {
        "data": [{"properties": {"mode": lit_str(mode)}}],
        "header": [{"properties": {"show": lit_bool(True), "text": lit_str(title), "fontSize": lit_num(8), "fontColor": lit_color("#475569")}}],
    }
    return make_visual(
        vid_key, x, y, w, h, z, "slicer",
        query_state={"Values": {"projections": [proj_col(table, prop)]}},
        objects=objs,
        vc_objects=make_vc_objects(show_title=False, radius=4),
    )


def generate_report():
    # Copy custom theme into RegisteredResources
    os.makedirs(REG_RES_DIR, exist_ok=True)
    theme_dest = os.path.join(REG_RES_DIR, "atliq-bi360-light.json")
    shutil.copyfile(THEME_SRC, theme_dest)

    # Update report.json (keep original Fluent2 baseTheme + register our custom theme!)
    report_json = {
        "$schema": REPORT_SCHEMA,
        "themeCollection": {
            "baseTheme": {
                "name": "Fluent2-CY26SU12",
                "reportVersionAtImport": {"visual": "2.16.0", "report": "3.5.0", "page": "2.4.0"},
                "type": "SharedResources",
            },
            "customTheme": {
                "name": "atliq-bi360-light.json",
                "reportVersionAtImport": {"visual": "2.16.0", "report": "3.5.0", "page": "2.4.0"},
                "type": "RegisteredResources",
            },
        },
        "objects": {
            "section": [{"properties": {"verticalAlignment": lit_str("Top")}}]
        },
        "resourcePackages": [
            {
                "name": "SharedResources",
                "type": "SharedResources",
                "items": [{"name": "Fluent2-CY26SU12", "path": "BaseThemes/Fluent2-CY26SU12.json", "type": "BaseTheme"}],
            },
            {
                "name": "RegisteredResources",
                "type": "RegisteredResources",
                "items": [{"name": "atliq-bi360-light.json", "path": "atliq-bi360-light.json", "type": "CustomTheme"}],
            },
        ],
        "settings": {
            "useStylableVisualContainerHeader": True,
            "exportDataMode": "AllowSummarized",
            "defaultDrillFilterOtherVisuals": True,
            "allowChangeFilterTypes": True,
            "useEnhancedTooltips": True,
            "useDefaultAggregateDisplayName": True,
        },
    }
    write_json(os.path.join(RP_DEF, "report.json"), report_json)

    # Clear old pages folder
    if os.path.isdir(PAGES_DIR):
        shutil.rmtree(PAGES_DIR)
    os.makedirs(PAGES_DIR, exist_ok=True)

    # Define Page IDs (keep original Page 1 ID for Home for seamless continuity!)
    page_defs = [
        ("home", "245b17e02b5eebc40321", "Home", 1280, 720, False),
        ("finance", det_id("page:finance"), "Finance View", 1280, 720, False),
        ("sales", det_id("page:sales"), "Sales View", 1280, 720, False),
        ("marketing", det_id("page:marketing"), "Marketing View", 1280, 720, False),
        ("supply_chain", det_id("page:supply_chain"), "Supply Chain View", 1280, 720, False),
        ("executive", det_id("page:executive"), "Executive View", 1280, 720, False),
        ("tt_customer", det_id("page:tt_customer"), "Customer Trend Tooltip", 360, 220, True),
    ]
    pid_map = {k: pid for k, pid, *_ in page_defs}

    # Reset bookmark (clears filters / keeps view clean)
    bm_id = det_id("bm:reset_filters")
    os.makedirs(BOOKMARKS_DIR, exist_ok=True)
    write_json(os.path.join(BOOKMARKS_DIR, f"{bm_id}.bookmark.json"), {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/bookmark/1.4.0/schema.json",
        "displayName": "Reset Filters",
        "name": bm_id,
        "options": {"targetVisualNames": [], "suppressActiveSection": True},
        "explorationState": {
            "version": "1.3",
            "activeSection": pid_map["home"],
            "sections": {},
            "objects": {},
        },
    })
    write_json(os.path.join(BOOKMARKS_DIR, "bookmarks.json"), {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/bookmarksMetadata/1.0.0/schema.json",
        "items": [{"name": bm_id}],
    })

    # Shared helper: left nav rail + top slicer bar + footer strip
    def add_chrome(visuals, page_key, page_title):
        p = page_key
        # Left Nav Rail background label
        visuals.append(make_textbox(f"{p}:brand", 4, 8, 96, 38, 100, "AtliQ BI360", font_size=10, color="#1D4ED8", bold=True, align="center"))
        nav_items = [
            ("home", "Home"),
            ("finance", "Finance"),
            ("sales", "Sales"),
            ("marketing", "Marketing"),
            ("supply_chain", "Supply Chain"),
            ("executive", "Executive"),
        ]
        y_pos = 58
        for idx, (nk, nlabel) in enumerate(nav_items):
            visuals.append(make_nav_button(
                f"{p}:nav_{nk}", 6, y_pos, 92, 36, 110 + idx, nlabel,
                target_page_id=pid_map[nk], is_active=(nk == p),
            ))
            y_pos += 44
        # Reset button at bottom of nav rail
        visuals.append(make_nav_button(
            f"{p}:reset", 6, 650, 92, 32, 130, "Reset",
            bookmark_id=bm_id, fill_override="#F1F5F9", text_color_override="#334155",
        ))
        # Page title strip
        visuals.append(make_textbox(
            f"{p}:title", 108, 8, 430, 32, 140, page_title,
            font_size=13, color="#0F172A", bold=True,
        ))
        # Top compact slicer bar (on analytical pages)
        if p != "home":
            visuals.append(make_slicer(f"{p}:sl_fy", 544, 6, 112, 46, 150, "Fiscal Year", "dim_date", "fiscal_year_label"))
            visuals.append(make_slicer(f"{p}:sl_qtr", 662, 6, 94, 46, 151, "Quarter", "dim_date", "fiscal_quarter"))
            visuals.append(make_slicer(f"{p}:sl_reg", 762, 6, 112, 46, 152, "Region", "dim_market", "region"))
            visuals.append(make_slicer(f"{p}:sl_mkt", 880, 6, 122, 46, 153, "Market", "dim_market", "market"))
            visuals.append(make_slicer(f"{p}:sl_cust", 1008, 6, 130, 46, 154, "Customer", "dim_customer", "customer"))
            visuals.append(make_slicer(f"{p}:sl_div", 1144, 6, 126, 46, 155, "Division", "dim_product", "division"))
        # Footer strip (live metadata measure!)
        visuals.append(make_visual(
            f"{p}:footer", 108, 688, 1162, 26, 200, "card",
            query_state={"Values": {"projections": [proj_msr("Report Scope Subtitle")]}},
            objects={
                "labels": [{"properties": {"fontSize": lit_num(8), "color": lit_color("#475569"), "fontFamily": lit_str("Segoe UI")}}],
                "categoryLabels": [{"properties": {"show": lit_bool(False)}}],
            },
            vc_objects=make_vc_objects(bg="#FFFFFF", border="#E2E8F0", radius=4, show_title=False),
        ))

    # Build each page's visuals
    for pkey, pid, pname, pw, ph, is_tt in page_defs:
        visuals = []
        if pkey == "home":
            add_chrome(visuals, pkey, "Business Insights 360 — AtliQ Hardware (Thanniru Srinivas)")
            # Base Mode Banner
            visuals.append(make_visual(
                "home:banner", 108, 52, 1162, 42, 300, "card",
                query_state={"Values": {"projections": [proj_msr("Data Mode Banner")]}},
                objects={
                    "labels": [{"properties": {"fontSize": lit_num(9), "color": lit_color("#92400E"), "fontFamily": lit_str("Segoe UI Semibold")}}],
                    "categoryLabels": [{"properties": {"show": lit_bool(False)}}],
                },
                vc_objects=make_vc_objects(bg="#FEF3C7", border="#F59E0B", radius=6, show_title=False),
            ))
            # 5 Analytical View Cards (Navigation Buttons)
            cards_meta = [
                ("finance", "1. Finance View\n\nUnits & FY22 Targets LIVE\nActual P&L Pending GDB056"),
                ("sales", "2. Sales View\n\nCustomer/Product Volume\nGM% Matrix Pending GDB056"),
                ("marketing", "3. Marketing View\n\nProduct Hierarchy & OpEx Rates\nNP% Toggle Pending GDB056"),
                ("supply_chain", "4. Supply Chain View\n\n100% LIVE: FA%, Net/Abs Error\nBias Risk & FY22 Est Qty"),
                ("executive", "5. Executive View\n\nStrategic Summary, Market Share\nSub-Zone, Division & Channel"),
            ]
            cx = 108
            for idx, (ck, clabel) in enumerate(cards_meta):
                visuals.append(make_nav_button(
                    f"home:card_{ck}", cx, 116, 222, 150, 310 + idx, clabel,
                    target_page_id=pid_map[ck],
                    fill_override="#EFF6FF" if ck == "supply_chain" else "#FFFFFF",
                    text_color_override="#0F172A",
                ))
                cx += 235

            # Live Headline Snapshot KPIs on Home
            visuals.append(make_card("home:k_act", 108, 286, 280, 96, 330, "Actual Sold Units (Selected Scope)", "Actual Sold Qty"))
            visuals.append(make_card("home:k_est", 402, 286, 280, 96, 331, "Est. Volume (Actual + Future Fcst)", "Est Qty (Act + Future Fcst)"))
            visuals.append(make_card("home:k_fa", 696, 286, 280, 96, 332, "Forecast Accuracy % (Elapsed Only)", "Forecast Accuracy %"))
            visuals.append(make_card("home:k_ms", 990, 286, 280, 96, 333, "AtliQ Market Share % (Annual FY)", "AtliQ Market Share %"))

            # Scope & Data Availability info card
            visuals.append(make_textbox(
                "home:scope", 108, 404, 574, 268, 340,
                "DATA SOURCES & AVAILABILITY\n\n"
                "• MySQL bi360 (from gdb041): dim_date, dim_market (Canada/USA fixed from 'nan' to 'NA'), "
                "dim_customer (209), dim_product (397), fact_act_est (1,920,810 aligned keys; actuals thru Dec 2021).\n"
                "• targets.xlsx (NsGmTarget): FY2022 market-month targets (3 Columbia rows missing; verify INR vs USD).\n"
                "• operating-expenses-table.xlsx: 113 market-year rates (empirically verified as % of Net Sales).\n"
                "• marketshare-v2022.xlsx: Annual sub-zone x category USD $M (FY2018–FY2022).\n"
                "• MISSING (Blocked): GDB056 tables (gross_price, pre/post deductions, mfg_cost, freight_cost).",
                font_size=10, color="#1E293B", bg="#FFFFFF", border="#E2E8F0",
            ))
            visuals.append(make_textbox(
                "home:glossary", 696, 404, 574, 268, 341,
                "KEY DEFINITIONS & CREDITS\n\n"
                "• Fiscal Year: Sep 1 – Aug 31 (e.g., FY2022 = Sep 2021 – Aug 2022).\n"
                "• Est Qty: Actuals for elapsed months + Forecast for future months only.\n"
                "• Forecast Accuracy %: MAX(0, 1 − Abs Error / Elapsed Forecast). Future months are unscored.\n"
                "• Bias Risk: EI = Excess Inventory (Forecast > Actual); OOS = Out of Stock (Forecast < Actual).\n"
                "• Credits: Independent portfolio rebuild by Thanniru Srinivas. Case by Codebasics; "
                "reference layout inspected from Abhilash17br/Project-Business-Insights-360.",
                font_size=10, color="#1E293B", bg="#FFFFFF", border="#E2E8F0",
            ))

        elif pkey == "finance":
            add_chrome(visuals, pkey, "Finance View (Units & FY22 Targets — Actual P&L Pending GDB056)")
            visuals.append(make_card("fin:k1", 108, 60, 276, 86, 300, "Est. Volume (Units)", "Est Qty (Act + Future Fcst)"))
            visuals.append(make_card("fin:k2", 398, 60, 276, 86, 301, "Target NS (FY22 Market Grain)", "Target NS (FY22 Market Grain)"))
            visuals.append(make_card("fin:k3", 688, 60, 276, 86, 302, "Target GM % (FY22)", "Target GM %"))
            visuals.append(make_card("fin:k4", 978, 60, 292, 86, 303, "Target NP % (FY22)", "Target NP %"))

            # Left: Market Target Table + Context Notice
            visuals.append(make_visual(
                "fin:tbl_tgt", 108, 158, 566, 444, 310, "tableEx",
                query_state={
                    "Values": {"projections": [
                        proj_col("dim_market", "market"),
                        proj_msr("Target NS (FY22 Market Grain)"),
                        proj_msr("Target GM (FY22 Market Grain)"),
                        proj_msr("Target GM %"),
                        proj_msr("Target NP (FY22 Market Grain)"),
                        proj_msr("Target NP %"),
                    ]}
                },
                vc_objects=make_vc_objects(title="FY2022 Market Targets (Verify INR vs USD Source Format)"),
            ))
            visuals.append(make_visual(
                "fin:msg", 108, 610, 566, 68, 311, "card",
                query_state={"Values": {"projections": [proj_msr("Finance Pending Message")]}},
                objects={
                    "labels": [{"properties": {"fontSize": lit_num(9), "color": lit_color("#92400E")}}],
                    "categoryLabels": [{"properties": {"show": lit_bool(False)}}],
                },
                vc_objects=make_vc_objects(bg="#FEF3C7", border="#F59E0B", show_title=False),
            ))
            # Upper Right: Monthly Volume Trend vs PY
            visuals.append(make_visual(
                "fin:trend", 688, 158, 582, 250, 320, "lineChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_date", "month_name_short")]},
                    "Y": {"projections": [
                        proj_msr("Est Qty (Act + Future Fcst)"),
                        proj_msr("Est Qty PY"),
                    ]},
                },
                vc_objects=make_vc_objects(title="Monthly Volume Trend: Selected FY Est vs Prior Year (Units)"),
            ))
            # Lower Right: Top Markets by Actual Sold Qty
            visuals.append(make_visual(
                "fin:top_mkt", 688, 420, 582, 258, 321, "clusteredBarChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_market", "market")]},
                    "Y": {"projections": [proj_msr("Actual Sold Qty")]},
                },
                vc_objects=make_vc_objects(title="Markets by Actual Sold Units (Gross/Net Sales Pending GDB056)"),
            ))

        elif pkey == "sales":
            add_chrome(visuals, pkey, "Sales View (Volume & Forecast Performance — GM% Pending GDB056)")
            # Bruce Haryali Tolerance Slicer (ready for GDB056)
            visuals.append(make_slicer("sls:tol", 108, 60, 210, 54, 300, "GM% Tolerance (pp — Pending GDB056)", "TolerancePP", "Value", mode="Between"))
            visuals.append(make_visual(
                "sls:tol_note", 328, 60, 942, 54, 301, "card",
                query_state={"Values": {"projections": [proj_msr("Finance Pending Message")]}},
                objects={
                    "labels": [{"properties": {"fontSize": lit_num(9), "color": lit_color("#475569")}}],
                    "categoryLabels": [{"properties": {"show": lit_bool(False)}}],
                },
                vc_objects=make_vc_objects(bg="#F8FAFC", border="#CBD5E1", show_title=False),
            ))
            # Upper Left: Customer Performance Table
            visuals.append(make_visual(
                "sls:cust", 108, 124, 574, 272, 310, "tableEx",
                query_state={
                    "Values": {"projections": [
                        proj_col("dim_customer", "customer"),
                        proj_col("dim_market", "market"),
                        proj_msr("Actual Sold Qty"),
                        proj_msr("Qty Contribution %"),
                        proj_msr("Qty YoY % (Equal Coverage)"),
                    ]}
                },
                vc_objects=make_vc_objects(title="Customer Performance (Actual Units, Contribution %, Equal-Coverage YoY %)"),
            ))
            # Upper Right: Scatter Chart (Volume vs Forecast Accuracy % — GM% Pending GDB056)
            visuals.append(make_visual(
                "sls:scatter", 696, 124, 574, 272, 311, "scatterChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_market", "market")]},
                    "X": {"projections": [proj_msr("Actual Sold Qty")]},
                    "Y": {"projections": [proj_msr("Forecast Accuracy %")]},
                    "Size": {"projections": [proj_msr("Elapsed Forecast Qty")]},
                },
                vc_objects=make_vc_objects(title="Market Matrix: Sold Units vs Forecast Accuracy % (GM% Pending GDB056)"),
            ))
            # Lower Left: Product Performance Table
            visuals.append(make_visual(
                "sls:prod", 108, 408, 574, 270, 320, "tableEx",
                query_state={
                    "Values": {"projections": [
                        proj_col("dim_product", "product"),
                        proj_col("dim_product", "variant"),
                        proj_msr("Actual Sold Qty"),
                        proj_msr("Qty YoY % (Equal Coverage)"),
                    ]}
                },
                vc_objects=make_vc_objects(title="Product Performance (Actual Units & YoY %)"),
            ))
            # Lower Right: Pending Unit Economics Breakdown
            visuals.append(make_textbox(
                "sls:ue_pending", 696, 408, 574, 270, 321,
                "UNIT ECONOMICS — PENDING AUTHORIZED GDB056\n\n"
                "Gross-to-Net Waterfall (requires):\n"
                "  • fact_gross_price (unit USD prices)\n"
                "  • fact_pre_invoice_deductions\n"
                "  • fact_post_invoice_deductions\n\n"
                "COGS-to-Margin Breakdown (requires):\n"
                "  • fact_manufacturing_cost\n"
                "  • fact_freight_cost (freight_pct & other_cost_pct)\n\n"
                "No fabricated $ or false zeroes are displayed.\n"
                "See docs/data-gaps.md to enable Full-Finance Mode.",
                font_size=10, color="#334155", bg="#FFFFFF", border="#CBD5E1",
            ))

        elif pkey == "marketing":
            add_chrome(visuals, pkey, "Marketing View (Product Hierarchy & OpEx Rate Reference)")
            # Natasha Rao Toggle Button (GM% vs NP%)
            visuals.append(make_slicer("mkt:toggle", 108, 60, 220, 52, 300, "Profit Metric Toggle", "ProfitMetricToggle", "Metric", mode="Basic"))
            visuals.append(make_visual(
                "mkt:toggle_msg", 340, 60, 930, 52, 301, "card",
                query_state={"Values": {"projections": [proj_msr("Marketing Metric Status")]}},
                objects={
                    "labels": [{"properties": {"fontSize": lit_num(9), "color": lit_color("#1E40AF")}}],
                    "categoryLabels": [{"properties": {"show": lit_bool(False)}}],
                },
                vc_objects=make_vc_objects(bg="#EFF6FF", border="#93C5FD", show_title=False),
            ))
            # Upper Left: Product Hierarchy Matrix (drill-down!)
            visuals.append(make_visual(
                "mkt:matrix", 108, 124, 574, 272, 310, "pivotTable",
                query_state={
                    "Rows": {"projections": [
                        proj_col("dim_product", "division"),
                        proj_col("dim_product", "segment"),
                        proj_col("dim_product", "category"),
                        proj_col("dim_product", "product"),
                    ]},
                    "Values": {"projections": [
                        proj_msr("Actual Sold Qty"),
                        proj_msr("Qty Contribution %"),
                        proj_msr("Qty YoY % (Equal Coverage)"),
                    ]},
                },
                vc_objects=make_vc_objects(title="Product Hierarchy Drill-Down (Division → Segment → Category → Product)"),
            ))
            # Upper Right: Segment/Category Scatter
            visuals.append(make_visual(
                "mkt:scatter", 696, 124, 574, 272, 311, "scatterChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_product", "category")]},
                    "X": {"projections": [proj_msr("Actual Sold Qty")]},
                    "Y": {"projections": [proj_msr("Forecast Accuracy %")]},
                },
                vc_objects=make_vc_objects(title="Category Matrix: Volume vs FA % (GM%/NP% Pending GDB056)"),
            ))
            # Lower Left: Live OpEx Rates Table
            visuals.append(make_visual(
                "mkt:opex", 108, 408, 574, 270, 320, "tableEx",
                query_state={
                    "Values": {"projections": [
                        proj_col("dim_market", "market"),
                        proj_col("dim_fiscal_year", "fiscal_year_label"),
                        proj_msr("Ads & Promo Rate %"),
                        proj_msr("Other OpEx Rate %"),
                    ]}
                },
                vc_objects=make_vc_objects(title="Operating Expense Rates (% of Net Sales — Verified Against Targets)"),
            ))
            # Lower Right: Market Ranking Bar Chart
            visuals.append(make_visual(
                "mkt:mkts", 696, 408, 574, 270, 321, "clusteredBarChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_market", "market")]},
                    "Y": {"projections": [proj_msr("Actual Sold Qty")]},
                },
                vc_objects=make_vc_objects(title="Market Ranking by Actual Sold Units"),
            ))

        elif pkey == "supply_chain":
            add_chrome(visuals, pkey, "Supply Chain View — LIVE Forecast Accuracy & Risk")
            visuals.append(make_card("sc:k1", 108, 60, 276, 86, 300, "Forecast Accuracy % (Elapsed Only)", "Forecast Accuracy %"))
            visuals.append(make_card("sc:k2", 398, 60, 276, 86, 301, "Signed Net Error (Units)", "Net Error (Units)"))
            visuals.append(make_card("sc:k3", 688, 60, 276, 86, 302, "Absolute Error (Units)", "Abs Error (Units)"))
            visuals.append(make_card("sc:k4", 978, 60, 292, 86, 303, "Est. Qty (Actual + Future Fcst)", "Est Qty (Act + Future Fcst)"))

            # Middle Left: Monthly FA % vs PY + Net Error %
            visuals.append(make_visual(
                "sc:combo", 108, 158, 700, 240, 310, "lineClusteredColumnComboChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_date", "month_name_short")]},
                    "Y": {"projections": [proj_msr("Net Error %")]},
                    "Y2": {"projections": [proj_msr("Forecast Accuracy %"), proj_msr("FA % PY")]},
                },
                vc_objects=make_vc_objects(title="Monthly Forecast Accuracy % vs PY & Net Error % (Future Months Unscored)"),
            ))
            # Middle Right: Actual vs Future Forecast Stacked Volume
            visuals.append(make_visual(
                "sc:vol", 820, 158, 450, 240, 311, "stackedColumnChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_date", "month_name_short")]},
                    "Y": {"projections": [proj_msr("Actual Sold Qty"), proj_msr("Future Forecast Qty")]},
                },
                vc_objects=make_vc_objects(title="Actual Sold vs Future Forecast (Fixed Est Qty)"),
            ))
            # Bottom Left: Customer Accuracy Table
            visuals.append(make_visual(
                "sc:cust", 108, 410, 574, 268, 320, "tableEx",
                query_state={
                    "Values": {"projections": [
                        proj_col("dim_customer", "customer"),
                        proj_col("dim_market", "market"),
                        proj_msr("Elapsed Actual Qty"),
                        proj_msr("Elapsed Forecast Qty"),
                        proj_msr("Net Error %"),
                        proj_msr("Forecast Accuracy %"),
                        proj_msr("FA % PY"),
                        proj_msr("Bias Risk Icon"),
                    ]}
                },
                vc_objects=make_vc_objects(title="Customer Forecast Accuracy & Inventory Risk (EI / OOS)"),
            ))
            # Bottom Right: Product Accuracy Table
            visuals.append(make_visual(
                "sc:prod", 696, 410, 574, 268, 321, "tableEx",
                query_state={
                    "Values": {"projections": [
                        proj_col("dim_product", "product"),
                        proj_col("dim_product", "variant"),
                        proj_msr("Elapsed Actual Qty"),
                        proj_msr("Elapsed Forecast Qty"),
                        proj_msr("Net Error %"),
                        proj_msr("Forecast Accuracy %"),
                        proj_msr("Bias Risk Icon"),
                    ]}
                },
                vc_objects=make_vc_objects(title="Product Forecast Accuracy & Inventory Risk"),
            ))

        elif pkey == "executive":
            add_chrome(visuals, pkey, "Executive View — Strategic Summary")
            visuals.append(make_card("ex:k1", 108, 60, 276, 86, 300, "Est. Volume (Actual + Future Fcst)", "Est Qty (Act + Future Fcst)"))
            visuals.append(make_card("ex:k2", 398, 60, 276, 86, 301, "Target GM % (FY22)", "Target GM %"))
            visuals.append(make_card("ex:k3", 688, 60, 276, 86, 302, "AtliQ Market Share % (Annual FY)", "AtliQ Market Share %"))
            visuals.append(make_card("ex:k4", 978, 60, 292, 86, 303, "Forecast Accuracy % (Elapsed)", "Forecast Accuracy %"))

            # Left Middle: Key Insights by Sub Zone
            visuals.append(make_visual(
                "ex:subzone", 108, 158, 574, 240, 310, "tableEx",
                query_state={
                    "Values": {"projections": [
                        proj_col("dim_sub_zone", "sub_zone"),
                        proj_msr("Actual Sold Qty"),
                        proj_msr("Qty Contribution %"),
                        proj_msr("AtliQ Market Share %"),
                        proj_msr("Net Error %"),
                        proj_msr("Bias Risk Icon"),
                    ]}
                },
                vc_objects=make_vc_objects(title="Key Insights by Sub Zone (NA Fixed from 'nan')"),
            ))
            # Top Right 1: Division Donut
            visuals.append(make_visual(
                "ex:div_donut", 696, 158, 280, 178, 311, "donutChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_product", "division")]},
                    "Y": {"projections": [proj_msr("Actual Sold Qty")]},
                },
                vc_objects=make_vc_objects(title="Volume Share by Division"),
            ))
            # Top Right 2: Channel Donut
            visuals.append(make_visual(
                "ex:ch_donut", 990, 158, 280, 178, 312, "donutChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_customer", "channel")]},
                    "Y": {"projections": [proj_msr("Actual Sold Qty")]},
                },
                vc_objects=make_vc_objects(title="Volume Share by Channel"),
            ))
            # Middle Right: Annual Trend Combo (2018–2022 Est)
            visuals.append(make_visual(
                "ex:yr_trend", 696, 348, 574, 158, 320, "lineClusteredColumnComboChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_date", "fiscal_year_label")]},
                    "Y": {"projections": [proj_msr("Est Qty (Act + Future Fcst)")]},
                    "Y2": {"projections": [proj_msr("AtliQ Market Share %")]},
                },
                vc_objects=make_vc_objects(title="Annual Trend: Est. Volume (Units) & AtliQ Market Share %"),
            ))
            # Bottom Left: Competitor Market Share Ribbon Chart
            visuals.append(make_visual(
                "ex:ms_ribbon", 108, 410, 574, 268, 330, "ribbonChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_fiscal_year", "fiscal_year_label")]},
                    "Series": {"projections": [proj_col("fact_market_share", "manufacturer")]},
                    "Y": {"projections": [proj_msr("Market Share %")]},
                },
                vc_objects=make_vc_objects(title="PC Market Share Trend — AtliQ & Competitors (Annual FY USD $M)"),
            ))
            # Bottom Right 1 & 2: Top 5 Customers & Products
            visuals.append(make_visual(
                "ex:top_c", 696, 518, 280, 160, 331, "tableEx",
                query_state={
                    "Values": {"projections": [
                        proj_col("dim_customer", "customer"),
                        proj_msr("Qty Contribution %"),
                        proj_msr("Forecast Accuracy %"),
                    ]}
                },
                vc_objects=make_vc_objects(title="Top Customers (Volume & FA %)"),
            ))
            visuals.append(make_visual(
                "ex:top_p", 990, 518, 280, 160, 332, "tableEx",
                query_state={
                    "Values": {"projections": [
                        proj_col("dim_product", "product"),
                        proj_msr("Qty Contribution %"),
                        proj_msr("Forecast Accuracy %"),
                    ]}
                },
                vc_objects=make_vc_objects(title="Top Products (Volume & FA %)"),
            ))

        elif pkey == "tt_customer":
            visuals.append(make_visual(
                "tt:cust_line", 8, 8, 344, 204, 100, "lineChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_date", "month_name_short")]},
                    "Y": {"projections": [proj_msr("Actual Sold Qty"), proj_msr("Actual Sold Qty PY")]},
                },
                vc_objects=make_vc_objects(title="Customer Monthly Volume vs PY (Units)"),
            ))

        # Write page.json & visuals
        pdir = os.path.join(PAGES_DIR, pid)
        vdir = os.path.join(pdir, "visuals")
        os.makedirs(vdir, exist_ok=True)
        pjson = {
            "$schema": PAGE_SCHEMA,
            "name": pid,
            "displayName": pname,
            "displayOption": "FitToPage",
            "height": ph,
            "width": pw,
        }
        if is_tt:
            pjson["type"] = "Tooltip"
            pjson["visibility"] = "HiddenInViewMode"
        else:
            pjson["objects"] = {
                "background": [{
                    "properties": {
                        "color": lit_color("#F4F6FA"),
                        "transparency": lit_num(0),
                    }
                }]
            }
        write_json(os.path.join(pdir, "page.json"), pjson)
        for vis in visuals:
            vd = os.path.join(vdir, vis["name"])
            os.makedirs(vd, exist_ok=True)
            write_json(os.path.join(vd, "visual.json"), vis)

    # Write pages.json
    write_json(os.path.join(PAGES_DIR, "pages.json"), {
        "$schema": PAGES_SCHEMA,
        "pageOrder": [pid for _, pid, *_ in page_defs],
        "activePageName": pid_map["home"],
    })
    return len(page_defs)


if __name__ == "__main__":
    tbls, msrs = generate_semantic_model()
    pgs = generate_report()
    print(f"GENERATED Semantic Model: {len(tbls)} tables, {len(msrs)} measures, 16 relationships, 4 parameters")
    print(f"GENERATED PBIR Report: {pgs} pages (Home + 5 analytical views + 1 tooltip page), 1 Reset bookmark, custom theme registered")
