"""
Read-only streaming profiler for AtliQ Hardware Business Insights 360 reference snapshot.
Author: Thanniru Srinivas (independent rebuild)
Credits: Case by Codebasics; reference snapshot from Abhilash17br/Project-Business-Insights-360.

Uses Python standard library only (compatible with Python 3.7+).
Never modifies reference files or executes SQL from the dump.
"""

import gzip
import json
import os
import re
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import datetime, timedelta

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF_DIR = os.path.join(REPO_ROOT, "reference", "upstream")
DATASET_DIR = os.path.join(REF_DIR, "DataSet")
OUT_JSON = os.path.join(REPO_ROOT, "docs", "profile-results.json")


def get_fiscal_year(date_str):
    """AtliQ fiscal year: Sep-Aug. FY = YEAR(DATE_ADD(date, INTERVAL 4 MONTH))."""
    y, m, d = int(date_str[0:4]), int(date_str[5:7]), int(date_str[8:10])
    return y + 1 if m >= 9 else y


def parse_sql_values(values_str):
    """Parse MySQL INSERT VALUES (...) tuples safely handling quoted strings and escapes."""
    rows = []
    i = 0
    n = len(values_str)
    while i < n:
        if values_str[i] == "(":
            i += 1
            row = []
            while i < n:
                while i < n and values_str[i] in " \t\r\n":
                    i += 1
                if i < n and values_str[i] == "'":
                    i += 1
                    buf = []
                    while i < n:
                        ch = values_str[i]
                        if ch == "\\" and i + 1 < n:
                            nxt = values_str[i + 1]
                            if nxt == "n":
                                buf.append("\n")
                            elif nxt == "r":
                                buf.append("\r")
                            elif nxt == "t":
                                buf.append("\t")
                            else:
                                buf.append(nxt)
                            i += 2
                        elif ch == "'":
                            if i + 1 < n and values_str[i + 1] == "'":
                                buf.append("'")
                                i += 2
                            else:
                                i += 1
                                break
                        else:
                            buf.append(ch)
                            i += 1
                    row.append("".join(buf))
                    while i < n and values_str[i] in " \t\r\n":
                        i += 1
                    if i < n and values_str[i] == ",":
                        i += 1
                    elif i < n and values_str[i] == ")":
                        i += 1
                        break
                else:
                    start = i
                    while i < n and values_str[i] not in ",)":
                        i += 1
                    token = values_str[start:i].strip()
                    if token.upper() == "NULL":
                        row.append(None)
                    else:
                        row.append(token)
                    if i < n and values_str[i] == ",":
                        i += 1
                    elif i < n and values_str[i] == ")":
                        i += 1
                        break
            rows.append(tuple(row))
        else:
            i += 1
    return rows


def profile_gdb041():
    gz_path = os.path.join(DATASET_DIR, "gdb041.sql.gz")
    ddl_events = []
    create_table_blocks = {}
    table_counts = Counter()

    customers = {}       # customer_code -> (customer, platform, channel, market)
    markets = {}         # market -> (sub_zone, region)
    products = {}        # product_code -> (division, segment, category, product, variant)

    dup_customer = 0
    dup_market = 0
    dup_product = 0
    null_dim_customer = Counter()
    null_dim_market = Counter()
    null_dim_product = Counter()

    sales_by_fy = Counter()
    sales_rows_by_fy = Counter()
    sales_by_month = Counter()
    sales_min_date, sales_max_date = None, None
    sales_nulls = Counter()
    sales_neg_qty = 0
    sales_zero_qty = 0
    sales_dup_keys = 0
    sales_keys = set()
    sales_cust_fy2022 = set()
    sales_prod_fy2022 = set()
    sales_mkt_fy2022 = set()
    croma_fy2021_qty = 0
    croma_fy2021_rows = 0
    croma_fy2021_by_month = Counter()

    fc_by_fy = Counter()
    fc_rows_by_fy = Counter()
    fc_by_month = Counter()
    fc_min_date, fc_max_date = None, None
    fc_nulls = Counter()
    fc_neg_qty = 0
    fc_zero_qty = 0
    fc_dup_keys = 0
    fc_keys = set()

    # Wait: store integer-encoded keys to keep RAM low if needed
    # customer_code and product_code can be mapped to ints or kept as tuple
    cust_orphan_sales = 0
    prod_orphan_sales = 0
    cust_orphan_fc = 0
    prod_orphan_fc = 0
    cust_orphan_mkt = 0

    current_table = None
    in_create = False
    create_buf = []
    col_orders = {}

    insert_re = re.compile(r"^INSERT INTO `([^`]+)`(?:\s*\(([^)]+)\))?\s*VALUES\s*(.+);$", re.IGNORECASE)
    # Note: mysqldump usually puts each INSERT INTO on one line.

    with gzip.open(gz_path, "rt", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("--") or s.startswith("/*"):
                continue

            if re.match(r"^(CREATE DATABASE|USE |DROP TABLE)", s, re.IGNORECASE):
                ddl_events.append(s[:160])

            if in_create:
                create_buf.append(s)
                if s.endswith(";"):
                    in_create = False
                    create_table_blocks[current_table] = "\n".join(create_buf)
                    create_buf = []
                continue

            m_ct = re.match(r"^CREATE TABLE(?:\s+IF NOT EXISTS)?\s+`([^`]+)`", s, re.IGNORECASE)
            if m_ct:
                current_table = m_ct.group(1)
                in_create = True
                create_buf = [s]
                continue

            if s.upper().startswith("INSERT INTO "):
                # Handle both single-line and rare multi-line
                if not s.endswith(";"):
                    parts = [s]
                    for nxt in f:
                        parts.append(nxt.strip())
                        if nxt.strip().endswith(";"):
                            break
                    s = " ".join(parts)
                m_ins = insert_re.match(s)
                if not m_ins:
                    ddl_events.append("UNPARSED_INSERT: " + s[:120])
                    continue
                tbl = m_ins.group(1).lower()
                cols_raw = m_ins.group(2)
                if cols_raw:
                    col_orders[tbl] = [c.strip(" `") for c in cols_raw.split(",")]
                vals_str = m_ins.group(3)
                rows = parse_sql_values(vals_str)
                table_counts[tbl] += len(rows)

                if tbl == "dim_customer":
                    for r in rows:
                        # Actual DDL: (customer, market, platform, channel, customer_code)
                        cust_name, mkt, plat, chan, cc = r[0], r[1], r[2], r[3], r[4]
                        if cc in customers:
                            dup_customer += 1
                        customers[cc] = (cust_name, plat, chan, mkt)
                        for idx, v in enumerate(r):
                            if v is None or v == "":
                                null_dim_customer[idx] += 1

                elif tbl == "dim_market":
                    for r in rows:
                        # Actual DDL: (market, sub_zone, region)
                        mk = r[0]
                        if mk in markets:
                            dup_market += 1
                        markets[mk] = (r[1], r[2])
                        for idx, v in enumerate(r):
                            if v is None or v == "":
                                null_dim_market[idx] += 1

                elif tbl == "dim_product":
                    for r in rows:
                        # Actual DDL: (product_code, division, segment, category, product, variant)
                        pc = r[0]
                        if pc in products:
                            dup_product += 1
                        products[pc] = (r[1], r[2], r[3], r[4], r[5])
                        for idx, v in enumerate(r):
                            if v is None or v == "":
                                null_dim_product[idx] += 1

                elif tbl == "fact_sales_monthly":
                    # Actual DDL: (date, division, category, product_code, product, market, platform, channel, customer_code, customer_name, sold_quantity)
                    for r in rows:
                        dt_raw, pc, cc, qty_s = r[0], r[3], r[8], r[10]
                        if dt_raw is None:
                            sales_nulls["date"] += 1
                            continue
                        dt = dt_raw[:10]
                        if pc is None:
                            sales_nulls["product_code"] += 1
                        if cc is None:
                            sales_nulls["customer_code"] += 1
                        if qty_s is None:
                            sales_nulls["sold_quantity"] += 1
                            qty = 0
                        else:
                            qty = int(qty_s)
                        if qty < 0:
                            sales_neg_qty += 1
                        elif qty == 0:
                            sales_zero_qty += 1
                        if sales_min_date is None or dt < sales_min_date:
                            sales_min_date = dt
                        if sales_max_date is None or dt > sales_max_date:
                            sales_max_date = dt
                        fy = get_fiscal_year(dt)
                        sales_by_fy[fy] += qty
                        sales_rows_by_fy[fy] += 1
                        sales_by_month[dt] += qty
                        k = (dt, pc, cc)
                        if k in sales_keys:
                            sales_dup_keys += 1
                        else:
                            sales_keys.add(k)
                        if fy == 2022:
                            sales_cust_fy2022.add(cc)
                            sales_prod_fy2022.add(pc)
                            if cc in customers:
                                sales_mkt_fy2022.add(customers[cc][3])
                        if fy == 2021 and cc == "90002002":
                            croma_fy2021_qty += qty
                            croma_fy2021_rows += 1
                            croma_fy2021_by_month[dt] += qty

                elif tbl == "fact_forecast_monthly":
                    # Actual DDL: (date, division, category, product_code, product, market, platform, channel, customer_code, customer_name, forecast_quantity)
                    for r in rows:
                        dt_raw, pc, cc, qty_s = r[0], r[3], r[8], r[10]
                        if dt_raw is None:
                            fc_nulls["date"] += 1
                            continue
                        dt = dt_raw[:10]
                        if pc is None:
                            fc_nulls["product_code"] += 1
                        if cc is None:
                            fc_nulls["customer_code"] += 1
                        if qty_s is None:
                            fc_nulls["forecast_quantity"] += 1
                            qty = 0
                        else:
                            qty = int(qty_s)
                        if qty < 0:
                            fc_neg_qty += 1
                        elif qty == 0:
                            fc_zero_qty += 1
                        if fc_min_date is None or dt < fc_min_date:
                            fc_min_date = dt
                        if fc_max_date is None or dt > fc_max_date:
                            fc_max_date = dt
                        fy = get_fiscal_year(dt)
                        fc_by_fy[fy] += qty
                        fc_rows_by_fy[fy] += 1
                        fc_by_month[dt] += qty
                        k = (dt, pc, cc)
                        if k in fc_keys:
                            fc_dup_keys += 1
                        else:
                            fc_keys.add(k)

    # Orphan checks
    for cc, info in customers.items():
        if len(info) >= 4 and info[3] not in markets:
            cust_orphan_mkt += 1
    for (dt, pc, cc) in sales_keys:
        if cc not in customers:
            cust_orphan_sales += 1
        if pc not in products:
            prod_orphan_sales += 1
    for (dt, pc, cc) in fc_keys:
        if cc not in customers:
            cust_orphan_fc += 1
        if pc not in products:
            prod_orphan_fc += 1

    # Combined keys & FY2022 estimate
    union_keys = sales_keys | fc_keys
    actual_only_keys = len(sales_keys - fc_keys)
    fc_only_keys = len(fc_keys - sales_keys)
    both_keys = len(sales_keys & fc_keys)

    # Future FY2022 forecast (after sales_max_date)
    fc_fy2022_future = sum(q for dt, q in fc_by_month.items() if get_fiscal_year(dt) == 2022 and dt > sales_max_date)
    fc_fy2022_elapsed = sum(q for dt, q in fc_by_month.items() if get_fiscal_year(dt) == 2022 and dt <= sales_max_date)
    fy2022_est_qty = sales_by_fy[2022] + fc_fy2022_future

    # Also check how many forecast-only keys are in elapsed vs future
    fc_only_elapsed = sum(1 for (dt, pc, cc) in (fc_keys - sales_keys) if dt <= sales_max_date)
    fc_only_future = sum(1 for (dt, pc, cc) in (fc_keys - sales_keys) if dt > sales_max_date)

    # Distinct platforms, channels, sub_zones, regions, divisions, segments, categories
    platforms = sorted(set(v[1] for v in customers.values() if len(v) > 1))
    channels = sorted(set(v[2] for v in customers.values() if len(v) > 2))
    sub_zones = sorted(set(v[0] for v in markets.values() if len(v) > 0))
    regions = sorted(set(v[1] for v in markets.values() if len(v) > 1))
    divisions = sorted(set(v[0] for v in products.values() if len(v) > 0))
    segments = sorted(set(v[1] for v in products.values() if len(v) > 1))
    categories = sorted(set(v[2] for v in products.values() if len(v) > 2))

    # Find Croma entries in dim_customer
    croma_entries = {cc: v for cc, v in customers.items() if "croma" in (v[0] or "").lower()}

    return {
        "ddl_events": ddl_events,
        "create_table_blocks": create_table_blocks,
        "table_counts": dict(table_counts),
        "dim_customer_distinct": len(customers),
        "dim_market_distinct": len(markets),
        "dim_product_distinct": len(products),
        "dim_market_keys": sorted(markets.keys()),
        "dup_dims": {"customer": dup_customer, "market": dup_market, "product": dup_product},
        "null_dims": {
            "customer": dict(null_dim_customer),
            "market": dict(null_dim_market),
            "product": dict(null_dim_product),
        },
        "dim_values": {
            "platforms": platforms,
            "channels": channels,
            "sub_zones": sub_zones,
            "regions": regions,
            "divisions": divisions,
            "segments": segments,
            "categories": categories,
        },
        "croma_entries": croma_entries,
        "sales": {
            "min_date": sales_min_date,
            "max_date": sales_max_date,
            "months_count": len(sales_by_month),
            "nulls": dict(sales_nulls),
            "neg_qty": sales_neg_qty,
            "zero_qty": sales_zero_qty,
            "dup_keys": sales_dup_keys,
            "by_fy_qty": {str(k): v for k, v in sorted(sales_by_fy.items())},
            "by_fy_rows": {str(k): v for k, v in sorted(sales_rows_by_fy.items())},
            "fy2022_distinct_customers": len(sales_cust_fy2022),
            "fy2022_distinct_products": len(sales_prod_fy2022),
            "fy2022_distinct_markets": len(sales_mkt_fy2022),
            "croma_90002002_fy2021_qty": croma_fy2021_qty,
            "croma_90002002_fy2021_rows": croma_fy2021_rows,
            "croma_90002002_fy2021_by_month": {k: v for k, v in sorted(croma_fy2021_by_month.items())},
        },
        "forecast": {
            "min_date": fc_min_date,
            "max_date": fc_max_date,
            "months_count": len(fc_by_month),
            "nulls": dict(fc_nulls),
            "neg_qty": fc_neg_qty,
            "zero_qty": fc_zero_qty,
            "dup_keys": fc_dup_keys,
            "by_fy_qty": {str(k): v for k, v in sorted(fc_by_fy.items())},
            "by_fy_rows": {str(k): v for k, v in sorted(fc_rows_by_fy.items())},
            "fy2022_elapsed_qty": fc_fy2022_elapsed,
            "fy2022_future_qty": fc_fy2022_future,
            "fy2022_est_qty": fy2022_est_qty,
        },
        "orphans": {
            "cust_missing_market": cust_orphan_mkt,
            "sales_missing_cust": cust_orphan_sales,
            "sales_missing_prod": prod_orphan_sales,
            "fc_missing_cust": cust_orphan_fc,
            "fc_missing_prod": prod_orphan_fc,
        },
        "combined": {
            "unique_keys": len(union_keys),
            "both_keys": both_keys,
            "actual_only_keys": actual_only_keys,
            "fc_only_keys": fc_only_keys,
            "fc_only_elapsed": fc_only_elapsed,
            "fc_only_future": fc_only_future,
        },
        "sub_zone_list_from_markets": sorted(set(v[0] for v in markets.values())),
        "market_to_subzone": {m: {"sub_zone": v[0], "region": v[1]} for m, v in sorted(markets.items())},
    }


def read_xlsx_rows(xlsx_path, sheet_index=1):
    """Read raw cell values from an xlsx sheet using pure stdlib zipfile + ElementTree."""
    ns = {"a": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(xlsx_path, "r") as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root.findall("a:si", ns):
                texts = [t.text or "" for t in si.findall(".//a:t", ns)]
                shared.append("".join(texts))
        # Also collect number formats
        numfmts = {}
        if "xl/styles.xml" in z.namelist():
            sroot = ET.fromstring(z.read("xl/styles.xml"))
            custom_fmts = {}
            for nf in sroot.findall(".//a:numFmt", ns):
                custom_fmts[int(nf.attrib["numFmtId"])] = nf.attrib.get("formatCode", "")
            xfs = sroot.findall(".//a:cellXfs/a:xf", ns)
            for idx, xf in enumerate(xfs):
                nfid = int(xf.attrib.get("numFmtId", 0))
                numfmts[idx] = custom_fmts.get(nfid, f"builtin:{nfid}")

        sheet_file = f"xl/worksheets/sheet{sheet_index}.xml"
        root = ET.fromstring(z.read(sheet_file))
        rows = []
        formats_seen = defaultdict(set)
        for row_el in root.findall(".//a:sheetData/a:row", ns):
            rdict = {}
            for c in row_el.findall("a:c", ns):
                ref = c.attrib["r"]
                col = "".join(ch for ch in ref if ch.isalpha())
                ctype = c.attrib.get("t", "")
                style_idx = int(c.attrib.get("s", 0))
                v_el = c.find("a:v", ns)
                if v_el is None:
                    val = None
                elif ctype == "s":
                    val = shared[int(v_el.text)]
                elif ctype == "b":
                    val = v_el.text == "1"
                else:
                    try:
                        val = float(v_el.text)
                    except ValueError:
                        val = v_el.text
                rdict[col] = val
                formats_seen[col].add(numfmts.get(style_idx, ""))
            rows.append(rdict)
        return rows, {k: sorted(v) for k, v in formats_seen.items()}


def excel_serial_to_date(val):
    if isinstance(val, (int, float)):
        return (datetime(1899, 12, 30) + timedelta(days=int(round(val)))).strftime("%Y-%m-%d")
    return str(val)


def profile_excels(dim_markets):
    dim_mkt_set = set(dim_markets)

    # 1. targets.xlsx
    t_rows, t_fmts = read_xlsx_rows(os.path.join(DATASET_DIR, "targets.xlsx"))
    t_data = t_rows[1:]
    t_markets = set()
    t_months = set()
    t_keys = Counter()
    t_nulls = Counter()
    t_by_month = defaultdict(set)
    t_totals = {"ns": 0.0, "gm": 0.0, "np": 0.0}
    for r in t_data:
        mkt = r.get("A")
        m_str = excel_serial_to_date(r.get("B"))
        ns, gm, np_ = r.get("C"), r.get("D"), r.get("E")
        t_markets.add(mkt)
        t_months.add(m_str)
        t_keys[(mkt, m_str)] += 1
        t_by_month[m_str].add(mkt)
        if ns is None:
            t_nulls["ns_target"] += 1
        else:
            t_totals["ns"] += float(ns)
        if gm is None:
            t_nulls["gm_target"] += 1
        else:
            t_totals["gm"] += float(gm)
        if np_ is None:
            t_nulls["np_target"] += 1
        else:
            t_totals["np"] += float(np_)
    missing_t_pairs = [
        (m, mk)
        for m in sorted(t_months)
        for mk in sorted(dim_mkt_set)
        if mk not in t_by_month[m]
    ]

    # 2. operating-expenses-table.xlsx
    o_rows, o_fmts = read_xlsx_rows(os.path.join(DATASET_DIR, "operating-expenses-table.xlsx"))
    o_data = o_rows[1:]
    o_markets = set()
    o_fys = set()
    o_keys = Counter()
    o_ranges = {"ads_min": 999, "ads_max": -999, "oth_min": 999, "oth_max": -999}
    o_map = {}
    for r in o_data:
        mkt = r.get("A")
        fy = int(r.get("B"))
        ads = float(r.get("C"))
        oth = float(r.get("D"))
        o_markets.add(mkt)
        o_fys.add(fy)
        o_keys[(mkt, fy)] += 1
        o_map[(mkt, fy)] = (ads, oth)
        o_ranges["ads_min"] = min(o_ranges["ads_min"], ads)
        o_ranges["ads_max"] = max(o_ranges["ads_max"], ads)
        o_ranges["oth_min"] = min(o_ranges["oth_min"], oth)
        o_ranges["oth_max"] = max(o_ranges["oth_max"], oth)

    # Check opex ratio vs target (gm_target - np_target) / ns_target for FY2022
    t_fy_by_mkt = defaultdict(lambda: [0.0, 0.0, 0.0])
    for r in t_data:
        mk = r.get("A")
        t_fy_by_mkt[mk][0] += float(r.get("C") or 0)
        t_fy_by_mkt[mk][1] += float(r.get("D") or 0)
        t_fy_by_mkt[mk][2] += float(r.get("E") or 0)
    opex_vs_target = {}
    for mk in sorted(t_fy_by_mkt):
        ns, gm, np_ = t_fy_by_mkt[mk]
        implied_pct_of_ns = (gm - np_) / ns if ns else None
        implied_pct_of_gm = (gm - np_) / gm if gm else None
        ads, oth = o_map.get((mk, 2022), (None, None))
        opex_vs_target[mk] = {
            "target_implied_opex_pct_of_ns": round(implied_pct_of_ns, 4) if implied_pct_of_ns is not None else None,
            "target_implied_opex_pct_of_gm": round(implied_pct_of_gm, 4) if implied_pct_of_gm is not None else None,
            "opex_sum_2022": round(ads + oth, 4) if ads is not None else None,
        }

    # 3. marketshare-v2022.xlsx
    m_rows, m_fmts = read_xlsx_rows(os.path.join(DATASET_DIR, "marketshare-v2022.xlsx"))
    m_data = m_rows[1:]
    m_keys = Counter()
    m_subzones = set()
    m_categories = set()
    m_fys = set()
    m_blanks = Counter()
    m_max_diff = 0.0
    m_diff_rows = []
    for idx, r in enumerate(m_data, start=2):
        sz, cat, fy = r.get("A"), r.get("B"), int(r.get("C"))
        m_subzones.add(sz)
        m_categories.add(cat)
        m_fys.add(fy)
        m_keys[(sz, cat, fy)] += 1
        tot = float(r.get("D") or 0)
        comp_sum = 0.0
        for col, name in [("E", "atliq"), ("F", "dale"), ("G", "innovo"), ("H", "pacer"), ("I", "bp"), ("J", "others")]:
            v = r.get(col)
            if v is None or v == "":
                m_blanks[f"{name} (row {idx}: {sz}/{cat}/{fy})"] += 1
            else:
                comp_sum += float(v)
        diff = abs(tot - comp_sum)
        if diff > m_max_diff:
            m_max_diff = diff
        if diff > 1e-4:
            m_diff_rows.append({"row": idx, "key": [sz, cat, fy], "total": tot, "sum": comp_sum, "diff": diff})

    # 4. Inspect Bi-360_Excel_Analyze.xlsx zip entries (NO refresh!)
    analyze_zip_entries = []
    analyze_conn_info = None
    analyze_path = os.path.join(REF_DIR, "Bi-360_Excel_Analyze.xlsx")
    with zipfile.ZipFile(analyze_path, "r") as z:
        analyze_zip_entries = z.namelist()
        if "xl/connections.xml" in analyze_zip_entries:
            analyze_conn_info = z.read("xl/connections.xml").decode("utf-8", errors="replace")[:1000]

    return {
        "targets": {
            "row_count": len(t_data),
            "distinct_markets": len(t_markets),
            "markets_not_in_dim_market": sorted(t_markets - dim_mkt_set),
            "dim_markets_not_in_targets": sorted(dim_mkt_set - t_markets),
            "months": sorted(t_months),
            "dup_keys": sum(1 for v in t_keys.values() if v > 1),
            "nulls": dict(t_nulls),
            "missing_market_month_pairs": missing_t_pairs,
            "formats": t_fmts,
            "fy2022_totals": {k: round(v, 2) for k, v in t_totals.items()},
            "fy2022_target_gm_pct": round(t_totals["gm"] / t_totals["ns"] * 100, 2) if t_totals["ns"] else None,
            "fy2022_target_np_pct": round(t_totals["np"] / t_totals["ns"] * 100, 2) if t_totals["ns"] else None,
        },
        "operating_expenses": {
            "row_count": len(o_data),
            "distinct_markets": len(o_markets),
            "markets_not_in_dim_market": sorted(o_markets - dim_mkt_set),
            "fiscal_years": sorted(o_fys),
            "expected_27x5": 135,
            "missing_count": 135 - len(o_data),
            "dup_keys": sum(1 for v in o_keys.values() if v > 1),
            "rate_ranges": o_ranges,
            "formats": o_fmts,
            "opex_vs_target_sample": {k: opex_vs_target[k] for k in ["India", "USA", "Canada", "Germany", "Norway", "Spain"]},
        },
        "marketshare": {
            "row_count": len(m_data),
            "sub_zones": sorted(m_subzones),
            "categories": sorted(m_categories),
            "fiscal_years": sorted(m_fys),
            "dup_keys": sum(1 for v in m_keys.values() if v > 1),
            "blanks": dict(m_blanks),
            "max_total_vs_components_diff": m_max_diff,
            "diff_rows_gt_1e4": m_diff_rows,
        },
        "bi360_excel_analyze_ref": {
            "zip_entries": analyze_zip_entries,
            "connections_xml_excerpt": analyze_conn_info,
        },
    }


def main():
    print("Profiling gdb041.sql.gz (read-only stream)...")
    db_profile = profile_gdb041()
    print("Profiling Excel reference files...")
    xl_profile = profile_excels(db_profile["dim_market_keys"])
    result = {"gdb041": db_profile, "excel": xl_profile}
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(f"Saved full profile to {OUT_JSON}")
    print("\n=== SUMMARY ===")
    print("Tables:", db_profile["table_counts"])
    print("Dims:", db_profile["dim_customer_distinct"], db_profile["dim_market_distinct"], db_profile["dim_product_distinct"])
    print("Sales by FY:", db_profile["sales"]["by_fy_qty"])
    print("Sales max date:", db_profile["sales"]["max_date"])
    print("Forecast by FY:", db_profile["forecast"]["by_fy_qty"])
    print("FY2022 Est Qty:", db_profile["forecast"]["fy2022_est_qty"])
    print("Combined unique keys:", db_profile["combined"])
    print("Croma 90002002 FY2021:", db_profile["sales"]["croma_90002002_fy2021_qty"])
    print("Orphans:", db_profile["orphans"])
    print("Missing targets:", xl_profile["targets"]["missing_market_month_pairs"])
    print("Targets totals:", xl_profile["targets"]["fy2022_totals"])
    print("OpEx sample vs target:", json.dumps(xl_profile["operating_expenses"]["opex_vs_target_sample"], indent=2))
    print("Marketshare blanks:", xl_profile["marketshare"]["blanks"], "max diff:", xl_profile["marketshare"]["max_total_vs_components_diff"])


if __name__ == "__main__":
    main()
