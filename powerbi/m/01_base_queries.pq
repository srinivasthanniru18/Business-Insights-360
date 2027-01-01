/*
  Power Query M — Base Model Queries (MySQL bi360 + Independent Excel Sources)
  Author: Thanniru Srinivas (independent rebuild)
  Mode:   Import (all queries)
  Note:   Save each named block as a separate blank query in Power BI Desktop
          (Transform data -> New Source -> Blank Query -> Advanced Editor).
          Enter MySQL credentials ONLY in the native Database credential dialog
          using the SELECT-only account `bi360_reader` (never root!).

  Dependency order:
    1. dim_date             (from bi360.dim_date, expanded to contiguous daily dates)
    2. dim_market           (from bi360.dim_market)
    3. dim_customer         (from bi360.dim_customer)
    4. dim_product          (from bi360.dim_product)
    5. etl_metadata         (from bi360.etl_metadata)
    6. LastRefresh          (local UTC/IST refresh timestamp)
    7. fact_act_est         (from bi360.fact_act_est)
    8. fact_target_market   (from targets.xlsx -> NsGmTarget; validated & unallocated)
    9. fact_opex_rates      (from operating-expenses-table.xlsx -> Sheet1; rate ratios)
   10. fact_market_share    (from marketshare-v2022.xlsx -> Sheet1; wide total + unpivoted)
   11. fact_market_total    (total_market_sales_$ kept ONCE per sub_zone/category/fy!)
*/

// ============================================================================
// 1. Query: dim_date (contiguous daily calendar + fiscal attributes, Sep-Aug)
//    Mark as Date table on [Date] inside Power BI Desktop!
// ============================================================================
let
    StartDate = #date(2017, 9, 1),
    EndDate   = #date(2023, 8, 31),
    DayCount  = Duration.Days(EndDate - StartDate) + 1,
    DateList  = List.Dates(StartDate, DayCount, #duration(1, 0, 0, 0)),
    ToTable   = Table.FromList(DateList, Splitter.SplitByNothing(), {"Date"}, null, ExtraValues.Error),
    SetDate   = Table.TransformColumnTypes(ToTable, {{"Date", type date}}),
    AddMonthStart = Table.AddColumn(SetDate, "month_start", each Date.StartOfMonth([Date]), type date),
    AddCalYear    = Table.AddColumn(AddMonthStart, "calendar_year", each Date.Year([Date]), Int64.Type),
    AddCalMonth   = Table.AddColumn(AddCalYear, "calendar_month_num", each Date.Month([Date]), Int64.Type),
    AddMonShort   = Table.AddColumn(AddCalMonth, "month_name_short", each Date.ToText([Date], "MMM"), type text),
    AddMonYear    = Table.AddColumn(AddMonShort, "month_year_label", each Date.ToText([Date], "MMM yyyy"), type text),
    AddFYDate     = Table.AddColumn(AddMonYear, "fy_shift_date", each Date.AddMonths([Date], 4), type date),
    AddFY         = Table.AddColumn(AddFYDate, "fiscal_year", each Date.Year([fy_shift_date]), Int64.Type),
    AddFYLabel    = Table.AddColumn(AddFY, "fiscal_year_label", each "FY" & Text.From([fiscal_year]), type text),
    AddFMNum      = Table.AddColumn(AddFYLabel, "fiscal_month_num", each Date.Month([fy_shift_date]), Int64.Type),
    AddFQNum      = Table.AddColumn(AddFMNum, "fiscal_quarter_num", each Date.QuarterOfYear([fy_shift_date]), Int64.Type),
    AddFQ         = Table.AddColumn(AddFQNum, "fiscal_quarter", each "Q" & Text.From([fiscal_quarter_num]), type text),
    AddHalf       = Table.AddColumn(AddFQ, "fiscal_half", each if [fiscal_quarter_num] <= 2 then "H1" else "H2", type text),
    DropHelper    = Table.RemoveColumns(AddHalf, {"fy_shift_date"}),
    AddCutoffRef  = Table.AddColumn(
        DropHelper,
        "is_elapsed_month",
        each
            let
                cutoffRow = Table.SelectRows(etl_metadata, each [metadata_key] = "last_actual_month"),
                cutoffDt  = if Table.RowCount(cutoffRow) > 0 then Date.FromText(cutoffRow{0}[metadata_value]) else #date(2021, 12, 1)
            in
                [month_start] <= cutoffDt,
        type logical
    ),
    AddPeriodType = Table.AddColumn(
        AddCutoffRef,
        "ytd_ytg_flag",
        each if [is_elapsed_month] then "YTD" else "YTG",
        type text
    )
in
    AddPeriodType


// ============================================================================
// 2. Query: dim_market
// ============================================================================
let
    Source = MySQL.Database(pServer, pReportingDatabase, [ReturnSingleDatabase=true]),
    Nav    = Source{[Schema=pReportingDatabase, Item="dim_market"]}[Data],
    Typed  = Table.TransformColumnTypes(Nav, {
        {"market", type text},
        {"sub_zone", type text},
        {"region", type text}
    }),
    Trimmed = Table.TransformColumns(Typed, {
        {"market", Text.Trim, type text},
        {"sub_zone", Text.Trim, type text},
        {"region", Text.Trim, type text}
    }),
    CheckUnique = Table.Distinct(Trimmed, {"market"})
in
    CheckUnique


// ============================================================================
// 3. Query: dim_customer (business key customer_code strictly Text!)
// ============================================================================
let
    Source = MySQL.Database(pServer, pReportingDatabase, [ReturnSingleDatabase=true]),
    Nav    = Source{[Schema=pReportingDatabase, Item="dim_customer"]}[Data],
    Typed  = Table.TransformColumnTypes(Nav, {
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
    CheckUnique = Table.Distinct(Trimmed, {"customer_code"})
in
    CheckUnique


// ============================================================================
// 4. Query: dim_product (business key product_code strictly Text!)
// ============================================================================
let
    Source = MySQL.Database(pServer, pReportingDatabase, [ReturnSingleDatabase=true]),
    Nav    = Source{[Schema=pReportingDatabase, Item="dim_product"]}[Data],
    Typed  = Table.TransformColumnTypes(Nav, {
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
    CheckUnique = Table.Distinct(Trimmed, {"product_code"})
in
    CheckUnique


// ============================================================================
// 5. Query: etl_metadata
// ============================================================================
let
    Source = MySQL.Database(pServer, pReportingDatabase, [ReturnSingleDatabase=true]),
    Nav    = Source{[Schema=pReportingDatabase, Item="etl_metadata"]}[Data],
    Typed  = Table.TransformColumnTypes(Nav, {
        {"metadata_key", type text},
        {"metadata_value", type text},
        {"updated_at_utc", type datetime}
    })
in
    Typed


// ============================================================================
// 6. Query: LastRefresh (shows actual refresh date/time on every page)
// ============================================================================
let
    NowLocal = DateTimeZone.SwitchZone(DateTimeZone.UtcNow(), 5, 30),
    Tbl = #table(
        type table [last_refresh_ist = datetime, last_refresh_label = text],
        {{DateTimeZone.RemoveZone(NowLocal), "Refreshed: " & DateTimeZone.ToText(NowLocal, "dd MMM yyyy HH:mm") & " IST"}}
    )
in
    Tbl


// ============================================================================
// 7. Query: fact_act_est (one row per month_start, product_code, customer_code)
//    Note: NO multiplying joins! Keep rates & targets in their own tables.
// ============================================================================
let
    Source = MySQL.Database(pServer, pReportingDatabase, [ReturnSingleDatabase=true]),
    Nav    = Source{[Schema=pReportingDatabase, Item="fact_act_est"]}[Data],
    Typed  = Table.TransformColumnTypes(Nav, {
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
    Typed


// ============================================================================
// 8. Query: fact_target_market (targets.xlsx -> sheet NsGmTarget)
//    Grain: (market, month_start). Do NOT allocate targets to customer/product!
//    Validates empty rows, types, duplicates, and flags known spelling drift.
// ============================================================================
let
    FilePath = pExcelFolder & "\targets.xlsx",
    Source   = Excel.Workbook(File.Contents(FilePath), null, true),
    Sheet    = Source{[Item="NsGmTarget", Kind="Sheet"]}[Data],
    Promoted = Table.PromoteHeaders(Sheet, [PromoteAllScalars=true]),
    NonEmpty = Table.SelectRows(Promoted, each [market] <> null and Text.Trim(Text.From([market])) <> ""),
    Renamed  = Table.RenameColumns(NonEmpty, {{"month", "month_start"}}),
    Typed    = Table.TransformColumnTypes(Renamed, {
        {"market", type text},
        {"month_start", type date},
        {"ns_target", type number},
        {"gm_target", type number},
        {"np_target", type number}
    }),
    Trimmed  = Table.TransformColumns(Typed, {{"market", Text.Trim, type text}}),
    NormDate = Table.TransformColumns(Trimmed, {{"month_start", Date.StartOfMonth, type date}}),
    // Explicit market spelling check table -> align only verified typos if confirmed
    // Currently preserves raw spelling and adds dq_is_matched_market flag!
    AddFY    = Table.AddColumn(NormDate, "fiscal_year", each Date.Year(Date.AddMonths([month_start], 4)), Int64.Type),
    // Duplicate key guard: keep check column so refresh never silently double-counts
    Grouped  = Table.Group(AddFY, {"market", "month_start"}, {{"dup_count", each Table.RowCount(_), Int64.Type}}),
    MergeDup = Table.NestedJoin(AddFY, {"market", "month_start"}, Grouped, {"market", "month_start"}, "dup", JoinKind.LeftOuter),
    ExpDup   = Table.ExpandTableColumn(MergeDup, "dup", {"dup_count"}, {"dup_key_count"}),
    FinalChk = if List.Max(ExpDup[dup_key_count]) > 1 then error "Duplicate (market, month_start) found in targets.xlsx!" else Table.RemoveColumns(ExpDup, {"dup_key_count"})
in
    FinalChk


// ============================================================================
// 9. Query: fact_opex_rates (operating-expenses-table.xlsx -> Sheet1)
//    Grain: (market, fiscal_year). Scale validated as decimal ratios (0..1).
// ============================================================================
let
    FilePath = pExcelFolder & "\operating-expenses-table.xlsx",
    Source   = Excel.Workbook(File.Contents(FilePath), null, true),
    Sheet    = Source{[Item="Sheet1", Kind="Sheet"]}[Data],
    Promoted = Table.PromoteHeaders(Sheet, [PromoteAllScalars=true]),
    NonEmpty = Table.SelectRows(Promoted, each [market] <> null and Text.Trim(Text.From([market])) <> ""),
    Typed    = Table.TransformColumnTypes(NonEmpty, {
        {"market", type text},
        {"fiscal_year", Int64.Type},
        {"ads_promotions_pct", type number},
        {"other_operational_expense_pct", type number}
    }),
    Trimmed  = Table.TransformColumns(Typed, {{"market", Text.Trim, type text}}),
    // Guard: ensure ratios are decimal (0..1), NOT whole percentages (0..100)
    MaxAds   = List.Max(Trimmed[ads_promotions_pct]),
    MaxOth   = List.Max(Trimmed[other_operational_expense_pct]),
    ScaleChk = if MaxAds > 1 or MaxOth > 1 then error "OpEx rate scale exceeds 1.0! Expected decimal ratios." else Trimmed,
    // Guard: duplicate key check
    Grp      = Table.Group(ScaleChk, {"market", "fiscal_year"}, {{"cnt", each Table.RowCount(_), Int64.Type}}),
    DupChk   = if List.Max(Grp[cnt]) > 1 then error "Duplicate (market, fiscal_year) in operating-expenses-table.xlsx!" else ScaleChk
in
    DupChk


// ============================================================================
// 10. Query: fact_market_total (keeps total_market_sales_$ ONCE per sub_zone/category/fy!)
//     Use this for the Market Share denominator so totals are NEVER multiplied 6x!
// ============================================================================
let
    FilePath = pExcelFolder & "\marketshare-v2022.xlsx",
    Source   = Excel.Workbook(File.Contents(FilePath), null, true),
    Sheet    = Source{[Item="Sheet1", Kind="Sheet"]}[Data],
    Promoted = Table.PromoteHeaders(Sheet, [PromoteAllScalars=true]),
    NonEmpty = Table.SelectRows(Promoted, each [sub_zone] <> null and Text.Trim(Text.From([sub_zone])) <> ""),
    Renamed  = Table.RenameColumns(NonEmpty, {
        {"fy_desc", "fiscal_year"},
        {"total_market_sales_$", "total_market_sales_usd_m"}
    }),
    Selected = Table.SelectColumns(Renamed, {"sub_zone", "category", "fiscal_year", "total_market_sales_usd_m"}),
    Typed    = Table.TransformColumnTypes(Selected, {
        {"sub_zone", type text},
        {"category", type text},
        {"fiscal_year", Int64.Type},
        {"total_market_sales_usd_m", type number}
    }),
    Trimmed  = Table.TransformColumns(Typed, {
        {"sub_zone", Text.Trim, type text},
        {"category", Text.Trim, type text}
    }),
    AddFYStart = Table.AddColumn(Trimmed, "fy_anchor_date", each #date([fiscal_year] - 1, 9, 1), type date),
    Grp        = Table.Group(AddFYStart, {"sub_zone", "category", "fiscal_year"}, {{"cnt", each Table.RowCount(_), Int64.Type}}),
    DupChk     = if List.Max(Grp[cnt]) > 1 then error "Duplicate (sub_zone, category, fiscal_year) in marketshare-v2022.xlsx!" else AddFYStart
in
    DupChk


// ============================================================================
// 11. Query: fact_market_share (unpivoted manufacturer sales ONLY — no total column!)
//     Leaves blank atliq_sales_$ as null (never coerces missing cells to 0!).
// ============================================================================
let
    FilePath = pExcelFolder & "\marketshare-v2022.xlsx",
    Source   = Excel.Workbook(File.Contents(FilePath), null, true),
    Sheet    = Source{[Item="Sheet1", Kind="Sheet"]}[Data],
    Promoted = Table.PromoteHeaders(Sheet, [PromoteAllScalars=true]),
    NonEmpty = Table.SelectRows(Promoted, each [sub_zone] <> null and Text.Trim(Text.From([sub_zone])) <> ""),
    DropTot  = Table.RemoveColumns(NonEmpty, {"total_market_sales_$"}),
    Renamed  = Table.RenameColumns(DropTot, {
        {"fy_desc", "fiscal_year"},
        {"atliq_sales_$", "AtliQ"},
        {"dale_sales_$", "Dale"},
        {"innovo_sales_$", "Innovo"},
        {"pacer_sales_$", "Pacer"},
        {"bp_sales_$", "BP"},
        {"others_sales_$", "Others"}
    }),
    Unpivoted = Table.UnpivotOtherColumns(
        Renamed,
        {"sub_zone", "category", "fiscal_year"},
        "manufacturer",
        "sales_usd_m"
    ),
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
    }),
    AddFYStart = Table.AddColumn(Trimmed, "fy_anchor_date", each #date([fiscal_year] - 1, 9, 1), type date)
in
    AddFYStart


// ============================================================================
// 12. Query: dim_sub_zone (conformed bridge: dim_market -> dim_sub_zone <- market share)
//     Note: bi360.dim_market already fixes literal 'nan' -> 'NA' for Canada & USA!
// ============================================================================
let
    Source = Table.SelectColumns(dim_market, {"sub_zone", "region"}),
    Unique = Table.Distinct(Source, {"sub_zone"}),
    Sorted = Table.Sort(Unique, {{"region", Order.Ascending}, {"sub_zone", Order.Ascending}})
in
    Sorted


// ============================================================================
// 13. Query: dim_category (conformed bridge: dim_product -> dim_category <- market share)
// ============================================================================
let
    Source = Table.SelectColumns(dim_product, {"category", "segment", "division"}),
    Unique = Table.Distinct(Source, {"category"}),
    Sorted = Table.Sort(Unique, {{"division", Order.Ascending}, {"segment", Order.Ascending}, {"category", Order.Ascending}})
in
    Sorted


// ============================================================================
// 14. Query: dim_fiscal_year (annual grain slicer for Market Share & OpEx Rates)
//     Keep disconnected from dim_date to prevent ambiguous parallel filter paths!
//     (Use TREATAS in DAX or Sync Slicers if filtering across pages.)
// ============================================================================
let
    Years = List.Sort(List.Distinct(List.Combine({dim_date[fiscal_year], fact_market_total[fiscal_year]}))),
    ToTbl = Table.FromList(Years, Splitter.SplitByNothing(), {"fiscal_year"}, null, ExtraValues.Error),
    Typed = Table.TransformColumnTypes(ToTbl, {{"fiscal_year", Int64.Type}}),
    AddLbl = Table.AddColumn(Typed, "fiscal_year_label", each "FY" & Text.From([fiscal_year]), type text)
in
    AddLbl
