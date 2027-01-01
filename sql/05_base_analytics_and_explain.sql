-- ============================================================================
-- Script 05: Base-Mode Analytical Queries & EXPLAIN Checks
-- Author:    Thanniru Srinivas (independent rebuild)
-- Note:      Quantity-based & forecast-accuracy queries work without GDB056.
--            Do NOT claim speed improvements until you record actual timings.
-- ============================================================================

USE bi360;

-- 1. Croma India (90002002) FY2021 monthly quantity breakdown (price pending GDB056)
SELECT
    f.month_start,
    f.product_code,
    p.product,
    p.variant,
    f.sold_quantity,
    CAST(NULL AS DECIMAL(12, 4)) AS gross_price_usd_pending_gdb056,
    CAST(NULL AS DECIMAL(18, 2)) AS gross_sales_usd_pending_gdb056
FROM bi360.fact_act_est AS f
INNER JOIN bi360.dim_product AS p ON p.product_code = f.product_code
WHERE f.customer_code = '90002002'
  AND f.fiscal_year = 2021
  AND f.has_actual = 1
ORDER BY f.month_start ASC, f.product_code ASC;

-- Croma India FY2021 monthly subtotal (for Excel vs SQL vs DAX check)
SELECT
    f.month_start,
    SUM(f.sold_quantity) AS total_sold_units
FROM bi360.fact_act_est AS f
WHERE f.customer_code = '90002002'
  AND f.fiscal_year = 2021
  AND f.has_actual = 1
GROUP BY f.month_start
ORDER BY f.month_start ASC;

-- 2. Global & Regional Customer Share by Sold Quantity (window functions, full denominator)
WITH cust_qty AS (
    SELECT
        c.region,
        f.customer_code,
        c.customer,
        SUM(f.sold_quantity) AS sold_units
    FROM bi360.fact_act_est AS f
    INNER JOIN bi360.dim_customer AS c ON c.customer_code = f.customer_code
    WHERE f.fiscal_year = 2021
      AND f.has_actual = 1
    GROUP BY c.region, f.customer_code, c.customer
),
shares AS (
    SELECT
        region,
        customer_code,
        customer,
        sold_units,
        ROUND(sold_units * 100.0 / NULLIF(SUM(sold_units) OVER (), 0), 4) AS global_qty_share_pct,
        ROUND(sold_units * 100.0 / NULLIF(SUM(sold_units) OVER (PARTITION BY region), 0), 4) AS regional_qty_share_pct
    FROM cust_qty
)
SELECT region, customer_code, customer, sold_units, global_qty_share_pct, regional_qty_share_pct
FROM shares
ORDER BY sold_units DESC, customer_code ASC
LIMIT 15;

-- 3. Top 5 Customers & Top 5 Products by FY2022 Actual Units (deterministic tie-breaker)
WITH ranked_cust AS (
    SELECT
        f.customer_code,
        c.customer,
        c.market,
        SUM(f.sold_quantity) AS actual_units_fy22_ytd,
        DENSE_RANK() OVER (ORDER BY SUM(f.sold_quantity) DESC) AS rk
    FROM bi360.fact_act_est AS f
    INNER JOIN bi360.dim_customer AS c ON c.customer_code = f.customer_code
    WHERE f.fiscal_year = 2022 AND f.has_actual = 1
    GROUP BY f.customer_code, c.customer, c.market
)
SELECT rk, customer_code, customer, market, actual_units_fy22_ytd
FROM ranked_cust
WHERE rk <= 5
ORDER BY rk ASC, customer_code ASC;

-- 4. EXPLAIN checks for derived table indexes (record actual Workbench Duration/Fetch!)
EXPLAIN
SELECT
    f.customer_code,
    SUM(f.elapsed_sold_qty_for_fa) AS sold_qty,
    SUM(f.elapsed_fc_qty_for_fa)   AS fc_qty
FROM bi360.fact_act_est AS f
WHERE f.fiscal_year = 2021
  AND f.is_elapsed_month = 1
GROUP BY f.customer_code;

-- MySQL 8.0.18+ execution plan with actual row counts & timing (run in Workbench):
EXPLAIN ANALYZE
SELECT
    f.customer_code,
    SUM(f.elapsed_sold_qty_for_fa) AS sold_qty,
    SUM(f.elapsed_fc_qty_for_fa)   AS fc_qty
FROM bi360.fact_act_est AS f
WHERE f.fiscal_year = 2021
  AND f.is_elapsed_month = 1
GROUP BY f.customer_code;

-- Check indexes currently present on bi360.fact_act_est
SHOW INDEX FROM bi360.fact_act_est;
