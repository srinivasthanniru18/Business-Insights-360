-- ============================================================================
-- Script 01: Create bi360 Schema, Fiscal Functions, and Cleaned Dimensions
-- Author:    Thanniru Srinivas (independent rebuild)
-- Credits:   Case by Codebasics; reference gdb041 snapshot by Abhilash17br
-- Engine:    MySQL 8.x (strict ONLY_FULL_GROUP_BY compatible, rerunnable)
-- Safety:    READ-ONLY on gdb041. Never alters raw tables or disables safe mode.
-- ============================================================================

-- Verify strict SQL mode (do NOT turn off ONLY_FULL_GROUP_BY)
SELECT @@sql_mode AS current_sql_mode;

CREATE SCHEMA IF NOT EXISTS bi360
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_0900_ai_ci;

USE bi360;

-- ----------------------------------------------------------------------------
-- 1. Optional deterministic fiscal-year helpers
-- AtliQ fiscal year runs September 1 through August 31.
--   Example: 2020-08-31 -> FY2020 (Month 12, Q4)
--            2020-09-01 -> FY2021 (Month 1,  Q1)
-- NOTE: If your account lacks CREATE ROUTINE privilege (or log_bin_trust_function_creators=0),
--       skip the FUNCTION blocks below; all tables/queries compute fiscal columns directly.
-- ----------------------------------------------------------------------------
DROP FUNCTION IF EXISTS bi360.fn_get_fiscal_year;
DROP FUNCTION IF EXISTS bi360.fn_get_fiscal_month_num;
DROP FUNCTION IF EXISTS bi360.fn_get_fiscal_quarter;

DELIMITER $$

CREATE FUNCTION bi360.fn_get_fiscal_year(p_date DATE)
RETURNS INT
DETERMINISTIC
NO SQL
BEGIN
    RETURN YEAR(DATE_ADD(p_date, INTERVAL 4 MONTH));
END$$

CREATE FUNCTION bi360.fn_get_fiscal_month_num(p_date DATE)
RETURNS TINYINT
DETERMINISTIC
NO SQL
BEGIN
    -- Sep=1, Oct=2, Nov=3, Dec=4, Jan=5, ..., Aug=12
    RETURN MONTH(DATE_ADD(p_date, INTERVAL 4 MONTH));
END$$

CREATE FUNCTION bi360.fn_get_fiscal_quarter(p_date DATE)
RETURNS CHAR(2)
DETERMINISTIC
NO SQL
BEGIN
    RETURN CONCAT('Q', QUARTER(DATE_ADD(p_date, INTERVAL 4 MONTH)));
END$$

DELIMITER ;

-- Boundary tests: both sides of 31 August!
SELECT
    '2020-08-31' AS test_date,
    bi360.fn_get_fiscal_year('2020-08-31') AS fiscal_year,
    bi360.fn_get_fiscal_month_num('2020-08-31') AS fiscal_month_num,
    bi360.fn_get_fiscal_quarter('2020-08-31') AS fiscal_quarter
UNION ALL
SELECT
    '2020-09-01',
    bi360.fn_get_fiscal_year('2020-09-01'),
    bi360.fn_get_fiscal_month_num('2020-09-01'),
    bi360.fn_get_fiscal_quarter('2020-09-01')
UNION ALL
SELECT
    '2021-08-31',
    bi360.fn_get_fiscal_year('2021-08-31'),
    bi360.fn_get_fiscal_month_num('2021-08-31'),
    bi360.fn_get_fiscal_quarter('2021-08-31')
UNION ALL
SELECT
    '2021-09-01',
    bi360.fn_get_fiscal_year('2021-09-01'),
    bi360.fn_get_fiscal_month_num('2021-09-01'),
    bi360.fn_get_fiscal_quarter('2021-09-01');

-- ----------------------------------------------------------------------------
-- 2. Contiguous Fiscal Calendar Dimension (month-start grain: 2017-09 to 2023-08)
-- Note: Power BI Date table will use daily contiguous dates built in M/DAX;
--       this SQL monthly dim_date supports reporting & Excel validations.
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS bi360.dim_date;

CREATE TABLE bi360.dim_date (
    month_start         DATE        NOT NULL,
    calendar_year       SMALLINT    NOT NULL,
    calendar_month_num  TINYINT     NOT NULL,
    month_name_short    CHAR(3)     NOT NULL,
    month_year_label    VARCHAR(10) NOT NULL,
    fiscal_year         SMALLINT    NOT NULL,
    fiscal_year_label   VARCHAR(10) NOT NULL,
    fiscal_month_num    TINYINT     NOT NULL,
    fiscal_quarter_num  TINYINT     NOT NULL,
    fiscal_quarter      CHAR(2)     NOT NULL,
    PRIMARY KEY (month_start),
    KEY idx_dim_date_fy (fiscal_year, fiscal_month_num)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

INSERT INTO bi360.dim_date (
    month_start, calendar_year, calendar_month_num, month_name_short, month_year_label,
    fiscal_year, fiscal_year_label, fiscal_month_num, fiscal_quarter_num, fiscal_quarter
)
WITH RECURSIVE months AS (
    SELECT DATE('2017-09-01') AS dt
    UNION ALL
    SELECT DATE_ADD(dt, INTERVAL 1 MONTH)
    FROM months
    WHERE dt < DATE('2023-08-01')
)
SELECT
    dt                                                          AS month_start,
    YEAR(dt)                                                    AS calendar_year,
    MONTH(dt)                                                   AS calendar_month_num,
    DATE_FORMAT(dt, '%b')                                       AS month_name_short,
    DATE_FORMAT(dt, '%b %Y')                                    AS month_year_label,
    YEAR(DATE_ADD(dt, INTERVAL 4 MONTH))                        AS fiscal_year,
    CONCAT('FY', YEAR(DATE_ADD(dt, INTERVAL 4 MONTH)))          AS fiscal_year_label,
    MONTH(DATE_ADD(dt, INTERVAL 4 MONTH))                       AS fiscal_month_num,
    QUARTER(DATE_ADD(dt, INTERVAL 4 MONTH))                     AS fiscal_quarter_num,
    CONCAT('Q', QUARTER(DATE_ADD(dt, INTERVAL 4 MONTH)))        AS fiscal_quarter
FROM months
ORDER BY dt;

-- ----------------------------------------------------------------------------
-- 3. Cleaned Dimension: dim_market
-- Actual raw columns in gdb041.dim_market: (market, sub_zone, region)
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS bi360.dim_market;

CREATE TABLE bi360.dim_market (
    market      VARCHAR(100) NOT NULL,
    sub_zone    VARCHAR(50)  NOT NULL,
    region      VARCHAR(50)  NOT NULL,
    PRIMARY KEY (market),
    KEY idx_dim_market_region (region, sub_zone)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

INSERT INTO bi360.dim_market (market, sub_zone, region)
SELECT
    TRIM(m.market) AS market,
    -- DATA QUALITY FIX (verified in gdb041.sql.gz):
    -- Source dim_market stores literal string 'nan' for Canada & USA (pandas NA-parsing bug for 'NA'!).
    -- Fix to 'NA' ONLY in derived bi360.dim_market so joins to marketshare-v2022.xlsx ('NA') succeed.
    CASE
        WHEN LOWER(TRIM(m.sub_zone)) = 'nan' AND TRIM(m.market) IN ('Canada', 'USA') THEN 'NA'
        ELSE TRIM(m.sub_zone)
    END AS sub_zone,
    CASE
        WHEN LOWER(TRIM(m.region)) = 'nan' AND TRIM(m.market) IN ('Canada', 'USA') THEN 'NA'
        ELSE TRIM(m.region)
    END AS region
FROM gdb041.dim_market AS m
GROUP BY
    TRIM(m.market),
    CASE
        WHEN LOWER(TRIM(m.sub_zone)) = 'nan' AND TRIM(m.market) IN ('Canada', 'USA') THEN 'NA'
        ELSE TRIM(m.sub_zone)
    END,
    CASE
        WHEN LOWER(TRIM(m.region)) = 'nan' AND TRIM(m.market) IN ('Canada', 'USA') THEN 'NA'
        ELSE TRIM(m.region)
    END
ORDER BY TRIM(m.market);

-- ----------------------------------------------------------------------------
-- 4. Cleaned Dimension: dim_customer
-- Actual raw columns in gdb041.dim_customer: (customer, market, platform, channel, customer_code)
-- IMPORTANT: Source dim_customer has NO region column. Derive region/sub_zone via dim_market.
-- Business key customer_code is preserved strictly as text (VARCHAR).
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS bi360.dim_customer;

CREATE TABLE bi360.dim_customer (
    customer_code   VARCHAR(30)  NOT NULL,
    customer        VARCHAR(150) NOT NULL,
    platform        VARCHAR(50)  NOT NULL,
    channel         VARCHAR(50)  NOT NULL,
    market          VARCHAR(100) NOT NULL,
    sub_zone        VARCHAR(50)  NULL,
    region          VARCHAR(50)  NULL,
    PRIMARY KEY (customer_code),
    KEY idx_dim_customer_market (market),
    CONSTRAINT fk_dim_customer_market
        FOREIGN KEY (market) REFERENCES bi360.dim_market (market)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

INSERT INTO bi360.dim_customer (customer_code, customer, platform, channel, market, sub_zone, region)
SELECT
    TRIM(c.customer_code) AS customer_code,
    TRIM(c.customer)      AS customer,
    TRIM(c.platform)      AS platform,
    TRIM(c.channel)       AS channel,
    TRIM(c.market)        AS market,
    m.sub_zone            AS sub_zone,
    m.region              AS region
FROM gdb041.dim_customer AS c
LEFT JOIN bi360.dim_market AS m
    ON m.market = TRIM(c.market)
ORDER BY TRIM(c.customer_code);

-- ----------------------------------------------------------------------------
-- 5. Cleaned Dimension: dim_product
-- Actual raw columns in gdb041.dim_product: (product_code, division, segment, category, product, variant)
-- Business key product_code is preserved strictly as text (VARCHAR).
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS bi360.dim_product;

CREATE TABLE bi360.dim_product (
    product_code    VARCHAR(30)  NOT NULL,
    division        VARCHAR(50)  NOT NULL,
    segment         VARCHAR(50)  NOT NULL,
    category        VARCHAR(80)  NOT NULL,
    product         VARCHAR(150) NOT NULL,
    variant         VARCHAR(80)  NOT NULL,
    PRIMARY KEY (product_code),
    KEY idx_dim_product_hier (division, segment, category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

INSERT INTO bi360.dim_product (product_code, division, segment, category, product, variant)
SELECT
    TRIM(p.product_code) AS product_code,
    TRIM(p.division)     AS division,
    TRIM(p.segment)      AS segment,
    TRIM(p.category)     AS category,
    TRIM(p.product)      AS product,
    TRIM(p.variant)      AS variant
FROM gdb041.dim_product AS p
ORDER BY TRIM(p.product_code);

-- ----------------------------------------------------------------------------
-- Quick verification counts (compare against docs/data-dictionary.md)
-- ----------------------------------------------------------------------------
SELECT 'dim_date'     AS table_name, COUNT(*) AS row_count FROM bi360.dim_date
UNION ALL
SELECT 'dim_market',   COUNT(*) FROM bi360.dim_market
UNION ALL
SELECT 'dim_customer', COUNT(*) FROM bi360.dim_customer
UNION ALL
SELECT 'dim_product',  COUNT(*) FROM bi360.dim_product;
