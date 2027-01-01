# Test Matrix — Business Insights 360

**Author:** Thanniru Srinivas  
**Status Legend:** `Verified` (run and confirmed this session) | `Prepared` (script/DAX written, awaiting Workbench/Desktop run) | `Blocked (GDB056)` (requires missing financial tables) | `Manual` (requires human UI check in Desktop/Service).

| ID | Test Case | Input / Setup | Expected Result | Observed Result | Status | Evidence |
|---|---|---|---|---|---|---|
| T01 | Raw dump schema & row counts | `gdb041.sql.gz` streamed read-only | Cust 209, Mkt 27, Prod 397, Sales 1,425,706, Fcst 1,885,941 | Exact match: 209, 27, 397, 1,425,706, 1,885,941 | **Verified** | `scripts/profile_reference_sources.py` |
| T02 | Fiscal-year boundary | `'2020-08-31'` vs `'2020-09-01'` | FY2020 (M12, Q4) vs FY2021 (M1, Q1) | SQL test included in `sql/01` | **Prepared** | `sql/01_create_bi360_schema_and_functions.sql` |
| T03 | Sold units by FY | All sales rows grouped by FY | 2018: 3,454,150; 2019: 10,784,989; 2020: 20,772,889; 2021: 50,164,582; 2022 YTD: 40,114,946 | Exact match to all 5 FY totals | **Verified** | `docs/profile-results.json` |
| T04 | FY2022 Forecast & Estimate | Sep–Dec actual + Jan–Aug forecast | Fcst FY22 = 86,823,329; Future = 50,181,073; Est = 90,296,019 | Exact match: 86,823,329 / 50,181,073 / 90,296,019 | **Verified** | `docs/profile-results.json` |
| T05 | Combined unique keys | UNION ALL + GROUP BY `(date, prod, cust)` | 1,920,810 unique keys | Exact match: 1,920,810 (`1,390,837` both, `34,869` act-only, `62,481` elapsed fc-only, `432,623` future fc-only) | **Verified** | `docs/profile-results.json` |
| T06 | Duplicate & orphan keys | Both facts + 3 dims | 0 duplicate keys, 0 orphan keys | 0 dups, 0 orphans across all 5 tables | **Verified** | `docs/profile-results.json` |
| T07 | `dim_market` `'nan'` check | Inspect `sub_zone` & `region` | Identify literal `'nan'` for North America | **Caught bug!** `Canada` & `USA` = `'nan'`. Fixed to `'NA'` in `bi360.dim_market` | **Verified (source)** / **Prepared (SQL fix)** | `sql/01` & `docs/erd-and-dictionary.md` |
| T08 | **Formula Unit Test 1** | Forecast `[100,100]`, Actual `[90,110]` (elapsed) | Net Error = `0`, Abs Error = `20`, FA % = `90.0%` | Verified mathematically & in Python; Excel formula documented | **Verified (math)** | `docs/excel-validation-guide.md` |
| T09 | **Formula Unit Test 2** | Future forecast `[150]`, Actual blank | Contributes `+150` to Est Qty; **0** contribution to Net/Abs Error & FA % | Enforced by `is_elapsed_month = 1` filter in SQL `03`/`04` & DAX `01` | **Prepared** | `sql/03`, `powerbi/dax/01_base_measures.dax` |
| T10 | YoY FA Decline join | `sp_get_forecast_accuracy_yoy_decline(2020, 2021)` | Zero unrelated customer pairings (`ON customer_code AND market`) | Fixed reference Cartesian join bug; test query appended | **Prepared** | `sql/04_supply_chain_procedures.sql` |
| T11 | Croma FY2021 reconciliation | `customer_code = '90002002'`, FY2021 | 710,324 units across 9 active months (SQL = Excel = DAX) | Source stream = `710,324` (Sep 2020 = `68,410`) | **Verified (source)** / **Manual (3-way)** | `docs/excel-validation-guide.md` |
| T12 | Wrong-grain targets | Filter `targets.xlsx` by Product / Customer | Product returns `BLANK()` + message; Customer shows parent market context only | Guarded via `ISFILTERED` in `[Target NS]` & `[Target Context Message]` | **Prepared** | `powerbi/dax/01_base_measures.dax` |
| T13 | `targets.xlsx` gaps & currency | Inspect `NsGmTarget` | Identify missing rows, duplicates, format issues | 3 missing rows (`Columbia`: Dec 21, Apr 22, Aug 22); 0 dups; `₹` format flagged | **Verified (source)** | `docs/profile-results.json` |
| T14 | Market share unduplicated total | Unpivot 6 manufacturers without multiplying total | Sum of 6 mfrs = `total_market_sales_$` | Max diff = `1.82e-12`; `NE/Personal Desktop/2019` AtliQ blank preserved | **Verified (source)** | `docs/profile-results.json` |
| T15 | Top-N ties & deterministic sort | `sp_get_top_n_products_by_qty` & DAX `RANKX` | Ties share rank (`DENSE_RANK`); deterministic tie-breaker | SQL & DAX written with `product_code`/`customer_code` tie-breakers | **Prepared** | `sql/04`, `powerbi/dax/01` |
| T16 | Time intelligence (`PY`) | Equal coverage YTD comparison | Elapsed FY22 (Sep–Dec) compares to Sep–Dec FY21 | `[Elapsed Actual Qty PY]` implemented | **Prepared** | `powerbi/dax/01_base_measures.dax` |
| T17 | Missing costs / Market badge | Missing `gdb056` prices | Badge returns `'Unavailable'` (never `'Silver'`); no fake `$0` | Implemented in `sql/optional_finance/02` | **Blocked (GDB056)** | `docs/data-gaps.md` |
| T18 | Stakeholder 1 (Bruce tolerance) | Tolerance slider `0–20 pp` | Filters GM % vs Target variance | DAX ready; active once GDB056 loaded | **Blocked (GDB056)** | `powerbi/dax/02_finance_pending_dax.md` |
| T19 | Stakeholder 2 (Natasha toggle) | `GM %` / `NP %` toggle button | Switches Marketing matrix metric & title | DAX + visual spec ready; active once GDB056 loaded | **Blocked (GDB056)** | `powerbi/dax/02_finance_pending_dax.md` |
| T20 | Stakeholder 3 (Executive view) | Nav button on all 6 pages + icons/color | Links work, declines show icon + color, glossary shown | Layout spec complete; needs Desktop build | **Manual** | `docs/visual-build.md` |
| T21 | Stakeholder 4 (LY/Target switch) | Toggle `LY` vs `Target` | Appropriate message when target is blank | DAX ready | **Prepared** | `powerbi/dax/01_base_measures.dax` |
| T22 | Stakeholder 5 (Quick fixes) | Refresh date, USD, `$M`, SC labels, 2022 Est, GM % axis | All 5 quick fixes present | Implemented in M/DAX/spec | **Prepared** / **Manual (UI)** | `docs/visual-build.md` |
| T23 | Filter reset & Desktop refresh | Click Reset bookmark; Home → Refresh | All slicers clear; zero query errors; `Last Refresh Label` updates | Requires local PBIP/PBIX + Connector/NET | **Manual** | `STATUS.md` |
