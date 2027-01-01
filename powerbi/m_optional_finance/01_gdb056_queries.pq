/*
  Power Query M — OPTIONAL FINANCE QUERIES (GDB056 — NOT IN ACTIVE REFRESH)
  Author: Thanniru Srinivas
  STATUS: PENDING — Do NOT load these into Power BI until authorized GDB056 tables
          are imported, validated with sql/optional_finance/01_validate_gdb056.sql,
          and unique-key checks pass!
  Why separate tables (not merged into fact_act_est)?
    Keeping annual/market lookup tables separate prevents accidental row
    multiplication inside the fact table and lets DAX surface missing-match counts.
*/

// Optional 1: dim_gross_price (unique on product_code + fiscal_year)
let
    Source = MySQL.Database(pServer, pFinanceDatabase, [ReturnSingleDatabase=true]),
    Nav    = Source{[Schema=pFinanceDatabase, Item="fact_gross_price"]}[Data],
    Typed  = Table.TransformColumnTypes(Nav, {
        {"product_code", type text},
        {"fiscal_year", Int64.Type},
        {"gross_price", type number}
    })
in
    Typed

// Optional 2: fact_pre_invoice_deductions (unique on customer_code + fiscal_year)
let
    Source = MySQL.Database(pServer, pFinanceDatabase, [ReturnSingleDatabase=true]),
    Nav    = Source{[Schema=pFinanceDatabase, Item="fact_pre_invoice_deductions"]}[Data],
    Typed  = Table.TransformColumnTypes(Nav, {
        {"customer_code", type text},
        {"fiscal_year", Int64.Type},
        {"pre_invoice_discount_pct", type number}
    })
in
    Typed

// Optional 3: fact_post_invoice_deductions (unique on date + product_code + customer_code)
let
    Source = MySQL.Database(pServer, pFinanceDatabase, [ReturnSingleDatabase=true]),
    Nav    = Source{[Schema=pFinanceDatabase, Item="fact_post_invoice_deductions"]}[Data],
    Renamed = Table.RenameColumns(Nav, {{"date", "month_start"}}),
    Typed  = Table.TransformColumnTypes(Renamed, {
        {"month_start", type date},
        {"product_code", type text},
        {"customer_code", type text},
        {"discounts_pct", type number},
        {"other_deductions_pct", type number}
    }),
    NormDate = Table.TransformColumns(Typed, {{"month_start", Date.StartOfMonth, type date}})
in
    NormDate

// Optional 4: fact_manufacturing_cost (unique on product_code + cost_year)
let
    Source = MySQL.Database(pServer, pFinanceDatabase, [ReturnSingleDatabase=true]),
    Nav    = Source{[Schema=pFinanceDatabase, Item="fact_manufacturing_cost"]}[Data],
    Renamed = Table.RenameColumns(Nav, {{"cost_year", "fiscal_year"}}),
    Typed  = Table.TransformColumnTypes(Renamed, {
        {"product_code", type text},
        {"fiscal_year", Int64.Type},
        {"manufacturing_cost", type number}
    })
in
    Typed

// Optional 5: fact_freight_cost (unique on market + fiscal_year)
let
    Source = MySQL.Database(pServer, pFinanceDatabase, [ReturnSingleDatabase=true]),
    Nav    = Source{[Schema=pFinanceDatabase, Item="fact_freight_cost"]}[Data],
    Typed  = Table.TransformColumnTypes(Nav, {
        {"market", type text},
        {"fiscal_year", Int64.Type},
        {"freight_pct", type number},
        {"other_cost_pct", type number}
    })
in
    Typed
