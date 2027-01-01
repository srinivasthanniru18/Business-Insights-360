-- ============================================================================
-- Script 03: Build Reusable Actual-vs-Forecast Fact Table (bi360.fact_act_est)
-- Author:    Thanniru Srinivas (independent rebuild)
-- Credits:   Case by Codebasics; reference gdb041 snapshot by Abhilash17br
-- Engine:    MySQL 8.x (strict ONLY_FULL_GROUP_BY, rerunnable, non-destructive)
-- Key Fixes vs. Reference Script 3:
--   1. Uses UNION ALL + GROUP BY (never UNION) so keys are aligned without silent dedupe.
--   2. Keeps raw actual NULL when no actual row exists (never fakes future months as 0!).
--   3. Adds explicit source flags: has_actual, has_forecast, is_elapsed_month, is_future_forecast_only.
--   4. Derives fiscal_year & fiscal_month_num directly from DATE(date) without altering gdb041.
--   5. Adds effective_est_qty = actual for elapsed months, forecast for future months.
-- ============================================================================

USE bi360;

DROP TABLE IF EXISTS bi360.fact_act_est;

CREATE TABLE bi360.fact_act_est (
    month_start             DATE        NOT NULL,
    fiscal_year             SMALLINT    NOT NULL,
    product_code            VARCHAR(30) NOT NULL,
    customer_code           VARCHAR(30) NOT NULL,
    sold_quantity           INT         NULL,
    forecast_quantity       INT         NULL,
    has_actual              TINYINT(1)  NOT NULL,
    has_forecast            TINYINT(1)  NOT NULL,
    is_elapsed_month        TINYINT(1)  NOT NULL,
    is_future_forecast_only TINYINT(1)  NOT NULL,
    -- For elapsed months, treat missing actual as 0 ONLY when scoring forecast-only keys
    -- inside closed months; keep future months NULL so they are NEVER scored as zero demand!
    elapsed_sold_qty_for_fa INT         NULL,
    elapsed_fc_qty_for_fa   INT         NULL,
    -- Estimated total volume across full year: actuals in elapsed months + forecast in future months
    effective_est_qty       INT         NULL,
    PRIMARY KEY (month_start, product_code, customer_code),
    KEY idx_fae_fy_cust (fiscal_year, customer_code),
    KEY idx_fae_fy_prod (fiscal_year, product_code),
    KEY idx_fae_elapsed (fiscal_year, is_elapsed_month),
    CONSTRAINT fk_fae_date     FOREIGN KEY (month_start)   REFERENCES bi360.dim_date (month_start),
    CONSTRAINT fk_fae_product  FOREIGN KEY (product_code)  REFERENCES bi360.dim_product (product_code),
    CONSTRAINT fk_fae_customer FOREIGN KEY (customer_code) REFERENCES bi360.dim_customer (customer_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Insert aligned full-outer-join emulation via UNION ALL + GROUP BY
INSERT INTO bi360.fact_act_est (
    month_start,
    fiscal_year,
    product_code,
    customer_code,
    sold_quantity,
    forecast_quantity,
    has_actual,
    has_forecast,
    is_elapsed_month,
    is_future_forecast_only,
    elapsed_sold_qty_for_fa,
    elapsed_fc_qty_for_fa,
    effective_est_qty
)
WITH cutoff AS (
    SELECT MAX(DATE(date)) AS last_actual_month
    FROM gdb041.fact_sales_monthly
),
unioned AS (
    SELECT
        DATE(s.date)         AS month_start,
        TRIM(s.product_code) AS product_code,
        TRIM(s.customer_code) AS customer_code,
        s.sold_quantity      AS sold_quantity,
        CAST(NULL AS SIGNED) AS forecast_quantity,
        1                    AS has_actual,
        0                    AS has_forecast
    FROM gdb041.fact_sales_monthly AS s

    UNION ALL

    SELECT
        DATE(f.date)         AS month_start,
        TRIM(f.product_code) AS product_code,
        TRIM(f.customer_code) AS customer_code,
        CAST(NULL AS SIGNED) AS sold_quantity,
        f.forecast_quantity  AS forecast_quantity,
        0                    AS has_actual,
        1                    AS has_forecast
    FROM gdb041.fact_forecast_monthly AS f
),
aligned AS (
    SELECT
        u.month_start,
        u.product_code,
        u.customer_code,
        SUM(u.sold_quantity)     AS sold_quantity,
        SUM(u.forecast_quantity) AS forecast_quantity,
        MAX(u.has_actual)        AS has_actual,
        MAX(u.has_forecast)      AS has_forecast
    FROM unioned AS u
    GROUP BY u.month_start, u.product_code, u.customer_code
)
SELECT
    a.month_start,
    YEAR(DATE_ADD(a.month_start, INTERVAL 4 MONTH)) AS fiscal_year,
    a.product_code,
    a.customer_code,
    a.sold_quantity,
    a.forecast_quantity,
    a.has_actual,
    a.has_forecast,
    CASE WHEN a.month_start <= c.last_actual_month THEN 1 ELSE 0 END AS is_elapsed_month,
    CASE WHEN a.month_start > c.last_actual_month AND a.has_actual = 0 THEN 1 ELSE 0 END AS is_future_forecast_only,
    CASE WHEN a.month_start <= c.last_actual_month THEN COALESCE(a.sold_quantity, 0) ELSE NULL END AS elapsed_sold_qty_for_fa,
    CASE WHEN a.month_start <= c.last_actual_month THEN COALESCE(a.forecast_quantity, 0) ELSE NULL END AS elapsed_fc_qty_for_fa,
    CASE
        WHEN a.month_start <= c.last_actual_month THEN COALESCE(a.sold_quantity, 0)
        ELSE COALESCE(a.forecast_quantity, 0)
    END AS effective_est_qty
FROM aligned AS a
CROSS JOIN cutoff AS c
ORDER BY a.month_start, a.product_code, a.customer_code;

-- Refresh table metadata/statistics for the MySQL 8 optimizer
ANALYZE TABLE bi360.fact_act_est;

-- Metadata view exposing last actual month cutoff to Power BI & Excel
DROP TABLE IF EXISTS bi360.etl_metadata;
CREATE TABLE bi360.etl_metadata (
    metadata_key    VARCHAR(60)  NOT NULL PRIMARY KEY,
    metadata_value  VARCHAR(255) NOT NULL,
    updated_at_utc  DATETIME     NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

INSERT INTO bi360.etl_metadata (metadata_key, metadata_value, updated_at_utc)
SELECT 'last_actual_month', DATE_FORMAT(MAX(DATE(date)), '%Y-%m-%d'), UTC_TIMESTAMP()
FROM gdb041.fact_sales_monthly
UNION ALL
SELECT 'gdb056_finance_loaded', 'false', UTC_TIMESTAMP()
UNION ALL
SELECT 'build_mode', 'base_quantity_and_supply_chain', UTC_TIMESTAMP();

-- ----------------------------------------------------------------------------
-- Post-load reconciliation checks
-- Expected for reference snapshot: 1,920,810 total unique keys;
-- FY2022 effective_est_qty = 90,296,019 units.
-- ----------------------------------------------------------------------------
SELECT
    COUNT(*)                                                                 AS total_combined_keys,
    SUM(CASE WHEN has_actual = 1 AND has_forecast = 1 THEN 1 ELSE 0 END)     AS both_actual_and_forecast,
    SUM(CASE WHEN has_actual = 1 AND has_forecast = 0 THEN 1 ELSE 0 END)     AS actual_only_keys,
    SUM(CASE WHEN has_actual = 0 AND has_forecast = 1 THEN 1 ELSE 0 END)     AS forecast_only_keys,
    SUM(CASE WHEN is_future_forecast_only = 1 THEN 1 ELSE 0 END)             AS future_forecast_only_keys,
    SUM(CASE WHEN is_elapsed_month = 1 AND has_actual = 0 THEN 1 ELSE 0 END) AS elapsed_forecast_only_keys
FROM bi360.fact_act_est;

SELECT
    fiscal_year,
    SUM(sold_quantity)           AS actual_sold_units,
    SUM(forecast_quantity)       AS full_forecast_units,
    SUM(elapsed_fc_qty_for_fa)   AS elapsed_forecast_units,
    SUM(effective_est_qty)       AS estimated_full_year_units
FROM bi360.fact_act_est
GROUP BY fiscal_year
ORDER BY fiscal_year;
