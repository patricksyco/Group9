"""Shared data access + helpers for the document builders."""
from __future__ import annotations

import shutil
import sqlite3
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "Group09_LibraryDW"
FIG = ROOT / "build_tools" / "figures"
MD_OUT = ROOT / "build_tools" / "docs_md"
DB = PKG / "03_Database_Files" / "library_dw.db"
sys.path.insert(0, str(PKG / "05_Analytics_Package"))
import run_analytics  # noqa: E402

GROUP = "Group 9"
GROUP_FILE = "Group09"
MEMBERS = [("HAKIZIMANA Daniel", "26RP00437", "Data Architect & Database Designer"),
           ("MUHIZI SHYAKA Patrick", "26RP20491", "ETL Specialist & Data Quality Manager"),
           ("NIKUZWE Marie Mercie", "26RP00265", "Analytics, Reporting & Security Lead")]
COURSE = "Data Mining and Data Warehousing - FA1 Group Work"
INSTITUTION = "Rwanda Polytechnic - Huye College"
DATE = "December 2026"


def collect_images():
    FIG.mkdir(exist_ok=True)
    for p in (ROOT / "build_tools" / "assets").glob("*.png"):
        shutil.copy(p, FIG / p.name)
    for p in (PKG / "06_Dashboards" / "metabase" / "screenshots").glob("*.png"):
        shutil.copy(p, FIG / p.name)
    for p in (PKG / "05_Analytics_Package" / "charts").glob("*.png"):
        shutil.copy(p, FIG / p.name)
    for p in (PKG / "06_Dashboards").glob("*.jpg"):
        shutil.copy(p, FIG / p.name)


def conn():
    return sqlite3.connect(DB)


def results():
    c = conn()
    qs = run_analytics.load_queries()
    res = {q["id"]: pd.read_sql(q["sql"], c) for q in qs}
    return qs, res


def md_table(df: pd.DataFrame, max_rows: int | None = None, floatfmt="{:,.1f}", intfmt="{:,}") -> str:
    d = df if max_rows is None else df.head(max_rows)
    def f(v):
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return ""
        if isinstance(v, bool):
            return str(v)
        if isinstance(v, int) or (hasattr(v, "dtype") and "int" in str(v.dtype)):
            return intfmt.format(int(v)) if abs(int(v)) >= 10000 else str(int(v))
        if isinstance(v, float):
            return floatfmt.format(v)
        return str(v).replace("|", "/").replace("\n", " ")
    lines = ["| " + " | ".join(str(c) for c in d.columns) + " |", "|" + "---|" * len(d.columns)]
    for row in d.itertuples(index=False):
        lines.append("| " + " | ".join(f(v) for v in row) + " |")
    out = "\n".join(lines)
    if max_rows is not None and len(df) > max_rows:
        out += f"\n\n<p class=\"small\">... {len(df) - max_rows} more rows (full result in query_results.xlsx)</p>"
    return out + "\n"


def img(name: str, caption: str, width: int = 495) -> str:
    return f'\n<img src="{name}" width="{width}"/>\n\n<p class="caption">{caption}</p>\n'


def members_table() -> str:
    rows = "".join(f"<tr><td>{i}</td><td><b>{n}</b></td><td>{sid}</td><td>{r}</td></tr>"
                   for i, (n, sid, r) in enumerate(MEMBERS, 1))
    return ('<table><tr><th>#</th><th>Name</th><th>Reg. number</th><th>Role</th></tr>' + rows + "</table>")


def cover(title: str, subtitle: str, extra: str = "") -> str:
    return (f'<p><img src="rp_huye_logo.png" width="640" height="87"></p>\n\n'
            f'<div class="cover-title">{title}</div>\n\n<div class="cover-sub">{subtitle}</div>\n\n'
            f'<div class="cover-meta"><b>Project:</b> University Library Analytics Data Warehouse<br/>'
            f'<b>Course:</b> {COURSE}<br/><b>Institution:</b> {INSTITUTION}<br/>'
            f'<b>Group:</b> {GROUP}<br/><b>Date:</b> {DATE}{extra}</div>\n\n'
            + members_table() + "\n\n" + PAGEBREAK)


PAGEBREAK = '\n<br clear="all" style="page-break-before: always">\n\n'


def sql_block(sql: str) -> str:
    return f"\n```sql\n{sql.strip()}\n```\n"
