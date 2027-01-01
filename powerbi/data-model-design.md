# Power BI Data Model Design (Snowflake Schema)

**Author:** Thanniru Srinivas  
**Mode:** Import | Single-direction (`1:*`), zero parallel active filter paths.

## 1. Architecture Diagram

```mermaid
flowchart LR
    DSZ["dim_sub_zone (sub_zone, region)"] -->|"1:*"| DM["dim_market (market)"]
    DM -->|"1:*"| DC["dim_customer (customer_code)"]
    DC -->|"1:*"| FAE["fact_act_est (month_start, product_code, customer_code)"]

    DCAT["dim_category (category, segment, division)"] -->|"1:*"| DP["dim_product (product_code)"]
    DP -->|"1:*"| FAE

    DD["dim_date (Date, marked Date Table)"] -->|"1:*"| FAE
    DD -->|"1:*"| FTM["fact_target_market (market, month_start)"]
    DM -->|"1:*"| FTM

    DM -->|"1:*"| FOR["fact_opex_rates (market, fiscal_year)"]
    DFY["dim_fiscal_year (fiscal_year)"] -->|"1:*"| FOR
    DFY -->|"1:*"| FMT["fact_market_total (sub_zone, category, fy)"]
    DFY -->|"1:*"| FMS["fact_market_share (sub_zone, category, fy, mfr)"]
    DSZ -->|"1:*"| FMT
    DSZ -->|"1:*"| FMS
    DCAT -->|"1:*"| FMT
    DCAT -->|"1:*"| FMS
```

## 2. Relationship Table

| From (1-side) | Key | To (*-side) | Key | Cardinality | Filter Direction | Active? | Reason |
|---|---|---|---|---|---|---|---|
| `dim_sub_zone` | `sub_zone` | `dim_market` | `sub_zone` | `1:*` | Single (`dim_sub_zone` → `dim_market`) | Active | Conforms sub-zone across sales and market share; fixes `'nan'` → `'NA'` upstream in `bi360.dim_market` |
| `dim_market` | `market` | `dim_customer` | `market` | `1:*` | Single (`dim_market` → `dim_customer`) | Active | Derives market/sub-zone/region cleanly (source `dim_customer` has no region!) |
| `dim_customer` | `customer_code` | `fact_act_est` | `customer_code` | `1:*` | Single | Active | Filters actual/forecast by customer, channel, platform, market, sub-zone, region |
| `dim_category` | `category` | `dim_product` | `category` | `1:*` | Single | Active | Conforms category across sales and market share |
| `dim_product` | `product_code` | `fact_act_est` | `product_code` | `1:*` | Single | Active | Filters actual/forecast by product, variant, category, segment, division |
| `dim_date` | `Date` | `fact_act_est` | `month_start` | `1:*` | Single | Active | Contiguous marked Date table; supports `SAMEPERIODLASTYEAR` and fiscal sorting |
| `dim_date` | `Date` | `fact_target_market` | `month_start` | `1:*` | Single | Active | Keeps targets at `(market, month_start)` grain; never duplicated into customer/product fact! |
| `dim_market` | `market` | `fact_target_market` | `market` | `1:*` | Single | Active | Market-level target filtering |
| `dim_market` | `market` | `fact_opex_rates` | `market` | `1:*` | Single | Active | Rate lookup table by market & fiscal year |
| `dim_fiscal_year` | `fiscal_year` | `fact_opex_rates` | `fiscal_year` | `1:*` | Single | Active | Annual OpEx rate filtering without multiplying rows |
| `dim_fiscal_year` | `fiscal_year` | `fact_market_total` | `fiscal_year` | `1:*` | Single | Active | Annual denominator table kept separate so total is NEVER multiplied 6x! |
| `dim_fiscal_year` | `fiscal_year` | `fact_market_share` | `fiscal_year` | `1:*` | Single | Active | Annual unpivoted manufacturer sales |
| `dim_sub_zone` | `sub_zone` | `fact_market_total` | `sub_zone` | `1:*` | Single | Active | Conformed sub-zone filter |
| `dim_sub_zone` | `sub_zone` | `fact_market_share` | `sub_zone` | `1:*` | Single | Active | Conformed sub-zone filter |
| `dim_category` | `category` | `fact_market_total` | `category` | `1:*` | Single | Active | Conformed category filter |
| `dim_category` | `category` | `fact_market_share` | `category` | `1:*` | Single | Active | Conformed category filter |

> **Important Note on `dim_fiscal_year` vs. `dim_date`:** Do **NOT** create an active relationship directly between `dim_date` and `dim_fiscal_year` (that would create ambiguous parallel paths via `dim_date`!). Instead, either sync the Fiscal Year slicer across pages using **Sync Slicers** on `dim_fiscal_year[fiscal_year]` (connecting `dim_fiscal_year` to `dim_date`? No — use `dim_date[fiscal_year]` as slicer on main pages and pass `TREATAS(VALUES(dim_date[fiscal_year]), dim_fiscal_year[fiscal_year])` inside market-share/OpEx DAX measures, OR connect `dim_fiscal_year (1) → (*) dim_date` and remove direct `month_start` slicing on Market Share). Documented rule: **zero ambiguous paths**.

## 3. Sort-By-Column Settings

| Table | Display Column | Sort By Column |
|---|---|---|
| `dim_date` | `month_name_short` | `fiscal_month_num` (Sep=1 … Aug=12!) |
| `dim_date` | `month_year_label` | `month_start` |
| `dim_date` | `fiscal_quarter` | `fiscal_quarter_num` |
| `dim_date` | `fiscal_year_label` | `fiscal_year` |
| `dim_pnl_rows` (optional finance) | `Line Item` | `SortOrder` |
| `BenchmarkSelector` | `Benchmark` | `Sort` |
| `ProfitMetricToggle` | `Metric` | `Sort` |
| `TopBottomSelector` | `Mode` | `Sort` |

## 4. Handling Annual Market Share Without Monthly Repetition

- `fact_market_total` stores `total_market_sales_usd_m` **once** per `(sub_zone, category, fiscal_year)` (123 rows).
- `fact_market_share` drops `total_market_sales_usd_m` before unpivoting the 6 manufacturers (738 rows).
- `[Market Share %] = DIVIDE([Manufacturer Sales $M], [Total Market Sales $M], BLANK())` reads numerator and denominator from their respective grains.
- If a user filters by a specific month (`dim_date[month_name_short]`), both measures return `BLANK()` and `[Market Share Scope Note]` instructs them to clear the month filter.
