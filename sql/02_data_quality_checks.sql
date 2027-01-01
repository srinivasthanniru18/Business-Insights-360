-- ============================================================================
-- Script 02: Read-Only Data Quality & Reconciliation Checks on Raw gdb041
-- Author:    Thanniru Srinivas (independent rebuild)
-- Credits:   Case by Codebasics; reference gdb041 snapshot by Abhilash17br
-- Safety:    100% READ-ONLY SELECT queries. Run BEFORE modeling.
-- ============================================================================

-- 1. Raw row counts & distinct business key counts
SELECT 'dim_customer' AS table_name, COUNT(*) AS total_rows, COUNT(DISTINCT customer_code) AS distinct_keys FROM gdb041.dim_customer
UNION ALL
SELECT 'dim_market', COUNT(*), COUNT(DISTINCT market) FROM gdb041.dim_market
UNION ALL
SELECT 'dim_product', COUNT(*), COUNT(DISTINCT product_code) FROM gdb041.dim_product
UNION ALL
SELECT 'fact_sales_monthly', COUNT(*), NULL FROM gdb041.fact_sales_monthly
UNION ALL
SELECT 'fact_forecast_monthly', COUNT(*), NULL FROM gdb041.fact_forecast_monthly;

-- 2. Date ranges & month counts
SELECT
    'fact_sales_monthly' AS source_table,
    MIN(DATE(date)) AS min_date,
    MAX(DATE(date)) AS max_date,
    COUNT(DISTINCT DATE(date)) AS distinct_months
FROM gdb041.fact_sales_monthly
UNION ALL
SELECT
    'fact_forecast_monthly',
    MIN(DATE(date)),
    MAX(DATE(date)),
    COUNT(DISTINCT DATE(date))
FROM gdb041.fact_forecast_monthly;

-- 3. NULL & blank checks on keys and measures
SELECT
    'fact_sales_monthly' AS source_table,
    SUM(CASE WHEN date IS NULL THEN 1 ELSE 0 END) AS null_dates,
    SUM(CASE WHEN product_code IS NULL OR TRIM(product_code) = '' THEN 1 ELSE 0 END) AS null_products,
    SUM(CASE WHEN customer_code IS NULL OR TRIM(customer_code) = '' THEN 1 ELSE 0 END) AS null_customers,
    SUM(CASE WHEN sold_quantity IS NULL THEN 1 ELSE 0 END) AS null_qty,
    SUM(CASE WHEN sold_quantity < 0 THEN 1 ELSE 0 END) AS negative_qty,
    SUM(CASE WHEN sold_quantity = 0 THEN 1 ELSE 0 END) AS zero_qty
FROM gdb041.fact_sales_monthly
UNION ALL
SELECT
    'fact_forecast_monthly',
    SUM(CASE WHEN date IS NULL THEN 1 ELSE 0 END),
    SUM(CASE WHEN product_code IS NULL OR TRIM(product_code) = '' THEN 1 ELSE 0 END),
    SUM(CASE WHEN customer_code IS NULL OR TRIM(customer_code) = '' THEN 1 ELSE 0 END),
    SUM(CASE WHEN forecast_quantity IS NULL THEN 1 ELSE 0 END),
    SUM(CASE WHEN forecast_quantity < 0 THEN 1 ELSE 0 END),
    SUM(CASE WHEN forecast_quantity = 0 THEN 1 ELSE 0 END)
FROM gdb041.fact_forecast_monthly;

-- 4. Duplicate grain check: (DATE(date), product_code, customer_code)
-- Expected: 0 rows returned for both facts
SELECT 'sales_dup_keys' AS check_name, COUNT(*) AS duplicate_key_groups
FROM (
    SELECT DATE(date) AS month_start, TRIM(product_code) AS product_code, TRIM(customer_code) AS customer_code
    FROM gdb041.fact_sales_monthly
    GROUP BY DATE(date), TRIM(product_code), TRIM(customer_code)
    HAVING COUNT(*) > 1
) AS d
UNION ALL
SELECT 'forecast_dup_keys', COUNT(*)
FROM (
    SELECT DATE(date) AS month_start, TRIM(product_code) AS product_code, TRIM(customer_code) AS customer_code
    FROM gdb041.fact_forecast_monthly
    GROUP BY DATE(date), TRIM(product_code), TRIM(customer_code)
    HAVING COUNT(*) > 1
) AS d;

-- 5. Check non-month-start dates (should be 0)
SELECT 'sales_non_month_start' AS check_name, COUNT(*) AS bad_rows
FROM gdb041.fact_sales_monthly
WHERE DAY(date) <> 1
UNION ALL
SELECT 'forecast_non_month_start', COUNT(*)
FROM gdb041.fact_forecast_monthly
WHERE DAY(date) <> 1;

-- 6. Orphan key checks against dimensions
SELECT 'cust_missing_market' AS check_name, COUNT(*) AS orphan_count
FROM gdb041.dim_customer AS c
LEFT JOIN gdb041.dim_market AS m ON TRIM(m.market) = TRIM(c.market)
WHERE m.market IS NULL
UNION ALL
SELECT 'sales_missing_customer', COUNT(*)
FROM gdb041.fact_sales_monthly AS s
LEFT JOIN gdb041.dim_customer AS c ON TRIM(c.customer_code) = TRIM(s.customer_code)
WHERE c.customer_code IS NULL
UNION ALL
SELECT 'sales_missing_product', COUNT(*)
FROM gdb041.fact_sales_monthly AS s
LEFT JOIN gdb041.dim_product AS p ON TRIM(p.product_code) = TRIM(s.product_code)
WHERE p.product_code IS NULL
UNION ALL
SELECT 'forecast_missing_customer', COUNT(*)
FROM gdb041.fact_forecast_monthly AS f
LEFT JOIN gdb041.dim_customer AS c ON TRIM(c.customer_code) = TRIM(f.customer_code)
WHERE c.customer_code IS NULL
UNION ALL
SELECT 'forecast_missing_product', COUNT(*)
FROM gdb041.fact_forecast_monthly AS f
LEFT JOIN gdb041.dim_product AS p ON TRIM(p.product_code) = TRIM(f.product_code)
WHERE p.product_code IS NULL;

-- 7. Fiscal year totals (Sep-Aug): actual sold units vs forecast units
WITH sales_fy AS (
    SELECT
        YEAR(DATE_ADD(DATE(date), INTERVAL 4 MONTH)) AS fiscal_year,
        COUNT(*) AS sales_rows,
        SUM(sold_quantity) AS sold_units,
        COUNT(DISTINCT TRIM(product_code)) AS distinct_products,
        COUNT(DISTINCT TRIM(customer_code)) AS distinct_customers,
        COUNT(DISTINCT TRIM(market)) AS distinct_markets
    FROM gdb041.fact_sales_monthly
    GROUP BY YEAR(DATE_ADD(DATE(date), INTERVAL 4 MONTH))
),
fc_fy AS (
    SELECT
        YEAR(DATE_ADD(DATE(date), INTERVAL 4 MONTH)) AS fiscal_year,
        COUNT(*) AS forecast_rows,
        SUM(forecast_quantity) AS forecast_units
    FROM gdb041.fact_forecast_monthly
    GROUP BY YEAR(DATE_ADD(DATE(date), INTERVAL 4 MONTH))
)
SELECT
    COALESCE(s.fiscal_year, f.fiscal_year) AS fiscal_year,
    s.sales_rows,
    s.sold_units,
    s.distinct_products,
    s.distinct_customers,
    s.distinct_markets,
    f.forecast_rows,
    f.forecast_units
FROM sales_fy AS s
LEFT JOIN fc_fy AS f ON f.fiscal_year = s.fiscal_year
UNION ALL
SELECT
    f.fiscal_year,
    s.sales_rows,
    s.sold_units,
    s.distinct_products,
    s.distinct_customers,
    s.distinct_markets,
    f.forecast_rows,
    f.forecast_units
FROM fc_fy AS f
LEFT JOIN sales_fy AS s ON s.fiscal_year = f.fiscal_year
WHERE s.fiscal_year IS NULL
ORDER BY fiscal_year;

-- 8. FY2022 Estimated Quantity check (Actuals thru last actual month + Future Forecast only)
WITH cutoff AS (
    SELECT MAX(DATE(date)) AS last_actual_month
    FROM gdb041.fact_sales_monthly
)
SELECT
    c.last_actual_month,
    (SELECT SUM(sold_quantity)
     FROM gdb041.fact_sales_monthly
     WHERE YEAR(DATE_ADD(DATE(date), INTERVAL 4 MONTH)) = 2022) AS fy2022_actual_units,
    (SELECT SUM(forecast_quantity)
     FROM gdb041.fact_forecast_monthly
     WHERE YEAR(DATE_ADD(DATE(date), INTERVAL 4 MONTH)) = 2022
       AND DATE(date) > c.last_actual_month) AS fy2022_future_forecast_units,
    (SELECT SUM(sold_quantity)
     FROM gdb041.fact_sales_monthly
     WHERE YEAR(DATE_ADD(DATE(date), INTERVAL 4 MONTH)) = 2022)
    + (SELECT SUM(forecast_quantity)
       FROM gdb041.fact_forecast_monthly
       WHERE YEAR(DATE_ADD(DATE(date), INTERVAL 4 MONTH)) = 2022
         AND DATE(date) > c.last_actual_month) AS fy2022_estimated_units
FROM cutoff AS c;

-- 9. Croma India (customer_code = '90002002') FY2021 check
SELECT
    TRIM(s.customer_code) AS customer_code,
    COUNT(*) AS row_count,
    SUM(s.sold_quantity) AS total_sold_units
FROM gdb041.fact_sales_monthly AS s
WHERE TRIM(s.customer_code) = '90002002'
  AND YEAR(DATE_ADD(DATE(s.date), INTERVAL 4 MONTH)) = 2021
GROUP BY TRIM(s.customer_code);

-- 10. Attribute drift check between denormalized fact columns and dimension tables
SELECT 'sales_vs_dim_customer_market_drift' AS check_name, COUNT(*) AS drifted_rows
FROM gdb041.fact_sales_monthly AS s
INNER JOIN gdb041.dim_customer AS c ON TRIM(c.customer_code) = TRIM(s.customer_code)
WHERE TRIM(s.market) <> TRIM(c.market)
   OR TRIM(s.customer_name) <> TRIM(c.customer)
   OR TRIM(s.channel) <> TRIM(c.channel)
   OR TRIM(s.platform) <> TRIM(c.platform)
UNION ALL
SELECT 'sales_vs_dim_product_drift', COUNT(*)
FROM gdb041.fact_sales_monthly AS s
INNER JOIN gdb041.dim_product AS p ON TRIM(p.product_code) = TRIM(s.product_code)
WHERE TRIM(s.division) <> TRIM(p.division)
   OR TRIM(s.category) <> TRIM(p.category)
   OR TRIM(s.product) <> TRIM(p.product);

-- 11. Check literal 'nan' strings in dim_market (Canada & USA bug for 'NA' = North America!)
SELECT market, sub_zone, region
FROM gdb041.dim_market
WHERE LOWER(TRIM(sub_zone)) = 'nan'
   OR LOWER(TRIM(region)) = 'nan'
ORDER BY market;
