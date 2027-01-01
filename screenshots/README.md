# Dashboard Screenshots Checklist

Capture these **sanitized** PNG screenshots directly from **Power BI Desktop** (recommended width `1440 px` at `16:9`, View → Actual size or Fit to page, with left nav rail & footer visible) and save them in this folder using the exact filenames below so `README.md` embeds them automatically.

| Filename | Page / View | Suggested Filter State | What to Highlight |
|---|---|---|---|
| `01_home.png` | **Home** | Default (all cleared) | Base Mode banner, 5 nav cards, 4 headline KPIs, sources & definitions |
| `02_finance_view.png` | **Finance View** | `FY2022` | Est Volume & FY22 Target KPIs, Market Targets table, Monthly Trend, Markets bar |
| `03_sales_view.png` | **Sales View** | `FY2021` or `FY2022` | Tolerance slicer (`Pending GDB056`), Customer & Product volume tables, Market Matrix scatter |
| `04_marketing_view.png` | **Marketing View** | `FY2021` or `FY2022` | `GM % / NP %` toggle, Product Hierarchy drill-down matrix, live OpEx rates table |
| `05_supply_chain_view.png` | **Supply Chain View** | `FY2022` | Headline KPIs (`37.2%` FA, `-3M` Net Err, `23M` Abs Err, `90M` Est Qty), combo chart, native column chart, 10-column Customer & Product FA tables |
| `06_executive_view.png` | **Executive View** | `FY2022` | Strategic KPIs, Sub-Zone table showing **`NA`** (fixed from `'nan'`), Division & Channel donuts, Annual Trend, Market Share ribbon, Top Customers & Products |
| `07_data_model_view.png` | **Model View** *(optional)* | Full canvas | Clean snowflake schema with 16 single-direction `1:*` relationships |

## Sanitization Checklist Before Saving/Committing
- Hide or crop out Windows taskbar notifications, personal emails, usernames, account avatars, and file paths.
- Never capture MySQL passwords, Workbench login dialogs, or Power BI Service URLs/tenant IDs.
- Keep `Base Mode` / `Pending GDB056` banners visible so reviewers see transparent, honest portfolio reporting.
