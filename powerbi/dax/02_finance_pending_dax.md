# Optional Finance DAX Measures (Pending Authorized GDB056)

**Author:** Thanniru Srinivas  
**Status:** **NOT active in Base Mode.** Load these measures into `_Measures` **only after** authorized `gdb056` tables pass `sql/optional_finance/01_validate_gdb056.sql` and the optional M queries in `powerbi/m_optional_finance/01_gdb056_queries.pq` are loaded.

## 1. Formula Verification Notes (Fixes vs. Reference `metrics-and-visual-list-finance-view.xlsx`)

- **Fixed typo in Row 10:** `Post Invoice other Deduction $` uses **Post** Invoice other deductions (reference sheet wrote `"Pre Invoice other Deduction"`).
- **Fixed circular reference in Row 11:** `Total Post Invoice Deduction $ = [Post Invoice Discount $] + [Post Invoice Other Deduction $]` (reference sheet referenced itself!).
- **Valuation rule:** Confirm every percentage base against the catalog and source:
  - `Pre-Invoice Deduction $` = `Gross Sales $ × pre_invoice_discount_pct`
  - `Net Invoice Sales $` = `Gross Sales $ - Pre-Invoice Deduction $`
  - `Post-Invoice Discount $` = `Net Invoice Sales $ × discounts_pct`
  - `Post-Invoice Other Deduction $` = `Net Invoice Sales $ × other_deductions_pct`
  - `Net Sales $` = `Net Invoice Sales $ - Total Post Invoice Deduction $`
  - `Manufacturing Cost $` = `Qty × manufacturing_cost` (unit cost)
  - `Freight Cost $` = `Net Sales $ × freight_pct`
  - `Other Cost $` = `Net Sales $ × other_cost_pct`
  - `Total COGS $` = `Manufacturing Cost $ + Freight Cost $ + Other Cost $`
  - `Gross Margin $` = `Net Sales $ - Total COGS $`
  - `Ads & Promo $` = `Net Sales $ × ads_promotions_pct` (empirically verified against `targets.xlsx`!)
  - `Other OpEx $` = `Net Sales $ × other_operational_expense_pct` (empirically verified against `targets.xlsx`!)
  - `Net Profit $` = `Gross Margin $ - Total OpEx $`

## 2. Core Finance Measures (DAX)

```dax
// Missing-lookup counters (surface incomplete totals instead of hiding them!)
[Missing Gross Price Rows] =
SUMX(
    FILTER(fact_act_est, fact_act_est[has_actual] = 1),
    IF(
        ISBLANK(
            LOOKUPVALUE(
                dim_gross_price[gross_price],
                dim_gross_price[product_code], fact_act_est[product_code],
                dim_gross_price[fiscal_year], fact_act_est[fiscal_year]
            )
        ),
        1, 0
    )
)

[Gross Sales $] =
SUMX(
    FILTER(fact_act_est, fact_act_est[has_actual] = 1),
    VAR UnitPrice =
        LOOKUPVALUE(
            dim_gross_price[gross_price],
            dim_gross_price[product_code], fact_act_est[product_code],
            dim_gross_price[fiscal_year], fact_act_est[fiscal_year]
        )
    RETURN fact_act_est[sold_quantity] * UnitPrice
)

[Gross Sales $M] = DIVIDE([Gross Sales $], 1000000, BLANK())

[Pre-Invoice Deduction $] =
SUMX(
    FILTER(fact_act_est, fact_act_est[has_actual] = 1),
    VAR UnitPrice = LOOKUPVALUE(dim_gross_price[gross_price], dim_gross_price[product_code], fact_act_est[product_code], dim_gross_price[fiscal_year], fact_act_est[fiscal_year])
    VAR PrePct = LOOKUPVALUE(fact_pre_invoice_deductions[pre_invoice_discount_pct], fact_pre_invoice_deductions[customer_code], fact_act_est[customer_code], fact_pre_invoice_deductions[fiscal_year], fact_act_est[fiscal_year])
    RETURN fact_act_est[sold_quantity] * UnitPrice * PrePct
)

[Net Invoice Sales $] = [Gross Sales $] - [Pre-Invoice Deduction $]

[Post-Invoice Discount $] =
SUMX(
    FILTER(fact_act_est, fact_act_est[has_actual] = 1),
    VAR UnitPrice = LOOKUPVALUE(dim_gross_price[gross_price], dim_gross_price[product_code], fact_act_est[product_code], dim_gross_price[fiscal_year], fact_act_est[fiscal_year])
    VAR PrePct = LOOKUPVALUE(fact_pre_invoice_deductions[pre_invoice_discount_pct], fact_pre_invoice_deductions[customer_code], fact_act_est[customer_code], fact_pre_invoice_deductions[fiscal_year], fact_act_est[fiscal_year])
    VAR PostDisc = LOOKUPVALUE(fact_post_invoice_deductions[discounts_pct], fact_post_invoice_deductions[month_start], fact_act_est[month_start], fact_post_invoice_deductions[product_code], fact_act_est[product_code], fact_post_invoice_deductions[customer_code], fact_act_est[customer_code])
    RETURN fact_act_est[sold_quantity] * UnitPrice * (1 - PrePct) * PostDisc
)

[Post-Invoice Other Deduction $] =
SUMX(
    FILTER(fact_act_est, fact_act_est[has_actual] = 1),
    VAR UnitPrice = LOOKUPVALUE(dim_gross_price[gross_price], dim_gross_price[product_code], fact_act_est[product_code], dim_gross_price[fiscal_year], fact_act_est[fiscal_year])
    VAR PrePct = LOOKUPVALUE(fact_pre_invoice_deductions[pre_invoice_discount_pct], fact_pre_invoice_deductions[customer_code], fact_act_est[customer_code], fact_pre_invoice_deductions[fiscal_year], fact_act_est[fiscal_year])
    VAR PostOther = LOOKUPVALUE(fact_post_invoice_deductions[other_deductions_pct], fact_post_invoice_deductions[month_start], fact_act_est[month_start], fact_post_invoice_deductions[product_code], fact_act_est[product_code], fact_post_invoice_deductions[customer_code], fact_act_est[customer_code])
    RETURN fact_act_est[sold_quantity] * UnitPrice * (1 - PrePct) * PostOther
)

[Total Post-Invoice Deduction $] = [Post-Invoice Discount $] + [Post-Invoice Other Deduction $]

[Net Sales $] = [Net Invoice Sales $] - [Total Post-Invoice Deduction $]
[Net Sales $M] = DIVIDE([Net Sales $], 1000000, BLANK())

[Manufacturing Cost $] =
SUMX(
    FILTER(fact_act_est, fact_act_est[has_actual] = 1),
    VAR MfgUnit = LOOKUPVALUE(fact_manufacturing_cost[manufacturing_cost], fact_manufacturing_cost[product_code], fact_act_est[product_code], fact_manufacturing_cost[fiscal_year], fact_act_est[fiscal_year])
    RETURN fact_act_est[sold_quantity] * MfgUnit
)

// Freight, Other Cost & OpEx computed per (market, fiscal_year) to avoid row-level repetition
[Freight Cost $] =
SUMX(
    SUMMARIZE(fact_act_est, dim_market[market], dim_date[fiscal_year]),
    VAR NS = [Net Sales $]
    VAR Pct = LOOKUPVALUE(fact_freight_cost[freight_pct], fact_freight_cost[market], dim_market[market], fact_freight_cost[fiscal_year], dim_date[fiscal_year])
    RETURN IF(ISBLANK(Pct), BLANK(), NS * Pct)
)

[Other Cost $] =
SUMX(
    SUMMARIZE(fact_act_est, dim_market[market], dim_date[fiscal_year]),
    VAR NS = [Net Sales $]
    VAR Pct = LOOKUPVALUE(fact_freight_cost[other_cost_pct], fact_freight_cost[market], dim_market[market], fact_freight_cost[fiscal_year], dim_date[fiscal_year])
    RETURN IF(ISBLANK(Pct), BLANK(), NS * Pct)
)

[Total COGS $] =
VAR M = [Manufacturing Cost $]
VAR F = [Freight Cost $]
VAR O = [Other Cost $]
RETURN IF(ISBLANK(M) || ISBLANK(F) || ISBLANK(O), BLANK(), M + F + O)

[Gross Margin $] =
IF(ISBLANK([Net Sales $]) || ISBLANK([Total COGS $]), BLANK(), [Net Sales $] - [Total COGS $])

[Gross Margin %] = DIVIDE([Gross Margin $], [Net Sales $], BLANK())
[GM / Unit]      = DIVIDE([Gross Margin $], [Actual Sold Qty], BLANK())

[Ads & Promo $] =
SUMX(
    SUMMARIZE(fact_act_est, dim_market[market], dim_date[fiscal_year]),
    VAR NS = [Net Sales $]
    VAR Pct = LOOKUPVALUE(fact_opex_rates[ads_promotions_pct], fact_opex_rates[market], dim_market[market], fact_opex_rates[fiscal_year], dim_date[fiscal_year])
    RETURN IF(ISBLANK(Pct), BLANK(), NS * Pct)
)

[Other OpEx $] =
SUMX(
    SUMMARIZE(fact_act_est, dim_market[market], dim_date[fiscal_year]),
    VAR NS = [Net Sales $]
    VAR Pct = LOOKUPVALUE(fact_opex_rates[other_operational_expense_pct], fact_opex_rates[market], dim_market[market], fact_opex_rates[fiscal_year], dim_date[fiscal_year])
    RETURN IF(ISBLANK(Pct), BLANK(), NS * Pct)
)

[Total OpEx $] =
IF(ISBLANK([Ads & Promo $]) || ISBLANK([Other OpEx $]), BLANK(), [Ads & Promo $] + [Other OpEx $])

[Net Profit $] =
IF(ISBLANK([Gross Margin $]) || ISBLANK([Total OpEx $]), BLANK(), [Gross Margin $] - [Total OpEx $])

[Net Profit %] = DIVIDE([Net Profit $], [Net Sales $], BLANK())
```

## 3. Ordered Disconnected P&L Row Table (`ROWS (2)` extended through Net Profit %)

Create calculated table `dim_pnl_rows` (sort `Line Item` by `SortOrder`):

| SortOrder | Line Item | IsPct | IsUnit |
|---:|---|---|---|
| 1 | Gross Sales | FALSE | FALSE |
| 2 | - Pre Invoice Deduction | FALSE | FALSE |
| 3 | Net Invoice Sales | FALSE | FALSE |
| 4 | - Post Discounts | FALSE | FALSE |
| 5 | - Post Deductions | FALSE | FALSE |
| 6 | Total Post Invoice Deduction | FALSE | FALSE |
| 7 | Net Sales | FALSE | FALSE |
| 8 | - Manufacturing Cost | FALSE | FALSE |
| 9 | - Freight Cost | FALSE | FALSE |
| 10 | - Other Cost | FALSE | FALSE |
| 11 | Total COGS | FALSE | FALSE |
| 12 | Gross Margin | FALSE | FALSE |
| 13 | Gross Margin % | TRUE | FALSE |
| 14 | GM / Unit | FALSE | TRUE |
| 15 | - Ads & Promotions | FALSE | FALSE |
| 16 | - Other Operating Expense | FALSE | FALSE |
| 17 | Total Operating Expenses | FALSE | FALSE |
| 18 | Net Profit | FALSE | FALSE |
| 19 | Net Profit % | TRUE | FALSE |

```dax
[P&L Value] =
VAR Line = SELECTEDVALUE(dim_pnl_rows[SortOrder])
RETURN
    SWITCH(
        Line,
        1,  [Gross Sales $],
        2,  -[Pre-Invoice Deduction $],
        3,  [Net Invoice Sales $],
        4,  -[Post-Invoice Discount $],
        5,  -[Post-Invoice Other Deduction $],
        6,  -[Total Post-Invoice Deduction $],
        7,  [Net Sales $],
        8,  -[Manufacturing Cost $],
        9,  -[Freight Cost $],
        10, -[Other Cost $],
        11, -[Total COGS $],
        12, [Gross Margin $],
        13, [Gross Margin %],
        14, [GM / Unit],
        15, -[Ads & Promo $],
        16, -[Other OpEx $],
        17, -[Total OpEx $],
        18, [Net Profit $],
        19, [Net Profit %],
        BLANK()
    )

// Use Dynamic Format String (Power BI Desktop -> Measure Format -> Dynamic):
// IF(SELECTEDVALUE(dim_pnl_rows[IsPct]), "0.0%", IF(SELECTEDVALUE(dim_pnl_rows[IsUnit]), "$#,##0.00", "$#,##0.0,,\"M\""))

[P&L Benchmark Value] =
VAR BM = [Selected Benchmark]
VAR Line = SELECTEDVALUE(dim_pnl_rows[SortOrder])
RETURN
    IF(
        BM = "LY",
        CALCULATE([P&L Value], SAMEPERIODLASTYEAR(dim_date[Date])),
        SWITCH(
            Line,
            7,  [Target NS (Raw Units — Verify Currency)],
            12, [Target GM (Raw Units — Verify Currency)],
            13, [Target GM %],
            18, [Target NP (Raw Units — Verify Currency)],
            19, [Target NP %],
            BLANK() // Unsupported target lines intentionally suppressed!
        )
    )

[P&L Change (Abs / pp)] =
VAR Cur = [P&L Value]
VAR Pri = [P&L Benchmark Value]
RETURN IF(NOT ISBLANK(Cur) && NOT ISBLANK(Pri), Cur - Pri, BLANK())

[P&L Change (%)] =
IF(
    SELECTEDVALUE(dim_pnl_rows[IsPct]),
    BLANK(), // Use percentage-point (pp) change for ratios!
    DIVIDE([P&L Change (Abs / pp)], ABS([P&L Benchmark Value]), BLANK())
)
```

## 4. Stakeholder Controls (Bruce & Natasha)

```dax
// Bruce Haryali: GM % vs Target Tolerance Filter (pp)
[GM % vs Target (pp)] =
VAR ActGM = [Gross Margin %]
VAR TgtGM = [Target GM %]
RETURN IF(NOT ISBLANK(ActGM) && NOT ISBLANK(TgtGM), (ActGM - TgtGM) * 100, BLANK())

[Within Tolerance Flag] =
VAR Gap = ABS([GM % vs Target (pp)])
VAR Tol = [Selected Tolerance (pp)]
RETURN
    SWITCH(
        TRUE(),
        ISBLANK(Gap), "No Target",
        Gap <= Tol, "Inside Tolerance",
        "Outside Tolerance"
    )

// Use as visual-level filter on Sales Performance Matrix = 1 to show OUTSIDE tolerance deviations:
[Outside Tolerance Filter] = IF([Within Tolerance Flag] = "Outside Tolerance", 1, 0)

// Natasha Rao: Marketing Profitability Toggle (GM % vs NP %)
[Selected Profitability %] =
IF([Selected Profit Metric] = "NP %", [Net Profit %], [Gross Margin %])
```
