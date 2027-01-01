-- ============================================================================
-- Script 04: Supply Chain Views & Stored Procedures (Strict MySQL 8.x)
-- Author:    Thanniru Srinivas (independent rebuild)
-- Credits:   Case by Codebasics; reference logic inspected from Abhilash17br
-- Key Fixes vs. Reference Script 3:
--   1. Elapsed months ONLY for forecast accuracy (future months never scored as 0!).
--   2. ABS error calculated at (month_start, product_code, customer_code) grain BEFORE SUM.
--   3. Strict ONLY_FULL_GROUP_BY (customer included in GROUP BY).
--   4. Division by zero returns NULL (never infinity or misleading 0%).
--   5. YoY decline join explicitly matches ON customer_code (AND market) —
--      fixes the Cartesian product bug in reference Problem Statement 2!
--   6. Deterministic tie-breakers in Top N rankings.
-- ============================================================================

USE bi360;

-- ----------------------------------------------------------------------------
-- 1. Refreshable Monthly Supply Chain Summary View (safe for Excel & Power BI)
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS bi360.vw_sc_monthly_summary;

CREATE VIEW bi360.vw_sc_monthly_summary AS
SELECT
    f.month_start,
    d.fiscal_year,
    d.fiscal_quarter,
    d.fiscal_month_num,
    f.customer_code,
    c.customer,
    c.market,
    c.sub_zone,
    c.region,
    f.is_elapsed_month,
    SUM(COALESCE(f.sold_quantity, 0))             AS actual_sold_units,
    SUM(COALESCE(f.forecast_quantity, 0))         AS full_forecast_units,
    SUM(COALESCE(f.elapsed_sold_qty_for_fa, 0))   AS elapsed_sold_units,
    SUM(COALESCE(f.elapsed_fc_qty_for_fa, 0))     AS elapsed_forecast_units,
    SUM(COALESCE(f.effective_est_qty, 0))         AS estimated_units,
    -- Signed & absolute errors computed at row grain BEFORE summing!
    SUM(
        CASE WHEN f.is_elapsed_month = 1
             THEN COALESCE(f.elapsed_fc_qty_for_fa, 0) - COALESCE(f.elapsed_sold_qty_for_fa, 0)
             ELSE 0
        END
    ) AS net_error_units,
    SUM(
        CASE WHEN f.is_elapsed_month = 1
             THEN ABS(COALESCE(f.elapsed_fc_qty_for_fa, 0) - COALESCE(f.elapsed_sold_qty_for_fa, 0))
             ELSE 0
        END
    ) AS abs_error_units
FROM bi360.fact_act_est AS f
INNER JOIN bi360.dim_date AS d ON d.month_start = f.month_start
INNER JOIN bi360.dim_customer AS c ON c.customer_code = f.customer_code
GROUP BY
    f.month_start, d.fiscal_year, d.fiscal_quarter, d.fiscal_month_num,
    f.customer_code, c.customer, c.market, c.sub_zone, c.region, f.is_elapsed_month;

-- ----------------------------------------------------------------------------
-- 2. Stored Procedure: Forecast Accuracy by Customer for a Fiscal Year
-- Example: CALL bi360.sp_get_forecast_accuracy(2021);
--          CALL bi360.sp_get_forecast_accuracy(2022); -- scores elapsed months only!
-- ----------------------------------------------------------------------------
DROP PROCEDURE IF EXISTS bi360.sp_get_forecast_accuracy;

DELIMITER $$

CREATE PROCEDURE bi360.sp_get_forecast_accuracy(IN in_fiscal_year INT)
BEGIN
    WITH cust_agg AS (
        SELECT
            f.customer_code,
            c.customer,
            c.market,
            c.region,
            COUNT(DISTINCT f.month_start) AS elapsed_months_count,
            SUM(f.elapsed_sold_qty_for_fa) AS total_sold_qty,
            SUM(f.elapsed_fc_qty_for_fa)   AS total_forecast_qty,
            SUM(f.elapsed_fc_qty_for_fa - f.elapsed_sold_qty_for_fa) AS net_error,
            SUM(ABS(f.elapsed_fc_qty_for_fa - f.elapsed_sold_qty_for_fa)) AS abs_error
        FROM bi360.fact_act_est AS f
        INNER JOIN bi360.dim_customer AS c
            ON c.customer_code = f.customer_code
        WHERE f.fiscal_year = in_fiscal_year
          AND f.is_elapsed_month = 1
        GROUP BY f.customer_code, c.customer, c.market, c.region
    )
    SELECT
        ca.customer_code,
        ca.customer,
        ca.market,
        ca.region,
        ca.elapsed_months_count,
        ca.total_sold_qty,
        ca.total_forecast_qty,
        ca.net_error,
        ROUND(ca.net_error * 100.0 / NULLIF(ca.total_forecast_qty, 0), 2) AS net_error_pct,
        ca.abs_error,
        ROUND(ca.abs_error * 100.0 / NULLIF(ca.total_forecast_qty, 0), 2) AS abs_error_pct,
        CASE
            WHEN ca.total_forecast_qty > 0
                THEN ROUND(GREATEST(0, 100.0 - (ca.abs_error * 100.0 / ca.total_forecast_qty)), 2)
            ELSE NULL
        END AS forecast_accuracy_pct,
        CASE
            WHEN ca.total_forecast_qty IS NULL OR ca.total_forecast_qty <= 0 THEN 'No Forecast'
            WHEN ca.net_error > 0 THEN 'Excess Inventory Risk'
            WHEN ca.net_error < 0 THEN 'Out of Stock Risk'
            ELSE 'Balanced Bias'
        END AS bias_risk_flag
    FROM cust_agg AS ca
    ORDER BY
        (CASE WHEN ca.total_forecast_qty > 0
              THEN GREATEST(0, 100.0 - (ca.abs_error * 100.0 / ca.total_forecast_qty))
              ELSE -1 END) DESC,
        ca.customer_code ASC;
END$$

-- ----------------------------------------------------------------------------
-- 3. Stored Procedure: YoY Forecast Accuracy Decline Report (FIXED JOIN!)
-- BUG FIXED: Reference script joined prior and current years WITHOUT customer_code!
-- Here we join strictly on customer_code AND market so zero unrelated customers pair.
-- Example: CALL bi360.sp_get_forecast_accuracy_yoy_decline(2020, 2021);
-- ----------------------------------------------------------------------------
DROP PROCEDURE IF EXISTS bi360.sp_get_forecast_accuracy_yoy_decline;

CREATE PROCEDURE bi360.sp_get_forecast_accuracy_yoy_decline(
    IN in_prior_fy INT,
    IN in_current_fy INT
)
BEGIN
    WITH yearly_fa AS (
        SELECT
            f.fiscal_year,
            f.customer_code,
            c.customer,
            c.market,
            SUM(f.elapsed_fc_qty_for_fa) AS total_forecast_qty,
            SUM(ABS(f.elapsed_fc_qty_for_fa - f.elapsed_sold_qty_for_fa)) AS abs_error
        FROM bi360.fact_act_est AS f
        INNER JOIN bi360.dim_customer AS c
            ON c.customer_code = f.customer_code
        WHERE f.fiscal_year IN (in_prior_fy, in_current_fy)
          AND f.is_elapsed_month = 1
        GROUP BY f.fiscal_year, f.customer_code, c.customer, c.market
    ),
    scored AS (
        SELECT
            fiscal_year,
            customer_code,
            customer,
            market,
            CASE
                WHEN total_forecast_qty > 0
                    THEN ROUND(GREATEST(0, 100.0 - (abs_error * 100.0 / total_forecast_qty)), 2)
                ELSE NULL
            END AS forecast_accuracy_pct
        FROM yearly_fa
    )
    SELECT
        p.customer_code,
        p.customer,
        p.market,
        in_prior_fy AS prior_fy,
        p.forecast_accuracy_pct AS prior_fa_pct,
        in_current_fy AS current_fy,
        c.forecast_accuracy_pct AS current_fa_pct,
        ROUND(c.forecast_accuracy_pct - p.forecast_accuracy_pct, 2) AS yoy_change_pp
    FROM scored AS p
    INNER JOIN scored AS c
        ON c.customer_code = p.customer_code
       AND c.market = p.market
       AND c.fiscal_year = in_current_fy
    WHERE p.fiscal_year = in_prior_fy
      AND p.forecast_accuracy_pct IS NOT NULL
      AND c.forecast_accuracy_pct IS NOT NULL
      AND p.forecast_accuracy_pct > c.forecast_accuracy_pct
    ORDER BY yoy_change_pp ASC, p.customer_code ASC;
END$$

-- ----------------------------------------------------------------------------
-- 4. Stored Procedure: Top N Products per Division by Sold Quantity
-- Uses DENSE_RANK (keeps ties together) with deterministic ORDER BY.
-- Example: CALL bi360.sp_get_top_n_products_by_qty('P & A', 2021, 3);
-- ----------------------------------------------------------------------------
DROP PROCEDURE IF EXISTS bi360.sp_get_top_n_products_by_qty;

CREATE PROCEDURE bi360.sp_get_top_n_products_by_qty(
    IN in_division VARCHAR(50),
    IN in_fiscal_year INT,
    IN in_top_n INT
)
BEGIN
    WITH prod_qty AS (
        SELECT
            p.division,
            p.product_code,
            p.product,
            p.variant,
            SUM(f.sold_quantity) AS total_sold_qty
        FROM bi360.fact_act_est AS f
        INNER JOIN bi360.dim_product AS p
            ON p.product_code = f.product_code
        WHERE f.fiscal_year = in_fiscal_year
          AND f.has_actual = 1
          AND (in_division IS NULL OR in_division = '' OR p.division = in_division)
        GROUP BY p.division, p.product_code, p.product, p.variant
    ),
    ranked AS (
        SELECT
            pq.*,
            DENSE_RANK() OVER (
                PARTITION BY pq.division
                ORDER BY pq.total_sold_qty DESC
            ) AS dense_rk
        FROM prod_qty AS pq
    )
    SELECT division, dense_rk, product_code, product, variant, total_sold_qty
    FROM ranked
    WHERE dense_rk <= in_top_n
    ORDER BY division ASC, dense_rk ASC, product_code ASC;
END$$

DELIMITER ;

-- ----------------------------------------------------------------------------
-- Test queries (run after creating procedures)
-- ----------------------------------------------------------------------------
CALL bi360.sp_get_forecast_accuracy(2021);
CALL bi360.sp_get_forecast_accuracy(2022);
CALL bi360.sp_get_forecast_accuracy_yoy_decline(2020, 2021);
CALL bi360.sp_get_top_n_products_by_qty('P & A', 2021, 3);

-- Verify ZERO unrelated customer pairings in the YoY decline query
WITH a AS (
    SELECT DISTINCT customer_code, market FROM bi360.fact_act_est f
    JOIN bi360.dim_customer c USING (customer_code)
    WHERE f.fiscal_year = 2020 AND f.is_elapsed_month = 1
),
b AS (
    SELECT DISTINCT customer_code, market FROM bi360.fact_act_est f
    JOIN bi360.dim_customer c USING (customer_code)
    WHERE f.fiscal_year = 2021 AND f.is_elapsed_month = 1
)
SELECT COUNT(*) AS max_possible_matched_customers
FROM a INNER JOIN b ON a.customer_code = b.customer_code AND a.market = b.market;
