-- ============================================================================
-- Script 06 TEMPLATE: Create Least-Privilege Reporting Account for Power BI
-- Author:    Thanniru Srinivas
-- IMPORTANT: DO NOT commit a real password to Git!
--   1. Copy this file to local\create_readonly_user.sql (which is gitignored).
--   2. Replace <REPLACE_WITH_STRONG_LOCAL_PASSWORD> locally.
--   3. Run once as MySQL admin in MySQL Workbench.
--   4. Enter the password only inside Power BI Desktop's native credential dialog.
-- ============================================================================

-- Create SELECT-only reporting account restricted to localhost
CREATE USER IF NOT EXISTS 'bi360_reader'@'localhost'
    IDENTIFIED BY '<REPLACE_WITH_STRONG_LOCAL_PASSWORD>';

-- Grant read-only access ONLY to the derived bi360 reporting objects
GRANT SELECT ON bi360.* TO 'bi360_reader'@'localhost';

-- Optional: grant EXECUTE only if Excel/tools need to call stored procedures directly
-- GRANT EXECUTE ON PROCEDURE bi360.sp_get_forecast_accuracy TO 'bi360_reader'@'localhost';
-- GRANT EXECUTE ON PROCEDURE bi360.sp_get_forecast_accuracy_yoy_decline TO 'bi360_reader'@'localhost';
-- GRANT EXECUTE ON PROCEDURE bi360.sp_get_top_n_products_by_qty TO 'bi360_reader'@'localhost';

-- Explicitly verify grants (should show NO INSERT, UPDATE, DELETE, DROP, ALTER)
SHOW GRANTS FOR 'bi360_reader'@'localhost';

-- Note: Power BI Desktop will NOT use root!
-- Use bi360_reader when prompted in Power BI Desktop -> MySQL database -> Database credentials.
