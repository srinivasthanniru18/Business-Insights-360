# Business Insights 360 — AtliQ Hardware

An independent, portfolio-grade rebuild of the **Codebasics AtliQ Hardware Business Insights 360** case study using **MySQL 8.x**, **Microsoft Power BI (PBIP / PBIR / TMDL)**, **Power Query M**, **DAX**, and **Microsoft Excel**.

- **Author:** Thanniru Srinivas
- **Repository:** `Business-Insights-360`
- **Build Status:** **Base Mode Live** (MySQL `gdb041` + 3 Excel workbooks loaded & reconciled; **GDB056 financial tables remain pending** — zero fabricated dollar figures).

> **Portfolio Transparency Notice:** This is an independent educational rebuild for a data analyst portfolio — not a real client engagement. No claims are made regarding real company savings, course completion, or external production deployment.

---

## 1. Business Problem
AtliQ Hardware, a global computer hardware manufacturer, previously tracked business performance in fragmented spreadsheets across departments. As global operations expanded, leadership lacked a single, validated analytics layer covering Finance, Sales, Marketing, Supply Chain, and Executive decision-making.

## 2. Project Objectives
1. Profile and validate the raw MySQL source (`gdb041`) and planning Excel workbooks **before** modeling.
2. Build a non-destructive, strict MySQL 8.x reporting schema (`bi360`) with clean fiscal logic (`Sep–Aug`), reusable tables, and saved stored procedures.
3. Implement a clean **snowflake semantic model** in Power BI using parameterized **Power Query M** (`Import` mode) and a **least-privilege read-only** database account (`bi360_reader`).
4. Author reliable **DAX measures** that respect grain alignment, avoid row-level percentage averaging, and keep future forecast-only months out of historical accuracy scoring.
5. Deliver a cohesive **6-page native Power BI report** (`Home`, `Finance`, `Sales`, `Marketing`, `Supply Chain`, `Executive`) plus a hidden tooltip page, openly distinguishing verified metrics from pending `GDB056` financials.

## 3. Technology Stack
| Layer | Tools |
|---|---|
| Database & ETL | **MySQL Server 8.x**, **MySQL Workbench 8.0**, **MySQL Connector/NET** |
| Profiling & Tooling | **Python 3.7+** (standard library read-only streaming profiler & PBIP validator) |
| BI & Modeling | **Microsoft Power BI Desktop** (native **PBIP / PBIR / TMDL** format), **Power Query M**, **DAX** |
| Cross-Validation | **Microsoft Excel** (independent validation workbook design) |
| Version Control | **Git** (source-friendly TMDL/PBIR definitions; raw data, caches & secrets excluded) |

## 4. Data Architecture

```mermaid
flowchart LR
    RAW[("MySQL gdb041 (raw, read-only)")] --> BI360[("MySQL bi360 (cleaned dims + fact_act_est)")]
    XL["Excel Planning Files (targets, opex rates, marketshare)"] --> PQ["Power Query M (Import + Validation)"]
    BI360 -->|"SELECT-only (bi360_reader)"| PQ
    PQ --> SM["Power BI Snowflake Model (TMDL, 19 tables, 16 rels)"]
    SM --> DAX["DAX Measures (_Measures, 51 Base Mode)"]
    DAX --> PBI["6-Page Native PBIR Report + Tooltip"]
    BI360 -.-> EXCEL["Excel Validation Workbook (local/)"]
    GDB56[("Pending GDB056 (missing from public snapshot)")] -.-> OPT["Optional Finance SQL/M/DAX (isolated)"]
```

- **Raw MySQL (`gdb041`):** `dim_customer` (`209`), `dim_market` (`27`), `dim_product` (`397`), `fact_sales_monthly` (`1,425,706` rows, ends `2021-12-01`), `fact_forecast_monthly` (`1,885,941` rows, ends `2022-08-01`).
- **Excel Inputs:** `targets.xlsx` (`NsGmTarget`, `321` FY2022 market-month rows), `operating-expenses-table.xlsx` (`113` market-year rate ratios), `marketshare-v2022.xlsx` (`123` annual sub-zone × category USD $M rows).
- **Missing External Source (`GDB056`):** `fact_gross_price`, `fact_pre_invoice_deductions`, `fact_post_invoice_deductions`, `fact_manufacturing_cost`, and `fact_freight_cost` are **absent** from the public snapshot. Details in [docs/data-gaps.md](docs/data-gaps.md).

## 5. Data Cleaning & Transformation
Key data-quality issues identified via [scripts/profile_reference_sources.py](scripts/profile_reference_sources.py) and fixed without modifying raw `gdb041`:

- **North America `'nan'` Key Bug Fixed:** `gdb041.dim_market` stored literal string `'nan'` for `Canada` and `USA` (pandas CSV export parsing `"NA"` as `NaN`), while `marketshare-v2022.xlsx` uses `'NA'`. Fixed in derived `bi360.dim_market` so North America never drops silently from Market Share.
- **Future Forecast-Only Months Protected:** Instead of coercing missing actuals to `0`, `bi360.fact_act_est` keeps actuals `NULL` in future months (`432,623` rows / `50.18M` forecast units) and flags `is_elapsed_month` vs `is_future_forecast_only`.
- **Market Share Denominator Protection:** `total_market_sales_$` is separated into `fact_market_total` (once per `sub_zone × category × fiscal_year`) **before** unpivoting the 6 manufacturers into `fact_market_share` — preventing a `6×` total inflation.
- **Source Quirks Documented (not silently altered):**
  - `targets.xlsx` misses `3` rows for `Columbia` (Dec 2021, Apr 2022, Aug 2022) and uses `₹` formatting on `ns_target` / `np_target`.
  - `operating-expenses-table.xlsx` omits `22` of `135` market-year combinations; empirically verified against FY2022 targets as **`% of Net Sales`**.
  - `marketshare-v2022.xlsx` has `1` blank cell (`NE / Personal Desktop / FY2019` AtliQ sales), preserved as `NULL`.
- Full audit trail in [docs/qa-log.md](docs/qa-log.md) and [docs/erd-and-dictionary.md](docs/erd-and-dictionary.md).

## 6. SQL Implementation (MySQL 8.x)
All scripts run strictly read-only against `gdb041` with `ONLY_FULL_GROUP_BY` enabled:

| Script | Purpose |
|---|---|
| [sql/00_execution_order_and_setup.md](sql/00_execution_order_and_setup.md) | Safe Windows import procedure & Workbench execution order |
| [sql/01_create_bi360_schema_and_functions.sql](sql/01_create_bi360_schema_and_functions.sql) | `bi360` schema, Sep–Aug fiscal functions, `dim_date`, cleaned dims (`'nan'` → `'NA'`) |
| [sql/02_data_quality_checks.sql](sql/02_data_quality_checks.sql) | 11 read-only profiling checks (duplicates, NULLs, orphans, 31 Aug boundary, `'nan'` check) |
| [sql/03_build_fact_act_est.sql](sql/03_build_fact_act_est.sql) | `UNION ALL + GROUP BY` aligned fact (`1,920,810` unique keys) + `etl_metadata` |
| [sql/04_supply_chain_procedures.sql](sql/04_supply_chain_procedures.sql) | `vw_sc_monthly_summary`, `sp_get_forecast_accuracy`, fixed `sp_get_forecast_accuracy_yoy_decline` (resolved Cartesian join missing `customer_code`!), `sp_get_top_n_products_by_qty` |
| [sql/05_base_analytics_and_explain.sql](sql/05_base_analytics_and_explain.sql) | Croma India FY2021 monthly breakdown, window-function shares, `EXPLAIN` / `EXPLAIN ANALYZE` |
| [sql/06_create_readonly_user_TEMPLATE.sql](sql/06_create_readonly_user_TEMPLATE.sql) | Least-privilege `bi360_reader@localhost` (`SELECT`-only template; no committed password) |
| [sql/optional_staging_trigger_demo.sql](sql/optional_staging_trigger_demo.sql) | Isolated staging-only demo covering `INSERT`, `UPDATE`, and `DELETE` triggers |
| `sql/optional_finance/` | Isolated validation & P&L scripts ready for authorized `GDB056` inputs |

## 7. Data Modeling (Snowflake Schema)
Full specification in [powerbi/data-model-design.md](powerbi/data-model-design.md):
- **19 tables** (`14` M Import + `4` disconnected DAX parameter tables + `_Measures`).
- **16 single-direction `many-to-one` relationships**, zero parallel active filter paths.
- Dedicated marked contiguous Date table (`dim_date`: `2017-09-01` → `2023-08-31`) with fiscal sort columns (`Sep=1 … Aug=12`).
- Annual-grain `dim_fiscal_year` kept disconnected from `dim_date` and bridged via `TREATAS` inside Market Share & OpEx measures to prevent ambiguous paths and monthly repetition.
- Hierarchies: `Geography Hierarchy`, `Product Hierarchy`, `Fiscal Calendar`.

## 8. DAX Measures (`51` Base Mode Measures)
Defined in [powerbi/dax/01_base_measures.dax](powerbi/dax/01_base_measures.dax) and inside `_Measures.tmdl` (pending finance DAX kept separate in [powerbi/dax/02_finance_pending_dax.md](powerbi/dax/02_finance_pending_dax.md)):
- **Volume:** `Actual Sold Qty`, `Forecast Qty (All Months)`, `Elapsed Actual Qty`, `Elapsed Forecast Qty`, `Future Forecast Qty`, `Est Qty (Act + Future Fcst)`, `Qty YoY % (Equal Coverage)`, `Qty Contribution %`
- **Supply Chain:** `Net Error (Units)`, `Abs Error (Units)`, `Net Error %`, `Abs Error %`, `Forecast Accuracy %`, `FA % PY`, `FA % YoY Change (pp)`, `Bias Risk Flag`, `Bias Risk Icon`
- **Targets & Rates:** `Target NS / GM / NP`, `Target GM %`, `Target NP %`, `Target Context Message`, `Ads & Promo Rate %`, `Other OpEx Rate %`
- **Market Share:** `Total Market Sales $M` (unduplicated), `Manufacturer Sales $M`, `Market Share %`, `AtliQ Market Share %`, `Market Share Coverage Check %`
- **Governance & Selectors:** `Last Refresh Label`, `Actual Cutoff Label`, `BenchmarkSelector`, `ProfitMetricToggle`, `TopBottomSelector`, `TolerancePP`, `Finance Pending Message`

## 9. Dashboard Pages (6 Analytical Pages + Tooltip)
Detailed breakdown in [docs/dashboard-pages.md](docs/dashboard-pages.md):
1. **Home:** Base Mode banner, 5 navigation cards, 4 headline KPIs, data sources, glossary & credits.
2. **Finance View:** Est Volume & FY2022 Target KPIs, Market Targets table, Monthly Est vs PY trend, Markets bar chart, Pending GDB056 notice.
3. **Sales View:** Tolerance slicer (`0–20 pp`, Bruce Haryali request — ready for GDB056), Customer & Product volume tables, Market Volume vs FA % matrix, Pending Unit Economics panel.
4. **Marketing View:** `GM % / NP %` toggle (Natasha Rao request — ready for GDB056), 4-level Product Hierarchy drill-down matrix, Category scatter, live OpEx Rate Reference table, Market ranking.
5. **Supply Chain View (100% Live):** FA %, Net Error, Abs Error & Est Qty KPIs, Monthly FA % vs PY & Net Error % combo chart, Actual vs Future Forecast stacked column chart (`columnChart`), 10-column Customer & Product FA / Bias Risk tables.
6. **Executive View:** Strategic KPIs, Sub-Zone table (with **`NA`** fixed), Division & Channel donuts, Annual Trend combo, Competitor Market Share ribbon chart, Top Customers & Top Products.
- **Hidden Tooltip:** `Customer Trend Tooltip` (Monthly Volume vs PY).

## 10. Verified Business Insights & Validation Results
Verified across the read-only Python profiler and live MySQL → Power BI Desktop refresh (cutoff `2021-12-01`):

- **Strong multi-year unit expansion:** Actual sold units grew from **`3.45M`** (FY2018) → **`10.78M`** (FY2019) → **`20.77M`** (FY2020) → **`50.16M`** (FY2021). In just 4 months of FY2022 (Sep–Dec 2021), sales reached **`40.11M`** units — projecting **`90.30M`** estimated full-year units (`90M` displayed on KPI card).
- **Headline bias masks SKU-level forecast volatility:** In FY2021, company-wide Net Error appears nearly balanced (`-1.52%`), yet true grain-level (`month × product × customer`) Forecast Accuracy is **`39.03%`** because over- and under-forecasts cancel out. In FY2022 YTD (Sep–Dec 2021), live Power BI shows **`37.2%` FA**, **`-3M` Signed Net Error** (`-9.48%`, OOS risk), and **`23M` Absolute Error**.
- **OpEx rates scale on Net Sales & compress target profitability:** Cross-checking `operating-expenses-table.xlsx` against FY2022 `targets.xlsx` confirms OpEx rates apply to **Net Sales** (e.g., Canada: `68.03%` vs `67.97%` implied; Norway: `31.31%` vs `31.05%`), explaining why combined FY2022 targets show **`38.34%` Gross Margin %** yet **`-14.19%` Net Profit %**.

## 11. Dashboard Screenshots
Add sanitized captures following [screenshots/README.md](screenshots/README.md):

- `screenshots/01_home.png` — Home & Navigation
- `screenshots/02_finance_view.png` — Finance View (Base Mode)
- `screenshots/03_sales_view.png` — Sales View
- `screenshots/04_marketing_view.png` — Marketing View
- `screenshots/05_supply_chain_view.png` — Supply Chain View (100% Live)
- `screenshots/06_executive_view.png` — Executive View
- `screenshots/07_data_model_view.png` — Snowflake Model View *(optional)*

## 12. Installation & Setup Instructions
1. **Prerequisites:** MySQL Server `8.x`, MySQL Workbench `8.0`, MySQL Connector/NET, Power BI Desktop (with `.pbip`/PBIR/TMDL enabled), Excel, Python `3.7+` (optional for validators).
2. **Database Setup:** Place `gdb041.sql.gz` locally inside `private-inputs/` or `local/` (gitignored), verify `gdb041` does not overwrite an existing DB, import cleanly, run `sql/01`–`05` in order, and create `bi360_reader@localhost` from `sql/06_create_readonly_user_TEMPLATE.sql`. See [sql/00_execution_order_and_setup.md](sql/00_execution_order_and_setup.md).
3. **Power BI Setup:** Open `powerbi/BusinessInsights360.pbip`, update `pExcelFolder` in **Transform data → Manage Parameters** to point to your local Excel folder, click **Home → Refresh**, and enter your `bi360_reader` credentials in Power BI's native dialog (never `root`).
4. **Validation Scripts (optional):**
   ```powershell
   py scripts/run_checks.py
   py scripts/validate_pbip_project.py
   ```
5. **Cross-Validation in Excel:** Follow [docs/excel-validation-guide.md](docs/excel-validation-guide.md) to build your own `local/BI360_Validation.xlsx` (do **not** reuse any external connection from reference files).

## 13. Limitations
- **Missing `GDB056` Financial Tables:** Gross Sales, Pre/Post-Invoice Deductions, Net Sales, COGS, Gross Margin (`$`, `%`, `/Unit`), Operating Expense `$`, Net Profit (`$`, `%`), and Market Badge cannot be computed from real data yet.
- **Currency Ambiguity in `targets.xlsx`:** `ns_target` and `np_target` carry Indian Rupee (`₹`) formatting while the case context specifies USD; requires source confirmation.
- **Partial FY2022 Actuals:** Sales end `2021-12-01`; `Jan–Aug 2022` are forecast-only months.
- **Manual UI Checks:** PBIP/PBIR structural validation passes automatically, while final pixel-level rendering, bookmark updates, tooltip binding, and Top-5 visual filters are completed in Power BI Desktop.

## 14. Future Enhancements
- Ingest authorized **`GDB056`** tables into an isolated `gdb056` schema and enable `sql/optional_finance/`, `powerbi/m_optional_finance/`, and `powerbi/dax/02_finance_pending_dax.md` to unlock the complete P&L statement, Gross-to-Net waterfall, Bruce's Tolerance filter, and Natasha's `GM % / NP %` toggle.
- Add automated CI checks (GitHub Actions running `scripts/validate_pbip_project.py` on push).
- Complete sanitized screenshots & interactive walkthrough GIF in `screenshots/`.
- Optional Power BI Service + Standard On-Premises Gateway setup if an eligible work/school account is available (see [docs/deployment-and-gateway.md](docs/deployment-and-gateway.md)).

## 15. Author Information
- **Thanniru Srinivas** — Independent Portfolio Rebuild (`Business-Insights-360`)
- Project tracking & verification log: [STATUS.md](STATUS.md) | Interview walkthrough: [docs/interview-walkthrough.md](docs/interview-walkthrough.md)

## 16. References & Acknowledgements
- **Codebasics:** Original *AtliQ Hardware — Business Insights 360* learning case and business requirements.
- **Abhilash17br:** Public read-only reference repository [`Project-Business-Insights-360`](https://github.com/Abhilash17br/Project-Business-Insights-360) (inspected at commit `c32dbd5c57654202c368ac793b4eb5c7610e794a`; no upstream scripts or external connections were executed or copied directly into the working pipeline).
