# Excel Cross-Validation Workbook Guide (Own Connection)

**Author:** Thanniru Srinivas  
**Rule:** Do **NOT** open, refresh, or reuse `reference/upstream/Bi-360_Excel_Analyze.xlsx` (it points to another author's live Power BI Service model). Build your own clean workbook at **`local/BI360_Validation.xlsx`** (gitignored).

## 1. Workbook Tabs to Create

| Tab Name | Source Connection | Purpose |
|---|---|---|
| `01_Croma_FY2021` | MySQL `bi360` (read-only ODBC / Power Query) or pasted CSV export from `sql/05` | Verify Croma India (`90002002`) monthly sold units (`710,324` total across 9 active months) |
| `02_FY_Summary` | MySQL `bi360.fact_act_est` | Verify annual Actual Sold Units, Forecast Units, Elapsed Forecast Units, and FY2022 Est (`90,296,019`) |
| `03_SC_Formula_UnitTest` | Manual formulas (no DB needed) | Verify Forecast Accuracy formula edge cases (`[100,100]` vs `[90,110]`, future unscored month) |
| `04_Target_Check` | `targets.xlsx` (`NsGmTarget`) | Verify FY2022 market-month target sums, Target GM %, Target NP %, and missing `Columbia` rows |
| `05_Reconciliation` | Cross-sheet Excel formulas | Side-by-side **SQL vs. Excel vs. Power BI** check showing `Delta = 0` |
| `06_Missing_Cost_Check` | Future GDB056 validation | Count unmatched `gross_price`, `pre_invoice`, `post_invoice`, `mfg_cost`, `freight_pct` rows |

## 2. Exact Formulas for `03_SC_Formula_UnitTest`

| Row | Label | Cell A (Period) | Cell B (Forecast) | Cell C (Actual) | Cell D (Elapsed? Y/N) | Cell E (Signed Error) | Cell F (Abs Error) |
|---:|---|---|---:|---:|---|---:|---:|
| 2 | Test 1a | Month 1 | `100` | `90` | `Y` | `=IF(D2="Y",B2-C2,"")` → `10` | `=IF(D2="Y",ABS(B2-C2),"")` → `10` |
| 3 | Test 1b | Month 2 | `100` | `110` | `Y` | `=IF(D3="Y",B3-C3,"")` → `-10` | `=IF(D3="Y",ABS(B3-C3),"")` → `10` |
| 4 | Test 2 | Future Month 3 | `150` | *(blank)* | `N` | `=IF(D4="Y",B4-C4,"")` → `""` | `=IF(D4="Y",ABS(B4-C4),"")` → `""` |

Summary formulas (below row 5):
- **Elapsed Forecast:** `=SUMIF(D2:D4,"Y",B2:B4)` → **`200`**
- **Net Error (Elapsed):** `=SUM(E2:E4)` → **`0`** *(balanced bias, NOT perfect accuracy!)*
- **Abs Error (Elapsed):** `=SUM(F2:F4)` → **`20`**
- **Forecast Accuracy %:** `=IF(SUMIF(D2:D4,"Y",B2:B4)>0, MAX(0, 1 - SUM(F2:F4)/SUMIF(D2:D4,"Y",B2:B4)), "")` → **`90.0%`**
- **Estimated Total Volume (Act + Future Fcst):** `=SUMIF(D2:D4,"Y",C2:C4)+SUMIF(D2:D4,"N",B2:B4)` → **`350`** *(Future 150 included in estimate, NEVER in historical error!)*

## 3. Exact PivotTable Setup for `02_FY_Summary`

1. In Excel: **Data → Get Data → From Database → From MySQL Database** (requires MySQL Connector/NET).
   - Server: `localhost:3306`, Database: `bi360`
   - Authenticate with **`bi360_reader`** (never `root`).
2. Load query from `bi360.vw_sc_monthly_summary` **as PivotTable Report** onto `02_FY_Summary`.
3. PivotTable fields:
   - **Rows:** `fiscal_year` (optional drill: `month_start`)
   - **Values:** Sum of `actual_sold_units`, Sum of `full_forecast_units`, Sum of `elapsed_forecast_units`, Sum of `estimated_units`, Sum of `net_error_units`, Sum of `abs_error_units`
4. Add calculated columns **outside** the PivotTable (never average % inside PivotTable!):
   - `FA % = IF(elapsed_fc>0, MAX(0, 1 - abs_err / elapsed_fc), "")`
   - `Net Error % = IF(elapsed_fc>0, net_err / elapsed_fc, "")`

## 4. Exact Three-Way Reconciliation Table (`05_Reconciliation`)

| Check Item | Scope | SQL (MySQL `bi360`) | Excel Pivot / Formula | Power BI DAX | Delta (`Excel-SQL`, `DAX-SQL`) | Status |
|---|---|---|---|---|---|---|
| Croma India (`90002002`) | FY2021 Units | `710,324` *(expected)* | *(fill after refresh)* | *(fill after refresh)* | `=C-B` / `=D-B` | Pending execution |
| Croma India | Sep 2020 Units | `68,410` *(expected)* | *(fill)* | *(fill)* | `0` target | Pending execution |
| Full FY2021 Sold Units | All Markets | `50,164,582` *(expected)* | *(fill)* | *(fill)* | `0` target | Pending execution |
| FY2022 Actual YTD | Sep–Dec 2021 | `40,114,946` *(expected)* | *(fill)* | *(fill)* | `0` target | Pending execution |
| FY2022 Est Qty | Act + Future Fcst | `90,296,019` *(expected)* | *(fill)* | *(fill)* | `0` target | Pending execution |
| Market Target NS | India Sep 2021 | N/A (Excel source) | `81,135,685.36` | *(fill)* | `0` target | Pending execution |
| Market Target GM % | All Markets FY2022 | N/A (Excel source) | `38.34%` | *(fill)* | `0` target | Pending execution |
| Market Target NP % | All Markets FY2022 | N/A (Excel source) | `-14.19%` | *(fill)* | `0` target | Pending execution |

> **Analyze in Excel (Optional):** Only if you later publish to Power BI Service with an eligible work/school account, use **Excel → Insert → PivotTable → From Power BI** with your own account. Never reuse the reference `.xlsx` connection XML.
