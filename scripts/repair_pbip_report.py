"""
Surgical PBIR Repair & UI/UX Polish Script for BusinessInsights360.pbip
Author:  Thanniru Srinivas (independent rebuild)

Preserves 100% of:
  - BusinessInsights360.SemanticModel/ (cache.abf, .tmdl, MySQL connection, DAX, relationships)
  - Existing page IDs (pages.json) and bookmark ID (bookmarks.json)
  - Custom theme registration (atliq-bi360-light.json)

Fixes:
  1. Replaces invalid `stackedColumnChart` with native `columnChart` (audits ALL visualTypes).
  2. Sets `"active": true` on EVERY projection in ALL tables/charts/matrices (fixes the 32
     measures Desktop set to `active: false`!). Adds ALL 8 requested measures to both
     Customer & Product Forecast Accuracy tables on Supply Chain View.
  3. Fixes ALL `actionButton` objects by adding base `show: true` outside `selector.id="default"`,
     hiding blank `icon`, setting rounded rectangle shape, centered readable text, and active highlight.
  4. Upgrades canvas to crisp 16:9 `1440 x 810` with full-height (`62px`) unclipped dropdown slicers,
     zero overlapping containers, readable KPI cards, consistent styling, and polished tables/charts.
"""

import json
import os
import re
import shutil
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PBI_ROOT = os.path.join(ROOT, "powerbi")
SM_DIR = os.path.join(PBI_ROOT, "BusinessInsights360.SemanticModel")
RP_DEF = os.path.join(PBI_ROOT, "BusinessInsights360.Report", "definition")
PAGES_DIR = os.path.join(RP_DEF, "pages")
BM_DIR = os.path.join(RP_DEF, "bookmarks")

NS = uuid.UUID("7b3c9d12-4e5a-4f8b-9c2d-1a2b3c4d5e6f")
VC_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.16.0/schema.json"
PAGE_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.2.0/schema.json"
PAGES_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json"

ALLOWED_NATIVE_VISUALS = {
    "actionButton", "card", "clusteredBarChart", "clusteredColumnChart",
    "columnChart", "donutChart", "lineChart", "lineClusteredColumnComboChart",
    "lineStackedColumnComboChart", "pivotTable", "ribbonChart", "scatterChart",
    "slicer", "tableEx", "textbox",
}


def det_id(key, length=20):
    return uuid.uuid5(NS, key).hex[:length]


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def lit_str(val):
    return {"expr": {"Literal": {"Value": "'" + val.replace("'", "''") + "'"}}}


def lit_num(val):
    return {"expr": {"Literal": {"Value": f"{val}D"}}}


def lit_int(val):
    return {"expr": {"Literal": {"Value": f"{val}L"}}}


def lit_bool(val):
    return {"expr": {"Literal": {"Value": "true" if val else "false"}}}


def lit_color(hex_color):
    return {"solid": {"color": {"expr": {"Literal": {"Value": f"'{hex_color}'"}}}}}


def proj_col(table, prop):
    return {
        "field": {
            "Column": {
                "Expression": {"SourceRef": {"Entity": table}},
                "Property": prop,
            }
        },
        "queryRef": f"{table}.{prop}",
        "active": True,
    }


def proj_msr(prop, table="_Measures"):
    return {
        "field": {
            "Measure": {
                "Expression": {"SourceRef": {"Entity": table}},
                "Property": prop,
            }
        },
        "queryRef": f"{table}.{prop}",
        "active": True,
    }


def make_vc_objects(title=None, bg="#FFFFFF", border="#E2E8F0", radius=6,
                    show_title=None, title_color="#0F172A", title_size=9.5,
                    shadow=False, pad_tb=4, pad_lr=6):
    objs = {}
    if title is not None or show_title is not None:
        st = True if show_title is None else show_title
        tp = {"show": lit_bool(st)}
        if title is not None:
            tp["text"] = lit_str(title)
            tp["fontColor"] = lit_color(title_color)
            tp["fontSize"] = lit_num(title_size)
            tp["fontFamily"] = lit_str("Segoe UI Semibold")
            tp["alignment"] = lit_str("left")
        objs["title"] = [{"properties": tp}]
    if bg is not None:
        objs["background"] = [{"properties": {
            "show": lit_bool(True),
            "color": lit_color(bg),
            "transparency": lit_num(0),
        }}]
    else:
        objs["background"] = [{"properties": {"show": lit_bool(False)}}]
    if border is not None:
        objs["border"] = [{"properties": {
            "show": lit_bool(True),
            "color": lit_color(border),
            "radius": lit_num(radius),
            "width": lit_num(1),
        }}]
    else:
        objs["border"] = [{"properties": {"show": lit_bool(False)}}]
    objs["dropShadow"] = [{"properties": {"show": lit_bool(shadow)}}]
    objs["spacing"] = [{"properties": {
        "verticalSpacing": lit_num(2),
    }}]
    if pad_tb is not None or pad_lr is not None:
        objs["padding"] = [{"properties": {
            "top": lit_num(pad_tb if pad_tb is not None else 0),
            "bottom": lit_num(pad_tb if pad_tb is not None else 0),
            "left": lit_num(pad_lr if pad_lr is not None else 0),
            "right": lit_num(pad_lr if pad_lr is not None else 0),
        }}]
    return objs


def make_visual(vid_key, x, y, w, h, z, visual_type, query_state=None, objects=None,
                vc_objects=None, drill_filter=True):
    assert visual_type in ALLOWED_NATIVE_VISUALS, f"Disallowed visualType: {visual_type}"
    vis = {"visualType": visual_type}
    if query_state:
        vis["query"] = {"queryState": query_state}
    if objects:
        vis["objects"] = objects
    if vc_objects:
        vis["visualContainerObjects"] = vc_objects
    vis["drillFilterOtherVisuals"] = drill_filter
    return {
        "$schema": VC_SCHEMA,
        "name": det_id(vid_key),
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
        "visual": vis,
    }


def make_textbox(vid_key, x, y, w, h, z, lines_spec, bg=None, border=None,
                 radius=6, pad_tb=6, pad_lr=10, valign="top"):
    """
    lines_spec: list of dicts {text, size, color, bold, align}
    """
    paragraphs = []
    for ln in lines_spec:
        paragraphs.append({
            "textRuns": [{
                "value": ln["text"],
                "textStyle": {
                    "fontFamily": ln.get("font", "Segoe UI"),
                    "fontSize": f"{ln.get('size', 9.5)}pt",
                    "color": ln.get("color", "#1E293B"),
                    "fontWeight": "bold" if ln.get("bold", False) else "normal",
                },
            }],
            "horizontalTextAlignment": ln.get("align", "left"),
        })
    objs = {"general": [{"properties": {"paragraphs": paragraphs}}]}
    return make_visual(
        vid_key, x, y, w, h, z, "textbox", objects=objs,
        vc_objects=make_vc_objects(bg=bg, border=border, radius=radius,
                                   show_title=False, pad_tb=pad_tb, pad_lr=pad_lr),
    )


def make_nav_button(vid_key, x, y, w, h, z, label, target_page_id=None, is_active=False,
                    bookmark_id=None, fill_override=None, text_color_override=None,
                    border_override=None, font_size=9.5, h_align="center", v_align="middle"):
    fill_c = fill_override if fill_override else ("#1D4ED8" if is_active else "#FFFFFF")
    txt_c = text_color_override if text_color_override else ("#FFFFFF" if is_active else "#1E293B")
    bdr_c = border_override if border_override else ("#1E40AF" if is_active else "#CBD5E1")
    hover_fill = "#1E40AF" if is_active else "#EFF6FF"
    hover_txt = "#FFFFFF" if is_active else "#1D4ED8"

    objs = {
        "icon": [
            {"properties": {"show": lit_bool(False)}},
        ],
        "shape": [
            {"properties": {
                "tileShape": lit_str("rectangleRoundedByPixel"),
                "rectangleRoundedCurve": lit_int(6),
            }},
        ],
        "text": [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "text": lit_str(label),
                    "fontColor": lit_color(txt_c),
                    "fontSize": lit_num(font_size),
                    "fontFamily": lit_str("Segoe UI Semibold"),
                    "bold": lit_bool(is_active),
                    "horizontalAlignment": lit_str(h_align),
                    "verticalAlignment": lit_str(v_align),
                    "leftMargin": lit_num(6),
                    "rightMargin": lit_num(6),
                    "topMargin": lit_num(2),
                    "bottomMargin": lit_num(2),
                },
                "selector": {"id": "default"},
            },
            {
                "properties": {
                    "text": lit_str(label),
                    "fontColor": lit_color(hover_txt),
                    "fontSize": lit_num(font_size),
                    "fontFamily": lit_str("Segoe UI Semibold"),
                },
                "selector": {"id": "hover"},
            },
        ],
        "fill": [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "fillColor": lit_color(fill_c),
                    "transparency": lit_num(0),
                },
                "selector": {"id": "default"},
            },
            {
                "properties": {
                    "fillColor": lit_color(hover_fill),
                    "transparency": lit_num(0),
                },
                "selector": {"id": "hover"},
            },
        ],
        "outline": [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "lineColor": lit_color(bdr_c),
                    "weight": lit_num(1),
                    "transparency": lit_num(0),
                },
                "selector": {"id": "default"},
            },
            {
                "properties": {
                    "lineColor": lit_color("#1D4ED8"),
                    "weight": lit_num(1.5),
                    "transparency": lit_num(0),
                },
                "selector": {"id": "hover"},
            },
        ],
    }

    vc_objs = make_vc_objects(bg=None, border=None, show_title=False, pad_tb=0, pad_lr=0)
    if target_page_id:
        vc_objs["visualLink"] = [{
            "properties": {
                "show": lit_bool(True),
                "type": lit_str("PageNavigation"),
                "navigationSection": lit_str(target_page_id),
            }
        }]
    elif bookmark_id:
        vc_objs["visualLink"] = [{
            "properties": {
                "show": lit_bool(True),
                "type": lit_str("Bookmark"),
                "bookmark": lit_str(bookmark_id),
            }
        }]
    return make_visual(vid_key, x, y, w, h, z, "actionButton", objects=objs, vc_objects=vc_objs)


def make_kpi_card(vid_key, x, y, w, h, z, title, measure_name, accent="#0F172A", val_size=20):
    objs = {
        "labels": [{
            "properties": {
                "fontSize": lit_num(val_size),
                "color": lit_color(accent),
                "fontFamily": lit_str("Segoe UI Semibold"),
            }
        }],
        "categoryLabels": [{"properties": {"show": lit_bool(False)}}],
    }
    return make_visual(
        vid_key, x, y, w, h, z, "card",
        query_state={"Values": {"projections": [proj_msr(measure_name)]}},
        objects=objs,
        vc_objects=make_vc_objects(
            title=title, title_size=8.5, title_color="#475569",
            bg="#FFFFFF", border="#CBD5E1", radius=6, pad_tb=6, pad_lr=10,
        ),
    )


def make_text_card(vid_key, x, y, w, h, z, measure_name, bg="#FFFFFF", border="#E2E8F0",
                   text_color="#334155", font_size=8.5, bold=False, pad_tb=3, pad_lr=8):
    objs = {
        "labels": [{
            "properties": {
                "fontSize": lit_num(font_size),
                "color": lit_color(text_color),
                "fontFamily": lit_str("Segoe UI Semibold" if bold else "Segoe UI"),
                "labelDisplayUnits": lit_num(0),
            }
        }],
        "categoryLabels": [{"properties": {"show": lit_bool(False)}}],
        "general": [{"properties": {"responsive": lit_bool(True)}}],
    }
    return make_visual(
        vid_key, x, y, w, h, z, "card",
        query_state={"Values": {"projections": [proj_msr(measure_name)]}},
        objects=objs,
        vc_objects=make_vc_objects(
            bg=bg, border=border, radius=5, show_title=False, pad_tb=pad_tb, pad_lr=pad_lr,
        ),
    )


def make_slicer(vid_key, x, y, w, h, z, title, table, prop, mode="Dropdown"):
    objs = {
        "data": [{"properties": {"mode": lit_str(mode)}}],
        "header": [{
            "properties": {
                "show": lit_bool(True),
                "text": lit_str(title),
                "fontSize": lit_num(8),
                "fontFamily": lit_str("Segoe UI Semibold"),
                "fontColor": lit_color("#475569"),
            }
        }],
        "items": [{
            "properties": {
                "fontSize": lit_num(8.5),
                "fontFamily": lit_str("Segoe UI"),
                "fontColor": lit_color("#0F172A"),
            }
        }],
    }
    return make_visual(
        vid_key, x, y, w, h, z, "slicer",
        query_state={"Values": {"projections": [proj_col(table, prop)]}},
        objects=objs,
        vc_objects=make_vc_objects(
            bg="#FFFFFF", border="#CBD5E1", radius=5, show_title=False, pad_tb=3, pad_lr=6,
        ),
    )


def table_style_objects(font_size=8.0):
    return {
        "grid": [{
            "properties": {
                "gridVertical": lit_bool(False),
                "gridHorizontal": lit_bool(True),
                "gridHorizontalColor": lit_color("#E2E8F0"),
                "rowPadding": lit_num(2),
                "textSize": lit_num(font_size),
            }
        }],
        "columnHeaders": [{
            "properties": {
                "fontFamily": lit_str("Segoe UI Semibold"),
                "fontSize": lit_num(font_size),
                "fontColor": lit_color("#0F172A"),
                "backColor": lit_color("#F1F5F9"),
                "wordWrap": lit_bool(True),
                "autoSizeColumnWidth": lit_bool(True),
            }
        }],
        "values": [{
            "properties": {
                "fontFamily": lit_str("Segoe UI"),
                "fontSize": lit_num(font_size),
                "fontColorPrimary": lit_color("#1E293B"),
                "backColorPrimary": lit_color("#FFFFFF"),
                "fontColorSecondary": lit_color("#1E293B"),
                "backColorSecondary": lit_color("#F8FAFC"),
                "wordWrap": lit_bool(False),
            }
        }],
        "total": [{
            "properties": {
                "fontFamily": lit_str("Segoe UI Semibold"),
                "fontSize": lit_num(font_size),
                "fontColor": lit_color("#0F172A"),
                "backColor": lit_color("#EFF6FF"),
            }
        }],
    }


def chart_common_objects(show_legend=True, legend_pos="Top"):
    objs = {
        "legend": [{
            "properties": {
                "show": lit_bool(show_legend),
                "position": lit_str(legend_pos),
                "fontSize": lit_num(8),
                "fontFamily": lit_str("Segoe UI"),
                "labelColor": lit_color("#334155"),
            }
        }],
        "categoryAxis": [{
            "properties": {
                "show": lit_bool(True),
                "showAxisTitle": lit_bool(False),
                "fontSize": lit_num(8),
                "labelColor": lit_color("#475569"),
            }
        }],
        "valueAxis": [{
            "properties": {
                "show": lit_bool(True),
                "showAxisTitle": lit_bool(False),
                "fontSize": lit_num(8),
                "labelColor": lit_color("#475569"),
            }
        }],
    }
    return objs


def run_repair():
    # Read existing page IDs & bookmark ID directly from live project
    with open(os.path.join(PAGES_DIR, "pages.json"), "r", encoding="utf-8") as f:
        pages_meta = json.load(f)
    existing_ids = {}
    for pid in pages_meta["pageOrder"]:
        with open(os.path.join(PAGES_DIR, pid, "page.json"), "r", encoding="utf-8") as f:
            pj = json.load(f)
        existing_ids[pj["displayName"]] = pid

    with open(os.path.join(BM_DIR, "bookmarks.json"), "r", encoding="utf-8") as f:
        bm_id = json.load(f)["items"][0]["name"]

    page_defs = [
        ("home", existing_ids["Home"], "Home", 1440, 810, False),
        ("finance", existing_ids["Finance View"], "Finance View", 1440, 810, False),
        ("sales", existing_ids["Sales View"], "Sales View", 1440, 810, False),
        ("marketing", existing_ids["Marketing View"], "Marketing View", 1440, 810, False),
        ("supply_chain", existing_ids["Supply Chain View"], "Supply Chain View", 1440, 810, False),
        ("executive", existing_ids["Executive View"], "Executive View", 1440, 810, False),
        ("tt_customer", existing_ids["Customer Trend Tooltip"], "Customer Trend Tooltip", 380, 230, True),
    ]
    pid_map = {k: pid for k, pid, *_ in page_defs}

    # Rebuild each page cleanly with zero overlaps, full 62px dropdowns, fixed nav buttons,
    # active=True on ALL projections, native columnChart, and polished typography!
    for pkey, pid, pname, pw, ph, is_tt in page_defs:
        visuals = []

        def add_chrome(page_title, subtitle_note=None):
            # Subtle left sidebar backing (light navy-tinted strip)
            visuals.append(make_textbox(
                f"{pkey}:brand", 8, 8, 118, 52, 100,
                [
                    {"text": "ATLIQ", "size": 12, "color": "#1D4ED8", "bold": True, "align": "center"},
                    {"text": "BI 360", "size": 9, "color": "#475569", "bold": True, "align": "center"},
                ],
                bg="#FFFFFF", border="#CBD5E1", radius=6, pad_tb=6, pad_lr=4,
            ))
            nav_items = [
                ("home", "Home"),
                ("finance", "Finance"),
                ("sales", "Sales"),
                ("marketing", "Marketing"),
                ("supply_chain", "Supply Chain"),
                ("executive", "Executive"),
            ]
            y_pos = 72
            for idx, (nk, nlabel) in enumerate(nav_items):
                visuals.append(make_nav_button(
                    f"{pkey}:nav_{nk}", 8, y_pos, 118, 40, 110 + idx, nlabel,
                    target_page_id=pid_map[nk], is_active=(nk == pkey), font_size=9.5,
                ))
                y_pos += 48
            # Reset button anchored near bottom of rail
            visuals.append(make_nav_button(
                f"{pkey}:reset", 8, 728, 118, 36, 130, "Reset Filters",
                bookmark_id=bm_id, fill_override="#F1F5F9",
                text_color_override="#334155", border_override="#CBD5E1", font_size=9,
            ))
            # Page title block
            title_lines = [{"text": page_title, "size": 13.5, "color": "#0F172A", "bold": True}]
            if subtitle_note:
                title_lines.append({"text": subtitle_note, "size": 8.0, "color": "#64748B", "bold": False})
            title_w = 1294 if pkey == "home" else 420
            visuals.append(make_textbox(
                f"{pkey}:title", 138, 8, title_w, 62 if pkey != "home" else 52, 140,
                title_lines, bg=None, border=None, pad_tb=4, pad_lr=2,
            ))
            # Full-height (62px!) unclipped top filter dropdowns on all 5 analytical pages
            if pkey != "home":
                sx = 568
                slicers = [
                    ("sl_fy", "Fiscal Year", "dim_date", "fiscal_year_label", 132),
                    ("sl_qtr", "Quarter", "dim_date", "fiscal_quarter", 112),
                    ("sl_reg", "Region", "dim_market", "region", 136),
                    ("sl_mkt", "Market", "dim_market", "market", 150),
                    ("sl_cust", "Customer", "dim_customer", "customer", 168),
                    ("sl_div", "Division", "dim_product", "division", 136),
                ]
                for idx, (sk, stitle, stbl, scol, sw) in enumerate(slicers):
                    visuals.append(make_slicer(
                        f"{pkey}:{sk}", sx, 8, sw, 62, 150 + idx, stitle, stbl, scol, mode="Dropdown"
                    ))
                    sx += sw + 6
            # Live footer strip
            visuals.append(make_text_card(
                f"{pkey}:footer", 138, 772, 1294, 30, 200,
                "Report Scope Subtitle", bg="#FFFFFF", border="#CBD5E1",
                text_color="#475569", font_size=8.0, pad_tb=2, pad_lr=10,
            ))

        # ---------------- PAGE 1: HOME ----------------
        if pkey == "home":
            add_chrome(
                "Business Insights 360 — AtliQ Hardware",
                "Independent Portfolio Rebuild by Thanniru Srinivas  |  Case: Codebasics  |  Reference: Abhilash17br",
            )
            # Base Mode Notice Bar
            visuals.append(make_textbox(
                "home:banner", 138, 68, 1294, 40, 300,
                [{
                    "text": "BASE MODE ACTIVE  •  Quantities, Forecast Accuracy, FY2022 Targets, OpEx Rates & Market Share are LIVE from MySQL + Excel. Actual $, Gross Margin & Net Profit are PENDING authorized GDB056 tables (no fabricated financials).",
                    "size": 8.8, "color": "#92400E", "bold": True, "align": "center",
                }],
                bg="#FEF3C7", border="#F59E0B", radius=6, pad_tb=8, pad_lr=12,
            ))
            # 5 Navigation Cards (clear visible text, rounded buttons!)
            cards_meta = [
                ("finance", "FINANCE VIEW\n\nUnits & FY2022 Targets\nLIVE from MySQL + Excel\n(Actual P&L Pending GDB056)", "#FFFFFF", "#CBD5E1"),
                ("sales", "SALES VIEW\n\nCustomer & Product Volume\nMarket Accuracy Matrix\n(GM % Pending GDB056)", "#FFFFFF", "#CBD5E1"),
                ("marketing", "MARKETING VIEW\n\nProduct Hierarchy Drill-Down\nOpEx Rates LIVE (% of NS)\n(NP % Pending GDB056)", "#FFFFFF", "#CBD5E1"),
                ("supply_chain", "SUPPLY CHAIN VIEW\n\n100% LIVE FROM MYSQL\nFA %, Net/Abs Error, Risk\n& FY2022 Estimated Qty", "#EFF6FF", "#2563EB"),
                ("executive", "EXECUTIVE VIEW\n\nStrategic KPIs, Sub-Zone\nDivision & Channel Donuts\n& Market Share Ribbon", "#FFFFFF", "#CBD5E1"),
            ]
            cx = 138
            cw = 249
            for idx, (ck, clabel, cbg, cbdr) in enumerate(cards_meta):
                visuals.append(make_nav_button(
                    f"home:card_{ck}", cx, 122, cw, 148, 310 + idx, clabel,
                    target_page_id=pid_map[ck], fill_override=cbg,
                    text_color_override="#0F172A", border_override=cbdr, font_size=9.5,
                ))
                cx += cw + 12

            # 4 Headline KPI Cards (All years / live)
            visuals.append(make_kpi_card("home:k_act", 138, 286, 314, 96, 330, "Actual Sold Units (All Loaded Scope)", "Actual Sold Qty", "#0F172A", 22))
            visuals.append(make_kpi_card("home:k_est", 464, 286, 314, 96, 331, "Est. Volume (Actual + Future Forecast)", "Est Qty (Act + Future Fcst)", "#1D4ED8", 22))
            visuals.append(make_kpi_card("home:k_fa", 790, 286, 314, 96, 332, "Forecast Accuracy % (Elapsed Months)", "Forecast Accuracy %", "#0F766E", 22))
            visuals.append(make_kpi_card("home:k_ms", 1116, 286, 316, 96, 333, "AtliQ Market Share % (Annual FY)", "AtliQ Market Share %", "#1E3A8A", 22))

            # Two balanced overview panels
            visuals.append(make_textbox(
                "home:scope", 138, 398, 640, 358, 340,
                [
                    {"text": "DATA SOURCES & VERIFIED AVAILABILITY", "size": 10, "color": "#1D4ED8", "bold": True},
                    {"text": " ", "size": 4},
                    {"text": "• MySQL bi360 (derived from gdb041 — read-only bi360_reader account):", "size": 9.2, "color": "#0F172A", "bold": True},
                    {"text": "   dim_date (Sep–Aug fiscal calendar), dim_market (Canada & USA fixed from 'nan' to 'NA'), dim_customer (209), dim_product (397), fact_act_est (1,920,810 aligned keys; actuals thru Dec 2021).", "size": 8.8, "color": "#334155"},
                    {"text": " ", "size": 4},
                    {"text": "• targets.xlsx (NsGmTarget — FY2022 only):", "size": 9.2, "color": "#0F172A", "bold": True},
                    {"text": "   321 market-month rows (Columbia missing Dec 2021, Apr 2022, Aug 2022). Source formats NS/NP with ₹ symbol — verify currency alignment before comparing to USD actuals.", "size": 8.8, "color": "#334155"},
                    {"text": " ", "size": 4},
                    {"text": "• operating-expenses-table.xlsx (Sheet1):", "size": 9.2, "color": "#0F172A", "bold": True},
                    {"text": "   113 market-year rates (empirically verified as % of Net Sales against FY2022 targets).", "size": 8.8, "color": "#334155"},
                    {"text": " ", "size": 4},
                    {"text": "• marketshare-v2022.xlsx (Sheet1):", "size": 9.2, "color": "#0F172A", "bold": True},
                    {"text": "   123 annual sub-zone × category rows (USD $M, FY2018–FY2022). NE / Personal Desktop / FY2019 AtliQ cell is blank in source and kept NULL.", "size": 8.8, "color": "#334155"},
                    {"text": " ", "size": 4},
                    {"text": "• PENDING (Blocked External Input — GDB056):", "size": 9.2, "color": "#B45309", "bold": True},
                    {"text": "   fact_gross_price, pre/post-invoice deductions, manufacturing cost & freight cost are absent from the public snapshot. No values are fabricated.", "size": 8.8, "color": "#78350F"},
                ],
                bg="#FFFFFF", border="#CBD5E1", radius=6, pad_tb=12, pad_lr=14,
            ))
            visuals.append(make_textbox(
                "home:glossary", 792, 398, 640, 358, 341,
                [
                    {"text": "KEY METRIC DEFINITIONS & GOVERNANCE", "size": 10, "color": "#1D4ED8", "bold": True},
                    {"text": " ", "size": 4},
                    {"text": "• Fiscal Year (Sep – Aug):", "size": 9.2, "color": "#0F172A", "bold": True},
                    {"text": "   FY = YEAR(DATE_ADD(date, INTERVAL 4 MONTH)). FY2022 runs 1 Sep 2021 – 31 Aug 2022.", "size": 8.8, "color": "#334155"},
                    {"text": " ", "size": 4},
                    {"text": "• Estimated Quantity (Act + Future Fcst):", "size": 9.2, "color": "#0F172A", "bold": True},
                    {"text": "   Combines elapsed actuals (Sep–Dec 2021) + future forecasts (Jan–Aug 2022). Never double-counts full-year forecast on top of actuals.", "size": 8.8, "color": "#334155"},
                    {"text": " ", "size": 4},
                    {"text": "• Forecast Accuracy % (Elapsed Months Only):", "size": 9.2, "color": "#0F172A", "bold": True},
                    {"text": "   MAX(0, 1 − SUM(|Forecast − Actual|) / SUM(Forecast)), computed at month × product × customer grain. Future forecast-only months are never scored as zero demand.", "size": 8.8, "color": "#334155"},
                    {"text": " ", "size": 4},
                    {"text": "• Inventory Bias Risk Flags:", "size": 9.2, "color": "#0F172A", "bold": True},
                    {"text": "   ▲ EI = Excess Inventory (Forecast > Actual)   |   ▼ OOS = Out of Stock (Forecast < Actual)   |   ● Balanced (Net Error = 0, does not imply 100% accuracy).", "size": 8.8, "color": "#334155"},
                    {"text": " ", "size": 4},
                    {"text": "• Credits:", "size": 9.2, "color": "#0F172A", "bold": True},
                    {"text": "   Independent portfolio rebuild by Thanniru Srinivas. Learning case by Codebasics; reference structure inspected from Abhilash17br/Project-Business-Insights-360.", "size": 8.8, "color": "#334155"},
                ],
                bg="#FFFFFF", border="#CBD5E1", radius=6, pad_tb=12, pad_lr=14,
            ))

        # ---------------- PAGE 2: FINANCE VIEW ----------------
        elif pkey == "finance":
            add_chrome("Finance View", "Units & FY2022 Market Targets  •  Actual P&L Pending GDB056")
            visuals.append(make_kpi_card("fin:k1", 138, 82, 314, 86, 300, "Est. Volume (Act + Future Fcst)", "Est Qty (Act + Future Fcst)", "#1D4ED8", 19))
            visuals.append(make_kpi_card("fin:k2", 464, 82, 314, 86, 301, "Target NS (FY22 Market Grain)", "Target NS (FY22 Market Grain)", "#0F172A", 18))
            visuals.append(make_kpi_card("fin:k3", 790, 82, 314, 86, 302, "Target GM % (FY22)", "Target GM %", "#0F766E", 19))
            visuals.append(make_kpi_card("fin:k4", 1116, 82, 316, 86, 303, "Target NP % (FY22)", "Target NP %", "#DC2626", 19))

            visuals.append(make_visual(
                "fin:tbl_tgt", 138, 180, 640, 520, 310, "tableEx",
                query_state={"Values": {"projections": [
                    proj_col("dim_market", "market"),
                    proj_msr("Target NS (FY22 Market Grain)"),
                    proj_msr("Target GM (FY22 Market Grain)"),
                    proj_msr("Target GM %"),
                    proj_msr("Target NP (FY22 Market Grain)"),
                    proj_msr("Target NP %"),
                ]}},
                objects=table_style_objects(8.0),
                vc_objects=make_vc_objects(title="FY2022 Market Targets (Verify ₹ vs USD Source Format)", border="#CBD5E1"),
            ))
            visuals.append(make_textbox(
                "fin:msg", 138, 710, 640, 50, 311,
                [
                    {"text": "PENDING GDB056 FINANCIAL INPUTS", "size": 8.5, "color": "#92400E", "bold": True},
                    {"text": "Gross Sales, Pre/Post Deductions, Net Sales, COGS, GM % & NP % require authorized GDB056 tables. See docs/data-gaps.md.", "size": 8.0, "color": "#78350F"},
                ],
                bg="#FEF3C7", border="#F59E0B", radius=6, pad_tb=6, pad_lr=10,
            ))
            visuals.append(make_visual(
                "fin:trend", 790, 180, 642, 282, 320, "lineChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_date", "month_name_short")]},
                    "Y": {"projections": [
                        proj_msr("Est Qty (Act + Future Fcst)"),
                        proj_msr("Est Qty PY"),
                    ]},
                },
                objects=chart_common_objects(True, "Top"),
                vc_objects=make_vc_objects(title="Monthly Volume Trend: Selected FY Est vs Prior Year (Units)", border="#CBD5E1"),
            ))
            visuals.append(make_visual(
                "fin:top_mkt", 790, 474, 642, 286, 321, "clusteredBarChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_market", "market")]},
                    "Y": {"projections": [proj_msr("Actual Sold Qty")]},
                },
                objects=chart_common_objects(False),
                vc_objects=make_vc_objects(title="Markets by Actual Sold Units (Gross/Net Sales Pending GDB056)", border="#CBD5E1"),
            ))

        # ---------------- PAGE 3: SALES VIEW ----------------
        elif pkey == "sales":
            add_chrome("Sales View", "Volume & Forecast Performance  •  GM % Matrix Pending GDB056")
            visuals.append(make_slicer("sls:tol", 138, 82, 252, 62, 300, "GM % Tolerance (pp — Pending GDB056)", "TolerancePP", "Value", mode="Between"))
            visuals.append(make_textbox(
                "sls:tol_note", 402, 82, 1030, 62, 301,
                [
                    {"text": "Tolerance Slicer Ready for Full-Finance Mode (Stakeholder Request — Bruce Haryali)", "size": 9.0, "color": "#1E3A8A", "bold": True},
                    {"text": "Once GDB056 actual GM % is loaded, this slicer filters entities whose GM % deviates from Target GM % by more than the selected tolerance (pp). Currently displaying verified volume & forecast metrics.", "size": 8.2, "color": "#334155"},
                ],
                bg="#EFF6FF", border="#93C5FD", radius=6, pad_tb=8, pad_lr=12,
            ))
            visuals.append(make_visual(
                "sls:cust", 138, 156, 640, 296, 310, "tableEx",
                query_state={"Values": {"projections": [
                    proj_col("dim_customer", "customer"),
                    proj_col("dim_market", "market"),
                    proj_msr("Actual Sold Qty"),
                    proj_msr("Qty Contribution %"),
                    proj_msr("Qty YoY % (Equal Coverage)"),
                ]}},
                objects=table_style_objects(8.0),
                vc_objects=make_vc_objects(title="Customer Performance (Actual Units, Contribution %, Equal-Coverage YoY %)", border="#CBD5E1"),
            ))
            visuals.append(make_visual(
                "sls:scatter", 790, 156, 642, 296, 311, "scatterChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_market", "market")]},
                    "X": {"projections": [proj_msr("Actual Sold Qty")]},
                    "Y": {"projections": [proj_msr("Forecast Accuracy %")]},
                    "Size": {"projections": [proj_msr("Elapsed Forecast Qty")]},
                },
                objects=chart_common_objects(False),
                vc_objects=make_vc_objects(title="Market Matrix: Sold Units vs Forecast Accuracy % (GM % Pending GDB056)", border="#CBD5E1"),
            ))
            visuals.append(make_visual(
                "sls:prod", 138, 464, 640, 296, 320, "tableEx",
                query_state={"Values": {"projections": [
                    proj_col("dim_product", "product"),
                    proj_col("dim_product", "variant"),
                    proj_msr("Actual Sold Qty"),
                    proj_msr("Qty YoY % (Equal Coverage)"),
                ]}},
                objects=table_style_objects(8.0),
                vc_objects=make_vc_objects(title="Product Performance (Actual Units & Equal-Coverage YoY %)", border="#CBD5E1"),
            ))
            visuals.append(make_textbox(
                "sls:ue_pending", 790, 464, 642, 296, 321,
                [
                    {"text": "UNIT ECONOMICS — PENDING AUTHORIZED GDB056", "size": 10.0, "color": "#1E293B", "bold": True},
                    {"text": " ", "size": 6},
                    {"text": "Gross-to-Net Waterfall (requires):", "size": 9.2, "color": "#0F172A", "bold": True},
                    {"text": "  • fact_gross_price (unit USD prices by product × fiscal year)", "size": 8.8, "color": "#334155"},
                    {"text": "  • fact_pre_invoice_deductions (customer × fiscal year %)", "size": 8.8, "color": "#334155"},
                    {"text": "  • fact_post_invoice_deductions (monthly discounts & other %)", "size": 8.8, "color": "#334155"},
                    {"text": " ", "size": 6},
                    {"text": "COGS-to-Margin Breakdown (requires):", "size": 9.2, "color": "#0F172A", "bold": True},
                    {"text": "  • fact_manufacturing_cost (unit cost by product × cost year)", "size": 8.8, "color": "#334155"},
                    {"text": "  • fact_freight_cost (freight_pct & other_cost_pct by market × FY)", "size": 8.8, "color": "#334155"},
                    {"text": " ", "size": 6},
                    {"text": "No fabricated dollar values or false zeroes are displayed.", "size": 8.8, "color": "#B45309", "bold": True},
                    {"text": "Place authorized files in private-inputs/gdb056/ to enable Full-Finance Mode.", "size": 8.5, "color": "#475569"},
                ],
                bg="#FFFFFF", border="#CBD5E1", radius=6, pad_tb=14, pad_lr=16,
            ))

        # ---------------- PAGE 4: MARKETING VIEW ----------------
        elif pkey == "marketing":
            add_chrome("Marketing View", "Product Hierarchy Drill-Down  •  Live OpEx Rate Reference")
            visuals.append(make_slicer("mkt:toggle", 138, 82, 232, 62, 300, "Profit Metric Toggle (Natasha Rao)", "ProfitMetricToggle", "Metric", mode="Basic"))
            visuals.append(make_textbox(
                "mkt:toggle_msg", 382, 82, 1050, 62, 301,
                [
                    {"text": "Profitability Toggle Ready: Switch Between GM % and NP %", "size": 9.0, "color": "#1E3A8A", "bold": True},
                    {"text": "Actual GM % and NP % require GDB056 cost/price tables. Below shows live Product Hierarchy volume drill-down, verified market OpEx rates (% of Net Sales), and market volume ranking.", "size": 8.2, "color": "#334155"},
                ],
                bg="#EFF6FF", border="#93C5FD", radius=6, pad_tb=8, pad_lr=12,
            ))
            visuals.append(make_visual(
                "mkt:matrix", 138, 156, 640, 296, 310, "pivotTable",
                query_state={
                    "Rows": {"projections": [
                        proj_col("dim_product", "division"),
                        proj_col("dim_product", "segment"),
                        proj_col("dim_product", "category"),
                        proj_col("dim_product", "product"),
                    ]},
                    "Values": {"projections": [
                        proj_msr("Actual Sold Qty"),
                        proj_msr("Qty Contribution %"),
                        proj_msr("Qty YoY % (Equal Coverage)"),
                    ]},
                },
                objects=table_style_objects(8.0),
                vc_objects=make_vc_objects(title="Product Hierarchy Drill-Down (Division → Segment → Category → Product)", border="#CBD5E1"),
            ))
            visuals.append(make_visual(
                "mkt:scatter", 790, 156, 642, 296, 311, "scatterChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_product", "category")]},
                    "X": {"projections": [proj_msr("Actual Sold Qty")]},
                    "Y": {"projections": [proj_msr("Forecast Accuracy %")]},
                },
                objects=chart_common_objects(False),
                vc_objects=make_vc_objects(title="Category Matrix: Actual Units vs FA % (GM % / NP % Pending GDB056)", border="#CBD5E1"),
            ))
            visuals.append(make_visual(
                "mkt:opex", 138, 464, 640, 296, 320, "tableEx",
                query_state={"Values": {"projections": [
                    proj_col("dim_market", "market"),
                    proj_col("dim_fiscal_year", "fiscal_year_label"),
                    proj_msr("Ads & Promo Rate %"),
                    proj_msr("Other OpEx Rate %"),
                ]}},
                objects=table_style_objects(8.0),
                vc_objects=make_vc_objects(title="Operating Expense Rates (% of Net Sales — Verified Against FY22 Targets)", border="#CBD5E1"),
            ))
            visuals.append(make_visual(
                "mkt:mkts", 790, 464, 642, 296, 321, "clusteredBarChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_market", "market")]},
                    "Y": {"projections": [proj_msr("Actual Sold Qty")]},
                },
                objects=chart_common_objects(False),
                vc_objects=make_vc_objects(title="Market Ranking by Actual Sold Units", border="#CBD5E1"),
            ))

        # ---------------- PAGE 5: SUPPLY CHAIN VIEW (100% LIVE!) ----------------
        elif pkey == "supply_chain":
            add_chrome("Supply Chain View", "100% LIVE from MySQL bi360  •  Elapsed-Month Scoring Only")
            visuals.append(make_kpi_card("sc:k1", 138, 82, 314, 86, 300, "Forecast Accuracy % (Elapsed Only)", "Forecast Accuracy %", "#0F766E", 22))
            visuals.append(make_kpi_card("sc:k2", 464, 82, 314, 86, 301, "Signed Net Error (Units)", "Net Error (Units)", "#DC2626", 22))
            visuals.append(make_kpi_card("sc:k3", 790, 82, 314, 86, 302, "Absolute Error (Units)", "Abs Error (Units)", "#D97706", 22))
            visuals.append(make_kpi_card("sc:k4", 1116, 82, 316, 86, 303, "Est. Qty (Actual + Future Fcst)", "Est Qty (Act + Future Fcst)", "#1D4ED8", 22))

            visuals.append(make_visual(
                "sc:combo", 138, 180, 770, 266, 310, "lineClusteredColumnComboChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_date", "month_name_short")]},
                    "Y": {"projections": [proj_msr("Net Error %")]},
                    "Y2": {"projections": [proj_msr("Forecast Accuracy %"), proj_msr("FA % PY")]},
                },
                objects=chart_common_objects(True, "Top"),
                vc_objects=make_vc_objects(title="Monthly Forecast Accuracy % vs PY & Net Error % (Future Months Unscored)", border="#CBD5E1"),
            ))
            # FIXED: native `columnChart` instead of invalid `stackedColumnChart`!
            visuals.append(make_visual(
                "sc:vol", 920, 180, 512, 266, 311, "columnChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_date", "month_name_short")]},
                    "Y": {"projections": [
                        proj_msr("Actual Sold Qty"),
                        proj_msr("Future Forecast Qty"),
                    ]},
                },
                objects=chart_common_objects(True, "Top"),
                vc_objects=make_vc_objects(title="Actual Sold vs Future Forecast (Fixed Est Qty)", border="#CBD5E1"),
            ))
            # FIXED: ALL 8 requested measures + active=True!
            visuals.append(make_visual(
                "sc:cust", 138, 458, 642, 302, 320, "tableEx",
                query_state={"Values": {"projections": [
                    proj_col("dim_customer", "customer"),
                    proj_col("dim_market", "market"),
                    proj_msr("Elapsed Actual Qty"),
                    proj_msr("Elapsed Forecast Qty"),
                    proj_msr("Net Error (Units)"),
                    proj_msr("Net Error %"),
                    proj_msr("Abs Error (Units)"),
                    proj_msr("Forecast Accuracy %"),
                    proj_msr("FA % PY"),
                    proj_msr("Bias Risk Icon"),
                ]}},
                objects=table_style_objects(7.5),
                vc_objects=make_vc_objects(title="Customer Forecast Accuracy & Inventory Risk (EI / OOS)", border="#CBD5E1"),
            ))
            # FIXED: ALL 8 requested measures + active=True!
            visuals.append(make_visual(
                "sc:prod", 790, 458, 642, 302, 321, "tableEx",
                query_state={"Values": {"projections": [
                    proj_col("dim_product", "product"),
                    proj_col("dim_product", "variant"),
                    proj_msr("Elapsed Actual Qty"),
                    proj_msr("Elapsed Forecast Qty"),
                    proj_msr("Net Error (Units)"),
                    proj_msr("Net Error %"),
                    proj_msr("Abs Error (Units)"),
                    proj_msr("Forecast Accuracy %"),
                    proj_msr("FA % PY"),
                    proj_msr("Bias Risk Icon"),
                ]}},
                objects=table_style_objects(7.5),
                vc_objects=make_vc_objects(title="Product Forecast Accuracy & Inventory Risk (EI / OOS)", border="#CBD5E1"),
            ))

        # ---------------- PAGE 6: EXECUTIVE VIEW ----------------
        elif pkey == "executive":
            add_chrome("Executive View", "Strategic Summary  •  Market Share, Sub-Zone & Volume Trends")
            visuals.append(make_kpi_card("ex:k1", 138, 82, 314, 86, 300, "Est. Volume (Actual + Future Fcst)", "Est Qty (Act + Future Fcst)", "#1D4ED8", 22))
            visuals.append(make_kpi_card("ex:k2", 464, 82, 314, 86, 301, "Target GM % (FY22)", "Target GM %", "#0F172A", 22))
            visuals.append(make_kpi_card("ex:k3", 790, 82, 314, 86, 302, "AtliQ Market Share % (Annual FY)", "AtliQ Market Share %", "#1E3A8A", 22))
            visuals.append(make_kpi_card("ex:k4", 1116, 82, 316, 86, 303, "Forecast Accuracy % (Elapsed)", "Forecast Accuracy %", "#0F766E", 22))

            visuals.append(make_visual(
                "ex:subzone", 138, 180, 642, 266, 310, "tableEx",
                query_state={"Values": {"projections": [
                    proj_col("dim_sub_zone", "sub_zone"),
                    proj_msr("Actual Sold Qty"),
                    proj_msr("Qty Contribution %"),
                    proj_msr("AtliQ Market Share %"),
                    proj_msr("Net Error %"),
                    proj_msr("Bias Risk Icon"),
                ]}},
                objects=table_style_objects(8.0),
                vc_objects=make_vc_objects(title="Key Insights by Sub Zone (NA Fixed from 'nan')", border="#CBD5E1"),
            ))
            visuals.append(make_visual(
                "ex:div_donut", 790, 180, 315, 198, 311, "donutChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_product", "division")]},
                    "Y": {"projections": [proj_msr("Actual Sold Qty")]},
                },
                objects={"legend": [{"properties": {"show": lit_bool(True), "position": lit_str("Right"), "fontSize": lit_num(8), "labelColor": lit_color("#334155")}}]},
                vc_objects=make_vc_objects(title="Volume Share by Division", border="#CBD5E1"),
            ))
            visuals.append(make_visual(
                "ex:ch_donut", 1117, 180, 315, 198, 312, "donutChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_customer", "channel")]},
                    "Y": {"projections": [proj_msr("Actual Sold Qty")]},
                },
                objects={"legend": [{"properties": {"show": lit_bool(True), "position": lit_str("Right"), "fontSize": lit_num(8), "labelColor": lit_color("#334155")}}]},
                vc_objects=make_vc_objects(title="Volume Share by Channel", border="#CBD5E1"),
            ))
            visuals.append(make_visual(
                "ex:yr_trend", 790, 390, 642, 178, 320, "lineClusteredColumnComboChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_date", "fiscal_year_label")]},
                    "Y": {"projections": [proj_msr("Est Qty (Act + Future Fcst)")]},
                    "Y2": {"projections": [proj_msr("AtliQ Market Share %")]},
                },
                objects=chart_common_objects(True, "Top"),
                vc_objects=make_vc_objects(title="Annual Trend: Est. Volume (Units) & AtliQ Market Share %", border="#CBD5E1"),
            ))
            visuals.append(make_visual(
                "ex:ms_ribbon", 138, 458, 642, 302, 330, "ribbonChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_fiscal_year", "fiscal_year_label")]},
                    "Series": {"projections": [proj_col("fact_market_share", "manufacturer")]},
                    "Y": {"projections": [proj_msr("Market Share %")]},
                },
                objects=chart_common_objects(True, "Top"),
                vc_objects=make_vc_objects(title="PC Market Share Trend — AtliQ & Competitors (Annual FY USD $M)", border="#CBD5E1"),
            ))
            visuals.append(make_visual(
                "ex:top_c", 790, 580, 315, 180, 331, "tableEx",
                query_state={"Values": {"projections": [
                    proj_col("dim_customer", "customer"),
                    proj_msr("Qty Contribution %"),
                    proj_msr("Forecast Accuracy %"),
                ]}},
                objects=table_style_objects(7.8),
                vc_objects=make_vc_objects(title="Top Customers (Volume & FA %)", border="#CBD5E1"),
            ))
            visuals.append(make_visual(
                "ex:top_p", 1117, 580, 315, 180, 332, "tableEx",
                query_state={"Values": {"projections": [
                    proj_col("dim_product", "product"),
                    proj_msr("Qty Contribution %"),
                    proj_msr("Forecast Accuracy %"),
                ]}},
                objects=table_style_objects(7.8),
                vc_objects=make_vc_objects(title="Top Products (Volume & FA %)", border="#CBD5E1"),
            ))

        # ---------------- TOOLTIP PAGE ----------------
        elif pkey == "tt_customer":
            visuals.append(make_visual(
                "tt:cust_line", 8, 8, 364, 214, 100, "lineChart",
                query_state={
                    "Category": {"projections": [proj_col("dim_date", "month_name_short")]},
                    "Y": {"projections": [proj_msr("Actual Sold Qty"), proj_msr("Actual Sold Qty PY")]},
                },
                objects=chart_common_objects(True, "Top"),
                vc_objects=make_vc_objects(title="Customer Monthly Volume vs PY (Units)", border="#CBD5E1"),
            ))

        # Write clean visuals directory (remove stale files inside this page's visuals/)
        pdir = os.path.join(PAGES_DIR, pid)
        vdir = os.path.join(pdir, "visuals")
        if os.path.isdir(vdir):
            shutil.rmtree(vdir)
        os.makedirs(vdir, exist_ok=True)

        pjson = {
            "$schema": PAGE_SCHEMA,
            "name": pid,
            "displayName": pname,
            "displayOption": "FitToPage",
            "height": ph,
            "width": pw,
        }
        if is_tt:
            pjson["type"] = "Tooltip"
            pjson["visibility"] = "HiddenInViewMode"
        else:
            pjson["objects"] = {
                "background": [{
                    "properties": {"color": lit_color("#F1F5F9"), "transparency": lit_num(0)}
                }]
            }
        write_json(os.path.join(pdir, "page.json"), pjson)
        for vis in visuals:
            vd = os.path.join(vdir, vis["name"])
            os.makedirs(vd, exist_ok=True)
            write_json(os.path.join(vd, "visual.json"), vis)

    write_json(os.path.join(PAGES_DIR, "pages.json"), {
        "$schema": PAGES_SCHEMA,
        "pageOrder": [pid for _, pid, *_ in page_defs],
        "activePageName": pid_map["home"],
    })
    print("REPAIR COMPLETE: 7 pages rebuilt cleanly with native columnChart, active=True on ALL projections, fixed actionButtons, 62px unclipped slicers, 1440x810 layout.")


if __name__ == "__main__":
    run_repair()
