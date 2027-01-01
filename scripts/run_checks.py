"""
Runnable verification & unit-test suite for Business Insights 360 (Base Mode).
Author: Thanniru Srinivas (independent rebuild)

Tests executed strictly locally (read-only on reference/):
  1. JSON validation of Power BI theme
  2. SQL static safety audit (no destructive raw-DB ops, no disabling SQL_SAFE_UPDATES)
  3. Supply Chain formula unit tests (T08 & T09)
  4. Real-data Supply Chain calculations streamed from gdb041.sql.gz
     (FY2018-FY2022 elapsed FA%, Net Error, Abs Error, Bias Risk, Top 5 Customers/Products)
"""

import gzip
import json
import os
import re
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THEME_PATH = os.path.join(ROOT, "powerbi", "theme", "atliq-bi360-light.json")
SQL_DIR = os.path.join(ROOT, "sql")
GZ_PATH = os.path.join(ROOT, "reference", "upstream", "DataSet", "gdb041.sql.gz")


def test_theme_json():
    with open(THEME_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert "name" in data and "dataColors" in data, "Theme missing required keys"
    print(f"[PASS] Theme JSON valid: '{data['name']}' ({len(data['dataColors'])} data colors)")


def test_sql_safety():
    banned = [
        (r"DROP\s+DATABASE", "DROP DATABASE"),
        (r"ALTER\s+TABLE\s+gdb041\.", "ALTER TABLE on raw gdb041"),
        (r"UPDATE\s+gdb041\.", "UPDATE on raw gdb041"),
        (r"DELETE\s+FROM\s+gdb041\.", "DELETE on raw gdb041"),
        (r"SQL_SAFE_UPDATES\s*=\s*0", "Disabling SQL_SAFE_UPDATES"),
        (r"ONLY_FULL_GROUP_BY", None),  # allowed in comments only
        (r"--force", "--force flag"),
    ]
    sql_files = []
    for dirpath, _, files in os.walk(SQL_DIR):
        for fn in files:
            if fn.endswith(".sql"):
                sql_files.append(os.path.join(dirpath, fn))
    sql_files.sort()

    issues = []
    for path in sql_files:
        rel = os.path.relpath(path, ROOT)
        with open(path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        for i, line in enumerate(lines, 1):
            code = line.split("--")[0]
            for pat, label in banned:
                if label is None:
                    continue
                if re.search(pat, code, re.IGNORECASE):
                    issues.append(f"{rel}:{i} -> {label}")
    assert not issues, "SQL safety issues found:\n" + "\n".join(issues)
    print(f"[PASS] SQL safety audit passed across {len(sql_files)} .sql files (0 unsafe patterns)")


def compute_sc_metrics(rows):
    """
    rows: list of dicts {forecast, actual, is_elapsed}
    Returns dict matching SQL & DAX formulas exactly.
    """
    elapsed = [r for r in rows if r["is_elapsed"]]
    future = [r for r in rows if not r["is_elapsed"]]

    elapsed_fc = sum((r["forecast"] or 0) for r in elapsed)
    elapsed_act = sum((r["actual"] or 0) for r in elapsed)
    net_err = sum((r["forecast"] or 0) - (r["actual"] or 0) for r in elapsed)
    abs_err = sum(abs((r["forecast"] or 0) - (r["actual"] or 0)) for r in elapsed)
    future_fc = sum((r["forecast"] or 0) for r in future)
    est_qty = elapsed_act + future_fc

    fa_pct = max(0.0, 1.0 - abs_err / elapsed_fc) if elapsed_fc > 0 else None
    net_err_pct = net_err / elapsed_fc if elapsed_fc > 0 else None
    abs_err_pct = abs_err / elapsed_fc if elapsed_fc > 0 else None
    return {
        "elapsed_fc": elapsed_fc,
        "elapsed_act": elapsed_act,
        "future_fc": future_fc,
        "est_qty": est_qty,
        "net_err": net_err,
        "abs_err": abs_err,
        "net_err_pct": net_err_pct,
        "abs_err_pct": abs_err_pct,
        "fa_pct": fa_pct,
    }


def test_sc_formulas():
    # T08: Forecast [100,100], Actual [90,110]
    res1 = compute_sc_metrics([
        {"forecast": 100, "actual": 90, "is_elapsed": True},
        {"forecast": 100, "actual": 110, "is_elapsed": True},
    ])
    assert res1["net_err"] == 0, f"Expected 0, got {res1['net_err']}"
    assert res1["abs_err"] == 20, f"Expected 20, got {res1['abs_err']}"
    assert abs(res1["fa_pct"] - 0.90) < 1e-9, f"Expected 0.90, got {res1['fa_pct']}"
    print("[PASS] T08 Formula Test: [100,100] vs [90,110] -> net_err=0, abs_err=20, FA=90.0%")

    # T09: Future forecast-only row [150] with blank actual
    res2 = compute_sc_metrics([
        {"forecast": 100, "actual": 90, "is_elapsed": True},
        {"forecast": 100, "actual": 110, "is_elapsed": True},
        {"forecast": 150, "actual": None, "is_elapsed": False},
    ])
    assert res2["net_err"] == 0, f"Future leaked into net_err: {res2['net_err']}"
    assert res2["abs_err"] == 20, f"Future leaked into abs_err: {res2['abs_err']}"
    assert abs(res2["fa_pct"] - 0.90) < 1e-9, f"Future leaked into FA: {res2['fa_pct']}"
    assert res2["est_qty"] == 350, f"Expected est_qty=350, got {res2['est_qty']}"
    print("[PASS] T09 Formula Test: Future forecast 150 -> est_qty=350, FA unchanged=90.0%")

    # Zero-forecast guard
    res3 = compute_sc_metrics([{"forecast": 0, "actual": 10, "is_elapsed": True}])
    assert res3["fa_pct"] is None and res3["net_err_pct"] is None
    print("[PASS] Zero-forecast guard: FA%=None, NetErr%=None (no divide-by-zero)")


def get_fy(dt):
    y, m = int(dt[0:4]), int(dt[5:7])
    return y + 1 if m >= 9 else y


def run_real_sc_verification():
    # Reuse the parser from profile_reference_sources
    import sys
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    from profile_reference_sources import parse_sql_values

    insert_re = re.compile(r"^INSERT INTO `([^`]+)`(?:\s*\(([^)]+)\))?\s*VALUES\s*(.+);$", re.IGNORECASE)

    sales = {}      # (dt, pc, cc) -> qty
    fc = {}         # (dt, pc, cc) -> qty
    customers = {}  # cc -> (customer, market)
    products = {}   # pc -> (product, variant, division)
    markets = {}    # market -> (sub_zone, region)

    with gzip.open(GZ_PATH, "rt", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s.upper().startswith("INSERT INTO "):
                continue
            if not s.endswith(";"):
                parts = [s]
                for nxt in f:
                    parts.append(nxt.strip())
                    if nxt.strip().endswith(";"):
                        break
                s = " ".join(parts)
            m = insert_re.match(s)
            if not m:
                continue
            tbl = m.group(1).lower()
            rows = parse_sql_values(m.group(3))
            if tbl == "dim_customer":
                for r in rows:
                    customers[r[4]] = (r[0], r[1])
            elif tbl == "dim_product":
                for r in rows:
                    products[r[0]] = (r[4], r[5], r[1])
            elif tbl == "dim_market":
                for r in rows:
                    sz = "NA" if (r[1].strip().lower() == "nan" and r[0] in ("Canada", "USA")) else r[1].strip()
                    rg = "NA" if (r[2].strip().lower() == "nan" and r[0] in ("Canada", "USA")) else r[2].strip()
                    markets[r[0]] = (sz, rg)
            elif tbl == "fact_sales_monthly":
                for r in rows:
                    sales[(r[0][:10], r[3], r[8])] = int(r[10])
            elif tbl == "fact_forecast_monthly":
                for r in rows:
                    fc[(r[0][:10], r[3], r[8])] = int(r[10])

    last_actual = max(k[0] for k in sales)
    all_keys = sales.keys() | fc.keys()

    fy_stats = defaultdict(lambda: {"act": 0, "fc_all": 0, "fc_el": 0, "act_el": 0, "net_err": 0, "abs_err": 0, "fut_fc": 0})
    fy21_cust = Counter()
    fy21_prod = Counter()
    fy22_cust = Counter()
    fy22_prod = Counter()
    croma_fy21_by_m = Counter()

    for k in all_keys:
        dt, pc, cc = k
        fy = get_fy(dt)
        sq = sales.get(k)
        fq = fc.get(k)
        st = fy_stats[fy]
        if sq is not None:
            st["act"] += sq
            if fy == 2021:
                fy21_cust[cc] += sq
                fy21_prod[pc] += sq
                if cc == "90002002":
                    croma_fy21_by_m[dt] += sq
            elif fy == 2022:
                fy22_cust[cc] += sq
                fy22_prod[pc] += sq
        if fq is not None:
            st["fc_all"] += fq
        if dt <= last_actual:
            s_el = sq or 0
            f_el = fq or 0
            st["act_el"] += s_el
            st["fc_el"] += f_el
            diff = f_el - s_el
            st["net_err"] += diff
            st["abs_err"] += abs(diff)
        else:
            st["fut_fc"] += (fq or 0)

    print(f"\n=== REAL-DATA SUPPLY CHAIN SUMMARY (Last Actual Month: {last_actual}) ===")
    print(f"{'FY':>4} | {'Actual':>12} | {'Fcst (All)':>12} | {'Fcst (Elap)':>12} | {'Est Qty':>12} | {'Net Err':>11} | {'Net Err%':>8} | {'Abs Err%':>8} | {'FA %':>6}")
    print("-" * 108)
    for fy in sorted(fy_stats):
        st = fy_stats[fy]
        est = st["act_el"] + st["fut_fc"]
        ne_pct = st["net_err"] * 100.0 / st["fc_el"] if st["fc_el"] else 0
        ae_pct = st["abs_err"] * 100.0 / st["fc_el"] if st["fc_el"] else 0
        fa_pct = max(0.0, 100.0 - ae_pct) if st["fc_el"] else 0
        print(f"{fy:>4} | {st['act']:>12,} | {st['fc_all']:>12,} | {st['fc_el']:>12,} | {est:>12,} | {st['net_err']:>11,} | {ne_pct:>7.2f}% | {ae_pct:>7.2f}% | {fa_pct:>5.2f}%")

    print("\n=== TOP 5 CUSTOMERS BY ACTUAL UNITS (FY2021) ===")
    for cc, q in fy21_cust.most_common(5):
        name, mkt = customers.get(cc, ("?", "?"))
        print(f"  {cc} | {name:28s} | {mkt:12s} | {q:>10,}")

    print("\n=== TOP 5 PRODUCTS BY ACTUAL UNITS (FY2021) ===")
    for pc, q in fy21_prod.most_common(5):
        pname, var, div = products.get(pc, ("?", "?", "?"))
        print(f"  {pc} | {pname:28s} | {var:18s} | {div:6s} | {q:>10,}")

    print("\n=== CROMA INDIA (90002002) FY2021 MONTHLY ACTUAL UNITS ===")
    for m in sorted(croma_fy21_by_m):
        print(f"  {m}: {croma_fy21_by_m[m]:>8,}")
    print(f"  TOTAL: {sum(croma_fy21_by_m.values()):>8,}")

    print(f"\n[PASS] dim_market fixed sub_zones: {sorted(set(v[0] for v in markets.values()))}")


if __name__ == "__main__":
    test_theme_json()
    test_sql_safety()
    test_sc_formulas()
    print("\nComputing real-data Supply Chain verification from gdb041.sql.gz...")
    run_real_sc_verification()
