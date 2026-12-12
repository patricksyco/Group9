"""
setup_metabase.py - builds the Group 9 Library DW dashboards in Metabase (open-source, web-based)
entirely through Metabase's REST API, so the result is reproducible.

What it does
  1. copies the warehouse (03_Database_Files/library_dw.db) to a Metabase snapshot, so Metabase never
     locks the file that the ETL rebuilds;
  2. completes Metabase's first-run setup (local admin account) or logs in;
  3. connects the snapshot as an SQLite database and syncs it;
  4. creates a "Group 9 - Library DW" collection with native-SQL questions;
  5. creates four dashboards (Executive, Department, Operational, OLAP & Analytics) with drop-down filters;
  6. enables public links (read-only, no login) and writes them to metabase_links.json.

Usage (Metabase must be running, see start_metabase.ps1):
    python setup_metabase.py                 # first build
    python setup_metabase.py --refresh       # after an ETL run: re-copy the data and re-sync
"""
from __future__ import annotations

import argparse
import json
import secrets
import shutil
import sqlite3
import sys
import time
import uuid
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
PKG = HERE.parents[1]
WAREHOUSE = PKG / "03_Database_Files" / "library_dw.db"
TOOLS = Path(r"D:\Bachelors\Data Mining\tools\metabase")
SNAPSHOT = TOOLS / "data" / "library_dw_snapshot.db"
LOGIN_FILE = TOOLS / "admin_login.json"          # local test credentials - kept outside the repository
URL = "http://localhost:3000"
GROUP = "Group 9"
MEMBERS = "HAKIZIMANA Daniel (26RP00437) · MUHIZI SHYAKA Patrick (26RP20491) · NIKUZWE Marie Mercie (26RP00265)"
DB_NAME = "Library DW - Group 9"
COLLECTION = "Group 9 - Library DW"
BLUE, ORANGE, AQUA, VIOLET, RED = "#257de0", "#f47230", "#00b894", "#6a4ce2", "#dc3c3d"
DEPTS = ["Computer Science", "Engineering", "Business", "Health Sciences", "Education", "Arts & Humanities"]
DEPT_COLORS = dict(zip(DEPTS, ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]))

S = requests.Session()


# ----------------------------------------------------------------------------- api helpers
def api(method, path, **kw):
    r = S.request(method, URL + "/api" + path, timeout=120, **kw)
    if r.status_code >= 400:
        raise RuntimeError(f"{method} {path} -> {r.status_code}: {r.text[:400]}")
    return r.json() if r.text and r.headers.get("content-type", "").startswith("application/json") else r.text


def login():
    props = api("GET", "/session/properties")
    if props.get("setup-token") and not props.get("has-user-setup"):
        cred = {"email": "admin@group9.local", "password": "G9-" + secrets.token_urlsafe(12)}
        LOGIN_FILE.write_text(json.dumps(cred, indent=1))
        res = api("POST", "/setup", json={
            "token": props["setup-token"],
            "user": {"first_name": "Group 9", "last_name": "Admin", "email": cred["email"],
                     "password": cred["password"], "site_name": "Library DW - Group 9"},
            "prefs": {"site_name": "Library DW - Group 9", "site_locale": "en", "allow_tracking": False}})
        sid = res["id"]
        print("Metabase first-run setup done; local admin login saved to", LOGIN_FILE)
    else:
        cred = json.loads(LOGIN_FILE.read_text())
        sid = api("POST", "/session", json={"username": cred["email"], "password": cred["password"]})["id"]
    S.headers["X-Metabase-Session"] = sid


def snapshot():
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(WAREHOUSE)
    dst = sqlite3.connect(SNAPSHOT)
    src.backup(dst)                         # consistent copy even if the ETL is running
    dst.close()
    src.close()


def database_id():
    dbs = api("GET", "/database")
    dbs = dbs["data"] if isinstance(dbs, dict) else dbs
    for d in dbs:
        if d["name"] == DB_NAME:
            return d["id"]
    d = api("POST", "/database", json={"engine": "sqlite", "name": DB_NAME, "details": {"db": str(SNAPSHOT)},
                                      "is_full_sync": True})
    return d["id"]


def sync(db):
    api("POST", f"/database/{db}/sync_schema")
    for _ in range(60):
        meta = api("GET", f"/database/{db}/metadata")
        if len(meta.get("tables", [])) >= 15:
            return
        time.sleep(2)


def collection_id():
    for c in api("GET", "/collection"):
        if c.get("name") == COLLECTION and not c.get("archived"):
            return c["id"]
    return api("POST", "/collection", json={"name": COLLECTION,
                                           "description": f"{GROUP} - University Library Analytics DW"})["id"]


# ----------------------------------------------------------------------------- content
def tag(name, display, typ, default):
    return {name: {"id": str(uuid.uuid4()), "name": name, "display-name": display, "type": typ,
                   "default": default, "required": True}}


def card(db, coll, name, sql, display, viz=None, tags=None, description=None):
    return api("POST", "/card", json={
        "name": name, "display": display, "collection_id": coll, "description": description,
        "dataset_query": {"type": "native", "database": db, "native": {"query": sql, "template-tags": tags or {}}},
        "visualization_settings": viz or {}})["id"]


def series(cols, colors, titles=None):
    return {c: {"color": col, **({"title": titles[i]} if titles else {})} for i, (c, col) in enumerate(zip(cols, colors))}


def graph(dim, metrics, colors, titles=None, x=None, y=None, values=False, stacked=False):
    v = {"graph.dimensions": [dim], "graph.metrics": metrics, "series_settings": series(metrics, colors, titles),
         "graph.show_values": values, "graph.x_axis.title_text": x or "", "graph.y_axis.title_text": y or ""}
    if stacked:
        v["stackable.stack_type"] = "stacked"
    return v


def text(md, row, col, w, h, n):
    return {"id": -1000 - n, "card_id": None, "row": row, "col": col, "size_x": w, "size_y": h,
            "parameter_mappings": [], "series": [],
            "visualization_settings": {"virtual_card": {"name": None, "display": "text", "visualization_settings": {},
                                                        "dataset_query": {}, "archived": False}, "text": md}}


def dashboard(coll, name, description, params, items):
    """items: (card_id | text dict, row, col, w, h, {param_slug: template_tag})"""
    d = api("POST", "/dashboard", json={"name": name, "description": description, "collection_id": coll,
                                        "parameters": params})
    dashcards = []
    for i, it in enumerate(items):
        if isinstance(it[0], dict):
            dashcards.append(it[0])
            continue
        cid, row, col, w, h, maps = it
        row += 2                                   # header card is 4 rows high, content starts at row 4
        dashcards.append({"id": -(i + 1), "card_id": cid, "row": row, "col": col, "size_x": w, "size_y": h,
                          "series": [], "visualization_settings": {},
                          "parameter_mappings": [{"parameter_id": p["id"], "card_id": cid,
                                                  "target": ["variable", ["template-tag", maps[p["slug"]]]]}
                                                 for p in params if p["slug"] in maps]})
    api("PUT", f"/dashboard/{d['id']}", json={"dashcards": dashcards, "parameters": params})
    return d["id"]


def param(pid, name, slug, typ, default, values):
    return {"id": pid, "name": name, "slug": slug, "type": typ, "sectionId": "string" if typ.startswith("string") else "number",
            "default": [default], "values_query_type": "list", "values_source_type": "static-list",
            "values_source_config": {"values": [[v] for v in values]}}


def header(title, subtitle, n):
    return text(f"## {title}\n**{GROUP}:** {MEMBERS} · Rwanda Polytechnic - Huye College\n\n{subtitle}", 0, 0, 24, 4, n)


def build(db, coll):
    w = sqlite3.connect(SNAPSHOT)
    last_month = w.execute("SELECT MAX(month_label) FROM v_usage_cube").fetchone()[0]
    years = [r[0] for r in w.execute("SELECT DISTINCT year_num FROM v_usage_cube ORDER BY 1")]
    months = [r[0] for r in w.execute("SELECT DISTINCT month_label FROM v_usage_cube ORDER BY 1 DESC")]
    w.close()
    last_year, last_m = years[-1], int(last_month[5:])
    YEAR = tag("year", "Year", "number", str(last_year))
    DEPT = tag("department", "Department", "text", "Engineering")
    MONTH = tag("month", "Month", "text", last_month)
    SVC = ("SUM(CASE WHEN service_type='Physical Loan' THEN activity_count ELSE 0 END) AS physical_loans, "
           "SUM(CASE WHEN service_type='Digital Download' THEN activity_count ELSE 0 END) AS digital_downloads, "
           "SUM(CASE WHEN service_type='Room Booking' THEN activity_count ELSE 0 END) AS room_bookings")

    # ---------------- 1 Executive
    ytd = f"month_num <= (SELECT MAX(month_num) FROM v_usage_cube WHERE year_num = (SELECT MAX(year_num) FROM v_usage_cube))"
    k = {}
    for key, label, expr in [("loans", "Physical loans (Jan to latest month)", "SUM(CASE WHEN service_type='Physical Loan' THEN activity_count ELSE 0 END)"),
                             ("dl", "Digital downloads (Jan to latest month)", "SUM(CASE WHEN service_type='Digital Download' THEN activity_count ELSE 0 END)"),
                             ("bk", "Room bookings (Jan to latest month)", "SUM(CASE WHEN service_type='Room Booking' THEN activity_count ELSE 0 END)"),
                             ("hrs", "Room hours booked (Jan to latest month)", "ROUND(SUM(CASE WHEN service_type='Room Booking' THEN usage_hours ELSE 0 END))")]:
        k[key] = card(db, coll, label, f"SELECT {expr} AS value FROM v_usage_cube WHERE year_num = {{{{year}}}} AND {ytd}",
                      "scalar", {"scalar.compact_primary_number": False}, YEAR)
    yoy = card(db, coll, "Change vs same months of the previous year", f"""
WITH y AS (SELECT year_num, {SVC} FROM v_usage_cube WHERE {ytd} AND year_num IN ({{{{year}}}}, {{{{year}}}} - 1) GROUP BY year_num)
SELECT 'Physical loans' AS service, MAX(CASE WHEN year_num={{{{year}}}} THEN physical_loans END) AS this_year,
       MAX(CASE WHEN year_num={{{{year}}}}-1 THEN physical_loans END) AS previous_year FROM y
UNION ALL SELECT 'Digital downloads', MAX(CASE WHEN year_num={{{{year}}}} THEN digital_downloads END),
       MAX(CASE WHEN year_num={{{{year}}}}-1 THEN digital_downloads END) FROM y
UNION ALL SELECT 'Room bookings', MAX(CASE WHEN year_num={{{{year}}}} THEN room_bookings END),
       MAX(CASE WHEN year_num={{{{year}}}}-1 THEN room_bookings END) FROM y""".replace("this_year, \n", "this_year,\n"),
               "table", {"table.column_formatting": []}, YEAR)
    # change % column is computed in a wrapping query so it shows as a percentage
    api("PUT", f"/card/{yoy}", json={"dataset_query": {"type": "native", "database": db, "native": {"template-tags": YEAR, "query": f"""
WITH y AS (SELECT year_num, {SVC} FROM v_usage_cube WHERE {ytd} AND year_num IN ({{{{year}}}}, {{{{year}}}} - 1) GROUP BY year_num),
t AS (
  SELECT 'Physical loans' AS service, MAX(CASE WHEN year_num={{{{year}}}} THEN physical_loans END) AS this_year,
         MAX(CASE WHEN year_num={{{{year}}}}-1 THEN physical_loans END) AS previous_year FROM y
  UNION ALL SELECT 'Digital downloads', MAX(CASE WHEN year_num={{{{year}}}} THEN digital_downloads END),
         MAX(CASE WHEN year_num={{{{year}}}}-1 THEN digital_downloads END) FROM y
  UNION ALL SELECT 'Room bookings', MAX(CASE WHEN year_num={{{{year}}}} THEN room_bookings END),
         MAX(CASE WHEN year_num={{{{year}}}}-1 THEN room_bookings END) FROM y)
SELECT service, this_year, previous_year, ROUND(1.0 * this_year / previous_year - 1, 3) AS change FROM t"""}},
        "visualization_settings": {"column_settings": {'["name","change"]': {"number_style": "percent", "decimals": 1, "column_title": "Change"},
                                                       '["name","service"]': {"column_title": "Service"},
                                                       '["name","this_year"]': {"column_title": "Selected year"},
                                                       '["name","previous_year"]': {"column_title": "Previous year"}},
                                   "table.column_formatting": [{"columns": ["change"], "type": "single", "operator": "<",
                                                                "value": 0, "color": "#dc3c3d", "highlight_row": False},
                                                               {"columns": ["change"], "type": "single", "operator": ">",
                                                                "value": 0, "color": "#0aac23", "highlight_row": False}]}})
    monthly_sql = f"SELECT month_label, {SVC} FROM v_usage_cube GROUP BY month_label ORDER BY month_label"
    m_loans = card(db, coll, "Physical loans per month", monthly_sql, "line",
                   graph("month_label", ["physical_loans"], [BLUE], ["Physical loans"], "Month", "Loans"))
    m_dl = card(db, coll, "Digital downloads per month", monthly_sql, "line",
                graph("month_label", ["digital_downloads"], [ORANGE], ["Digital downloads"], "Month", "Downloads"))
    m_bk = card(db, coll, "Room bookings per month", monthly_sql, "line",
                graph("month_label", ["room_bookings"], [AQUA], ["Room bookings"], "Month", "Bookings"))
    share = card(db, coll, "Department share of all activity (selected year)",
                 "SELECT department_name, SUM(activity_count) AS activity FROM v_usage_cube "
                 "WHERE department_code <> 'UNK' AND year_num = {{year}} GROUP BY department_name ORDER BY activity DESC",
                 "pie", {"pie.dimension": "department_name", "pie.metric": "activity", "pie.colors": DEPT_COLORS,
                         "pie.show_legend": True, "pie.percent_visibility": "inside"}, YEAR)
    dpl = card(db, coll, "Digital downloads per physical loan (Jan to latest month)", f"""
SELECT CAST(year_num AS TEXT) AS year,
       ROUND(1.0 * SUM(CASE WHEN service_type='Digital Download' THEN activity_count ELSE 0 END)
             / SUM(CASE WHEN service_type='Physical Loan' THEN activity_count ELSE 0 END), 1) AS downloads_per_loan
FROM v_usage_cube WHERE {ytd} GROUP BY year_num ORDER BY year_num""", "bar",
               graph("year", ["downloads_per_loan"], [ORANGE], ["Downloads per loan"], "Year", "", values=True))
    p_year = param("year", "Year", "year", "number/=", last_year, years)
    d_exec = dashboard(coll, "1. Executive dashboard - Library Director",
                       "Year-to-date KPIs vs last year, monthly trends, department share", [p_year], [
        (header("Executive dashboard - University Library", f"Data loaded to **{last_month}**. Choose a **Year** above; "
                "KPIs cover January to the latest loaded month and compare with the same months of the previous year.", 1),),
        (k["loans"], 2, 0, 6, 3, {"year": "year"}), (k["dl"], 2, 6, 6, 3, {"year": "year"}),
        (k["bk"], 2, 12, 6, 3, {"year": "year"}), (k["hrs"], 2, 18, 6, 3, {"year": "year"}),
        (m_loans, 5, 0, 8, 6, {}), (m_dl, 5, 8, 8, 6, {}), (m_bk, 5, 16, 8, 6, {}),
        (share, 11, 0, 7, 7, {"year": "year"}), (dpl, 11, 7, 6, 7, {}), (yoy, 11, 13, 11, 7, {"year": "year"}),
    ])

    # ---------------- 2 Department
    dsel = "department_name = {{department}} AND year_num = {{year}}"
    dk = {}
    for key, label, expr in [("loans", "Physical loans", "SUM(CASE WHEN service_type='Physical Loan' THEN activity_count ELSE 0 END)"),
                             ("dl", "Digital downloads", "SUM(CASE WHEN service_type='Digital Download' THEN activity_count ELSE 0 END)"),
                             ("bk", "Room bookings", "SUM(CASE WHEN service_type='Room Booking' THEN activity_count ELSE 0 END)")]:
        dk[key] = card(db, coll, f"{label} - selected department and year",
                       f"SELECT {expr} AS value FROM v_usage_cube WHERE {dsel}", "scalar", {}, {**DEPT, **YEAR})
    dk["days"] = card(db, coll, "Average loan days (returned loans) - selected department and year",
                      "SELECT ROUND(AVG(loan_duration_days), 1) AS avg_loan_days FROM v_loan_detail "
                      "WHERE is_returned = 1 AND department_name = {{department}} AND year_num = {{year}}", "scalar", {},
                      {**DEPT, **YEAR})
    dmon = f"SELECT month_num, month_name, {SVC} FROM v_usage_cube WHERE {dsel} GROUP BY month_num, month_name ORDER BY month_num"
    dm = [card(db, coll, f"{t} by month - selected department", dmon, "bar",
               graph("month_name", [c], [col], [t], "Month", "", values=False), {**DEPT, **YEAR})
          for t, c, col in [("Loans", "physical_loans", BLUE), ("Downloads", "digital_downloads", ORANGE),
                            ("Room bookings", "room_bookings", AQUA)]]
    pivot = card(db, coll, "Pivot: resource usage by department (selected year)", """
SELECT dp.department_name AS department,
  SUM(CASE WHEN x.r='E-book' THEN x.q ELSE 0 END) AS "E-book", SUM(CASE WHEN x.r='Journal' THEN x.q ELSE 0 END) AS "Journal",
  SUM(CASE WHEN x.r='Article' THEN x.q ELSE 0 END) AS "Article", SUM(CASE WHEN x.r='Textbook' THEN x.q ELSE 0 END) AS "Textbook loans",
  SUM(CASE WHEN x.r='Reference' THEN x.q ELSE 0 END) AS "Reference loans",
  SUM(CASE WHEN x.r='Research Monograph' THEN x.q ELSE 0 END) AS "Monograph loans",
  SUM(CASE WHEN x.r='Fiction' THEN x.q ELSE 0 END) AS "Fiction loans"
FROM (SELECT f.department_key, f.date_key d, r.resource_type r, f.download_count q FROM fact_digital_usage f
        JOIN dim_resource r ON r.resource_key = f.resource_key
      UNION ALL SELECT f.department_key, f.checkout_date_key, b.book_category, 1 FROM fact_book_loan f
        JOIN dim_book b ON b.book_key = f.book_key) x
JOIN dim_department dp ON dp.department_key = x.department_key
JOIN dim_date dd ON dd.date_key = x.d
WHERE dp.department_code <> 'UNK' AND dd.year_num = {{year}}
GROUP BY dp.department_name ORDER BY dp.department_name""", "table",
                 {"table.column_formatting": [{"columns": [c], "type": "range", "colors": ["#ffffff", BLUE],
                                               "min_type": None, "max_type": None, "highlight_row": False}
                                              for c in ["E-book", "Journal", "Article", "Textbook loans", "Reference loans",
                                                        "Monograph loans", "Fiction loans"]]}, YEAR)
    rank = card(db, coll, "Ranking: activity per registered student (selected year)", """
WITH u AS (SELECT department_name, SUM(activity_count) AS act FROM v_usage_cube
           WHERE department_code <> 'UNK' AND year_num = {{year}} GROUP BY department_name),
s AS (SELECT dp.department_name, COUNT(*) AS n FROM dim_student st JOIN dim_department dp ON dp.department_key = st.department_key
      WHERE st.is_current = 1 AND st.record_source = 'REGISTRAR' GROUP BY dp.department_name)
SELECT u.department_name, ROUND(1.0 * u.act / s.n, 1) AS activity_per_student FROM u JOIN s ON s.department_name = u.department_name
ORDER BY activity_per_student DESC""", "row", graph("department_name", ["activity_per_student"], [VIOLET],
                                                     ["Activity per student"], "", "", values=True), YEAR)
    p_dept = param("department", "Department", "department", "string/=", "Engineering", DEPTS)
    both = {"department": "department", "year": "year"}
    d_dept = dashboard(coll, "2. Department dashboard - heads of department",
                       "Choose a department and a year", [p_dept, p_year], [
        (header("Department dashboard - library usage by academic unit",
                "Choose a **Department** and a **Year** above. The pivot and ranking compare all departments.", 2),),
        (dk["loans"], 2, 0, 6, 3, both), (dk["dl"], 2, 6, 6, 3, both), (dk["bk"], 2, 12, 6, 3, both),
        (dk["days"], 2, 18, 6, 3, both),
        (dm[0], 5, 0, 8, 6, both), (dm[1], 5, 8, 8, 6, both), (dm[2], 5, 16, 8, 6, both),
        (pivot, 11, 0, 24, 8, {"year": "year"}), (rank, 19, 0, 12, 7, {"year": "year"}),
    ])

    # ---------------- 3 Operational
    ok = {}
    for key, label, expr in [("loans", "Loans this month", "SUM(CASE WHEN service_type='Physical Loan' THEN activity_count ELSE 0 END)"),
                             ("dl", "Downloads this month", "SUM(CASE WHEN service_type='Digital Download' THEN activity_count ELSE 0 END)"),
                             ("bk", "Room bookings this month", "SUM(CASE WHEN service_type='Room Booking' THEN activity_count ELSE 0 END)"),
                             ("hrs", "Room hours booked this month", "ROUND(SUM(CASE WHEN service_type='Room Booking' THEN usage_hours ELSE 0 END))")]:
        ok[key] = card(db, coll, label, f"SELECT {expr} AS value FROM v_usage_cube WHERE month_label = {{{{month}}}}",
                       "scalar", {}, MONTH)
    daily = card(db, coll, "Daily room bookings and loans (selected month)", """
SELECT day_of_month AS day,
  SUM(CASE WHEN service_type='Room Booking' THEN activity_count ELSE 0 END) AS room_bookings,
  SUM(CASE WHEN service_type='Physical Loan' THEN activity_count ELSE 0 END) AS physical_loans
FROM v_usage_cube c JOIN dim_date d USING (date_key)
WHERE c.month_label = {{month}} GROUP BY day_of_month ORDER BY day_of_month""", "bar",
                 graph("day", ["room_bookings", "physical_loans"], [AQUA, BLUE], ["Room bookings", "Loans"], "Day of month", ""),
                 MONTH)
    heat = card(db, coll, "Peak times: bookings by day and part of day (selected month)", """
SELECT d.day_of_week AS n, d.day_name AS day,
  SUM(CASE WHEN t.day_part='Morning' THEN 1 ELSE 0 END) AS "Morning",
  SUM(CASE WHEN t.day_part='Afternoon' THEN 1 ELSE 0 END) AS "Afternoon",
  SUM(CASE WHEN t.day_part='Evening' THEN 1 ELSE 0 END) AS "Evening"
FROM fact_room_booking f JOIN dim_date d ON d.date_key = f.date_key JOIN dim_time_slot t ON t.time_slot_key = f.time_slot_key
WHERE d.month_label = {{month}} GROUP BY d.day_of_week, d.day_name ORDER BY d.day_of_week""", "table",
                {"table.columns": [{"name": "n", "enabled": False}, {"name": "day", "enabled": True},
                                   {"name": "Morning", "enabled": True}, {"name": "Afternoon", "enabled": True},
                                   {"name": "Evening", "enabled": True}],
                 "table.column_formatting": [{"columns": ["Morning", "Afternoon", "Evening"], "type": "range",
                                              "colors": ["#ffffff", BLUE], "min_type": None, "max_type": None,
                                              "highlight_row": False}]}, MONTH)
    util = card(db, coll, "Room utilisation % (selected month)", """
SELECT r.room_number || ' ' || r.room_type AS room,
  ROUND(100.0 * SUM(f.duration_hours) / (12 * (SELECT COUNT(*) FROM dim_date WHERE month_label = {{month}})), 1) AS utilisation_pct
FROM fact_room_booking f JOIN dim_room r ON r.room_key = f.room_key JOIN dim_date d ON d.date_key = f.date_key
WHERE d.month_label = {{month}} GROUP BY r.room_number, r.room_type ORDER BY utilisation_pct DESC""", "row",
                graph("room", ["utilisation_pct"], [AQUA], ["Utilisation %"], "", "", values=True), MONTH)
    overdue = card(db, coll, "Books overdue > 28 days (current)", """
SELECT dp.department_name, SUM(f.is_overdue) AS overdue FROM fact_book_loan f
JOIN dim_department dp ON dp.department_key = f.department_key WHERE f.is_returned = 0
GROUP BY dp.department_name ORDER BY overdue DESC""", "row",
                   graph("department_name", ["overdue"], [RED], ["Overdue"], "", "", values=True))
    etl = card(db, coll, "Data-load health (ETL batches)", "SELECT batch_id, load_mode, started_at, status, rows_loaded, "
               "rows_rejected FROM etl_batch_log ORDER BY batch_id DESC", "table",
               {"table.column_formatting": [{"columns": ["status"], "type": "single", "operator": "=", "value": "SUCCESS",
                                             "color": "#0aac23", "highlight_row": False},
                                            {"columns": ["status"], "type": "single", "operator": "=", "value": "FAILED",
                                             "color": "#dc3c3d", "highlight_row": False}]})
    p_month = param("month", "Month", "month", "string/=", last_month, months)
    mm = {"month": "month"}
    d_ops = dashboard(coll, "3. Operational dashboard - library staff", "Choose a month", [p_month], [
        (header("Operational dashboard - daily library operations", "Choose a **Month** above.", 3),),
        (ok["loans"], 2, 0, 6, 3, mm), (ok["dl"], 2, 6, 6, 3, mm), (ok["bk"], 2, 12, 6, 3, mm), (ok["hrs"], 2, 18, 6, 3, mm),
        (daily, 5, 0, 15, 8, mm), (heat, 5, 15, 9, 8, mm),
        (util, 13, 0, 12, 8, mm), (overdue, 13, 12, 12, 8, {}), (etl, 21, 0, 24, 4, {}),
    ])

    # ---------------- 4 OLAP & analytics (business questions)
    sys.path.insert(0, str(PKG / "05_Analytics_Package"))
    import run_analytics  # noqa: E402
    Q = {q["id"]: q for q in run_analytics.load_queries()}
    def qcard(qid, display, viz=None):
        return card(db, coll, f"{qid} - {Q[qid]['title']}", Q[qid]["sql"], display, viz, description=Q[qid]["purpose"][:900])
    c_drill = card(db, coll, "Drill-down: room bookings by quarter (2025)", Q["Q09"]["sql"], "bar",
                   graph("quarter_label", ["room_bookings"], [AQUA], ["Room bookings"], "2025 quarter", "", values=True))
    c_rooms = qcard("Q18", "row", {**graph("room_number", ["utilisation_pct"], [AQUA], ["Utilisation %"], "", "", values=True),
                                   "graph.max_categories_enabled": True, "graph.max_categories": 20})
    c_slots = qcard("Q04", "bar", graph("slot_label", ["bookings"], [AQUA], ["Bookings"], "Time slot", "", values=True))
    c_books = qcard("Q05", "row", graph("title", ["times_borrowed"], [BLUE], ["Times borrowed"], "", "", values=True))
    c_jour = qcard("Q06", "row", graph("resource_title", ["downloads"], [ORANGE], ["Downloads"], "", "", values=True))
    c_anom = qcard("Q22", "line", graph("week_start", ["sessions", "expected_sessions"], [ORANGE, "#9c9c9c"],
                                        ["Actual sessions", "Expected (same week, other years)"], "Week", "Sessions"))
    c_ugpg = qcard("Q16", "table")
    c_yoy = qcard("Q17", "table", {"column_settings": {'["name","year_num"]': {"number_separators": ".", "column_title": "Year"}}})
    c_dept = qcard("Q02", "table")
    d_olap = dashboard(coll, "4. OLAP and analytics - business questions",
                       "Drill-down, peak times, popular resources, rooms, UG vs graduate, anomalies", [], [
        (header("OLAP and analytics - business questions", "Answers to the brief's business questions "
                "(query ids refer to 05_Analytics_Package/business_queries.sql).", 4),),
        (c_dept, 2, 0, 24, 7, {}),
        (c_drill, 9, 0, 8, 9, {}), (c_slots, 9, 8, 8, 9, {}), (c_rooms, 9, 16, 8, 9, {}),
        (c_books, 18, 0, 12, 7, {}), (c_jour, 18, 12, 12, 7, {}),
        (c_anom, 25, 0, 24, 6, {}),
        (c_ugpg, 31, 0, 24, 4, {}), (c_yoy, 35, 0, 24, 5, {}),
    ])
    return {"executive": d_exec, "department": d_dept, "operational": d_ops, "olap": d_olap}


def publish(dashboards):
    api("PUT", "/setting/enable-public-sharing", json={"value": True})
    links = {}
    for name, did in dashboards.items():
        res = api("POST", f"/dashboard/{did}/public_link")
        links[name] = {"id": did, "app_url": f"{URL}/dashboard/{did}", "public_url": f"{URL}/public/dashboard/{res['uuid']}"}
    (HERE / "metabase_links.json").write_text(json.dumps(links, indent=1))
    return links


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-copy the warehouse and re-sync only")
    a = ap.parse_args()
    snapshot()
    login()
    db = database_id()
    sync(db)
    if a.refresh:
        print("Snapshot refreshed and Metabase re-synced.")
        return
    coll = collection_id()
    for c in api("GET", f"/collection/{coll}/items").get("data", []):     # rebuild cleanly
        if c["model"] in ("card", "dashboard"):
            api("PUT", f"/{c['model']}/{c['id']}", json={"archived": True})
    boards = build(db, coll)
    links = publish(boards)
    print(json.dumps(links, indent=1))


if __name__ == "__main__":
    main()
