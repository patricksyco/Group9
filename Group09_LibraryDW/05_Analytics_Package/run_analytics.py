"""
run_analytics.py - executes business_queries.sql against the warehouse, writes every result
to query_results.xlsx, builds the 6-month forecast (bonus Q12) and draws the analysis charts
(charts/*.png) used in the OLAP demo, the design document and the presentation.

    python run_analytics.py            (after etl_script.py has built the warehouse)
"""
from __future__ import annotations

import re
import sqlite3
import time
from pathlib import Path

import numpy as np
import pandas as pd

import chart_style as cs
import office_style as OS

HERE = Path(__file__).resolve().parent
DB = HERE.parent / "03_Database_Files" / "library_dw.db"
CHARTS = HERE / "charts"
plt = cs.plt


def load_queries(path: Path = HERE / "business_queries.sql") -> list[dict]:
    text = path.read_text(encoding="utf-8")
    parts = re.split(r"(?m)^-- @(Q\d+) \| (.*)$", text)[1:]
    out = []
    for i in range(0, len(parts), 3):
        body = parts[i + 2].strip()
        comment = " ".join(l[2:].strip() for l in body.splitlines() if l.startswith("--"))
        sql = "\n".join(l for l in body.splitlines() if not l.startswith("--")).strip()
        out.append(dict(id=parts[i], title=parts[i + 1].strip(), purpose=comment, sql=sql))
    return out


def run_queries(conn) -> dict[str, pd.DataFrame]:
    res = {}
    for q in load_queries():
        t0 = time.time()
        res[q["id"]] = pd.read_sql(q["sql"], conn)
        q["ms"] = round((time.time() - t0) * 1000)
        q["rows"] = len(res[q["id"]])
    return res


# --------------------------------------------------------------------------- forecast
def seasonal_trend_forecast(series: pd.Series, horizon: int = 6):
    """Linear trend x monthly seasonal index (multiplicative decomposition)."""
    y = series.to_numpy(float)
    t = np.arange(1, len(y) + 1)
    slope, intercept = np.polyfit(t, y, 1)
    trend = intercept + slope * t
    months = pd.PeriodIndex(series.index, freq="M").month
    ratio = pd.Series(y / trend, index=months)
    season = ratio.groupby(level=0).mean()
    season = season / season.mean()
    resid = y / (trend * season.reindex(months).to_numpy()) - 1
    sd = float(np.std(resid, ddof=1))
    last = pd.Period(series.index[-1], freq="M")
    rows = []
    for h in range(1, horizon + 1):
        p = last + h
        tt = len(y) + h
        f = (intercept + slope * tt) * season[p.month]
        rows.append(dict(month_label=str(p), forecast=round(f), low_95=round(f * (1 - 1.96 * sd)),
                         high_95=round(f * (1 + 1.96 * sd))))
    return pd.DataFrame(rows), slope, intercept, season


def forecasts(conn):
    m = pd.read_sql("SELECT service_type, month_label, SUM(activity_count) AS y FROM v_usage_cube "
                    "GROUP BY service_type, month_label ORDER BY month_label", conn)
    fc, back = [], []
    for svc, g in m.groupby("service_type"):
        s = g.set_index("month_label").y
        f, slope, _, season = seasonal_trend_forecast(s)
        f.insert(0, "service_type", svc)
        f["trend_slope_per_month"] = round(slope, 2)
        fc.append(f)
        # back-test: fit without the last 6 months, compare with actuals
        bf, *_ = seasonal_trend_forecast(s.iloc[:-6])
        bf["actual"] = s.iloc[-6:].to_numpy()
        bf["abs_pct_error"] = (abs(bf.forecast - bf.actual) / bf.actual * 100).round(1)
        bf.insert(0, "service_type", svc)
        back.append(bf)
    return m, pd.concat(fc, ignore_index=True), pd.concat(back, ignore_index=True)


# --------------------------------------------------------------------------- excel
def write_excel(queries, res, fc, back, path: Path):
    with pd.ExcelWriter(path, engine="xlsxwriter") as xw:
        wb = xw.book
        h1 = wb.add_format({"bold": True, "font_size": 14, "font_color": "#0e3d7e"})
        it = wb.add_format({"italic": True, "font_color": "#666666", "text_wrap": True, "valign": "top"})
        hdr = wb.add_format({"bold": True, "bg_color": "#0e3d7e", "font_color": "white", "border": 1, "text_wrap": True})
        mono = wb.add_format({"font_name": "Consolas", "font_size": 9, "text_wrap": True, "valign": "top"})
        idx = pd.DataFrame([dict(Query=q["id"], Title=q["title"], Rows=q["rows"], Runtime_ms=q["ms"],
                                 Purpose=q["purpose"]) for q in queries]
                           + [dict(Query="FC", Title="6-month forecast (trend x seasonal index) + back-test",
                                   Rows=len(fc), Runtime_ms=None, Purpose="Bonus Q12 - computed in run_analytics.py")])
        idx.to_excel(xw, sheet_name="Index", startrow=3, index=False)
        ws = xw.sheets["Index"]
        ws.write(0, 0, "University Library Analytics - Query Results", h1)
        ws.write(1, 0, f"Generated {pd.Timestamp.now():%Y-%m-%d %H:%M} from library_dw.db. One sheet per query; "
                       "the SQL text is printed under each result.", it)
        ws.write(2, 0, OS.MEMBER_LINE, it)
        OS.add_logo(ws, "E1")
        for c, w in enumerate([8, 70, 7, 11, 110]):
            ws.set_column(c, c, w)
        for c, name in enumerate(idx.columns):
            ws.write(3, c, name, hdr)
        for r, q in enumerate(queries):
            ws.write_url(4 + r, 0, f"internal:'{q['id']}'!A1", string=q["id"])
        for q in queries:
            df = res[q["id"]]
            df.to_excel(xw, sheet_name=q["id"], startrow=3, index=False)
            ws = xw.sheets[q["id"]]
            ws.write(0, 0, f"{q['id']} - {q['title']}", h1)
            ws.write(1, 0, q["purpose"], it)
            for c, name in enumerate(df.columns):
                ws.write(3, c, name, hdr)
                width = max(len(str(name)), *(len(str(v)) for v in df[name].head(200))) if len(df) else len(name)
                ws.set_column(c, c, min(max(width + 2, 9), 45))
            ws.freeze_panes(4, 0)
            r0 = len(df) + 6
            ws.write(r0, 0, "SQL", hdr)
            ws.merge_range(r0 + 1, 0, r0 + 1, max(len(df.columns) - 1, 6), q["sql"], mono)
            ws.set_row(r0 + 1, min(15 * (q["sql"].count("\n") + 1), 400))
            ws.write_url(0, max(len(df.columns), 7), "internal:'Index'!A1", string="<< Index")
        for name, df, note in [("Forecast", fc, "Next 6 months per service: linear trend x monthly seasonal index; 95% band from residual spread."),
                               ("Forecast_backtest", back, "Model fitted WITHOUT the last 6 loaded months, compared with what actually happened.")]:
            df.to_excel(xw, sheet_name=name, startrow=3, index=False)
            ws = xw.sheets[name]
            ws.write(0, 0, name.replace("_", " "), h1)
            ws.write(1, 0, note, it)
            for c, col in enumerate(df.columns):
                ws.write(3, c, col, hdr)
                ws.set_column(c, c, max(len(col) + 3, 14))


# --------------------------------------------------------------------------- charts
def save(fig, name):
    CHARTS.mkdir(exist_ok=True)
    fig.savefig(CHARTS / f"{name}.png")
    plt.close(fig)


def charts(conn, res, monthly, fc):
    cs.apply()
    svc_order = ["Physical Loan", "Digital Download", "Room Booking"]

    # 1 monthly trends - small multiples (different scales -> never a dual axis)
    q = res["Q01"]
    x = pd.to_datetime(q.month_label)
    fig, axes = plt.subplots(3, 1, figsize=(10, 6.6), sharex=True)
    for ax, col, svc in zip(axes, ["physical_loans", "digital_downloads", "room_bookings"], svc_order):
        ax.plot(x, q[col], color=cs.SERVICE_COLOR[svc], lw=2)
        ax.set_title(f"{svc}s per month", fontsize=10)
        cs.thousands(ax)
        ax.set_ylim(0, q[col].max() * 1.18)
        i = q[col].idxmax()
        ax.annotate(f"{q[col][i]:,}", (x[i], q[col][i]), xytext=(0, 5), textcoords="offset points",
                    ha="center", fontsize=8.5, color=cs.TEXT)
    fig.suptitle("Monthly usage trend by service, Jan 2024 - Nov 2026", x=0.01, ha="left", fontweight="bold")
    fig.tight_layout()
    save(fig, "c01_monthly_trends")

    # 2 department ranking - per-service panels
    q = res["Q02"].sort_values("total_activity")
    fig, axes = plt.subplots(1, 4, figsize=(12, 3.6), sharey=True)
    for ax, col, title, color in zip(axes, ["loans", "downloads", "room_bookings", "activity_per_student"],
                                     ["Physical loans", "Digital downloads", "Room bookings", "Activity per student"],
                                     [cs.SERIES[0], cs.SERIES[1], cs.SERIES[2], "#6a6a6a"]):
        ax.barh(q.department_name, q[col], color=color, height=0.62)
        ax.set_title(title, fontsize=10)
        ax.grid(axis="x"); ax.grid(axis="y", visible=False)
        cs.thousands(ax, "x")
        for yv, v in zip(q.department_name, q[col]):
            ax.text(v, yv, f" {v:,.0f}", va="center", fontsize=8, color=cs.TEXT)
        ax.set_xlim(0, q[col].max() * 1.3)
    fig.suptitle("Department usage ranking (all three services)", x=0.01, ha="left", fontweight="bold")
    fig.tight_layout()
    save(fig, "c02_department_ranking")

    # 3 peak heat map day x day-part
    q = res["Q03"].set_index("day_name")[["morning", "afternoon", "evening"]]
    fig, ax = plt.subplots(figsize=(6.2, 4.2))
    im = ax.imshow(q.values, cmap=cs.BLUE_SEQ, aspect="auto")
    ax.set_xticks(range(3), ["Morning\n08-12", "Afternoon\n12-16", "Evening\n16-20"])
    ax.set_yticks(range(len(q)), q.index)
    ax.grid(False)
    for (r, c), v in np.ndenumerate(q.values):
        ax.text(c, r, f"{v:,}", ha="center", va="center", fontsize=9,
                color="white" if v > q.values.max() * 0.55 else cs.TEXT)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title("Room bookings by day and part of day")
    fig.colorbar(im, ax=ax, shrink=0.8, label="bookings")
    save(fig, "c03_peak_heatmap")

    # 4 peak slots
    q = res["Q04"]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    colors = [cs.SERIES[2] if r == 1 else "#9fd9c8" for r in q.slot_rank]
    ax.bar(q.slot_label, q.bookings, color=colors, width=0.62)
    for xv, v, sh in zip(q.slot_label, q.bookings, q.share_pct):
        ax.text(xv, v, f"{v:,}\n{sh}%", ha="center", va="bottom", fontsize=8.5)
    ax.set_ylim(0, q.bookings.max() * 1.25)
    ax.set_title("Bookings per 2-hour slot (peak highlighted)")
    save(fig, "c04_peak_slots")

    # 5/6 top books / journals
    for qid, col, label, name, color in [("Q05", "times_borrowed", "title", "c05_top_books", cs.SERIES[0]),
                                         ("Q06", "downloads", "resource_title", "c06_top_journals", cs.SERIES[1])]:
        q = res[qid].iloc[::-1]
        fig, ax = plt.subplots(figsize=(8, 4.2))
        ax.barh(q[label], q[col], color=color, height=0.62)
        ax.grid(axis="x"); ax.grid(axis="y", visible=False)
        for yv, v in zip(q[label], q[col]):
            ax.text(v, yv, f" {v:,}", va="center", fontsize=8.5)
        ax.set_xlim(0, q[col].max() * 1.15)
        ax.set_title("Top 10 borrowed books" if qid == "Q05" else "Top 10 downloaded journals")
        save(fig, name)

    # 7 loan duration heat map dept x category
    q = res["Q07"].pivot(index="department_name", columns="book_category", values="avg_loan_days")
    q = q.reindex([d for d in cs.DEPT_ORDER if d in q.index])
    fig, ax = plt.subplots(figsize=(7.4, 4))
    im = ax.imshow(q.values, cmap=cs.BLUE_SEQ, aspect="auto")
    ax.set_xticks(range(len(q.columns)), q.columns)
    ax.set_yticks(range(len(q)), q.index)
    ax.grid(False)
    for (r, c), v in np.ndenumerate(q.values):
        ax.text(c, r, f"{v:.1f}", ha="center", va="center", fontsize=9,
                color="white" if v > np.nanmax(q.values) * 0.55 else cs.TEXT)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title("Average loan duration (days) - department x book category")
    fig.colorbar(im, ax=ax, shrink=0.8, label="days")
    save(fig, "c07_loan_duration")

    # 8 drill-down path (room bookings)
    fig, axes = plt.subplots(1, 4, figsize=(13, 3.4), gridspec_kw={"width_ratios": [1, 1.3, 1, 3]})
    for ax, (qid, xcol, title) in zip(axes, [("Q08", "year_num", "Year"), ("Q09", "quarter_label", "2025 > Quarter"),
                                              ("Q10", "month_name", "2025-Q2 > Month"), ("Q11", "full_date", "May 2025 > Day")]):
        q = res[qid]
        xs = q[xcol].astype(str).str[-2:] if qid == "Q11" else q[xcol].astype(str)
        ax.bar(xs, q.room_bookings, color=cs.SERIES[2], width=0.65)
        ax.set_title(title, fontsize=10)
        if qid == "Q11":
            ax.tick_params(axis="x", labelsize=7)
            ax.set_xticks(range(0, len(xs), 3), xs[::3])
        if qid == "Q09":
            ax.bar(xs.iloc[1], q.room_bookings.iloc[1], color="#00806a", width=0.65)
    fig.suptitle("Drill-down: room bookings  Year > Quarter > Month > Day", x=0.01, ha="left", fontweight="bold")
    fig.tight_layout()
    save(fig, "c08_drilldown")

    # 9 roll-up day > week > month (2025 room bookings)
    daily = pd.read_sql("SELECT d.full_date, COUNT(*) n FROM fact_room_booking f JOIN dim_date d ON d.date_key=f.date_key "
                        "WHERE d.year_num=2025 GROUP BY d.full_date", conn)
    q = res["Q12"]
    mon = q.groupby("month_label").month_bookings_rollup.first()
    fig, axes = plt.subplots(3, 1, figsize=(10, 6.4))
    axes[0].plot(pd.to_datetime(daily.full_date), daily.n, color=cs.SERIES[2], lw=1)
    axes[0].set_title("Daily", fontsize=10)
    axes[1].bar(pd.to_datetime(q.week_start), q.week_bookings, width=5, color=cs.SERIES[2])
    axes[1].set_title("Rolled up to weeks", fontsize=10)
    axes[2].bar(mon.index, mon.values, color=cs.SERIES[2], width=0.62)
    axes[2].set_title("Rolled up to months", fontsize=10)
    for xv, v in zip(mon.index, mon.values):
        axes[2].text(xv, v, f"{v}", ha="center", va="bottom", fontsize=8)
    axes[2].set_ylim(0, mon.max() * 1.2)
    fig.suptitle("Roll-up: 2025 room bookings  Day > Week > Month", x=0.01, ha="left", fontweight="bold")
    fig.tight_layout()
    save(fig, "c09_rollup")

    # 10 slice Q1 2024
    q = res["Q13"]
    q = q[q.department_name != "Unknown"].set_index("department_name").reindex(cs.DEPT_ORDER)
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.4), sharey=True)
    for ax, col, svc in zip(axes, ["physical_loans", "digital_downloads", "room_bookings"], svc_order):
        ax.barh(q.index[::-1], q[col][::-1], color=cs.SERVICE_COLOR[svc], height=0.62)
        ax.set_title(svc + "s", fontsize=10)
        ax.grid(axis="x"); ax.grid(axis="y", visible=False)
        for yv, v in zip(q.index[::-1], q[col][::-1]):
            ax.text(v, yv, f" {v:,}", va="center", fontsize=8)
        ax.set_xlim(0, q[col].max() * 1.25)
    fig.suptitle("Slice: Q1 2024 only, by department", x=0.01, ha="left", fontweight="bold")
    fig.tight_layout()
    save(fig, "c10_slice_q1_2024")

    # 11 dice
    q = res["Q14"]
    piv = q.pivot_table(index=["year_num", "user_type_name"], columns="resource_type", values="downloads", aggfunc="sum").fillna(0)
    fig, ax = plt.subplots(figsize=(8, 3.8))
    labels = [f"{y}\n{u}" for y, u in piv.index]
    xpos = np.arange(len(piv))
    wbar = 0.26
    for i, rt in enumerate(["E-book", "Journal", "Article"]):
        if rt in piv:
            ax.bar(xpos + (i - 1) * wbar, piv[rt], width=wbar - 0.03, color=cs.SERIES[[1, 3, 4][i]], label=rt)
    ax.set_xticks(xpos, labels, fontsize=8.5)
    ax.legend(ncol=3, loc="upper left")
    ax.set_title("Dice: Engineering x March x students - downloads by resource type")
    save(fig, "c11_dice")

    # 12 pivot heat map (row share %)
    q = res["Q15"].set_index("department_name")
    cols = ["ebook_downloads", "journal_downloads", "article_downloads", "textbook_loans", "reference_loans",
            "monograph_loans", "fiction_loans"]
    names = ["E-book", "Journal", "Article", "Textbook\nloans", "Reference\nloans", "Monograph\nloans", "Fiction\nloans"]
    dig = q[cols[:3]].div(q[cols[:3]].sum(axis=1), axis=0) * 100
    phy = q[cols[3:]].div(q[cols[3:]].sum(axis=1), axis=0) * 100
    mat = pd.concat([dig, phy], axis=1).reindex(cs.DEPT_ORDER)
    fig, ax = plt.subplots(figsize=(9, 4))
    im = ax.imshow(mat.values, cmap=cs.BLUE_SEQ, aspect="auto", vmin=0)
    ax.set_xticks(range(len(names)), names, fontsize=8.5)
    ax.set_yticks(range(len(mat)), mat.index)
    ax.axvline(2.5, color="white", lw=4)
    ax.grid(False)
    for (r, c), v in np.ndenumerate(mat.values):
        ax.text(c, r, f"{v:.0f}%", ha="center", va="center", fontsize=8.5,
                color="white" if v > 45 else cs.TEXT)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title("Pivot: resource mix per department (% of digital | % of physical)")
    fig.colorbar(im, ax=ax, shrink=0.8, label="% of row")
    save(fig, "c12_pivot_heatmap")

    # 13 UG vs graduate
    q = res["Q16"].set_index("student_level")
    metrics = [("loans_per_student", "Loans / student"), ("bookings_per_student", "Room bookings / student"),
               ("downloads_per_student", "Downloads / student*"), ("avg_loan_days", "Avg loan days"),
               ("journal_share_pct", "Journal share of downloads %")]
    fig, axes = plt.subplots(1, len(metrics), figsize=(12.5, 3))
    for ax, (col, title) in zip(axes, metrics):
        ax.bar(q.index, q[col], color=[cs.SERIES[0], cs.SERIES[6]], width=0.6)
        ax.set_title(title, fontsize=9.5)
        for xv, v in zip(q.index, q[col]):
            ax.text(xv, v, f"{v:,.1f}", ha="center", va="bottom", fontsize=8.5)
        ax.set_ylim(0, q[col].max() * 1.22)
        ax.tick_params(axis="x", labelsize=8)
    fig.suptitle("Undergraduate vs graduate usage", x=0.01, ha="left", fontweight="bold")
    fig.text(0.01, -0.04, "* The digital source has no StudentID: downloads by user type ('Student' / 'Grad Student') "
             "divided by registered students of that level.", fontsize=8, color=cs.TEXT2)
    fig.tight_layout()
    save(fig, "c13_ug_vs_grad")

    # 14 digital vs physical - indexed (one axis)
    piv = monthly.pivot(index="month_label", columns="service_type", values="y")
    roll = piv.rolling(12).sum().dropna()
    idxd = roll / roll.iloc[0] * 100
    fig, ax = plt.subplots(figsize=(9, 3.8))
    for svc in svc_order:
        ax.plot(pd.to_datetime(idxd.index), idxd[svc], color=cs.SERVICE_COLOR[svc], lw=2)
        ax.text(pd.to_datetime(idxd.index[-1]), idxd[svc].iloc[-1], f"  {svc} {idxd[svc].iloc[-1]:.0f}",
                va="center", fontsize=9, color=cs.TEXT)
    ax.axhline(100, color="#bdbdbd", lw=1)
    ax.set_title("Rolling 12-month usage, indexed (12 months to Dec 2024 = 100)")
    ax.set_xlim(right=pd.to_datetime(idxd.index[-1]) + pd.Timedelta(days=150))
    save(fig, "c14_digital_vs_physical")

    # 15 rooms popularity
    q = res["Q18"].iloc[::-1]
    fig, ax = plt.subplots(figsize=(8.5, 4.4))
    colors = [cs.SERIES[2] if p else "#9fd9c8" for p in q.has_projector]
    ax.barh(q.room_number + " " + q.room_type, q.utilisation_pct, color=colors, height=0.62)
    ax.grid(axis="x"); ax.grid(axis="y", visible=False)
    for yv, v, cap in zip(q.room_number + " " + q.room_type, q.utilisation_pct, q.capacity):
        ax.text(v, yv, f" {v}%  ({cap} seats)", va="center", fontsize=8)
    ax.set_xlim(0, q.utilisation_pct.max() * 1.35)
    ax.set_title("Room utilisation (booked hours / opening hours)")
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=cs.SERIES[2], label="has projector"), Patch(color="#9fd9c8", label="no projector")],
              loc="lower right")
    save(fig, "c15_room_popularity")

    # 16 correlation scatter (student level)
    ps = pd.read_sql("SELECT s.student_key, s.student_level, "
                     "(SELECT COUNT(*) FROM fact_book_loan f WHERE f.student_key=s.student_key) loans, "
                     "(SELECT COUNT(*) FROM fact_room_booking f WHERE f.student_key=s.student_key) bookings "
                     "FROM dim_student s WHERE s.student_key<>0 AND s.is_current=1", conn)
    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    for lvl, col in [("Undergraduate", cs.SERIES[0]), ("Graduate", cs.SERIES[6])]:
        d = ps[ps.student_level == lvl]
        ax.scatter(d.loans, d.bookings, s=14, alpha=0.55, color=col, label=lvl, edgecolors="white", linewidths=0.4)
    m, b = np.polyfit(ps.loans, ps.bookings, 1)
    xx = np.array([0, ps.loans.max()])
    ax.plot(xx, m * xx + b, color=cs.TEXT2, lw=1.2, ls="--")
    ax.set_xlabel("books borrowed per student")
    ax.set_ylabel("room bookings per student")
    ax.grid(axis="x")
    ax.legend(loc="upper left")
    ax.set_title(f"Borrowing vs room use per student (r = {res['Q19'].pearson_r[0]:.2f})")
    save(fig, "c16_correlation")

    # 17 forecast
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.6))
    for ax, svc in zip(axes, svc_order):
        hist = monthly[monthly.service_type == svc]
        f = fc[fc.service_type == svc]
        xh, xf = pd.to_datetime(hist.month_label), pd.to_datetime(f.month_label)
        ax.plot(xh, hist.y, color=cs.SERVICE_COLOR[svc], lw=1.8)
        ax.plot([xh.iloc[-1], *xf], [hist.y.iloc[-1], *f.forecast], color=cs.SERVICE_COLOR[svc], lw=1.8, ls="--")
        ax.fill_between(xf, f.low_95, f.high_95, color=cs.SERVICE_COLOR[svc], alpha=0.15, lw=0)
        ax.set_title(svc + "s (dashed = forecast)", fontsize=10)
        cs.thousands(ax)
        import matplotlib.dates as mdates
        ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
        ax.tick_params(axis="x", labelsize=8)
    fig.suptitle("Six-month forecast, Dec 2026 - May 2027 (trend x seasonality, 95% band)",
                 x=0.01, ha="left", fontweight="bold")
    fig.tight_layout()
    save(fig, "c17_forecast")

    # 18 anomalies
    q = res["Q22"]
    x = pd.to_datetime(q.week_start)
    fig, ax = plt.subplots(figsize=(10, 3.6))
    ax.plot(x, q.expected_sessions, color="#9c9c9c", lw=1.4, label="expected (same week, other years)")
    ax.plot(x, q.sessions, color=cs.SERIES[1], lw=1.8, label="actual sessions")
    fl = q[q.flag == "DROP"]
    ax.scatter(pd.to_datetime(fl.week_start), fl.sessions, s=60, color=cs.CRITICAL, zorder=5, edgecolors="white", linewidths=1.5)
    if len(fl):
        ax.annotate("e-resource platform outage\n" + ", ".join(fl.week_label), (pd.to_datetime(fl.week_start.iloc[0]), fl.sessions.iloc[0]),
                    xytext=(40, 55), textcoords="offset points", fontsize=8.5,
                    arrowprops=dict(arrowstyle="-", color=cs.TEXT2))
    ax.legend(loc="upper left", ncol=2)
    ax.set_title("Anomaly detection: weekly digital sessions vs seasonal expectation")
    save(fig, "c18_anomaly")


def main():
    conn = sqlite3.connect(DB)
    queries = load_queries()
    res = {}
    for q in queries:
        t0 = time.time()
        res[q["id"]] = pd.read_sql(q["sql"], conn)
        q["ms"] = round((time.time() - t0) * 1000)
        q["rows"] = len(res[q["id"]])
        print(f"{q['id']}  {q['rows']:>4} rows  {q['ms']:>4} ms  {q['title']}")
    monthly, fc, back = forecasts(conn)
    write_excel(queries, res, fc, back, HERE / "query_results.xlsx")
    OS.apply_font(HERE / "query_results.xlsx")
    charts(conn, res, monthly, fc)
    print("Forecast back-test MAPE by service:", back.groupby("service_type").abs_pct_error.mean().round(1).to_dict())
    print(f"Wrote query_results.xlsx and {len(list(CHARTS.glob('*.png')))} charts")


if __name__ == "__main__":
    main()
