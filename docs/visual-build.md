# Power BI Report Visual Build Specification (6 Pages)

**Author:** Thanniru Srinivas (independent rebuild)  
**Theme:** Import `powerbi/theme/atliq-bi360-light.json` (**View → Themes → Browse for themes**).  
**Canvas:** 16:9 (`1280 × 720 px`), Light background (`#F4F6FA`), blue accents (`#1D4ED8`), white cards (`#FFFFFF`, subtle border `#E2E8F0`).  
**Global Left Navigation Rail:** `x=0, y=0, w=72, h=720` (white/navy strip with 6 icon/text buttons linking via Page Navigation to **Home, Finance, Sales, Marketing, Supply Chain, Executive**). Highlight the active page button. **Every page includes the Executive link.**  
**Global Top Filter Bar:** `x=80, y=8, w=1188, h=56` (Region/Market, Customer, Segment/Category/Product, Fiscal Year, Quarter, YTD/YTG, Benchmark `LY`/`Target` where applicable, plus **Reset Filters** bookmark button).  
**Global Footer Strip:** `x=80, y=696, w=1188, h=20` showing `[Last Refresh Label]`, `[Actual Cutoff Label]`, `"Currency: USD ($M) | Volume: Units"`, and glossary `"BM=Benchmark, LY=Last Year, EI=Excess Inventory, OOS=Out of Stock"`.

> **Base Mode Rule (Current State — No GDB056):** Show **genuine quantity-based visuals** with clearly labeled titles (e.g., `"Sold Units"` — never call quantity `"Revenue"`!), and place a clean white card displaying `[Finance Pending Message]` for any `$`, `GM %`, or `NP %` section that requires GDB056.

---

## Page 1: Home (Overview & Navigation)
- **Layout:** Hero header (`AtliQ Hardware — Business Insights 360 | Portfolio Rebuild by Thanniru Srinivas`), `[Data Mode Banner]` callout bar (`#FEF3C7` soft amber when in Base Mode).
- **5 Navigation Cards (`y=190, h=140`):** Finance, Sales, Marketing, Supply Chain, Executive — each with one-line purpose, live status badge (`LIVE` for Supply Chain, `QTY + PENDING $` for others), and Page Navigation action.
- **Right/Bottom Info Cards:**
  - Data Sources & Grain summary (`gdb041`, `targets.xlsx`, `operating-expenses-table.xlsx`, `marketshare-v2022.xlsx`, missing `gdb056`).
  - Key Metric Definitions (plain English).
  - Live `[Last Refresh Label]` & `[Actual Cutoff Label]`.
  - Credits: Case by **Codebasics**; reference layout inspected from **Abhilash17br/Project-Business-Insights-360**.

## Page 2: Finance View
- **Base Mode Title:** `"Finance View — Quantity & FY2022 Target Context (Actual P&L Pending GDB056)"`
- **Top KPI Row (`y=72, h=86`):**
  1. `Sold Units (Act/Est)` — `[Est Qty (Act + Future Fcst)]` + sub-label `[Qty YoY % (Equal Coverage)]`
  2. `Target NS (FY22)` — `[Target NS (Raw Units — Verify Currency)]` + `[Target Context Message]`
  3. `Target GM % (FY22)` — `[Target GM %]` (`0.0%`)
  4. `Target NP % (FY22)` — `[Target NP %]` (`0.0%`)
  *(Full-Finance Mode switches cards 1–3 to Actual `NS $M`, `GM %`, `NP %` with dynamic `BM: LY / Target` subtitle!)*
- **Left Panel (`x=84, y=168, w=560, h=520`):**
  - *Full-Finance Mode:* Ordered P&L **Matrix** (`dim_pnl_rows[Line Item]` sorted by `SortOrder`; values `[P&L Value]`, `[P&L Benchmark Value]`, `[P&L Change (Abs / pp)]`, `[P&L Change (%)]`).
  - *Base Mode:* Clean **"Pending GDB056 P&L Statement"** table showing the 19 P&L rows with `[Target NS/GM/GM%/NP/NP%]` on the 5 supported FY2022 target lines and `"Pending GDB056"` note on actual columns.
- **Upper Right (`x=656, y=168, w=612, h=252`):** **Line Chart** — Monthly Trend (`dim_date[month_name_short]` sorted by `fiscal_month_num`). Base Mode: `[Est Qty (Act + Future Fcst)]` vs `[Est Qty PY]`. Full-Finance Mode: `[Net Sales $M]` vs `[BM Net Sales $M]`.
- **Lower Right (`x=656, y=432, w=612, h=256`):** **Table / Bar Chart** — Top/Bottom Markets, Customers, Products (switched via `TopBottomSelector` + entity selector). Base Mode uses `[Actual Sold Qty]`, `[Qty YoY %]`.

## Page 3: Sales View
- **Base Mode Title:** `"Sales View — Customer & Product Volume (Gross-to-Net Pending GDB056)"`
- **Stakeholder Control (Bruce Haryali):** Disconnected **Tolerance Slicer** (`TolerancePP[Value]`, `0.0` to `20.0` pp, single value). Add concise helper note: *"Shows entities whose GM % differs from Target GM % by more than the selected tolerance (outside tolerance). Active once GDB056 actual GM % is loaded."*
- **Upper Left (`x=84, y=76, w=560, h=296`):** Customer Performance **Table** (`dim_customer[customer]`, `dim_market[market]`; Base Mode: `[Actual Sold Qty]`, `[Qty Contribution %]`, `[Qty YoY %]`; Full-Finance: `[Net Sales $M]`, `[GM $]`, `[GM %]`). Attach Report Tooltip Page `tt_customer_trend`!
- **Upper Right (`x=656, y=76, w=612, h=296`):** **Scatter Chart** (`Performance Matrix`) with switcher (`Customer` / `Market` / `Region`). *Stakeholder Fix (Nick Puri):* Y-axis is **`GM %` (NOT GM $)** in Full-Finance Mode! Base Mode shows `[Actual Sold Qty]` (X) vs `[Forecast Accuracy %]` (Y) clearly retitled `"Volume vs Forecast Accuracy Matrix (GM % Pending GDB056)"`.
- **Lower Left (`x=84, y=384, w=560, h=304`):** Unit Economics 1 (Gross-to-Net) & Unit Economics 2 (COGS-to-Margin) **Waterfall / Stacked Bar** cards. Base Mode shows clear `"Pending GDB056"` state card listing the exact missing tables.
- **Lower Right (`x=656, y=384, w=612, h=304`):** Product Performance **Table** (`dim_product[product]`, `dim_product[variant]`, units, YoY %, pending GM %).
- **Hidden Tooltip Page (`tt_customer_trend`, `320 × 200 px`):** Customer Monthly Trend mini line chart (Base: Actual Qty vs PY; Full-Finance: NS $M & GM %).

## Page 4: Marketing View
- **Base Mode Title:** `"Marketing View — Product Hierarchy & OpEx Rate Reference (NP Pending GDB056)"`
- **Stakeholder Control (Natasha Rao):** **Profitability Toggle Button** (`ProfitMetricToggle[Metric]`: `"GM %"` vs `"NP %"`) styled as pill slicer / horizontal button bar.
- **Upper Left (`x=84, y=76, w=560, h=296`):** Product Hierarchy Performance **Matrix** (`Division → Segment → Category → Product` drill-down; Base: `[Actual Sold Qty]`, `[Qty YoY %]`).
- **Upper Right (`x=656, y=76, w=612, h=296`):** Performance Matrix **Scatter Chart** (Segment / Category / Product). Y-axis driven by `[Selected Profitability %]` in Full-Finance Mode (title dynamically shows `"Net Sales vs " & [Selected Profitability %]`). Base Mode shows Volume vs FA % + Pending note.
- **Lower Left (`x=84, y=384, w=560, h=304`):** OpEx Rate Reference **Table** from `operating-expenses-table.xlsx` (`market`, `fiscal_year`, `ads_promotions_pct`, `other_operational_expense_pct`) — **live in Base Mode!** Note: *"Rates verified as % of Net Sales; $ amounts pending GDB056."*
- **Lower Right (`x=656, y=384, w=612, h=304`):** Market Ranking **Bar/Table** (Base: `[Actual Sold Qty]`, `[Qty Contribution %]`, FY2022 Target NS context).

## Page 5: Supply Chain View (100% LIVE IN BASE MODE!)
- **Title:** `"Supply Chain View — Forecast Accuracy & Inventory Risk (LIVE from gdb041)"`
- **Top KPI Row (`y=72, h=86`):**
  1. `Forecast Accuracy %` — `[Forecast Accuracy %]` (`0.0%`) + `[FA % PY]` & `[FA % YoY Change (pp)]`
  2. `Signed Net Error` — `[Net Error (Units)]` (`#,##0`) + `[Net Error %]` (`+0.0%;-0.0%`) + `[Bias Risk Icon]`
  3. `Absolute Error` — `[Abs Error (Units)]` (`#,##0`) + `[Abs Error %]` (`0.0%`)
  4. `Est Qty (Act + Future Fcst)` — `[Est Qty (Act + Future Fcst)]` + `[Qty Period Label]`
- **Middle Row (`y=168, h=236`):**
  - **Line & Clustered Column Combo Chart:** Monthly `[Forecast Accuracy %]` vs `[FA % PY]` (lines) and `[Net Error %]` (bars) across `dim_date[month_name_short]` (sorted Sep→Aug). **Visual Rule:** Future months (Jan–Aug 2022) show **blank** FA % and subtitle `"Unscored months (Jan–Aug 2022) contain forecast only — excluded from historical accuracy"`.
  - **Small Callout / Volume Chart (`x=860`):** FY2022 Monthly `[Actual Sold Qty]` vs `[Future Forecast Qty]` stacked bars (**fixed 2022 Est chart!**).
- **Bottom Row (`y=414, h=274`):**
  - **Left Table (`w=585`):** Sortable **Customer** Forecast Accuracy (`customer`, `market`, `Elapsed Actual Qty`, `Elapsed Forecast Qty`, `Net Error`, `Net Error %`, `FA %`, `FA % PY`, `Bias Risk Icon`). Include conditional formatting icon + color for `EI` / `OOS`.
  - **Right Table (`w=585`):** Sortable **Product** Forecast Accuracy (`product`, `variant`, `Elapsed Actual Qty`, `Elapsed Forecast Qty`, `Net Error %`, `FA %`, `FA % PY`, `Bias Risk Icon`).

## Page 6: Executive View (Inspired by Slide 2 — Original Layout)
- **Base Mode Title:** `"Executive View — Strategic Summary (Actual $ Pending GDB056)"`
- **Top KPI Row (`y=72, h=86`):**
  1. `Est Volume` (`[Est Qty (Act + Future Fcst)]`, LIVE) *(Full-Finance: `Net Sales $M`)*
  2. `Target GM %` (`[Target GM %]`, FY22 Target) *(Full-Finance: `GM %`)*
  3. `AtliQ Market Share %` (`[AtliQ Market Share %]`, LIVE Annual FY) *(Full-Finance: `NP %`)*
  4. `Forecast Accuracy %` (`[Forecast Accuracy %]`, LIVE)
  *Use icons (`▲`/`▼`) alongside color for declines (accessibility!).*
- **Left Middle (`x=84, y=168, w=580, h=248`):** **Key Insights by Sub Zone Table** (`dim_sub_zone[sub_zone]`; Base: `[Actual Sold Qty]`, `[Qty Contribution %]`, `[AtliQ Market Share %]`, `[Net Error %]`, `[Bias Risk Icon]`). Show `NA` (not `'nan'`!) thanks to our `bi360.dim_market` fix!
- **Top Right (`x=676, y=168, w=290, h=190`):** **Donut Chart** — Volume Share by Division (`dim_product[division]`, `[Actual Sold Qty]`).
- **Top Far Right (`x=978, y=168, w=290, h=190`):** **Donut Chart** — Volume Share by Channel (`dim_customer[channel]`, `[Actual Sold Qty]`).
- **Middle Right (`x=676, y=368, w=592, h=156`):** **Combo Chart** — Annual Trend (`2018–2022 Est`: `[Est Qty]` bars + `[AtliQ Market Share %]` line).
- **Bottom Left (`x=84, y=426, w=580, h=262`):** **Ribbon / Stacked Column Chart** — **PC Market Share Trend: AtliQ & Competitors** (`dim_fiscal_year[fiscal_year]`, legend `fact_market_share[manufacturer]`, value `[Market Share %]`). Add `[Market Share Scope Note]`.
- **Bottom Right 1 (`x=676, y=534, w=290, h=154`):** **Top 5 Customers** table (`customer`, `[Qty Contribution %]`, `[FA %]`).
- **Bottom Right 2 (`x=978, y=534, w=290, h=154`):** **Top 5 Products** table (`product`, `[Qty Contribution %]`, `[FA %]`).

## Exact Manual Steps to Save as Editable PBIP First
1. Open **Power BI Desktop** (installed: `2.161.851.0`).
2. **File → Options and settings → Options → Preview features →** check **Power BI Project (.pbip) save option** (and **Store semantic model using TMDL format** if available). Click OK and restart Desktop if prompted.
3. Click **Blank report → File → Save as** → choose folder `<your-project-folder>\powerbi\` → Save as type **Power BI project files (*.pbip)** → name **`BusinessInsights360`**.
4. Also save a local working copy as `BusinessInsights360.pbix` (gitignored).
5. Load parameters and queries from `powerbi/m/00_parameters.pq` and `powerbi/m/01_base_queries.pq`, configure relationships per `powerbi/data-model-design.md`, paste measures from `powerbi/dax/01_base_measures.dax`, apply `powerbi/theme/atliq-bi360-light.json`, and build the 6 pages above.
