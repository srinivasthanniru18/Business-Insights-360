-- ============================================================================
-- OPTIONAL ISOLATED DEMO: Staging-Only Triggers (INSERT, UPDATE, DELETE)
-- Author:    Thanniru Srinivas
-- Safety:    Uses brand-new staging tables inside bi360; NEVER touches gdb041.
-- Purpose:   Shows how production sync triggers handle INSERT, UPDATE, AND DELETE
--            (reference Script 3 only covered AFTER INSERT!).
-- ============================================================================

USE bi360;

DROP TABLE IF EXISTS bi360.stg_sales_demo;
DROP TABLE IF EXISTS bi360.stg_forecast_demo;
DROP TABLE IF EXISTS bi360.stg_act_est_demo;

CREATE TABLE bi360.stg_sales_demo (
    month_start   DATE        NOT NULL,
    product_code  VARCHAR(30) NOT NULL,
    customer_code VARCHAR(30) NOT NULL,
    sold_quantity INT         NOT NULL,
    PRIMARY KEY (month_start, product_code, customer_code)
);

CREATE TABLE bi360.stg_forecast_demo (
    month_start       DATE        NOT NULL,
    product_code      VARCHAR(30) NOT NULL,
    customer_code     VARCHAR(30) NOT NULL,
    forecast_quantity INT         NOT NULL,
    PRIMARY KEY (month_start, product_code, customer_code)
);

CREATE TABLE bi360.stg_act_est_demo (
    month_start       DATE        NOT NULL,
    product_code      VARCHAR(30) NOT NULL,
    customer_code     VARCHAR(30) NOT NULL,
    sold_quantity     INT         NULL,
    forecast_quantity INT         NULL,
    PRIMARY KEY (month_start, product_code, customer_code)
);

DELIMITER $$

-- Sales INSERT / UPDATE / DELETE triggers
CREATE TRIGGER bi360.trg_stg_sales_ai
AFTER INSERT ON bi360.stg_sales_demo
FOR EACH ROW
BEGIN
    INSERT INTO bi360.stg_act_est_demo (month_start, product_code, customer_code, sold_quantity)
    VALUES (NEW.month_start, NEW.product_code, NEW.customer_code, NEW.sold_quantity)
    ON DUPLICATE KEY UPDATE sold_quantity = VALUES(sold_quantity);
END$$

CREATE TRIGGER bi360.trg_stg_sales_au
AFTER UPDATE ON bi360.stg_sales_demo
FOR EACH ROW
BEGIN
    -- Handle primary-key change or quantity change cleanly
    IF OLD.month_start <> NEW.month_start
       OR OLD.product_code <> NEW.product_code
       OR OLD.customer_code <> NEW.customer_code THEN
        UPDATE bi360.stg_act_est_demo
        SET sold_quantity = NULL
        WHERE month_start = OLD.month_start
          AND product_code = OLD.product_code
          AND customer_code = OLD.customer_code;
    END IF;
    INSERT INTO bi360.stg_act_est_demo (month_start, product_code, customer_code, sold_quantity)
    VALUES (NEW.month_start, NEW.product_code, NEW.customer_code, NEW.sold_quantity)
    ON DUPLICATE KEY UPDATE sold_quantity = VALUES(sold_quantity);
END$$

CREATE TRIGGER bi360.trg_stg_sales_ad
AFTER DELETE ON bi360.stg_sales_demo
FOR EACH ROW
BEGIN
    UPDATE bi360.stg_act_est_demo
    SET sold_quantity = NULL
    WHERE month_start = OLD.month_start
      AND product_code = OLD.product_code
      AND customer_code = OLD.customer_code;
    DELETE FROM bi360.stg_act_est_demo
    WHERE month_start = OLD.month_start
      AND product_code = OLD.product_code
      AND customer_code = OLD.customer_code
      AND sold_quantity IS NULL
      AND forecast_quantity IS NULL;
END$$

DELIMITER ;

-- Smoke test: insert -> update -> delete
INSERT INTO bi360.stg_sales_demo VALUES ('2021-12-01', 'A01', '90002002', 100);
SELECT 'after_insert' AS step, d.* FROM bi360.stg_act_est_demo AS d;

UPDATE bi360.stg_sales_demo SET sold_quantity = 125
WHERE month_start = '2021-12-01' AND product_code = 'A01' AND customer_code = '90002002';
SELECT 'after_update' AS step, d.* FROM bi360.stg_act_est_demo AS d;

DELETE FROM bi360.stg_sales_demo
WHERE month_start = '2021-12-01' AND product_code = 'A01' AND customer_code = '90002002';
SELECT 'after_delete' AS step, COUNT(*) AS remaining_rows FROM bi360.stg_act_est_demo;
