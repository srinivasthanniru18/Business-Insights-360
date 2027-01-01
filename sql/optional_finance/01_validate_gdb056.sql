-- ============================================================================
-- OPTIONAL FINANCE SCRIPT 01: Validate Authorized GDB056 Inputs BEFORE Mapping
-- Author:    Thanniru Srinivas
-- STATUS:    PENDING — DO NOT RUN until authorized GDB056 schema is loaded!
-- Expected physical tables (verify actual names first via SHOW TABLES FROM gdb056):
--   - fact_gross_price            (product_code, fiscal_year, gross_price)
--   - fact_pre_invoice_deductions (customer_code, fiscal_year, pre_invoice_discount_pct)
--   - fact_post_invoice_deductions(date, product_code, customer_code, discounts_pct, other_deductions_pct)
--   - fact_manufacturing_cost     (product_code, cost_year, manufacturing_cost)
--   - fact_freight_cost           (market, fiscal_year, freight_pct, other_cost_pct)
-- ============================================================================

-- 1. Check table presence in gdb056
SELECT table_name, table_rows
FROM information_schema.tables
WHERE table_schema = 'gdb056'
ORDER BY table_name;

-- 2. Check uniqueness of every lookup key (MUST return 0 duplicate groups!)
SELECT 'gross_price_dups' AS check_name, COUNT(*) AS dup_groups FROM (
    SELECT product_code, fiscal_year FROM gdb056.fact_gross_price
    GROUP BY product_code, fiscal_year HAVING COUNT(*) > 1
) t
UNION ALL
SELECT 'pre_inv_dups', COUNT(*) FROM (
    SELECT customer_code, fiscal_year FROM gdb056.fact_pre_invoice_deductions
    GROUP BY customer_code, fiscal_year HAVING COUNT(*) > 1
) t
UNION ALL
SELECT 'post_inv_dups', COUNT(*) FROM (
    SELECT DATE(date) AS dt, product_code, customer_code FROM gdb056.fact_post_invoice_deductions
    GROUP BY DATE(date), product_code, customer_code HAVING COUNT(*) > 1
) t
UNION ALL
SELECT 'mfg_cost_dups', COUNT(*) FROM (
    SELECT product_code, cost_year FROM gdb056.fact_manufacturing_cost
    GROUP BY product_code, cost_year HAVING COUNT(*) > 1
) t
UNION ALL
SELECT 'freight_dups', COUNT(*) FROM (
    SELECT market, fiscal_year FROM gdb056.fact_freight_cost
    GROUP BY market, fiscal_year HAVING COUNT(*) > 1
) t;

-- 3. Check invalid discount / cost rate scales (expect ratios between 0 and 1, not 0..100!)
SELECT 'pre_inv_invalid_pct' AS check_name, COUNT(*) AS bad_rows
FROM gdb056.fact_pre_invoice_deductions
WHERE pre_invoice_discount_pct IS NULL OR pre_invoice_discount_pct < 0 OR pre_invoice_discount_pct > 1
UNION ALL
SELECT 'post_inv_invalid_pct', COUNT(*)
FROM gdb056.fact_post_invoice_deductions
WHERE discounts_pct < 0 OR discounts_pct > 1
   OR other_deductions_pct < 0 OR other_deductions_pct > 1
   OR (discounts_pct + other_deductions_pct) > 1
UNION ALL
SELECT 'freight_invalid_pct', COUNT(*)
FROM gdb056.fact_freight_cost
WHERE freight_pct < 0 OR freight_pct > 1 OR other_cost_pct < 0 OR other_cost_pct > 1;

-- 4. Row-count & unit-sum preservation BEFORE vs AFTER every join (must match base!)
SELECT
    (SELECT COUNT(*) FROM bi360.fact_act_est WHERE has_actual = 1) AS base_actual_rows,
    (SELECT SUM(sold_quantity) FROM bi360.fact_act_est WHERE has_actual = 1) AS base_actual_units,
    COUNT(*) AS after_all_joins_rows,
    SUM(f.sold_quantity) AS after_all_joins_units,
    SUM(CASE WHEN g.gross_price IS NULL THEN 1 ELSE 0 END) AS missing_gross_price_rows,
    SUM(CASE WHEN pre.pre_invoice_discount_pct IS NULL THEN 1 ELSE 0 END) AS missing_pre_inv_rows,
    SUM(CASE WHEN post.discounts_pct IS NULL THEN 1 ELSE 0 END) AS missing_post_inv_rows,
    SUM(CASE WHEN mfg.manufacturing_cost IS NULL THEN 1 ELSE 0 END) AS missing_mfg_cost_rows,
    SUM(CASE WHEN fr.freight_pct IS NULL THEN 1 ELSE 0 END) AS missing_freight_rows
FROM bi360.fact_act_est AS f
INNER JOIN bi360.dim_customer AS c ON c.customer_code = f.customer_code
LEFT JOIN gdb056.fact_gross_price AS g
    ON g.product_code = f.product_code AND g.fiscal_year = f.fiscal_year
LEFT JOIN gdb056.fact_pre_invoice_deductions AS pre
    ON pre.customer_code = f.customer_code AND pre.fiscal_year = f.fiscal_year
LEFT JOIN gdb056.fact_post_invoice_deductions AS post
    ON DATE(post.date) = f.month_start AND post.product_code = f.product_code AND post.customer_code = f.customer_code
LEFT JOIN gdb056.fact_manufacturing_cost AS mfg
    ON mfg.product_code = f.product_code AND mfg.cost_year = f.fiscal_year
LEFT JOIN gdb056.fact_freight_cost AS fr
    ON fr.market = c.market AND fr.fiscal_year = f.fiscal_year
WHERE f.has_actual = 1;
