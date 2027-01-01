# MySQL 8.x Safe Setup & Execution Order

**Author:** Thanniru Srinivas  
**Defaults:** Host `localhost`, Port `3306`, Raw DB `gdb041`, Derived schema `bi360`, Reporting account `bi360_reader@localhost` (`SELECT` only).

> **Safety Rule:** The dump `reference/upstream/DataSet/gdb041.sql.gz` contains `CREATE DATABASE gdb041`, `USE gdb041`, and `DROP TABLE IF EXISTS` for all 5 tables. Always check whether `gdb041` already exists **before** importing. Never overwrite an existing database, never use `--force`, and never run raw reference SQL scripts wholesale.

## Step 1: Check Whether `gdb041` Already Exists (Workbench or PowerShell)

In **MySQL Workbench**:
1. Open your local connection (do NOT use `root` later in Power BI).
2. Run:
   ```sql
   SHOW DATABASES LIKE 'gdb041';
   ```
3. If `gdb041` **already exists**, stop and inspect it read-only (`SHOW TABLES FROM gdb041;`). Do NOT re-import over it.
4. If `gdb041` **does not exist**, proceed to Step 2.

## Step 2: Safe Windows Import of `gdb041.sql.gz` (Fresh Database Only)

In Windows PowerShell (replace `<dev_user>` with your local MySQL admin/dev user; MySQL will prompt securely for the password — never type it inline):

```powershell
# Decompress to local\ (gitignored) so the original reference dump stays untouched
New-Item -ItemType Directory -Force -Path "local" | Out-Null
$in  = [System.IO.File]::OpenRead("reference\upstream\DataSet\gdb041.sql.gz")
$gz  = New-Object System.IO.Compression.GZipStream($in, [System.IO.Compression.CompressionMode]::Decompress)
$out = [System.IO.File]::Create("local\gdb041.sql")
$gz.CopyTo($out)
$out.Close(); $gz.Close(); $in.Close()

# Verify header before import (should show CREATE DATABASE gdb041)
Get-Content "local\gdb041.sql" -TotalCount 30

# Import ONLY into a fresh instance where gdb041 does NOT exist (no --force!)
& "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -h localhost -P 3306 -u <dev_user> -p < "local\gdb041.sql"
```

After verifying the import, delete `local\gdb041.sql` if you want to save disk space.

## Step 3: Base Execution Order (Safe, Rerunnable, Strict MySQL 8)

Run these scripts **in exact order** in MySQL Workbench (with `ONLY_FULL_GROUP_BY` enabled — do **not** disable `sql_mode` or `SQL_SAFE_UPDATES`):

1. `sql/01_create_bi360_schema_and_functions.sql` — Creates `bi360` schema, optional deterministic fiscal-year function (if privileges allow), `dim_date`, and cleaned `dim_market`, `dim_customer`, `dim_product`.
2. `sql/02_data_quality_checks.sql` — Read-only profiling checks against raw `gdb041` (row counts, duplicates, NULLs, orphans, fiscal boundary tests, Croma check, FY2022 cutoff check).
3. `sql/03_build_fact_act_est.sql` — Builds `bi360.fact_act_est` (`UNION ALL` + `GROUP BY`, preserves actual-only & forecast-only keys, explicit flags, future months NOT coerced to 0 actuals) and verifies row/key totals.
4. `sql/04_supply_chain_procedures.sql` — Creates `vw_sc_monthly_summary`, `sp_get_forecast_accuracy`, `sp_get_forecast_accuracy_yoy_decline` (with fixed customer join!), and `sp_get_top_n_products_by_qty`.
5. `sql/05_base_analytics_and_explain.sql` — Base quantity queries, Croma India FY2021 monthly units, and `EXPLAIN` / `EXPLAIN ANALYZE` checks.
6. `sql/06_create_readonly_user_TEMPLATE.sql` — Copy into `local/create_readonly_user.sql` (gitignored), set a strong local password, run once as admin, then delete or keep strictly inside `local/`.

## Optional / Pending Scripts (DO NOT run in Base Mode)

- `sql/optional_finance/01_validate_gdb056.sql` — Run **only after** importing authorized `gdb056` tables.
- `sql/optional_finance/02_finance_views_and_procs.sql` — Run **only after** `01_validate_gdb056.sql` passes with zero duplicates/unexpected drops.
- `sql/optional_staging_trigger_demo.sql` — Isolated staging-table demo showing `INSERT`/`UPDATE`/`DELETE` triggers without touching `gdb041`.

## Script-by-Script Plain-English Summary

| Script | Purpose (Simple English) | Touches Raw `gdb041`? |
|---|---|---|
| `01_create_bi360_schema_and_functions.sql` | Sets up our clean workspace (`bi360`), builds the Sep–Aug fiscal calendar, and copies clean dimension tables with `region` attached to each customer. | Read-only |
| `02_data_quality_checks.sql` | Checks the raw data for missing values, duplicate keys, broken links, and exact unit totals before we trust it in any report. | Read-only |
| `03_build_fact_act_est.sql` | Combines actual sales and forecasts into one clean table at `(month, product, customer)` grain while keeping future months clearly flagged instead of turning them into fake zeros. | Read-only |
| `04_supply_chain_procedures.sql` | Creates reusable saved queries (stored procedures) for forecast accuracy, year-over-year accuracy decline (fixing the reference join bug), and top products by division. | Read-only |
| `05_base_analytics_and_explain.sql` | Runs our core quantity-based portfolio checks and shows how MySQL executes the queries using `EXPLAIN`. | Read-only |
| `06_create_readonly_user_TEMPLATE.sql` | Creates a safe `SELECT`-only login for Power BI so the dashboard can never accidentally modify or delete database tables. | Admin setup only |
