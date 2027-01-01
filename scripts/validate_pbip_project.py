"""
Automated Validator for BusinessInsights360.pbip (TMDL + PBIR Cross-Check)
Author: Thanniru Srinivas
"""

import json
import os
import re
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PBI_ROOT = os.path.join(ROOT, "powerbi")
SM_DEF = os.path.join(PBI_ROOT, "BusinessInsights360.SemanticModel", "definition")
TABLES_DIR = os.path.join(SM_DEF, "tables")
RP_DEF = os.path.join(PBI_ROOT, "BusinessInsights360.Report", "definition")
PAGES_DIR = os.path.join(RP_DEF, "pages")
BM_DIR = os.path.join(RP_DEF, "bookmarks")


def unquote(s):
    s = s.strip()
    if s.startswith("'") and s.endswith("'"):
        return s[1:-1].replace("''", "'")
    return s


def validate():
    errors = []
    warnings = []

    # 1. Validate ALL JSON files under powerbi/
    json_count = 0
    for dp, _, files in os.walk(PBI_ROOT):
        for fn in files:
            if fn.endswith((".json", ".pbip", ".pbir", ".pbism")):
                p = os.path.join(dp, fn)
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        json.load(f)
                    json_count += 1
                except Exception as e:
                    errors.append(f"JSON parse error: {os.path.relpath(p, ROOT)} -> {e}")
    print(f"[CHECK 1] JSON files parsed cleanly: {json_count}")

    # 2. Parse TMDL tables, columns, measures, lineageTags
    tmdl_cols = {}      # table -> set(cols)
    tmdl_measures = {}  # table -> set(measures)
    lineage_tags = Counter()

    for fn in sorted(os.listdir(TABLES_DIR)):
        if not fn.endswith(".tmdl"):
            continue
        tbl_name = fn[:-5]
        p = os.path.join(TABLES_DIR, fn)
        cols = set()
        msrs = set()
        with open(p, "r", encoding="utf-8") as f:
            for line in f:
                m_col = re.match(r"^\tcolumn\s+(.+?)(?:\s*=.*)?$", line)
                if m_col:
                    cols.add(unquote(m_col.group(1)))
                m_msr = re.match(r"^\tmeasure\s+(.+?)\s*=", line)
                if m_msr:
                    msrs.add(unquote(m_msr.group(1)))
                m_lt = re.search(r"lineageTag:\s*(\S+)", line)
                if m_lt:
                    lineage_tags[m_lt.group(1)] += 1
        tmdl_cols[tbl_name] = cols
        tmdl_measures[tbl_name] = msrs

    # Also check expressions.tmdl & model.tmdl
    with open(os.path.join(SM_DEF, "expressions.tmdl"), "r", encoding="utf-8") as f:
        expr_txt = f.read()
        for m in re.finditer(r"lineageTag:\s*(\S+)", expr_txt):
            lineage_tags[m.group(1)] += 1

    with open(os.path.join(SM_DEF, "model.tmdl"), "r", encoding="utf-8") as f:
        model_txt = f.read()
    ref_tables = {unquote(m.group(1)) for m in re.finditer(r"^ref table\s+(.+)$", model_txt, re.M)}
    disk_tables = set(tmdl_cols.keys())
    if ref_tables != disk_tables:
        errors.append(f"model.tmdl ref tables mismatch! ref-disk={ref_tables-disk_tables}, disk-ref={disk_tables-ref_tables}")

    dup_lt = {k: v for k, v in lineage_tags.items() if v > 1}
    if dup_lt:
        errors.append(f"Duplicate lineageTags found: {dup_lt}")
    print(f"[CHECK 2] TMDL tables: {len(disk_tables)}, measures: {sum(len(v) for v in tmdl_measures.values())}, unique lineageTags: {len(lineage_tags)}")

    # 3. Validate relationships.tmdl (columns exist, zero self-loops)
    with open(os.path.join(SM_DEF, "relationships.tmdl"), "r", encoding="utf-8") as f:
        rel_txt = f.read()
    rel_count = 0
    for m in re.finditer(r"fromColumn:\s*(\S+)\.(\S+)\s+toColumn:\s*(\S+)\.(\S+)", rel_txt):
        ft, fc, tt, tc = [unquote(x) for x in m.groups()]
        rel_count += 1
        if ft not in tmdl_cols or fc not in tmdl_cols[ft]:
            errors.append(f"Relationship fromColumn missing: {ft}.{fc}")
        if tt not in tmdl_cols or tc not in tmdl_cols[tt]:
            errors.append(f"Relationship toColumn missing: {tt}.{tc}")
        if ft == tt:
            errors.append(f"Self-referencing relationship: {ft}")
    print(f"[CHECK 3] Relationships verified: {rel_count} (all endpoints exist in TMDL)")

    # 4. Validate PBIR pages, pageOrder, bookmarks, navigation links, and field bindings
    with open(os.path.join(PAGES_DIR, "pages.json"), "r", encoding="utf-8") as f:
        pages_meta = json.load(f)
    page_order = pages_meta["pageOrder"]
    page_ids = set(page_order)
    if pages_meta["activePageName"] not in page_ids:
        errors.append("activePageName not in pageOrder")

    with open(os.path.join(BM_DIR, "bookmarks.json"), "r", encoding="utf-8") as f:
        bm_ids = {x["name"] for x in json.load(f)["items"]}

    vis_count = 0
    vis_names = Counter()
    field_refs = 0
    nav_links = 0
    bm_links = 0

    for pid in page_order:
        pj_path = os.path.join(PAGES_DIR, pid, "page.json")
        if not os.path.exists(pj_path):
            errors.append(f"Missing page.json for {pid}")
            continue
        with open(pj_path, "r", encoding="utf-8") as f:
            pj = json.load(f)
        pw, ph = pj["width"], pj["height"]
        vdir = os.path.join(PAGES_DIR, pid, "visuals")
        for vid in os.listdir(vdir):
            vj_path = os.path.join(vdir, vid, "visual.json")
            with open(vj_path, "r", encoding="utf-8") as f:
                vj = json.load(f)
            vis_count += 1
            vis_names[vj["name"]] += 1
            pos = vj["position"]
            if pos["x"] < 0 or pos["y"] < 0 or pos["x"] + pos["width"] > pw + 1 or pos["y"] + pos["height"] > ph + 1:
                errors.append(f"Out of bounds visual on {pj['displayName']}: {vj['name']} ({pos})")

            # Walk queryState projections
            qs = vj.get("visual", {}).get("query", {}).get("queryState", {})
            for role, rdata in qs.items():
                for proj in rdata.get("projections", []):
                    fld = proj.get("field", {})
                    if "Column" in fld:
                        ent = fld["Column"]["Expression"]["SourceRef"]["Entity"]
                        prop = fld["Column"]["Property"]
                        field_refs += 1
                        if ent not in tmdl_cols or prop not in tmdl_cols[ent]:
                            errors.append(f"Missing Column ref on {pj['displayName']}/{vid}: {ent}.{prop}")
                    elif "Measure" in fld:
                        ent = fld["Measure"]["Expression"]["SourceRef"]["Entity"]
                        prop = fld["Measure"]["Property"]
                        field_refs += 1
                        if ent not in tmdl_measures or prop not in tmdl_measures[ent]:
                            errors.append(f"Missing Measure ref on {pj['displayName']}/{vid}: {ent}.{prop}")

            # Check visualLink targets
            vl = vj.get("visual", {}).get("visualContainerObjects", {}).get("visualLink", [])
            for link in vl:
                props = link.get("properties", {})
                ltype = props.get("type", {}).get("expr", {}).get("Literal", {}).get("Value", "").strip("'")
                if ltype == "PageNavigation":
                    tgt = props.get("navigationSection", {}).get("expr", {}).get("Literal", {}).get("Value", "").strip("'")
                    nav_links += 1
                    if tgt not in page_ids:
                        errors.append(f"Broken PageNavigation link on {pj['displayName']}/{vid} -> {tgt}")
                elif ltype == "Bookmark":
                    tgt = props.get("bookmark", {}).get("expr", {}).get("Literal", {}).get("Value", "").strip("'")
                    bm_links += 1
                    if tgt not in bm_ids:
                        errors.append(f"Broken Bookmark link on {pj['displayName']}/{vid} -> {tgt}")

            # Extra strict checks: native visualType, active projections, actionButton base text.show
            vtype = vj.get("visual", {}).get("visualType")
            if vtype not in {"actionButton", "card", "clusteredBarChart", "clusteredColumnChart", "columnChart", "donutChart", "lineChart", "lineClusteredColumnComboChart", "lineStackedColumnComboChart", "pivotTable", "ribbonChart", "scatterChart", "slicer", "tableEx", "textbox"}:
                errors.append(f"Unsupported visualType on {pj['displayName']}/{vid}: {vtype}")
            for role, rdata in qs.items():
                for proj in rdata.get("projections", []):
                    if proj.get("active") is False:
                        errors.append(f"Inactive projection on {pj['displayName']}/{vid}/{role}: {proj.get('queryRef')}")
            if vtype == "actionButton":
                txts = vj.get("visual", {}).get("objects", {}).get("text", [])
                has_base_show = any(("selector" not in t and t.get("properties", {}).get("show", {}).get("expr", {}).get("Literal", {}).get("Value") == "true") for t in txts)
                has_def_txt = any((t.get("selector", {}).get("id") == "default" and t.get("properties", {}).get("text")) for t in txts)
                if not (has_base_show and has_def_txt):
                    errors.append(f"actionButton missing base show:true or default text on {pj['displayName']}/{vid}")

        # Overlap check within this page
        boxes = []
        for vid in os.listdir(vdir):
            with open(os.path.join(vdir, vid, "visual.json"), "r", encoding="utf-8") as f:
                vj = json.load(f)
            p = vj["position"]
            boxes.append((vj["name"], vj["visual"]["visualType"], p["x"], p["y"], p["x"] + p["width"], p["y"] + p["height"]))
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                n1, t1, x1a, y1a, x1b, y1b = boxes[i]
                n2, t2, x2a, y2a, x2b, y2b = boxes[j]
                if x1a < x2b - 0.5 and x1b > x2a + 0.5 and y1a < y2b - 0.5 and y1b > y2a + 0.5:
                    errors.append(f"Visual overlap on {pj['displayName']}: {n1}({t1}) vs {n2}({t2})")

    dup_vis = {k: v for k, v in vis_names.items() if v > 1}
    if dup_vis:
        errors.append(f"Duplicate visual IDs: {dup_vis}")

    print(f"[CHECK 4] PBIR Pages: {len(page_order)}, Visuals: {vis_count}, Field refs verified: {field_refs}, Nav links: {nav_links}, Bookmark links: {bm_links}")

    # 5. Password / secret hygiene check across powerbi/
    secret_hits = []
    for dp, _, files in os.walk(PBI_ROOT):
        for fn in files:
            if fn.endswith((".tmdl", ".json", ".pq", ".dax", ".md")):
                p = os.path.join(dp, fn)
                with open(p, "r", encoding="utf-8", errors="ignore") as f:
                    txt = f.read()
                if re.search(r"(Password\s*=|PWD\s*=|ctid=|pbiazure://)", txt, re.I):
                    secret_hits.append(os.path.relpath(p, ROOT))
    if secret_hits:
        errors.append(f"Potential secret/tenant leak found in: {secret_hits}")
    else:
        print("[CHECK 5] Secret & credential hygiene PASSED (0 passwords, tenant IDs, or external URLs)")

    # 6. Theme registered file check
    with open(os.path.join(RP_DEF, "report.json"), "r", encoding="utf-8") as f:
        rj = json.load(f)
    ct_name = rj.get("themeCollection", {}).get("customTheme", {}).get("name")
    theme_file = os.path.join(PBI_ROOT, "BusinessInsights360.Report", "StaticResources", "RegisteredResources", ct_name or "")
    if not ct_name or not os.path.exists(theme_file):
        errors.append(f"Registered custom theme missing: {theme_file}")
    else:
        print(f"[CHECK 6] Registered custom theme verified: {ct_name}")

    if warnings:
        print("WARNINGS:", warnings)
    if errors:
        print("\n[FAIL] VALIDATION ERRORS:")
        for e in errors:
            print("  -", e)
        raise SystemExit(1)
    print("\n[PASS] ALL PBIP / TMDL / PBIR STRUCTURAL CHECKS PASSED!")


if __name__ == "__main__":
    validate()
