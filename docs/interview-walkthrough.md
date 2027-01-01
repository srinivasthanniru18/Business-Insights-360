# Interview Walkthrough, Verified Findings & Resume Bullet

**Author:** Thanniru Srinivas

## 1. Interview Walkthrough (Real Issue → Fix → Evidence)

> **Question:** *"Tell me about a real data-quality or SQL bug you caught in a project and how you fixed it."*

- **Situation:** While independently rebuilding AtliQ Hardware Business Insights 360 from the public `gdb041.sql.gz` snapshot, I profiled the raw tables with a read-only streaming Python script before writing any Power BI visuals.
- **Issues Caught (pick either or tell both!):**
  1. **The `'nan'` North America Bug:** `dim_market` had `sub_zone = 'nan'` and `region = 'nan'` for **Canada** and **USA** because an upstream pandas CSV export parsed `"NA"` (North America) as a missing value (`NaN`). Meanwhile, `marketshare-v2022.xlsx` correctly used `"NA"`. Without catching this, joining sales to market share would have silently dropped AtliQ's entire North American business.
     - *Fix:* Kept raw `gdb041` untouched and mapped literal `'nan'` → `'NA'` inside the derived `bi360.dim_market` table (`sql/01_create_bi360_schema_and_functions.sql`), then added a regression check to `sql/02_data_quality_checks.sql`.
  2. **The Supply Chain Forecast-Scoring & Cartesian Join Bugs:** The reference SQL script (`Sql Insights-3`) filled missing actuals with `0` (turning 432,623 future forecast-only rows — **50.18M units** of Jan–Aug 2022 demand — into fake zero demand!) and joined FY2020 vs. FY2021 accuracy **without `ON customer_code`**, creating a Cartesian product that compared unrelated customers.
     - *Fix:* Rebuilt `bi360.fact_act_est` with `UNION ALL + GROUP BY`, explicit `is_elapsed_month` and `is_future_forecast_only` flags, `NULL` actuals for future months, and strict `ON customer_code AND market` join keys in `sp_get_forecast_accuracy_yoy_decline`.
- **Evidence:** Both fixes are documented in `docs/qa-log.md`, reproduced in `docs/profile-results.json` (1,920,810 combined keys, `432,623` future-only rows, `90,296,019` FY2022 Est Qty), and protected by test cases `T05`, `T07`, `T09`, and `T10` in `docs/test-matrix.md`.

## 2. Three Actual Verified Findings (From Real Profiled Data Only)

*(Only findings directly supported by our read-only profiling of `gdb041.sql.gz`, `targets.xlsx`, `operating-expenses-table.xlsx`, and `marketshare-v2022.xlsx` — no fabricated dollar/margin claims!)*

1. **Rapid multi-year unit expansion with partial FY2022 pacing strongly ahead of prior year:** Actual sold volume grew from **3.45M** units (FY2018) → **10.78M** (FY2019) → **20.77M** (FY2020) → **50.16M** (FY2021). In just the first **4 months** of FY2022 (Sep–Dec 2021), actual volume reached **40.11M** units — roughly **80%** of all of FY2021 — and combining actuals with Jan–Aug 2022 forecasts produces an estimated **90.30M** units (**+80.0%** vs. FY2021 units, and **+3.47M** units above the full-year FY2022 forecast of 86.82M).
2. **Operating expense rates align empirically with % of Net Sales (not Gross Margin) and vary sharply by market:** Cross-checking `operating-expenses-table.xlsx` against FY2022 `targets.xlsx` (`(gm_target - np_target) / ns_target`) confirms OpEx rates are applied on **Net Sales** (e.g., Canada: `68.03%` sum vs. `67.97%` implied; India: `58.74%` vs. `57.73%`; Norway: `31.31%` vs. `31.05%`). Across markets, combined FY2022 targets imply a **38.34% Gross Margin %** yet a **-14.19% Net Profit %**, driven by high combined OpEx rates in growth/core markets.
3. **Real data gaps exist in both reference sources and must be surfaced explicitly:** Beyond the missing `gdb056` financial schema, `targets.xlsx` is missing exactly **3 market-month rows** (all for `Columbia`: Dec 2021, Apr 2022, Aug 2022) and mixes `₹` formatting with a USD business context; `operating-expenses-table.xlsx` omits **22 of 135** market-year pairs; and `marketshare-v2022.xlsx` has **1 blank cell** (`NE / Personal Desktop / FY2019` AtliQ sales).

## 3. Honest Resume Bullet (For Verified Current Stage)

*(Do NOT claim real clients, savings, deployment, or GDB056 financial dashboard completion until those steps are verified!)*

> **AtliQ Hardware Business Insights 360 (Independent Portfolio Rebuild — MySQL 8, Power Query M, DAX, Excel)**  
> *Profiled a 3.3M-row multi-table supply-chain dataset (`gdb041`) and 3 Excel planning workbooks using read-only Python streaming; diagnosed and resolved a silent North America `'nan'` key corruption bug, a missing-customer Cartesian join in YoY forecast-accuracy SQL, and future-month zero-demand distortion across 432K forecast-only rows; authored strict MySQL 8.x `bi360` schema/procedures, parameterized Power Query M ETL, snowflake data model, and DAX library with honest gap handling for missing financial tables (`gdb056`).*

*(Once you run the Workbench scripts, build/refresh the Power BI Desktop report, and verify the 3-way reconciliation in Excel, update this bullet to state "built and validated interactive 6-page Power BI report".)*
