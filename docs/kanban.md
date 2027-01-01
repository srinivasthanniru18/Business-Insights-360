# Project Kanban Board — Business Insights 360

**Owner:** Thanniru Srinivas  
Keep this short and update statuses as manual steps complete.

| Column | Task |
|---|---|
| **Done (Verified locally)** | Shallow clone read-only reference repo into `reference/upstream` (commit `c32dbd5c57654202c368ac793b4eb5c7610e794a`) |
| **Done (Verified locally)** | Inventory tools: Git 2.53, MySQL Server 8.0.46 (running), Workbench 8.0, Excel, Power BI Desktop 2.161.851.0, Python 3.7 |
| **Done (Verified locally)** | Inspect README, 3 SQL scripts, `Mock-up Dashboard.pdf`, 5 stakeholder PPTX decks, data catalog, P&L structure, metrics list, benchmark doc, Excel files |
| **Done (Verified locally)** | Identify missing GDB056 financial tables, SQL bugs, formula bugs, and `targets.xlsx` currency/spelling issues |
| **Done (Prepared)** | `.gitignore`, `docs/data-gaps.md`, `docs/charter-and-stakeholders.md`, `docs/kanban.md` |
| **In Progress** | Complete read-only profiling of `gdb041.sql.gz` and save `docs/profile-results.json` |
| **To Do (This session)** | Write numbered MySQL 8.x scripts (`sql/`), Power Query M files (`powerbi/m/`), DAX library (`powerbi/dax/`), Excel validation guide & builder script, visual build guide, theme JSON, ERD & data dictionary, test matrix, interview walkthrough, README, `STATUS.md` |
| **To Do (Manual — Thanniru)** | Install MySQL Connector/NET on Windows host for Power BI Desktop & Gateway |
| **To Do (Manual — Thanniru)** | Import `gdb041.sql.gz` into a fresh local `gdb041` schema & run `sql/` scripts in MySQL Workbench |
| **To Do (Manual — Thanniru)** | Create `bi360_reader@localhost` with `SELECT`-only privileges on `bi360` (and `gdb041` if needed) |
| **To Do (Manual — Thanniru)** | Save blank Power BI project as `powerbi/BusinessInsights360.pbip` (or build visuals using `docs/visual-build.md`) |
| **To Do (Manual — Thanniru)** | Refresh Power BI Desktop, verify totals vs. SQL & Excel, save local PBIX, take sanitized portfolio screenshots |
| **Blocked (External Input)** | Authorized `gdb056` dump/extracts needed in `private-inputs/` to unlock Gross Sales, Deductions, Net Sales, COGS, GM, NP |
| **Optional (Manual)** | Private GitHub repo push (after reviewing `git status`), Power BI Service + Standard Gateway setup (requires eligible work/school account) |
