-- ============================================================================
-- OPTIONAL FINANCE SCRIPT 02: Gross-to-Net Views, Market Badge & Top-N Procs
-- Author:    Thanniru Srinivas
-- STATUS:    PENDING — DO NOT RUN until 01_validate_gdb056.sql passes!
-- Key Fixes vs. Reference Scripts 1 & 2:
--   1. Market badge returns 'Unavailable' when gross price/sales are NULL (never Silver!).
--   2. Strict ONLY_FULL_GROUP_BY on every query and procedure.
--   3. Uses LEFT JOINs so missing cost/price rows surface instead of silently vanishing.
--   4. Top 2 markets per region uses DENSE_RANK + deterministic tie-breaker.
-- ============================================================================

USE bi360;

-- 1. Pre-Invoice Sales View
CREATE OR REPLACE VIEW bi360.vw_pre_invoice_sales AS
SELECT
    f.month_start,
    f.fiscal_year,
    f.product_code,
    p.division,
    p.segment,
    p.category,
    p.product,
    p.variant,
    f.customer_code,
    c.customer,
    c.market,
    c.sub_zone,
    c.region,
    f.sold_quantity,
    g.gross_price,
    ROUND(f.sold_quantity * g.gross_price, 4) AS gross_sales_usd,
    pre.pre_invoice_discount_pct,
    ROUND(f.sold_quantity * g.gross_price * (1 - pre.pre_invoice_discount_pct), 4) AS net_invoice_sales_usd
FROM bi360.fact_act_est AS f
INNER JOIN bi360.dim_customer AS c ON c.customer_code = f.customer_code
INNER JOIN bi360.dim_product AS p  ON p.product_code  = f.product_code
LEFT JOIN gdb056.fact_gross_price AS g
    ON g.product_code = f.product_code AND g.fiscal_year = f.fiscal_year
LEFT JOIN gdb056.fact_pre_invoice_deductions AS pre
    ON pre.customer_code = f.customer_code AND pre.fiscal_year = f.fiscal_year
WHERE f.has_actual = 1;

-- 2. Post-Invoice Sales View
CREATE OR REPLACE VIEW bi360.vw_post_invoice_sales AS
SELECT
    pre.*,
    post.discounts_pct         AS post_discounts_pct,
    post.other_deductions_pct  AS post_other_deductions_pct,
    (post.discounts_pct + post.other_deductions_pct) AS total_post_invoice_deduction_pct
FROM bi360.vw_pre_invoice_sales AS pre
LEFT JOIN gdb056.fact_post_invoice_deductions AS post
    ON DATE(post.date) = pre.month_start
   AND post.product_code = pre.product_code
   AND post.customer_code = pre.customer_code;

-- 3. Net Sales View (computes post-invoice discounts & other deductions separately on NIS!)
CREATE OR REPLACE VIEW bi360.vw_net_sales AS
SELECT
    post.*,
    ROUND(post.net_invoice_sales_usd * post.post_discounts_pct, 4)        AS post_discount_usd,
    ROUND(post.net_invoice_sales_usd * post.post_other_deductions_pct, 4) AS post_other_deduction_usd,
    ROUND(post.net_invoice_sales_usd * (1 - post.total_post_invoice_deduction_pct), 4) AS net_sales_usd
FROM bi360.vw_post_invoice_sales AS post;

-- 4. Croma India FY2021 Monthly Product Report + Monthly/Annual Totals
-- Product grain:
-- SELECT month_start, product, variant, sold_quantity, gross_price, gross_sales_usd
-- FROM bi360.vw_pre_invoice_sales
-- WHERE customer_code = '90002002' AND fiscal_year = 2021
-- ORDER BY month_start ASC, product_code ASC;

-- 5. Stored Procedures (Market Badge, Customer Gross Sales, Top-N Net Sales)
DROP PROCEDURE IF EXISTS bi360.sp_market_badge;
DROP PROCEDURE IF EXISTS bi360.sp_gross_sales_monthly_by_customer;
DROP PROCEDURE IF EXISTS bi360.sp_top_n_markets_by_net_sales;
DROP PROCEDURE IF EXISTS bi360.sp_top_n_customers_by_net_sales;
DROP PROCEDURE IF EXISTS bi360.sp_top_n_products_by_net_sales;
DROP PROCEDURE IF EXISTS bi360.sp_top_n_customers_by_market_net_sales;

DELIMITER $$

CREATE PROCEDURE bi360.sp_market_badge(
    IN in_market VARCHAR(100),
    IN in_fiscal_year INT
)
BEGIN
    SELECT
        in_market      AS market,
        in_fiscal_year AS fiscal_year,
        COUNT(*)       AS actual_rows,
        SUM(CASE WHEN gross_price IS NULL THEN 1 ELSE 0 END) AS missing_price_rows,
        SUM(gross_sales_usd) AS total_gross_sales_usd,
        CASE
            WHEN COUNT(*) = 0 THEN 'Unavailable'
            WHEN SUM(CASE WHEN gross_price IS NULL THEN 1 ELSE 0 END) > 0 THEN 'Unavailable'
            WHEN SUM(gross_sales_usd) > 5000000 THEN 'Gold'
            ELSE 'Silver'
        END AS market_badge
    FROM bi360.vw_pre_invoice_sales
    WHERE market = in_market
      AND fiscal_year = in_fiscal_year;
END$$

CREATE PROCEDURE bi360.sp_gross_sales_monthly_by_customer(
    IN in_customer_code VARCHAR(30),
    IN in_market VARCHAR(100)
)
BEGIN
    SELECT
        month_start,
        fiscal_year,
        SUM(sold_quantity) AS total_units,
        ROUND(SUM(gross_sales_usd), 2) AS gross_sales_usd
    FROM bi360.vw_pre_invoice_sales
    WHERE customer_code = in_customer_code
      AND market = in_market
    GROUP BY month_start, fiscal_year
    ORDER BY month_start ASC;
END$$

CREATE PROCEDURE bi360.sp_top_n_markets_by_net_sales(IN in_fiscal_year INT, IN in_top_n INT)
BEGIN
    SELECT market, ROUND(SUM(net_sales_usd) / 1000000, 2) AS net_sales_mln_usd
    FROM bi360.vw_net_sales
    WHERE fiscal_year = in_fiscal_year
    GROUP BY market
    ORDER BY SUM(net_sales_usd) DESC, market ASC
    LIMIT in_top_n;
END$$

CREATE PROCEDURE bi360.sp_top_n_customers_by_net_sales(IN in_fiscal_year INT, IN in_top_n INT)
BEGIN
    SELECT customer_code, customer, ROUND(SUM(net_sales_usd) / 1000000, 2) AS net_sales_mln_usd
    FROM bi360.vw_net_sales
    WHERE fiscal_year = in_fiscal_year
    GROUP BY customer_code, customer
    ORDER BY SUM(net_sales_usd) DESC, customer_code ASC
    LIMIT in_top_n;
END$$

CREATE PROCEDURE bi360.sp_top_n_products_by_net_sales(IN in_fiscal_year INT, IN in_top_n INT)
BEGIN
    SELECT product_code, product, ROUND(SUM(net_sales_usd) / 1000000, 2) AS net_sales_mln_usd
    FROM bi360.vw_net_sales
    WHERE fiscal_year = in_fiscal_year
    GROUP BY product_code, product
    ORDER BY SUM(net_sales_usd) DESC, product_code ASC
    LIMIT in_top_n;
END$$

CREATE PROCEDURE bi360.sp_top_n_customers_by_market_net_sales(
    IN in_market VARCHAR(100),
    IN in_fiscal_year INT,
    IN in_top_n INT
)
BEGIN
    SELECT customer_code, customer, ROUND(SUM(net_sales_usd) / 1000000, 2) AS net_sales_mln_usd
    FROM bi360.vw_net_sales
    WHERE market = in_market AND fiscal_year = in_fiscal_year
    GROUP BY customer_code, customer
    ORDER BY SUM(net_sales_usd) DESC, customer_code ASC
    LIMIT in_top_n;
END$$

DELIMITER ;

-- 6. Top 2 Markets per Region by Gross Sales (FY2021) — strict ONLY_FULL_GROUP_BY + DENSE_RANK
-- WITH mkt_gs AS (
--     SELECT region, market, SUM(gross_sales_usd) AS gross_sales_usd
--     FROM bi360.vw_pre_invoice_sales
--     WHERE fiscal_year = 2021
--     GROUP BY region, market
-- ),
-- ranked AS (
--     SELECT region, market, ROUND(gross_sales_usd / 1000000, 2) AS gross_sales_mln_usd,
--            DENSE_RANK() OVER (PARTITION BY region ORDER BY gross_sales_usd DESC) AS dense_rk
--     FROM mkt_gs
-- )
-- SELECT region, dense_rk, market, gross_sales_mln_usd
-- FROM ranked
-- WHERE dense_rk <= 2
-- ORDER BY region ASC, dense_rk ASC, market ASC;
