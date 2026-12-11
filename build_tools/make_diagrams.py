"""Draws the architecture, galaxy-schema, ERD and ETL-flow diagrams (PNG) with matplotlib."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "Group09_LibraryDW"
OUT = ROOT / "build_tools" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
NAVY, BLUE, ORANGE, AQUA, GREY = "#0e3d7e", "#257de0", "#f47230", "#00b894", "#666666"
LIGHT = {"blue": "#e8f1fd", "orange": "#fdeee6", "aqua": "#e0f6f0", "grey": "#f2f2f2", "yellow": "#fdf3d9",
         "violet": "#eeeafd", "red": "#fde8e8"}
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 9.5})


def box(ax, x, y, w, h, text, fc, ec, size=9, bold=False, align="center", radius=0.02):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={radius}", fc=fc, ec=ec, lw=1.3))
    ax.text(x + (w / 2 if align == "center" else 0.012), y + h / 2, text, ha=align, va="center", fontsize=size,
            fontweight="bold" if bold else "normal", color="#191919", linespacing=1.35)


def arrow(ax, x1, y1, x2, y2, color=GREY, style="-|>", lw=1.3, ls="-", rad=0.0):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style, mutation_scale=12, color=color, lw=lw,
                                 linestyle=ls, connectionstyle=f"arc3,rad={rad}"))


def canvas(w, h):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    return fig, ax


# ----------------------------------------------------------------------------- architecture
def architecture():
    fig, ax = canvas(13, 7.2)
    ax.text(0.01, 0.97, "Four-tier data warehouse architecture (Kimball bottom-up, bus of conformed dimensions)",
            fontsize=13, fontweight="bold", color=NAVY)
    tiers = [(0.01, "1  SOURCE TIER", "blue"), (0.255, "2  STAGING TIER", "yellow"), (0.50, "3  WAREHOUSE TIER", "aqua"),
             (0.745, "4  PRESENTATION / OLAP TIER", "orange")]
    for x, t, c in tiers:
        ax.add_patch(FancyBboxPatch((x, 0.17), 0.235, 0.74, boxstyle="round,pad=0,rounding_size=0.015",
                                    fc=LIGHT[c], ec="none"))
        ax.text(x + 0.012, 0.88, t, fontsize=10, fontweight="bold", color=NAVY)
    src = [("Book Lending System\nMySQL - book_transactions", 0.72), ("Digital Resources\nExcel - digital_usage.xlsx (4 sheets)", 0.58),
           ("Room Booking web app\nCSV - room_bookings.csv", 0.44), ("Reference / master data\nstudents · catalogue · rooms", 0.30)]
    for t, y in src:
        box(ax, 0.025, y, 0.205, 0.1, t, "white", BLUE, 8.5)
        arrow(ax, 0.232, y + 0.05, 0.268, y + 0.05)
    box(ax, 0.27, 0.55, 0.205, 0.27, "Staging area  (stg_*)\nraw text, exactly as extracted\n\n"
                                      "profile -> cleanse -> conform\n(Python / pandas, rules DQ-01..18)", "white", "#d29a00", 8.5)
    box(ax, 0.27, 0.30, 0.205, 0.2, "ETL control\netl_batch_log · etl_error_log\netl_dq_metrics · etl_watermark",
        "white", "#d29a00", 8.5)
    arrow(ax, 0.477, 0.685, 0.513, 0.685)
    box(ax, 0.515, 0.62, 0.205, 0.2, "3 fact tables\nfact_book_loan\nfact_digital_usage\nfact_room_booking", "white", AQUA, 8.5, True)
    box(ax, 0.515, 0.30, 0.205, 0.28, "9 conformed dimensions\ndim_date · dim_department\ndim_student (SCD-2) · dim_book\n"
                                      "dim_resource · dim_user_type\ndim_room · dim_time_slot\ndim_booking_purpose",
        "white", AQUA, 8.5)
    arrow(ax, 0.6175, 0.585, 0.6175, 0.615, style="-", color=AQUA, lw=2)
    arrow(ax, 0.722, 0.6, 0.758, 0.6)
    pres = [("ROLAP views\nv_library_usage · v_usage_cube", 0.72), ("25 business SQL queries\ndrill · roll-up · slice · dice · pivot", 0.58),
            ("3 Excel dashboards\nexecutive · department · operational", 0.44), ("Advanced analytics\ncorrelation · forecast · anomalies", 0.30)]
    for t, y in pres:
        box(ax, 0.76, y, 0.205, 0.1, t, "white", ORANGE, 8.5)
    # cross-cutting
    box(ax, 0.01, 0.075, 0.97, 0.07, "SECURITY (cross-cutting):  RBAC admin / analyst / dept_head  ·  row-level views  ·  "
                                     "pseudonymised StudentID + masking  ·  TLS in transit, AES at rest  ·  audit log",
        LIGHT["red"], "#dc3c3d", 9)
    box(ax, 0.01, 0.0, 0.97, 0.065, "OPERATIONS:  nightly incremental ETL · weekly full + daily incremental encrypted "
                                    "backups · automated restore test · error log review", LIGHT["grey"], GREY, 9)
    fig.savefig(OUT / "architecture.png", dpi=170, bbox_inches="tight")
    plt.close(fig)


# ----------------------------------------------------------------------------- galaxy schema
def galaxy():
    fig, ax = canvas(13, 8)
    ax.text(0.01, 0.97, "Galaxy schema (fact constellation): 3 business-process stars sharing conformed dimensions",
            fontsize=13, fontweight="bold", color=NAVY)
    facts = {"fact_book_loan": (0.08, 0.42), "fact_digital_usage": (0.37, 0.42), "fact_room_booking": (0.64, 0.42)}
    fm = {"fact_book_loan": "loan_count · loan_duration_days\nis_returned · is_overdue",
          "fact_digital_usage": "download_count · reading_minutes\nreading_minutes_est",
          "fact_room_booking": "booking_count · duration_hours\nis_walk_in"}
    for n, (x, y) in facts.items():
        box(ax, x, y, 0.17, 0.13, f"\n\n{fm[n]}", "#fff6ea", ORANGE, 8.5)
        ax.text(x + 0.085, y + 0.1, n, ha="center", fontsize=9.5, fontweight="bold")
    shared = {"dim_date": (0.385, 0.80), "dim_department": (0.385, 0.10), "dim_student": (0.20, 0.80)}
    own = {"dim_book": (0.0, 0.70), "dim_resource": (0.20, 0.22), "dim_user_type": (0.56, 0.22),
           "dim_room": (0.86, 0.75), "dim_time_slot": (0.86, 0.45), "dim_booking_purpose": (0.86, 0.15)}
    for n, (x, y) in {**shared, **own}.items():
        conf = n in shared
        box(ax, x, y, 0.14, 0.07, n + ("\n(conformed)" if conf else ""),
            "#e7f7f2" if conf else "#eef4fd", AQUA if conf else BLUE, 8.5, conf)
    def c(n, side="c"):
        x, y = {**shared, **own}[n]
        return x + 0.07, y + 0.035
    def fpt(n):
        x, y = facts[n]
        return x + 0.085, y + 0.065
    links = [("fact_book_loan", "dim_date"), ("fact_book_loan", "dim_student"), ("fact_book_loan", "dim_department"),
             ("fact_book_loan", "dim_book"),
             ("fact_digital_usage", "dim_date"), ("fact_digital_usage", "dim_department"), ("fact_digital_usage", "dim_user_type"),
             ("fact_digital_usage", "dim_resource"),
             ("fact_room_booking", "dim_date"), ("fact_room_booking", "dim_student"), ("fact_room_booking", "dim_department"),
             ("fact_room_booking", "dim_room"), ("fact_room_booking", "dim_time_slot"), ("fact_room_booking", "dim_booking_purpose")]
    for f, d in links:
        (x1, y1), (x2, y2) = fpt(f), c(d)
        ax.plot([x1, x2], [y1, y2], color=AQUA if d in shared else "#9dc8f7", lw=1.4, zorder=0)
    ax.text(0.01, 0.02, "dim_date is role-playing (checkout date, return date, usage date, booking date).  "
                        "dim_student -> dim_department and sec_student_identity (restricted) are not drawn.",
            fontsize=8.5, color=GREY)
    fig.savefig(OUT / "galaxy_schema.png", dpi=170, bbox_inches="tight")
    plt.close(fig)


# ----------------------------------------------------------------------------- ERD
def erd():
    conn = sqlite3.connect(PKG / "03_Database_Files" / "library_dw.db")
    def cols(t):
        info = conn.execute(f"PRAGMA table_info({t})").fetchall()
        fks = {r[3] for r in conn.execute(f"PRAGMA foreign_key_list({t})")}
        out = []
        for r in info:
            tag = "PK " if r[5] else ("FK " if r[1] in fks else "   ")
            out.append((tag, r[1], r[2]))
        return out
    layout = {  # table: (x, y_top)
        "dim_book": (0.01, 0.97), "dim_student": (0.01, 0.58), "sec_student_identity": (0.01, 0.18),
        "fact_book_loan": (0.215, 0.97), "dim_department": (0.215, 0.43),
        "dim_date": (0.42, 0.97), "fact_digital_usage": (0.42, 0.43),
        "fact_room_booking": (0.625, 0.97), "dim_user_type": (0.625, 0.43), "dim_resource": (0.625, 0.22),
        "dim_room": (0.83, 0.97), "dim_time_slot": (0.83, 0.62), "dim_booking_purpose": (0.83, 0.37),
    }
    fig, ax = canvas(16, 12)
    ax.set_xlim(0, 1.03)
    lh = 0.0175
    pos = {}
    for t, (x, yt) in layout.items():
        cl = cols(t)
        w, h = 0.185, lh * (len(cl) + 1.4)
        color = ORANGE if t.startswith("fact") else ("#dc3c3d" if t.startswith("sec") else BLUE)
        ax.add_patch(FancyBboxPatch((x, yt - h), w, h, boxstyle="round,pad=0,rounding_size=0.006", fc="white", ec=color, lw=1.4))
        ax.add_patch(FancyBboxPatch((x, yt - lh * 1.3), w, lh * 1.3, boxstyle="round,pad=0,rounding_size=0.006", fc=color, ec=color))
        ax.text(x + 0.006, yt - lh * 0.65, t, va="center", color="white", fontweight="bold", fontsize=9)
        for i, (tag, name, typ) in enumerate(cl):
            y = yt - lh * (1.95 + i)
            ax.text(x + 0.005, y, tag, fontsize=7, color=NAVY if tag.strip() == "PK" else "#b5541c", fontweight="bold",
                    family="Consolas", va="center")
            ax.text(x + 0.027, y, name, fontsize=7.4, va="center")
            ax.text(x + w - 0.004, y, typ.lower(), fontsize=6.6, va="center", ha="right", color=GREY)
        pos[t] = (x, yt, w, h)
    for t in layout:
        for r in conn.execute(f"PRAGMA foreign_key_list({t})"):
            ref = r[2]
            x1, y1t, w1, h1 = pos[t]
            x2, y2t, w2, h2 = pos[ref]
            a = (x1 + w1 / 2, y1t - h1 / 2)
            b = (x2 + w2 / 2, y2t - h2 / 2)
            # attach to nearest vertical edges
            if abs(a[0] - b[0]) > 0.05:
                a = (x1 + (w1 if b[0] > a[0] else 0), a[1])
                b = (x2 + (0 if b[0] > a[0] else w2), b[1])
            else:
                a = (a[0], y1t - (h1 if b[1] < a[1] else 0))
                b = (b[0], y2t - (0 if b[1] < a[1] else h2))
            ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="-|>", color="#9c9c9c", lw=0.9,
                                                            connectionstyle="arc3,rad=0.08"))
    ax.text(0.01, 0.005, "Entity-Relationship Diagram - physical model generated from the live database (PRAGMA table_info / "
                         "foreign_key_list).  Arrows point from the many side (FK) to the one side (PK).  "
                         "Orange = fact, blue = dimension, red = restricted.", fontsize=9, color=GREY)
    fig.savefig(OUT / "erd.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


# ----------------------------------------------------------------------------- ETL flow
def etl_flow():
    fig, ax = canvas(12, 13)
    ax.set_ylim(-0.06, 1)
    ax.text(0.01, 0.985, "ETL process flowchart (etl_script.py)", fontsize=13, fontweight="bold", color=NAVY)
    W, H, X = 0.5, 0.045, 0.24
    steps = [
        ("START  python etl_script.py --mode full | incremental", "grey"),
        ("Open batch: new batch_id, status RUNNING in etl_batch_log", "grey"),
        ("EXTRACT  read CSV / 4 Excel sheets / CSV + masters as TEXT", "blue"),
        ("Land in staging stg_*  (commit - raw data kept for audit)", "yellow"),
        ("PROFILE  'before' data-quality metrics per source", "yellow"),
        ("TRANSFORM  de-duplicate (exact, logical, near)  DQ-06/07/08", "aqua"),
        ("Standardise names: department, room, slot, type, purpose  DQ-01/10/11/12", "aqua"),
        ("Parse dates by source format -> ISO 8601; range checks  DQ-03/04", "aqua"),
        ("Convert & validate numbers; handle missing values  DQ-05/13/15/16/17", "aqua"),
        ("LOAD dimensions: static dims, students SCD-2, books, resources", "orange"),
        ("LOAD facts: insert new ids, update returned loans, digital > watermark", "orange"),
    ]
    y = 0.93
    centers = []
    for t, c in steps:
        box(ax, X, y, W, H, t, LIGHT[c], {"grey": GREY, "blue": BLUE, "yellow": "#d29a00", "aqua": AQUA,
                                          "orange": ORANGE}[c], 8.8)
        centers.append(y)
        y -= 0.07
    for a, b in zip(centers, centers[1:]):
        arrow(ax, X + W / 2, a, X + W / 2, b + H)
    # reject branch
    box(ax, 0.78, 0.50, 0.21, 0.13, "Row fails a rule?\nERROR -> row rejected\nWARNING -> row fixed\n"
                                    "both -> etl_error_log", LIGHT["red"], "#dc3c3d", 8.5)
    arrow(ax, X + W, centers[6] + H / 2, 0.78, 0.58, color="#dc3c3d", ls="--")
    # decision
    yd = y - 0.02
    ax.add_patch(plt.Polygon([[0.5, yd + 0.06], [0.64, yd], [0.5, yd - 0.06], [0.36, yd]], fc="white", ec=NAVY, lw=1.4))
    ax.text(0.5, yd, "POST-LOAD\nVALIDATION\nFK, uniqueness,\nkeys, SCD  (DQ-18)", ha="center", va="center", fontsize=8)
    arrow(ax, 0.5, centers[-1], 0.5, yd + 0.06)
    box(ax, 0.02, yd - 0.16, 0.3, 0.09, "FAIL -> ROLLBACK whole load\nbatch status FAILED + message\n"
                                         "warehouse unchanged; staging kept", LIGHT["red"], "#dc3c3d", 8.5)
    arrow(ax, 0.36, yd, 0.17, yd - 0.07, color="#dc3c3d")
    ax.text(0.22, yd + 0.01, "fail", color="#dc3c3d", fontsize=9, fontweight="bold")
    box(ax, 0.6, yd - 0.16, 0.38, 0.09, "PASS -> write error log + DQ metrics,\nupdate watermarks, batch SUCCESS,\n"
                                         "COMMIT, audit entry, error_log_batch_NNN.txt", LIGHT["aqua"], AQUA, 8.5)
    arrow(ax, 0.64, yd, 0.79, yd - 0.07, color="#00806a")
    ax.text(0.73, yd + 0.01, "pass", color="#00806a", fontsize=9, fontweight="bold")
    fig.savefig(OUT / "etl_flowchart.png", dpi=170, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    architecture()
    galaxy()
    erd()
    etl_flow()
    import shutil
    (PKG / "03_Database_Files" / "diagrams").mkdir(exist_ok=True)
    for n in ["architecture", "erd", "galaxy_schema"]:
        shutil.copy(OUT / f"{n}.png", PKG / "03_Database_Files" / "diagrams" / f"{n}.png")
    shutil.copy(OUT / "etl_flowchart.png", PKG / "04_ETL_Files" / "etl_flowchart.png")
    print("figures:", sorted(p.name for p in OUT.glob("*.png")))
