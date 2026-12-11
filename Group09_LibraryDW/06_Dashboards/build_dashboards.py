"""
build_dashboards.py - builds the three interactive Excel dashboards (+ a JPG snapshot of each)
straight from the warehouse.

    executive_dashboard.xlsx    Library Director: KPIs, year-over-year, trends, department share
    department_dashboard.xlsx   Heads of department: pick a department and a year
    operational_dashboard.xlsx  Library staff: pick a month - daily activity, peak times, rooms,
                                overdue books, data-load health

Interactivity is native Excel: drop-down selectors (data validation) drive SUMIFS formulas,
and the charts are bound to those formula ranges, so they redraw when the selection changes.
No macros, so the files open safely in Excel, LibreOffice and Google Sheets.
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "05_Analytics_Package"))
import chart_style as cs  # noqa: E402
import office_style as OS  # noqa: E402

DB = HERE.parent / "03_Database_Files" / "library_dw.db"
plt = cs.plt
NAVY, BLUE, ORANGE, AQUA = "#0e3d7e", cs.SERIES[0], cs.SERIES[1], cs.SERIES[2]


def fmt(wb):
    f = {}
    f["title"] = wb.add_format({"bold": True, "font_size": 20, "font_color": NAVY})
    f["sub"] = wb.add_format({"italic": True, "font_color": "#666666"})
    f["label"] = wb.add_format({"bold": True, "font_color": "#666666", "font_size": 9, "bg_color": "#f4f8fe",
                                "top": 2, "top_color": BLUE})
    f["kpi"] = wb.add_format({"bold": True, "font_size": 22, "num_format": "#,##0", "bg_color": "#f4f8fe"})
    f["delta"] = wb.add_format({"font_size": 9, "num_format": '+0.0%" vs prev.";-0.0%" vs prev.";0.0%',
                                "bg_color": "#f4f8fe", "font_color": "#444444"})
    f["sel"] = wb.add_format({"bold": True, "bg_color": "#fff2cc", "border": 2, "border_color": "#f2a600",
                              "font_size": 12, "align": "center"})
    f["hdr"] = wb.add_format({"bold": True, "bg_color": NAVY, "font_color": "white", "border": 1, "text_wrap": True,
                              "valign": "vcenter"})
    f["int"] = wb.add_format({"num_format": "#,##0", "border": 1, "border_color": "#dddddd"})
    f["dec"] = wb.add_format({"num_format": "#,##0.0", "border": 1, "border_color": "#dddddd"})
    f["pct"] = wb.add_format({"num_format": "0.0%", "border": 1, "border_color": "#dddddd"})
    f["txt"] = wb.add_format({"border": 1, "border_color": "#dddddd"})
    f["note"] = wb.add_format({"text_wrap": True, "valign": "top", "font_color": "#333333"})
    f["h2"] = wb.add_format({"bold": True, "font_size": 12, "font_color": NAVY, "bottom": 1, "bottom_color": "#bdbdbd"})
    return f


def write_table(ws, df, r, c, f, formats=None):
    for j, col in enumerate(df.columns):
        ws.write(r, c + j, col, f["hdr"])
    for i, row in enumerate(df.itertuples(index=False)):
        for j, v in enumerate(row):
            k = (formats or {}).get(df.columns[j], "int" if isinstance(v, (int, np.integer)) else
                                    ("dec" if isinstance(v, (float, np.floating)) else "txt"))
            if isinstance(v, float) and np.isnan(v):
                v = None
            ws.write(r + 1 + i, c + j, v, f[k])
    return r + 1 + len(df)


def line_chart(wb, sheet, cats, vals, name, color, title, y_title=None):
    ch = wb.add_chart({"type": "line"})
    ch.add_series({"name": name, "categories": f"='{sheet}'!{cats}", "values": f"='{sheet}'!{vals}",
                   "line": {"color": color, "width": 2}})
    ch.set_title({"name": title, "name_font": {"size": 11, "bold": True}})
    ch.set_legend({"none": True})
    ch.set_x_axis({"num_font": {"size": 8, "rotation": -45}, "major_gridlines": {"visible": False}})
    ch.set_y_axis({"num_format": "#,##0", "num_font": {"size": 8}, "major_gridlines": {"visible": True, "line": {"color": "#e6e6e6"}},
                   "name": y_title})
    ch.set_chartarea({"border": {"none": True}})
    return ch


def bar_chart(wb, sheet, cats, vals, name, color, title, horizontal=True):
    ch = wb.add_chart({"type": "bar" if horizontal else "column"})
    ch.add_series({"name": name, "categories": f"='{sheet}'!{cats}", "values": f"='{sheet}'!{vals}",
                   "fill": {"color": color}, "gap": 60, "data_labels": {"value": True, "num_format": "#,##0",
                                                                         "font": {"size": 8}}})
    ch.set_title({"name": title, "name_font": {"size": 11, "bold": True}})
    ch.set_legend({"none": True})
    ax = {"num_format": "#,##0", "num_font": {"size": 8}, "major_gridlines": {"visible": True, "line": {"color": "#e6e6e6"}}}
    if horizontal:
        ch.set_x_axis(ax)
        ch.set_y_axis({"reverse": True, "num_font": {"size": 8}})
    else:
        ch.set_y_axis(ax)
        ch.set_x_axis({"num_font": {"size": 8}})
    ch.set_chartarea({"border": {"none": True}})
    return ch


def to_jpg(fig, path: Path):
    # branding: RP Huye College logo top-right, Group 9 member line under the subtitle
    lax = fig.add_axes([0.76, 0.925, 0.22, 0.065])
    lax.imshow(plt.imread(OS.LOGO))
    lax.axis("off")
    fig.text(0.02, 0.912, OS.MEMBER_LINE, fontsize=9, color=cs.TEXT2)
    png = path.with_suffix(".png")
    fig.savefig(png, dpi=110)
    plt.close(fig)
    Image.open(png).convert("RGB").save(path, quality=92)
    png.unlink()


def kpi_tile(ax, label, value, delta, color):
    ax.axis("off")
    ax.add_patch(plt.Rectangle((0, 0), 1, 1, color="#f4f8fe", transform=ax.transAxes))
    ax.add_patch(plt.Rectangle((0, 0.94), 1, 0.06, color=color, transform=ax.transAxes))
    ax.text(0.06, 0.70, label, fontsize=9.5, color=cs.TEXT2, transform=ax.transAxes)
    ax.text(0.06, 0.30, value, fontsize=20, fontweight="bold", color=cs.TEXT, transform=ax.transAxes)
    if delta is not None:
        ax.text(0.06, 0.08, f"{delta:+.1%} vs same period last year", fontsize=8.5, color=cs.TEXT2, transform=ax.transAxes)


# =============================================================================== data
def load(conn):
    d = {}
    d["monthly"] = pd.read_sql("""
        SELECT year_num AS year, month_num AS month, month_label,
               SUM(CASE WHEN service_type='Physical Loan' THEN activity_count ELSE 0 END) AS loans,
               SUM(CASE WHEN service_type='Digital Download' THEN activity_count ELSE 0 END) AS downloads,
               SUM(CASE WHEN service_type='Room Booking' THEN activity_count ELSE 0 END) AS bookings,
               ROUND(SUM(CASE WHEN service_type='Room Booking' THEN usage_hours ELSE 0 END),1) AS room_hours,
               ROUND(SUM(CASE WHEN service_type='Digital Download' THEN usage_hours ELSE 0 END),1) AS reading_hours
        FROM v_usage_cube GROUP BY year_num, month_num, month_label ORDER BY month_label""", conn)
    d["dept_month"] = pd.read_sql("""
        SELECT department_name AS department, year_num AS year, month_num AS month, month_label,
               SUM(CASE WHEN service_type='Physical Loan' THEN activity_count ELSE 0 END) AS loans,
               SUM(CASE WHEN service_type='Digital Download' THEN activity_count ELSE 0 END) AS downloads,
               SUM(CASE WHEN service_type='Room Booking' THEN activity_count ELSE 0 END) AS bookings
        FROM v_usage_cube WHERE department_code <> 'UNK'
        GROUP BY department_name, year_num, month_num, month_label ORDER BY department_name, month_label""", conn)
    d["dept_res"] = pd.read_sql("""
        SELECT dp.department_name AS department, d.year_num AS year, x.resource, SUM(x.qty) AS qty FROM (
            SELECT f.department_key, f.date_key, r.resource_type AS resource, f.download_count AS qty
            FROM fact_digital_usage f JOIN dim_resource r ON r.resource_key=f.resource_key
            UNION ALL
            SELECT f.department_key, f.checkout_date_key, b.book_category || ' loans', 1
            FROM fact_book_loan f JOIN dim_book b ON b.book_key=f.book_key) x
        JOIN dim_department dp ON dp.department_key=x.department_key JOIN dim_date d ON d.date_key=x.date_key
        WHERE dp.department_code <> 'UNK' GROUP BY 1,2,3""", conn)
    d["dept_loan"] = pd.read_sql("""
        SELECT dp.department_name AS department, d.year_num AS year, b.book_category AS category,
               COUNT(*) AS returned, SUM(f.loan_duration_days) AS total_days, SUM(f.is_overdue) AS overdue
        FROM fact_book_loan f JOIN dim_department dp ON dp.department_key=f.department_key
        JOIN dim_book b ON b.book_key=f.book_key JOIN dim_date d ON d.date_key=f.checkout_date_key
        WHERE f.is_returned=1 GROUP BY 1,2,3""", conn)
    d["daily"] = pd.read_sql("""
        SELECT full_date AS date, month_label, day_name, is_weekend,
               SUM(CASE WHEN service_type='Physical Loan' THEN activity_count ELSE 0 END) AS loans,
               SUM(CASE WHEN service_type='Digital Download' THEN activity_count ELSE 0 END) AS downloads,
               SUM(CASE WHEN service_type='Room Booking' THEN activity_count ELSE 0 END) AS bookings,
               ROUND(SUM(CASE WHEN service_type='Room Booking' THEN usage_hours ELSE 0 END),1) AS room_hours
        FROM v_usage_cube GROUP BY full_date, month_label, day_name, is_weekend ORDER BY full_date""", conn)
    d["slot"] = pd.read_sql("""
        SELECT d.month_label, d.day_of_week, d.day_name, t.day_part, COUNT(*) AS bookings
        FROM fact_room_booking f JOIN dim_date d ON d.date_key=f.date_key
        JOIN dim_time_slot t ON t.time_slot_key=f.time_slot_key GROUP BY 1,2,3,4""", conn)
    d["room"] = pd.read_sql("""
        SELECT d.month_label, r.room_number || ' ' || r.room_type AS room, r.capacity,
               COUNT(*) AS bookings, SUM(f.duration_hours) AS hours
        FROM fact_room_booking f JOIN dim_date d ON d.date_key=f.date_key JOIN dim_room r ON r.room_key=f.room_key
        GROUP BY 1,2,3""", conn)
    d["open_loans"] = pd.read_sql("""
        SELECT dp.department_name AS department, COUNT(*) AS on_loan, SUM(f.is_overdue) AS overdue
        FROM fact_book_loan f JOIN dim_department dp ON dp.department_key=f.department_key
        WHERE f.is_returned=0 GROUP BY 1 ORDER BY 3 DESC""", conn)
    d["batches"] = pd.read_sql("SELECT batch_id, load_mode, started_at, status, rows_extracted, rows_loaded, rows_rejected "
                               "FROM etl_batch_log ORDER BY batch_id", conn)
    d["errors"] = pd.read_sql("SELECT batch_id, source_system, severity, COUNT(*) AS events FROM etl_error_log "
                              "WHERE batch_id=(SELECT MAX(batch_id) FROM etl_batch_log) GROUP BY 1,2,3", conn)
    d["top_books"] = pd.read_sql("""SELECT b.title, COUNT(*) AS loans FROM fact_book_loan f JOIN dim_book b
        ON b.book_key=f.book_key GROUP BY b.title ORDER BY 2 DESC LIMIT 10""", conn)
    return d


# =============================================================================== executive
def executive(d, path: Path):
    m = d["monthly"]
    years = sorted(m.year.unique())
    with pd.ExcelWriter(path, engine="xlsxwriter") as xw:
        wb = xw.book
        f = fmt(wb)
        ws = wb.add_worksheet("Dashboard")
        xw.sheets["Dashboard"] = ws
        m.to_excel(xw, sheet_name="Data", index=False)
        n = len(m) + 1
        dm = d["dept_month"]
        dm.to_excel(xw, sheet_name="DeptData", index=False)
        nd = len(dm) + 1
        lists = wb.add_worksheet("Lists")
        lists.write_column(0, 0, years)
        ws.hide_gridlines(2)
        ws.set_column("A:A", 2)
        ws.set_column("B:P", 11.5)
        ws.write("B1", "Executive Dashboard - University Library", f["title"])
        ws.write("B2", f"Library Director view · data loaded to {m.month_label.iloc[-1]} · "
                       "pick a year in the yellow cell; KPIs compare the same months of the previous year", f["sub"])
        ws.write("B3", OS.MEMBER_LINE, f["sub"])
        OS.add_logo(ws, "N1")
        ws.write("B4", "Year:", wb.add_format({"bold": True, "align": "right"}))
        ws.write("C4", int(years[-1]), f["sel"])
        ws.data_validation("C4", {"validate": "list", "source": f"=Lists!$A$1:$A${len(years)}"})
        ws.write("D4", "months included:", wb.add_format({"align": "right", "font_color": "#666666"}))
        ws.write_formula("E4", f"=IF(C4=MAX(Data!$A$2:$A${n}),_xlfn.MAXIFS(Data!$B$2:$B${n},Data!$A$2:$A${n},C4),12)",
                         wb.add_format({"bold": True}))
        tiles = [("Physical loans", "D"), ("Digital downloads", "E"), ("Room bookings", "F"),
                 ("Room hours booked", "G"), ("Est. reading hours", "H")]
        for i, (label, col) in enumerate(tiles):
            c0 = 1 + i * 3
            ws.merge_range(5, c0, 5, c0 + 2, label, f["label"])
            cur = f"SUMIFS(Data!${col}$2:${col}${n},Data!$A$2:$A${n},$C$4,Data!$B$2:$B${n},\"<=\"&$E$4)"
            prev = f"SUMIFS(Data!${col}$2:${col}${n},Data!$A$2:$A${n},$C$4-1,Data!$B$2:$B${n},\"<=\"&$E$4)"
            ws.merge_range(6, c0, 6, c0 + 2, "", f["kpi"])
            ws.write_formula(6, c0, "=" + cur, f["kpi"])
            ws.merge_range(7, c0, 7, c0 + 2, "", f["delta"])
            ws.write_formula(7, c0, f"=IFERROR({cur}/{prev}-1,\"no previous year\")", f["delta"])
        # department share for the selected year (formula table -> live pie)
        depts = cs.DEPT_ORDER
        ws.write("R5", "Department", f["hdr"])
        ws.write("S5", "Activity (sel. year)", f["hdr"])
        for i, dep in enumerate(depts):
            ws.write(5 + i, 17, dep, f["txt"])
            ws.write_formula(5 + i, 18, f"=SUMIFS(DeptData!$E$2:$E${nd},DeptData!$A$2:$A${nd},R{6 + i},DeptData!$B$2:$B${nd},$C$4)"
                                        f"+SUMIFS(DeptData!$F$2:$F${nd},DeptData!$A$2:$A${nd},R{6 + i},DeptData!$B$2:$B${nd},$C$4)"
                                        f"+SUMIFS(DeptData!$G$2:$G${nd},DeptData!$A$2:$A${nd},R{6 + i},DeptData!$B$2:$B${nd},$C$4)",
                             f["int"])
        ws.set_column("R:R", 18)
        ws.set_column("S:S", 14)
        cats = f"$C$2:$C${n}"
        for (col, name, color, title), pos in zip(
                [("D", "Physical loans", BLUE, "Physical loans per month"),
                 ("E", "Digital downloads", ORANGE, "Digital downloads per month"),
                 ("F", "Room bookings", AQUA, "Room bookings per month")], ["B10", "G10", "L10"]):
            ch = line_chart(wb, "Data", cats, f"${col}$2:${col}${n}", name, color, title)
            ch.set_size({"width": 470, "height": 280})
            ws.insert_chart(pos, ch)
        pie = wb.add_chart({"type": "doughnut"})
        pie.add_series({"name": "Share", "categories": "='Dashboard'!$R$6:$R$11", "values": "='Dashboard'!$S$6:$S$11",
                        "points": [{"fill": {"color": c}} for c in cs.SERIES[:6]],
                        "data_labels": {"percentage": True, "font": {"size": 8}}})
        pie.set_title({"name": "Department share of activity (selected year)", "name_font": {"size": 11, "bold": True}})
        pie.set_hole_size(55)
        pie.set_size({"width": 470, "height": 300})
        ws.insert_chart("B25", pie)
        # yearly comparison column chart (static, all years)
        y = m.groupby("year")[["loans", "bookings"]].sum().reset_index()
        y["downloads_per_loan"] = (m.groupby("year").downloads.sum() / m.groupby("year").loans.sum()).round(1).values
        r = write_table(ws, y.rename(columns={"year": "Year", "loans": "Loans", "bookings": "Room bookings",
                                              "downloads_per_loan": "Downloads per loan"}), 13, 17, f,
                        {"Downloads per loan": "dec"})
        ch = bar_chart(wb, "Dashboard", f"$R$15:$R${r}", f"$U$15:$U${r}", "Downloads per loan", ORANGE,
                       "Digital downloads per physical loan", horizontal=False)
        ch.set_size({"width": 470, "height": 300})
        ws.insert_chart("G25", ch)
        ws.merge_range("L25:P40", "", f["note"])
        ins = insights(d)
        ws.write("L25", "KEY INSIGHTS\n\n" + "\n\n".join("• " + s for s in ins), f["note"])
        for s in (xw.sheets["Data"], xw.sheets["DeptData"]):
            s.set_column("A:J", 14)
            s.freeze_panes(1, 0)
        lists.hide()
        ws.activate()

    OS.apply_font(path)

    # ---- JPG snapshot (latest year)
    cs.apply()
    ly = years[-1]
    lm = m[m.year == ly].month.max()
    cur = m[(m.year == ly) & (m.month <= lm)].sum(numeric_only=True)
    prev = m[(m.year == ly - 1) & (m.month <= lm)].sum(numeric_only=True)
    fig = plt.figure(figsize=(16, 9.5))
    fig.text(0.02, 0.965, "Executive Dashboard - University Library", fontsize=19, fontweight="bold", color=NAVY)
    fig.text(0.02, 0.935, f"Year {ly} (Jan-{pd.Timestamp(2000, lm, 1):%b}) vs same months {ly - 1} · data to {m.month_label.iloc[-1]}",
             fontsize=10, color=cs.TEXT2)
    gs = fig.add_gridspec(3, 5, top=0.9, bottom=0.05, left=0.03, right=0.98, hspace=0.45, wspace=0.28,
                          height_ratios=[0.55, 1.3, 1.3])
    for i, (lab, col, c) in enumerate([("Physical loans", "loans", BLUE), ("Digital downloads", "downloads", ORANGE),
                                       ("Room bookings", "bookings", AQUA), ("Room hours booked", "room_hours", AQUA),
                                       ("Est. reading hours", "reading_hours", ORANGE)]):
        kpi_tile(fig.add_subplot(gs[0, i]), lab, f"{cur[col]:,.0f}", cur[col] / prev[col] - 1, c)
    x = pd.to_datetime(m.month_label)
    for i, (col, c, t) in enumerate([("loans", BLUE, "Physical loans / month"), ("downloads", ORANGE, "Digital downloads / month"),
                                     ("bookings", AQUA, "Room bookings / month")]):
        ax = fig.add_subplot(gs[1, i * 5 // 3:(i + 1) * 5 // 3] if False else gs[1, [0, 2, 3][i]:[2, 3, 5][i]])
        ax.plot(x, m[col], color=c)
        ax.set_title(t, fontsize=10.5)
        cs.thousands(ax)
        import matplotlib.dates as mdates
        ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7] if i else [1, 4, 7, 10]))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
        ax.tick_params(labelsize=8)
    dm = d["dept_month"]
    share = dm[dm.year == ly].groupby("department")[["loans", "downloads", "bookings"]].sum().sum(axis=1).reindex(cs.DEPT_ORDER)
    ax = fig.add_subplot(gs[2, 0:2])
    ax.barh(share.index[::-1], share.values[::-1], color=[cs.DEPT_COLOR[k] for k in share.index[::-1]], height=0.6)
    for yv, v in zip(share.index[::-1], share.values[::-1]):
        ax.text(v, yv, f" {v:,.0f} ({v / share.sum():.0%})", va="center", fontsize=8.5)
    ax.set_xlim(0, share.max() * 1.35)
    ax.grid(axis="x"); ax.grid(axis="y", visible=False)
    ax.set_title(f"Activity by department, {ly}", fontsize=10.5)
    ax = fig.add_subplot(gs[2, 2])
    yy = m.groupby("year")
    dpl = (yy.downloads.sum() / yy.loans.sum())
    ax.bar(dpl.index.astype(str), dpl.values, color=ORANGE, width=0.55)
    for xv, v in zip(dpl.index.astype(str), dpl.values):
        ax.text(xv, v, f"{v:.1f}", ha="center", va="bottom", fontsize=9)
    ax.set_ylim(0, dpl.max() * 1.25)
    ax.set_title("Downloads per physical loan", fontsize=10.5)
    ax = fig.add_subplot(gs[2, 3:5])
    ax.axis("off")
    ax.text(0, 1, "Key insights", fontsize=11, fontweight="bold", va="top", color=NAVY)
    ax.text(0, 0.88, "\n".join("• " + s for s in insights(d)), fontsize=9, va="top", wrap=True, linespacing=1.5)
    to_jpg(fig, path.with_suffix(".jpg"))


def insights(d):
    m = d["monthly"]
    y = m.groupby("year")[["loans", "downloads"]].sum()
    lm = m[m.year == m.year.max()].month.max()
    ytd = m[m.month <= lm].groupby("year")[["loans", "downloads"]].sum()
    ly = ytd.index.max()
    return [
        f"Digital downloads grew {ytd.downloads[ly] / ytd.downloads[ly - 1] - 1:+.0%} and physical loans "
        f"{ytd.loans[ly] / ytd.loans[ly - 1] - 1:+.0%} (Jan-{pd.Timestamp(2000, lm, 1):%b} {ly} vs {ly - 1}):\n  digital is replacing print.",
        "Rooms are busiest Tue-Thu, 14:00-16:00; exam months\n  (Apr-May, Nov) double bookings.",
        "Media/projector rooms (R202, R201, R103) are the most used;\n  1-2 seat pods are under-used.",
        "Graduate students borrow ~1.6x and book rooms ~1.5x\n  more than undergraduates.",
        "July 2025 e-resource outage cut digital use by over 90% for\n  two weeks - flagged automatically.",
    ]


# =============================================================================== department
def department(d, path: Path):
    dm, dr, dl = d["dept_month"], d["dept_res"], d["dept_loan"]
    years = sorted(dm.year.unique())
    months = list(range(1, 13))
    with pd.ExcelWriter(path, engine="xlsxwriter") as xw:
        wb = xw.book
        f = fmt(wb)
        ws = wb.add_worksheet("Dashboard")
        xw.sheets["Dashboard"] = ws
        dm.to_excel(xw, sheet_name="DeptMonth", index=False)
        dr.to_excel(xw, sheet_name="DeptResource", index=False)
        dl.to_excel(xw, sheet_name="DeptLoans", index=False)
        n1, n2, n3 = len(dm) + 1, len(dr) + 1, len(dl) + 1
        lists = wb.add_worksheet("Lists")
        lists.write_column(0, 0, cs.DEPT_ORDER)
        lists.write_column(0, 1, years)
        ws.hide_gridlines(2)
        ws.set_column("A:A", 2)
        ws.set_column("B:Q", 11.5)
        ws.write("B1", "Department Dashboard - library usage by academic unit", f["title"])
        ws.write("B2", "For heads of department · choose a department and a year in the yellow cells", f["sub"])
        ws.write("B3", OS.MEMBER_LINE, f["sub"])
        OS.add_logo(ws, "N1")
        ws.write("B4", "Department:", wb.add_format({"bold": True, "align": "right"}))
        ws.merge_range("C4:E4", "Engineering", f["sel"])
        ws.data_validation("C4", {"validate": "list", "source": f"=Lists!$A$1:$A${len(cs.DEPT_ORDER)}"})
        ws.write("F4", "Year:", wb.add_format({"bold": True, "align": "right"}))
        ws.write("G4", int(years[-1]), f["sel"])
        ws.data_validation("G4", {"validate": "list", "source": f"=Lists!$B$1:$B${len(years)}"})
        crit = f"DeptMonth!$A$2:$A${n1},$C$4,DeptMonth!$B$2:$B${n1},$G$4"
        for i, (label, col) in enumerate([("Physical loans", "E"), ("Digital downloads", "F"), ("Room bookings", "G")]):
            c0 = 1 + i * 3
            ws.merge_range(5, c0, 5, c0 + 2, label, f["label"])
            ws.merge_range(6, c0, 6, c0 + 2, "", f["kpi"])
            ws.write_formula(6, c0, f"=SUMIFS(DeptMonth!${col}$2:${col}${n1},{crit})", f["kpi"])
            ws.merge_range(7, c0, 7, c0 + 2, "", f["delta"])
            ws.write_formula(7, c0, f"=SUMIFS(DeptMonth!${col}$2:${col}${n1},{crit})/SUMIFS(DeptMonth!${col}$2:${col}${n1},"
                                    f"DeptMonth!$B$2:$B${n1},$G$4)", wb.add_format(
                {"font_size": 9, "num_format": '0.0%" of library total"', "bg_color": "#f4f8fe", "font_color": "#444444"}))
        ws.merge_range(5, 10, 5, 12, "Avg loan days (returned)", f["label"])
        ws.merge_range(6, 10, 6, 12, "", wb.add_format({"bold": True, "font_size": 22, "num_format": "0.0", "bg_color": "#f4f8fe"}))
        ws.write_formula(6, 10, f"=IFERROR(SUMIFS(DeptLoans!$E$2:$E${n3},DeptLoans!$A$2:$A${n3},$C$4,DeptLoans!$B$2:$B${n3},$G$4)/"
                                f"SUMIFS(DeptLoans!$D$2:$D${n3},DeptLoans!$A$2:$A${n3},$C$4,DeptLoans!$B$2:$B${n3},$G$4),0)",
                         wb.add_format({"bold": True, "font_size": 22, "num_format": "0.0", "bg_color": "#f4f8fe"}))
        ws.merge_range(7, 10, 7, 12, "loan policy: 28 days", f["delta"])
        # monthly helper table for the selected department -> live charts
        ws.write("S5", "Month", f["hdr"]); ws.write("T5", "Loans", f["hdr"])
        ws.write("U5", "Downloads", f["hdr"]); ws.write("V5", "Bookings", f["hdr"])
        for i, mo in enumerate(months):
            r = 6 + i
            ws.write(r - 1, 18, pd.Timestamp(2000, mo, 1).strftime("%b"), f["txt"])
            for j, col in enumerate(["E", "F", "G"]):
                ws.write_formula(r - 1, 19 + j, f"=SUMIFS(DeptMonth!${col}$2:${col}${n1},{crit},DeptMonth!$C$2:$C${n1},{mo})", f["int"])
        for (col, name, color), pos in zip([("T", "Loans", BLUE), ("U", "Downloads", ORANGE), ("V", "Room bookings", AQUA)],
                                           ["B10", "G10", "L10"]):
            ch = wb.add_chart({"type": "column"})
            ch.add_series({"name": name, "categories": "='Dashboard'!$S$6:$S$17", "values": f"='Dashboard'!${col}$6:${col}$17",
                           "fill": {"color": color}, "gap": 50})
            ch.set_title({"name": f"{name} by month (selected dept & year)", "name_font": {"size": 10, "bold": True}})
            ch.set_legend({"none": True})
            ch.set_y_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": "#e6e6e6"}}})
            ch.set_chartarea({"border": {"none": True}})
            ch.set_size({"width": 470, "height": 270})
            ws.insert_chart(pos, ch)
        # pivot matrix (all departments x resource, selected year) with heat-map formatting
        res = ["E-book", "Journal", "Article", "Textbook loans", "Reference loans", "Research Monograph loans", "Fiction loans"]
        ws.write("B25", "Pivot: resource usage by department (selected year) - colour = intensity within each column", f["h2"])
        ws.write(26, 1, "Department", f["hdr"])
        for j, rr in enumerate(res):
            ws.write(26, 2 + j * 2, rr, f["hdr"])
            ws.write(26, 3 + j * 2, "", f["hdr"])
        for i, dep in enumerate(cs.DEPT_ORDER):
            ws.write(27 + i, 1, dep, f["txt"])
            for j, rr in enumerate(res):
                ws.write_formula(27 + i, 2 + j * 2, f"=SUMIFS(DeptResource!$D$2:$D${n2},DeptResource!$A$2:$A${n2},$B{28 + i},"
                                                    f"DeptResource!$B$2:$B${n2},$G$4,DeptResource!$C$2:$C${n2},\"{rr}\")", f["int"])
        for j in range(len(res)):
            col_letter = chr(ord("C") + j * 2)
            ws.conditional_format(f"{col_letter}28:{col_letter}33", {"type": "2_color_scale", "min_color": "#f4f8fe",
                                                                     "max_color": "#2370cd"})
        ws.set_column("B:B", 18)
        # ranking table
        ws.write("B36", "Ranking (selected year)", f["h2"])
        for j, h in enumerate(["Department", "Loans", "Downloads", "Bookings", "Total", "Rank"]):
            ws.write(36, 1 + j, h, f["hdr"])
        for i, dep in enumerate(cs.DEPT_ORDER):
            r = 37 + i
            ws.write(r, 1, dep, f["txt"])
            for j, col in enumerate(["E", "F", "G"]):
                ws.write_formula(r, 2 + j, f"=SUMIFS(DeptMonth!${col}$2:${col}${n1},DeptMonth!$A$2:$A${n1},$B{r + 1},"
                                           f"DeptMonth!$B$2:$B${n1},$G$4)", f["int"])
            ws.write_formula(r, 5, f"=SUM(C{r + 1}:E{r + 1})", f["int"])
            ws.write_formula(r, 6, f"=RANK(F{r + 1},$F$38:$F$43)", f["int"])
        ws.conditional_format("B38:G43", {"type": "formula", "criteria": "=$B38=$C$4",
                                          "format": wb.add_format({"bold": True, "bg_color": "#fff2cc"})})
        for s in ("DeptMonth", "DeptResource", "DeptLoans"):
            xw.sheets[s].set_column("A:H", 16)
            xw.sheets[s].autofilter(0, 0, 0, 6)
        lists.hide()
        ws.activate()

    OS.apply_font(path)

    # ---- JPG snapshot: Engineering, latest year + all-department pivot
    cs.apply()
    ly = years[-1]
    dep = "Engineering"
    sel = dm[(dm.department == dep) & (dm.year == ly)]
    fig = plt.figure(figsize=(16, 9.5))
    fig.text(0.02, 0.965, "Department Dashboard - library usage by academic unit", fontsize=19, fontweight="bold", color=NAVY)
    fig.text(0.02, 0.935, f"Selected: {dep}, {ly}  (in the Excel file the department and year are drop-down selectors)",
             fontsize=10, color=cs.TEXT2)
    gs = fig.add_gridspec(3, 4, top=0.9, bottom=0.05, left=0.08, right=0.98, hspace=0.5, wspace=0.55,
                          height_ratios=[0.5, 1.1, 1.5])
    tot = dm[dm.year == ly][["loans", "downloads", "bookings"]].sum()
    for i, (lab, col, c) in enumerate([("Physical loans", "loans", BLUE), ("Digital downloads", "downloads", ORANGE),
                                       ("Room bookings", "bookings", AQUA)]):
        ax = fig.add_subplot(gs[0, i])
        kpi_tile(ax, lab, f"{sel[col].sum():,.0f}", None, c)
        ax.text(0.06, 0.08, f"{sel[col].sum() / tot[col]:.1%} of library total", fontsize=8.5, color=cs.TEXT2, transform=ax.transAxes)
    l = dl[(dl.department == dep) & (dl.year == ly)]
    kpi_tile(fig.add_subplot(gs[0, 3]), "Avg loan days (returned)", f"{l.total_days.sum() / l.returned.sum():.1f}", None, "#6a6a6a")
    for i, (col, c) in enumerate([("loans", BLUE), ("downloads", ORANGE), ("bookings", AQUA)]):
        ax = fig.add_subplot(gs[1, i] if i < 2 else gs[1, 2:4])
        ax.bar(sel.month.map(lambda mo: pd.Timestamp(2000, mo, 1).strftime("%b")), sel[col], color=c, width=0.65)
        ax.set_title(f"{col.capitalize()} by month", fontsize=10.5)
        cs.thousands(ax)
        ax.tick_params(labelsize=8)
    piv = dr[dr.year == ly].pivot_table(index="department", columns="resource", values="qty", aggfunc="sum").reindex(cs.DEPT_ORDER)
    res = ["E-book", "Journal", "Article", "Textbook loans", "Reference loans", "Research Monograph loans", "Fiction loans"]
    piv = piv[res]
    norm = piv / piv.max()
    ax = fig.add_subplot(gs[2, 0:3])
    ax.imshow(norm.values, cmap=cs.BLUE_SEQ, aspect="auto", vmin=0, vmax=1)
    ax.set_xticks(range(len(res)), [r.replace(" loans", "\nloans").replace("Research Monograph", "Monograph") for r in res], fontsize=8.5)
    ax.set_yticks(range(len(piv)), piv.index)
    ax.grid(False)
    for (r, c), v in np.ndenumerate(piv.values):
        ax.text(c, r, f"{v:,.0f}", ha="center", va="center", fontsize=8.5, color="white" if norm.values[r, c] > 0.6 else cs.TEXT)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title(f"Pivot: resource usage by department, {ly} (colour = intensity within column)", fontsize=10.5)
    ax = fig.add_subplot(gs[2, 3])
    rank = dm[dm.year == ly].groupby("department")[["loans", "downloads", "bookings"]].sum().sum(axis=1).sort_values()
    ax.barh(rank.index, rank.values, color=[cs.DEPT_COLOR[k] for k in rank.index], height=0.6)
    ax.grid(axis="x"); ax.grid(axis="y", visible=False)
    ax.set_title(f"Ranking, {ly}", fontsize=10.5)
    ax.tick_params(labelsize=8)
    cs.thousands(ax, "x")
    to_jpg(fig, path.with_suffix(".jpg"))


# =============================================================================== operational
def operational(d, path: Path):
    daily, slot, room = d["daily"], d["slot"], d["room"]
    months = sorted(daily.month_label.unique())
    with pd.ExcelWriter(path, engine="xlsxwriter") as xw:
        wb = xw.book
        f = fmt(wb)
        ws = wb.add_worksheet("Dashboard")
        xw.sheets["Dashboard"] = ws
        daily.to_excel(xw, sheet_name="Daily", index=False)
        slot.to_excel(xw, sheet_name="Slots", index=False)
        room.to_excel(xw, sheet_name="Rooms", index=False)
        n1, n2, n3 = len(daily) + 1, len(slot) + 1, len(room) + 1
        lists = wb.add_worksheet("Lists")
        lists.write_column(0, 0, months)
        ws.hide_gridlines(2)
        ws.set_column("A:A", 2)
        ws.set_column("B:Q", 11)
        ws.write("B1", "Operational Dashboard - daily library operations", f["title"])
        ws.write("B2", "For library staff · choose a month in the yellow cell", f["sub"])
        ws.write("B3", OS.MEMBER_LINE, f["sub"])
        OS.add_logo(ws, "N1")
        ws.write("B4", "Month:", wb.add_format({"bold": True, "align": "right"}))
        ws.write("C4", months[-1], f["sel"])
        ws.data_validation("C4", {"validate": "list", "source": f"=Lists!$A$1:$A${len(months)}"})
        crit = f"Daily!$B$2:$B${n1},$C$4"
        for i, (label, col, fm) in enumerate([("Loans this month", "E", "#,##0"), ("Downloads this month", "F", "#,##0"),
                                              ("Room bookings this month", "G", "#,##0"), ("Room hours booked", "H", "#,##0")]):
            c0 = 1 + i * 3
            ws.merge_range(5, c0, 5, c0 + 2, label, f["label"])
            ws.merge_range(6, c0, 6, c0 + 2, "", f["kpi"])
            ws.write_formula(6, c0, f"=SUMIFS(Daily!${col}$2:${col}${n1},{crit})", f["kpi"])
            ws.merge_range(7, c0, 7, c0 + 2, "", f["delta"])
            ws.write_formula(7, c0, f"=SUMIFS(Daily!${col}$2:${col}${n1},{crit})/COUNTIFS({crit})",
                             wb.add_format({"font_size": 9, "num_format": '#,##0.0" per day"', "bg_color": "#f4f8fe"}))
        # daily helper table (31 rows) for the selected month
        ws.write("S5", "Day", f["hdr"]); ws.write("T5", "Loans", f["hdr"]); ws.write("U5", "Bookings", f["hdr"])
        ws.write("V5", "Downloads", f["hdr"])
        for i in range(31):
            r = 5 + i
            ws.write(r, 18, i + 1, f["int"])
            for j, col in enumerate(["E", "G", "F"]):
                ws.write_formula(r, 19 + j, f"=IFERROR(INDEX(Daily!${col}$2:${col}${n1},MATCH($C$4&\"-\"&TEXT($S{r + 1},\"00\"),"
                                            f"Daily!$A$2:$A${n1},0)),NA())", f["int"])
        ch = wb.add_chart({"type": "column"})
        ch.add_series({"name": "Room bookings", "categories": "='Dashboard'!$S$6:$S$36", "values": "='Dashboard'!$U$6:$U$36",
                       "fill": {"color": AQUA}, "gap": 40})
        ch.add_series({"name": "Loans", "categories": "='Dashboard'!$S$6:$S$36", "values": "='Dashboard'!$T$6:$T$36",
                       "fill": {"color": BLUE}, "gap": 40})
        ch.set_title({"name": "Daily room bookings and loans (selected month)", "name_font": {"size": 10, "bold": True}})
        ch.set_legend({"position": "top"})
        ch.set_y_axis({"major_gridlines": {"visible": True, "line": {"color": "#e6e6e6"}}})
        ch.set_chartarea({"border": {"none": True}})
        ch.set_size({"width": 720, "height": 290})
        ws.insert_chart("B10", ch)
        # heat map day x part (selected month)
        ws.write("L10", "Peak times: bookings by day and part of day (selected month)", f["h2"])
        parts = ["Morning", "Afternoon", "Evening"]
        ws.write(10, 11, "Day", f["hdr"])
        for j, p in enumerate(parts):
            ws.write(10, 12 + j, p, f["hdr"])
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        for i, dn in enumerate(days):
            ws.write(11 + i, 11, dn, f["txt"])
            for j, p in enumerate(parts):
                ws.write_formula(11 + i, 12 + j, f"=SUMIFS(Slots!$E$2:$E${n2},Slots!$A$2:$A${n2},$C$4,Slots!$C$2:$C${n2},$L{12 + i},"
                                                 f"Slots!$D$2:$D${n2},\"{p}\")", f["int"])
        ws.conditional_format("M12:O18", {"type": "2_color_scale", "min_color": "#f4f8fe", "max_color": "#1757ac"})
        # room utilisation (selected month)
        ws.write("B26", "Room usage (selected month)", f["h2"])
        rooms = sorted(room.room.unique())
        for j, h in enumerate(["Room", "Bookings", "Hours", "Utilisation"]):
            ws.write(26, 1 + j * 2 if j == 0 else 2 + j, h, f["hdr"])
        ws.write(26, 2, "", f["hdr"])
        for i, rn in enumerate(rooms):
            r = 27 + i
            ws.merge_range(r, 1, r, 2, rn, f["txt"])
            ws.write_formula(r, 3, f"=SUMIFS(Rooms!$D$2:$D${n3},Rooms!$A$2:$A${n3},$C$4,Rooms!$B$2:$B${n3},$B{r + 1})", f["int"])
            ws.write_formula(r, 4, f"=SUMIFS(Rooms!$E$2:$E${n3},Rooms!$A$2:$A${n3},$C$4,Rooms!$B$2:$B${n3},$B{r + 1})", f["dec"])
            ws.write_formula(r, 5, f"=E{r + 1}/(12*COUNTIFS({crit}))", f["pct"])
        ws.conditional_format(f"F28:F{27 + len(rooms)}", {"type": "data_bar", "bar_color": AQUA, "bar_solid": True})
        # overdue + data-load health (static, current state)
        ws.write("H26", "Books not returned (current)", f["h2"])
        write_table(ws, d["open_loans"].rename(columns={"department": "Department", "on_loan": "On loan", "overdue": "Overdue >28d"}), 26, 7, f)
        ws.set_column("H:H", 18)
        ws.write("L26", "Data-load health (ETL batches)", f["h2"])
        b = d["batches"][["batch_id", "load_mode", "status", "rows_loaded", "rows_rejected"]]
        write_table(ws, b.rename(columns={"batch_id": "Batch", "load_mode": "Mode", "status": "Status",
                                          "rows_loaded": "Loaded", "rows_rejected": "Rejected"}), 26, 11, f)
        ws.conditional_format("N28:N40", {"type": "cell", "criteria": "==", "value": '"SUCCESS"',
                                          "format": wb.add_format({"font_color": "#006c10", "bold": True})})
        ws.conditional_format("N28:N40", {"type": "cell", "criteria": "==", "value": '"FAILED"',
                                          "format": wb.add_format({"font_color": "#dc3c3d", "bold": True})})
        for s in ("Daily", "Slots", "Rooms"):
            xw.sheets[s].set_column("A:H", 14)
            xw.sheets[s].autofilter(0, 0, 0, 4)
        lists.hide()
        ws.activate()

    OS.apply_font(path)

    # ---- JPG snapshot (latest month)
    cs.apply()
    lm = months[-1]
    dd = daily[daily.month_label == lm]
    fig = plt.figure(figsize=(16, 9.5))
    fig.text(0.02, 0.965, "Operational Dashboard - daily library operations", fontsize=19, fontweight="bold", color=NAVY)
    fig.text(0.02, 0.935, f"Selected month: {lm}  (drop-down selector in the Excel file)", fontsize=10, color=cs.TEXT2)
    gs = fig.add_gridspec(3, 4, top=0.9, bottom=0.05, left=0.06, right=0.98, hspace=0.5, wspace=0.35,
                          height_ratios=[0.5, 1.3, 1.3])
    for i, (lab, col, c) in enumerate([("Loans this month", "loans", BLUE), ("Downloads this month", "downloads", ORANGE),
                                       ("Room bookings this month", "bookings", AQUA), ("Room hours booked", "room_hours", AQUA)]):
        ax = fig.add_subplot(gs[0, i])
        kpi_tile(ax, lab, f"{dd[col].sum():,.0f}", None, c)
        ax.text(0.06, 0.08, f"{dd[col].mean():,.1f} per day", fontsize=8.5, color=cs.TEXT2, transform=ax.transAxes)
    ax = fig.add_subplot(gs[1, 0:2])
    xd = pd.to_datetime(dd.date).dt.day
    ax.bar(xd - 0.2, dd.bookings, width=0.4, color=AQUA, label="Room bookings")
    ax.bar(xd + 0.2, dd.loans, width=0.4, color=BLUE, label="Loans")
    ax.legend(loc="upper left", ncol=2)
    ax.set_title("Daily room bookings and loans", fontsize=10.5)
    ax.set_xlabel("day of month")
    ax = fig.add_subplot(gs[1, 2:4])
    s = slot[slot.month_label == lm].pivot_table(index="day_name", columns="day_part", values="bookings", aggfunc="sum")
    s = s.reindex(["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"])[["Morning", "Afternoon", "Evening"]].fillna(0)
    ax.imshow(s.values, cmap=cs.BLUE_SEQ, aspect="auto")
    ax.set_xticks(range(3), s.columns)
    ax.set_yticks(range(7), s.index)
    ax.grid(False)
    for (r, c), v in np.ndenumerate(s.values):
        ax.text(c, r, f"{v:.0f}", ha="center", va="center", fontsize=9, color="white" if v > s.values.max() * 0.55 else cs.TEXT)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.set_title("Peak times: bookings by day and part of day", fontsize=10.5)
    ax = fig.add_subplot(gs[2, 0:2])
    rm = room[room.month_label == lm].assign(util=lambda x: x.hours / (12 * len(dd)) * 100).sort_values("util")
    ax.barh(rm.room, rm.util, color=AQUA, height=0.6)
    for yv, v in zip(rm.room, rm.util):
        ax.text(v, yv, f" {v:.0f}%", va="center", fontsize=8)
    ax.set_xlim(0, rm.util.max() * 1.2)
    ax.grid(axis="x"); ax.grid(axis="y", visible=False)
    ax.tick_params(labelsize=8)
    ax.set_title("Room utilisation (booked hours / 12 h per opening day)", fontsize=10.5)
    ax = fig.add_subplot(gs[2, 2])
    ol = d["open_loans"].sort_values("overdue")
    ax.barh(ol.department, ol.overdue, color=cs.CRITICAL, height=0.6)
    for yv, v in zip(ol.department, ol.overdue):
        ax.text(v, yv, f" {v}", va="center", fontsize=8.5)
    ax.set_xlim(0, ol.overdue.max() * 1.25)
    ax.grid(axis="x"); ax.grid(axis="y", visible=False)
    ax.tick_params(labelsize=8)
    ax.set_title("Books overdue > 28 days", fontsize=10.5)
    ax = fig.add_subplot(gs[2, 3])
    ax.axis("off")
    ax.text(0, 1, "Data-load health", fontsize=10.5, fontweight="bold", va="top")
    y0 = 0.85
    for r in d["batches"].itertuples():
        ax.text(0, y0, f"Batch {r.batch_id} {r.load_mode:<11}", fontsize=9, va="top", family="monospace")
        ax.text(0.62, y0, r.status, fontsize=9, va="top",
                color="#006c10" if r.status == "SUCCESS" else cs.CRITICAL, fontweight="bold")
        ax.text(0, y0 - 0.09, f"loaded {r.rows_loaded:,} · rejected {r.rows_rejected}", fontsize=8.5, va="top", color=cs.TEXT2)
        y0 -= 0.24
    to_jpg(fig, path.with_suffix(".jpg"))


def main():
    conn = sqlite3.connect(DB)
    d = load(conn)
    executive(d, HERE / "executive_dashboard.xlsx")
    department(d, HERE / "department_dashboard.xlsx")
    operational(d, HERE / "operational_dashboard.xlsx")
    print("dashboards written:", [p.name for p in sorted(HERE.glob("*_dashboard.*"))])


if __name__ == "__main__":
    main()
