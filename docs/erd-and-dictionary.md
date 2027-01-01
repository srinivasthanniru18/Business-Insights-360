# ERD, Data Dictionary & Benchmark Reconciliation

**Author:** Thanniru Srinivas (independent rebuild)  
**Verified Snapshot:** `reference/upstream` commit `c32dbd5c57654202c368ac793b4eb5c7610e794a` (profiled read-only via `scripts/profile_reference_sources.py`; zero raw rows modified).

## 1. Entity-Relationship Diagram (`bi360` Derived Schema)

```mermaid
erDiagram
    dim_market ||--o{ dim_customer : "market (1:*)"
    dim_customer ||--o{ fact_act_est : "customer_code (1:*)"
    dim_product ||--o{ fact_act_est : "product_code (1:*)"
    dim_date ||--o{ fact_act_est : "month_start (1:*)"
    dim_market {
        varchar market PK
        varchar sub_zone "Fixed 'nan' -> 'NA' for Canada & USA"
        varchar region "Fixed 'nan' -> 'NA' for Canada & USA"
    }
    dim_customer {
        varchar customer_code PK "Text key (e.g. 90002002)"
        varchar customer
        varchar platform
        varchar channel
        varchar market FK
        varchar sub_zone "Derived via dim_market"
        varchar region "Derived via dim_market"
    }
    dim_product {
        varchar product_code PK "Text key"
        varchar division
        varchar segment
        varchar category
        varchar product
        varchar variant
    }
    dim_date {
        date month_start PK "2017-09-01 to 2023-08-01"
        smallint fiscal_year "Sep-Aug"
        tinyint fiscal_month_num "Sep=1..Aug=12"
        char fiscal_quarter "Q1..Q4"
    }
    fact_act_est {
        date month_start PK,FK
        varchar product_code PK,FK
        varchar customer_code PK,FK
        smallint fiscal_year
        int sold_quantity "NULL if no actual row"
        int forecast_quantity "NULL if no forecast row"
        tinyint has_actual
        tinyint has_forecast
        tinyint is_elapsed_month
        tinyint is_future_forecast_only
        int elapsed_sold_qty_for_fa
        int elapsed_fc_qty_for_fa
        int effective_est_qty "Actual if elapsed, Forecast if future"
    }
```

## 2. Source & Derived Data Dictionary

| Table | Source | Grain / PK | Row Count (Verified) | Key Fields, Units & Notes |
|---|---|---|---:|---|
| `gdb041.dim_customer` | `gdb041.sql.gz` | `customer_code` | 209 | Raw order: `(customer, market, platform, channel, customer_code)`. **No PK/FK, no `region` column.** 0 duplicates, 0 NULLs. |
| `gdb041.dim_market` | `gdb041.sql.gz` | `market` | 27 | Raw order: `(market, sub_zone, region)`. **BUG:** `Canada` & `USA` store literal string `'nan'` instead of `'NA'`. Fixed in `bi360.dim_market`. |
| `gdb041.dim_product` | `gdb041.sql.gz` | `product_code` | 397 | Columns: `(product_code, division, segment, category, product, variant)`. 0 duplicates, 0 NULLs. |
| `gdb041.fact_sales_monthly` | `gdb041.sql.gz` | `(date, product_code, customer_code)` | 1,425,706 | 11 denormalized cols (`DATETIME` date, **no `fiscal_year`**). Units (integers). Range: `2017-09-01` to `2021-12-01` (52 months). 0 dups, 0 NULLs, 0 negative, 783 zero-qty rows, 0 orphans. |
| `gdb041.fact_forecast_monthly` | `gdb041.sql.gz` | `(date, product_code, customer_code)` | 1,885,941 | 11 denormalized cols (`DATETIME` date, **no `fiscal_year`**). Units (integers). Range: `2017-09-01` to `2022-08-01` (60 months). 0 dups, 0 NULLs, 0 negative, 432 zero-qty rows, 0 orphans. |
| `bi360.fact_act_est` | Derived (`sql/03`) | `(month_start, product_code, customer_code)` | 1,920,810 (expected) | `1,390,837` both + `34,869` actual-only + `495,104` forecast-only (`62,481` elapsed + `432,623` future forecast-only). |
| `targets.xlsx` (`NsGmTarget`) | Excel | `(market, month)` | 321 | FY2022 only (`2021-09-01` to `2022-08-01`). **3 missing rows:** `Columbia` for Dec 2021, Apr 2022, Aug 2022. `ns_target` & `np_target` formatted with `₹` symbol — confirm currency before claiming USD. Total raw: NS `3,807,090,638.63`, GM `1,459,513,665.75` (`38.34%`), NP `-540,265,607.90` (`-14.19%`). |
| `operating-expenses-table.xlsx` (`Sheet1`) | Excel | `(market, fiscal_year)` | 113 | Decimal ratios (`0.0667`–`0.4573` ads; `0.0819`–`0.3791` other). 22 of 135 `(market, fy)` rows missing. Verified empirically as **% of Net Sales** against `targets.xlsx`. |
| `marketshare-v2022.xlsx` (`Sheet1`) | Excel | `(sub_zone, category, fy_desc)` | 123 | Annual USD millions. 7 sub-zones (`ANZ`, `India`, `LATAM`, `NA`, `NE`, `ROA`, `SE`), 4 PC categories, FY2018–FY2022. Manufacturer sum matches `total_market_sales_$` within `1.82e-12`. **1 blank cell:** `atliq_sales_$` row 32 (`NE / Personal Desktop / 2019`). |

## 3. Raw Data Verification vs. `benchmark-numbers.docx`

> `benchmark-numbers.docx` is recorded separately. Where values differ from the actual `gdb041.sql.gz` snapshot, **we never edit the data to force a match.**

| Metric | Fiscal Year / Filter | Actual (from `gdb041.sql.gz`) | `benchmark-numbers.docx` | Delta (Actual − Doc) | Notes / Assessment |
|---|---|---:|---:|---:|---|
| Total Sold Units | FY2018 (Sep 2017–Aug 2018) | `3,454,150` | `3,454,150` (`3.45415M`) | `0` | Exact match |
| Total Sold Units | FY2019 (Sep 2018–Aug 2019) | `10,784,989` | `10,784,650` (`10.78465M`) | `+339` | Minor rounding / snapshot revision in PO doc |
| Total Sold Units | FY2020 (Sep 2019–Aug 2020) | `20,772,889` | `20,773,400` (`20.7734M`) | `-511` | Minor snapshot revision in PO doc |
| Total Sold Units | FY2021 (Sep 2020–Aug 2021) | `50,164,582` | `50,164,720` (`50.16472M`) | `-138` | Minor snapshot revision in PO doc |
| Total Sold Units (YTD) | FY2022 (Sep–Dec 2021 only) | `40,114,946` | Not listed | N/A | Partial year; actuals end `2021-12-01` |
| Total Forecast Units | FY2022 (Sep 2021–Aug 2022) | `86,823,329` | `86,823,460` (`86.82346M`) | `-131` | Minor snapshot revision in PO doc |
| **FY2022 Estimated Qty** | Sep–Dec Act + Jan–Aug Fcst | **`90,296,019`** | Not listed | N/A | `40,114,946 + 50,181,073` (verified!) |
| Distinct Products Sold | FY2022 | `345` | `345` | `0` | Exact match |
| Active Customers | FY2022 | `209` | `209` | `0` | Exact match |
| Active Markets | FY2022 | `27` | `27` | `0` | Exact match |
| Croma India (`90002002`) | FY2021 | `710,324` | Not listed | N/A | 9 active months (no sales rows in Nov 2020, Mar 2021, Jul 2021) |
| Combined `(month, prod, cust)` | Full range | `1,920,810` | Not listed | N/A | Exact match to expected `1,920,810` |

## 4. Known Inherited Source Quirks

1. **`dim_market` literal `'nan'` bug:** `Canada` and `USA` have `'nan'` instead of `'NA'` in `gdb041.dim_market` (classic pandas `read_csv` default NA parsing of `"NA"` = North America!). Fixed inside `bi360.dim_market` only.
2. **Market spelling quirks:** `Columbia`, `Newzealand`, and `Philiphines` appear identically across `dim_market`, `targets.xlsx`, and `operating-expenses-table.xlsx` — **keep exact strings as join keys**; add separate display aliases only if desired in UI.
3. **`targets.xlsx` currency format:** `ns_target` and `np_target` carry Indian Rupee formatting (`₹`) while the case describes USD. Flagged for stakeholder/source confirmation.
4. **Partial FY2022 actuals:** `fact_sales_monthly` stops at `2021-12-01`. Forecast accuracy for FY2022 must score **only** Sep–Dec 2021 (`4` elapsed months); Jan–Aug 2022 (`8` months) contribute to `Est Qty` only.
