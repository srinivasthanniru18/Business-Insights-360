# Data Gaps & Source Availability Assessment

**Project:** Business Insights 360 — AtliQ Hardware (Independent Portfolio Rebuild)  
**Author:** Thanniru Srinivas  
**Credits:** Learning case by **Codebasics**; read-only reference snapshot from **Abhilash17br/Project-Business-Insights-360** (commit `c32dbd5c57654202c368ac793b4eb5c7610e794a`).

## 1. Summary

The inspected public reference snapshot contains **GDB041** (dimensions, sales quantities, and forecast quantities) plus three Excel workbooks (targets, operating expense rates, and market share). It does **not** contain the **GDB056** financial tables documented in `atliq-data-catalog.xlsx`, and no authorized local copy was found in `private-inputs/` (`private-inputs/` does not exist yet).

Accordingly, this project runs in **Base Mode (Verified Quantity, Forecast, Targets, OpEx Rates & Market Share)** until matching, authorized **GDB056** inputs are provided. Pending finance SQL, Power Query M, and DAX are kept completely separate from the active refresh chain. No financial values are fabricated, hard-coded, or defaulted to zero.

## 2. Available vs. Missing Tables

| Source / DB | Table / File | Status | Key / Grain | Notes |
|---|---|---|---|---|
| `gdb041` | `dim_customer` | **Available** | `customer_code` | No `region` column in source; derive region via `dim_market` on `market`. Column order: `customer, market, platform, channel, customer_code`. |
| `gdb041` | `dim_market` | **Available** | `market` | Columns: `market, sub_zone, region`. |
| `gdb041` | `dim_product` | **Available** | `product_code` | Columns: `product_code, division, segment, category, product, variant`. |
| `gdb041` | `fact_sales_monthly` | **Available** | `(date, product_code, customer_code)` | Denormalized 11-column table; `date` is `DATETIME`; **no `fiscal_year`**; actuals end December 2021. |
| `gdb041` | `fact_forecast_monthly` | **Available** | `(date, product_code, customer_code)` | Denormalized 11-column table; `date` is `DATETIME`; **no `fiscal_year`**; runs through August 2022. |
| Excel | `targets.xlsx` (`NsGmTarget`) | **Available (independent)** | `(market, month)` | FY2022 only (`2021-09-01` to `2022-08-01`). `ns_target` and `np_target` formatted with `₹` symbol despite USD context — verify currency confirmation before presenting as USD. |
| Excel | `operating-expenses-table.xlsx` (`Sheet1`) | **Available (rates only)** | `(market, fiscal_year)` | Decimal ratios (`ads_promotions_pct`, `other_operational_expense_pct`). Only 113 of 135 `(market, fiscal_year)` combinations present. |
| Excel | `marketshare-v2022.xlsx` (`Sheet1`) | **Available (independent)** | `(sub_zone, category, fy_desc)` | Annual sub-zone/category USD millions; blank `atliq_sales_$` in `NE / Personal Desktop / 2019`. |
| `gdb056` | `fact_gross_price` (`GrossPrice`) | **MISSING** | `(product_code, fiscal_year)` | Required for `gross_price` (USD per unit). Blocks Gross Sales, Market Badge, Pre/Post Invoice $, Net Sales, COGS, GM, NP. |
| `gdb056` | `fact_pre_invoice_deductions` (`PreInvoiceDeductions`) | **MISSING** | `(customer_code, fiscal_year)` | Required for `pre_invoice_discount_pct`. Blocks Pre-Invoice Deduction $ and Net Invoice Sales $. |
| `gdb056` | `fact_post_invoice_deductions` (`PostInvoiceDeductions`) | **MISSING** | `(date, product_code, customer_code)` | Required for `discounts_pct` and `other_deductions_pct`. Blocks Post-Invoice Deduction $ and Net Sales $. |
| `gdb056` | `fact_manufacturing_cost` (`ManufacturingCost`) | **MISSING** | `(product_code, cost_year / fiscal_year)` | Required for `manufacturing_cost` (USD per unit). Blocks Manufacturing Cost $, Total COGS $, GM $, GM %, NP $. |
| `gdb056` | `fact_freight_cost` (`FreightCost`) | **MISSING** | `(market, fiscal_year)` | Required for `freight_pct` and `other_cost_pct` (% of Net Sales). Blocks Freight Cost $, Other Cost $, Total COGS $, GM $, NP $. |
| `gdb013–gdb024` | Regional / Daily tables | **Out of scope / Not present** | Various | Listed in `atliq-data-catalog.xlsx` under Loki Lal; not part of the GDB041+GDB056 core case. |

## 3. Exact Missing Fields & Impact by Page

| Missing Table | Missing Fields | Required Join Key | Blocked Metrics & Features |
|---|---|---|---|
| `fact_gross_price` | `product_code`, `fiscal_year`, `gross_price` | `(product_code, fiscal_year)` | Gross Sales $, Gross Sales Mln, Market Badge (Gold > $5M), Croma unit price & gross revenue, Top 2 markets/region by gross sales |
| `fact_pre_invoice_deductions` | `customer_code`, `fiscal_year`, `pre_invoice_discount_pct` | `(customer_code, fiscal_year)` | Pre-Invoice Deduction $, Net Invoice Sales $ |
| `fact_post_invoice_deductions` | `date`, `product_code`, `customer_code`, `discounts_pct`, `other_deductions_pct` | `(date, product_code, customer_code)` | Post-Invoice Discount $, Post-Invoice Other Deduction $, Total Post-Invoice Deduction $, Net Sales $ |
| `fact_manufacturing_cost` | `product_code`, `cost_year`, `manufacturing_cost` | `(product_code, fiscal_year)` | Manufacturing Cost $, Total COGS $, Gross Margin $, Gross Margin %, GM/Unit |
| `fact_freight_cost` | `market`, `fiscal_year`, `freight_pct`, `other_cost_pct` | `(market, fiscal_year)` | Freight Cost $, Other Cost $, Total COGS $, Gross Margin $, Gross Margin %, Net Profit $, Net Profit % |

## 4. What Works Today (Base Mode — Zero Fabrication)

- **Supply Chain View (100% live from real data):** Actual Qty, Forecast Qty, Elapsed Forecast Qty, FY2022 Estimated Qty (Sep–Dec actual + Jan–Aug forecast), Signed Net Error, Absolute Error, Net Error %, Absolute Error %, Forecast Accuracy %, Prior-Year FA %, Bias Risk (`Excess Inventory` / `Out of Stock` / `Balanced`), Top/Bottom Customers & Products, future unscored month labeling.
- **Independent Target Context (`targets.xlsx`):** Target Net Sales, Target Gross Margin, Target Gross Margin %, Target Net Profit, Target Net Profit % (FY2022, market-month grain). **No actual vs. target variance** is computed until actual NS/GM/NP exist.
- **Independent OpEx Rates (`operating-expenses-table.xlsx`):** Ads & Promotions % and Other OpEx % rate table by market and fiscal year (displayed as reference rates only; no $ amounts until Net Sales exists).
- **Market Share View (`marketshare-v2022.xlsx`):** Total market sales $, AtliQ and competitor sales $, Market Share % across sub-zones, categories, and FY2018–FY2022.
- **Quantity-Based Views on Finance / Sales / Marketing / Executive:** Genuine sold units, YoY unit growth, product/division/channel unit mix, and clear **"Pending GDB056 Financial Inputs"** cards/placeholders for unsupported dollar and margin visuals.

## 5. How to Switch to Full-Finance Mode Later

1. Place your authorized `gdb056` dump or individual CSV/XLSX extracts inside `private-inputs/gdb056/` (already gitignored).
2. Inspect physical table names, column names, types, fiscal-year coverage, currency, and key uniqueness before mapping.
3. Run the isolated staging import into a fresh `gdb056` schema (never overwrite `gdb041`).
4. Run `sql/optional_finance/01_validate_gdb056.sql` to check duplicates, NULLs, orphan keys, and row-count preservation before/after every cost join.
5. Run `sql/optional_finance/02_finance_views_and_procs.sql` to create the `bi360` financial views and stored procedures.
6. In Power BI Desktop, switch query parameter `pIncludeFinance = true` (or load the optional finance M queries from `powerbi/m_optional_finance/`), refresh, and enable the optional finance DAX measures in `powerbi/dax/02_finance_pending_dax.md`.
7. Re-run every row in `docs/test-matrix.md` marked `Blocked (GDB056)` and update `STATUS.md`.

## 6. Note on Simulated Demo Data

No synthetic or simulated financial data has been created or mixed into the project. If you later explicitly ask for a deterministic synthetic demo for visual testing, it will be placed in a separate `synthetic_demo/` folder with a separate schema and a visible **"SYNTHETIC DEMO — NOT ACTUAL ATLIQ DATA"** banner on every affected page.
