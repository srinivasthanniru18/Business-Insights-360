# Dashboard Pages Documentation

**Author:** Thanniru Srinivas  
**Report Format:** Native Power BI Enhanced Report Format (PBIR, `1440 × 810` 16:9 widescreen, custom light-blue theme `atliq-bi360-light.json`).

All 6 main pages include a consistent left navigation rail (`Home`, `Finance`, `Sales`, `Marketing`, `Supply Chain`, `Executive`, plus `Reset Filters` bookmark button), active-page highlighting (`#1D4ED8`), and a live metadata footer strip displaying last refresh time (IST), actual cutoff date (`Dec 2021`), currency (`USD $M`), and volume unit (`Units`).

| # | Page | Data Status | Primary Visuals & Interactive Features |
|---:|---|---|---|
| 1 | **Home** | Live + Overview | Base Mode notice banner, 5 page-navigation cards, 4 headline KPI cards (`Actual Sold Units`, `Est. Volume`, `Forecast Accuracy %`, `AtliQ Market Share %`), Data Sources & Availability card, Key Definitions & Credits card. |
| 2 | **Finance View** | Qty & FY22 Targets Live *(Actual P&L Pending GDB056)* | Top KPI cards (`Est. Volume`, `Target NS`, `Target GM %`, `Target NP %`), FY2022 Market Targets table (with `₹` vs USD source note), Pending GDB056 callout, Monthly Volume Trend line chart (`Selected FY Est vs PY`), Markets bar chart. |
| 3 | **Sales View** | Volume & FA Live *(GM % Matrix Pending GDB056)* | Stakeholder Tolerance Slicer (`TolerancePP`, `0–20 pp` — ready for GDB056), Customer Performance table (`Units`, `Contribution %`, `Equal-Coverage YoY %`), Market Matrix scatter (`Sold Units vs FA %`), Product Performance table, Pending Unit Economics card listing missing GDB056 tables. |
| 4 | **Marketing View** | Hierarchy & OpEx Rates Live *(NP % Toggle Pending GDB056)* | Stakeholder Profitability Toggle (`GM %` vs `NP %`), 4-level Product Hierarchy drill-down matrix (`Division → Segment → Category → Product`), Category Matrix scatter, live Operating Expense Rates table (`% of Net Sales`), Market Ranking bar chart. |
| 5 | **Supply Chain View** | **100% Live from MySQL `bi360`** | KPI cards (`Forecast Accuracy %`, `Signed Net Error`, `Absolute Error`, `Est. Qty`), Monthly FA % vs PY & Net Error % combo chart (future months unscored), Actual Sold vs Future Forecast native stacked column chart (`columnChart`), 10-column Customer & Product Forecast Accuracy tables (`Actual`, `Forecast`, `Net Error`, `Net Error %`, `Abs Error`, `FA %`, `FA % PY`, `Bias Risk Icon`). |
| 6 | **Executive View** | Volume, Targets, FA & Market Share Live *(Actual $ Pending GDB056)* | 4 strategic KPI cards, Key Insights by Sub Zone table (showing **`NA`** fixed from `'nan'`), Division & Channel donut charts, Annual Trend combo (`Est. Volume` + `AtliQ MS %`), PC Market Share Trend ribbon chart (AtliQ & competitors), Top Customers & Top Products tables. |
| — | **Customer Trend Tooltip** *(hidden)* | Live | `380 × 230` report-page tooltip showing Customer Monthly Volume vs Prior Year (`Actual Sold Qty` vs `PY`). |
