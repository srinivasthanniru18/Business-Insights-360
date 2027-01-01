# Project Charter, Stakeholder Mapping & Feedback Checklist

**Project:** Business Insights 360 — AtliQ Hardware (Independent Portfolio Rebuild)  
**Author:** Thanniru Srinivas  
**Credits:** Case design by **Codebasics**; reference repository by **Abhilash17br/Project-Business-Insights-360**.

## 1. Project Charter

- **Objective:** Build an independent, reproducible SQL + Excel + Power BI analytics solution covering Finance, Sales, Marketing, Supply Chain, and Executive views for AtliQ Hardware's global hardware business.
- **Problem Statement:** AtliQ Hardware previously relied on scattered Excel files. Leadership needs a single, validated reporting layer on MySQL 8.x, Power Query, DAX, and Power BI Desktop with clear data-quality checks and stakeholder-requested interactivity.
- **Scope (In):**
  - Read-only profiling of `gdb041.sql.gz` and the 3 Excel workbooks (`targets.xlsx`, `operating-expenses-table.xlsx`, `marketshare-v2022.xlsx`).
  - Clean, rerunnable MySQL 8.x `bi360` reporting schema (non-destructive to raw `gdb041`).
  - Parameterized Power Query M scripts, snowflake data model, complete DAX measure library.
  - Honest Base Mode (real quantities, forecast accuracy, targets, OpEx rates, market share) + isolated optional Finance Mode ready for authorized `gdb056` inputs.
  - Excel cross-validation design, test matrix, documentation, and interview walkthrough.
- **Scope (Out):**
  - Fabricated/hard-coded financial figures or fake zeroes for missing `gdb056` tables.
  - Real-client deployment claims, savings claims, or public "Publish to web" links.
  - Replacing Power BI with a web app, Python dashboard, or static images.
- **Key Risks & Mitigations:**
  - *Missing GDB056 tables:* Mitigated by Base Mode with explicit "Data Unavailable" states and separate pending finance artifacts.
  - *Currency mismatch indicator (`₹` in `targets.xlsx`):* Flagged in `docs/data-gaps.md` and `docs/qa-log.md` for confirmation before claiming USD alignment.
  - *Partial FY2022 actuals (ends Dec 2021):* Mitigated by explicit cutoff date, separate elapsed-month forecast accuracy scoring, and `Actual + Future Forecast` estimate labeling.

## 2. Stakeholder Mapping & Feedback Checklist

Source: Five PowerPoint decks inside `reference/upstream/Stakeholders_Implementation/`.

| # | Stakeholder | Feedback / Request | Implementation Plan | Base Mode Status | Full-Finance Status |
|---|---|---|---|---|---|
| 1 | **Bruce Haryali** | Dynamic tolerance slicer to filter/highlight Market / Customer by deviation from Target GM % in Sales Performance Matrix | Disconnected tolerance parameter table (`0.0%`–`20.0%`, step `0.5%` / pp) + `[GM % vs Target (pp)]` + `[Tolerance Filter Flag]`. Clearly state behavior inside vs. outside tolerance. | DAX + spec ready; **visual unavailable** until actual GM % exists | Ready once GDB056 loaded |
| 2 | **Natasha Rao** | Toggle button to switch between GM % and NP % in Marketing View | Field parameter or disconnected selector table (`"GM %"`, `"NP %"`) + `[Selected Profitability %]` + dynamic title/axis label. | DAX + spec ready; **visual shows pending state** until actual GM % / NP % exist | Ready once GDB056 loaded |
| 3 | **Nick Puri** | Build Executive View (4 KPI cards, Sub-Zone table, Division & Channel donuts, Yearly Trend combo, Market Share ribbon, Top 5 Customers & Products, decline icons + color, links on every page) | Full Executive layout built with icons + color for declines, glossary footer (`BM`, `LY`, `EI`, `OOS`), and Executive nav button on all 6 pages. | Units + FA% + Market Share live; financial cards/columns marked Pending GDB056 | Ready once GDB056 loaded |
| 4 | **Thor Hathodawla & Nick Puri** | Add `targets.xlsx`; dynamic switch between Targets and LY; display appropriate message when target returns blank; P&L visuals compare Target or LY dynamically | Disconnected Benchmark Selector (`"LY"`, `"Target"`) + `[BM Value]` / `[BM Message]` with explicit `"Target unavailable for selected period/filter"` message. Suppress unsupported target lines (e.g., Gross Sales, customer-level allocation). | Target-only FY2022 cards & LY/Target switch for units ready; P&L comparison marked Pending GDB056 | Ready once GDB056 loaded |
| 5 | **Tchalla Tiwari & Nick Puri** | Quick fixes: show last refresh date, currency type (USD), values in Millions, fix SC View labels, fix 2022 Est chart in SC View (check Forecast Qty formula), show GM % instead of GM in Sales & Marketing matrix | `Last Refresh` query table, explicit subtitle/footer (`USD ($M) | Units | Actuals thru Dec 2021`), fixed `FY2022 Est Qty = Sep–Dec Actual + Jan–Aug Forecast`, fixed SC axis/card labels, matrix Y-axis uses GM % (not GM $). | Implemented in M, DAX, SQL & visual spec | Complete |
