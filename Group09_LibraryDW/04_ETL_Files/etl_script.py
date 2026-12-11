"""
etl_script.py - ETL pipeline for the University Library Analytics data warehouse.

Approach: ETL (transform BEFORE load).  Raw extracts land unchanged in the staging tables
(stg_*), are profiled, cleansed and conformed in Python/pandas, validated, and only then
loaded into the dimensional model (dim_* / fact_*).  The whole load of a batch runs in one
database transaction: if any validation fails the batch is rolled back, marked FAILED in
etl_batch_log, and the warehouse is left exactly as it was.

Usage
    python etl_script.py --mode full                       # rebuild everything
    python etl_script.py --mode full --cutoff 2025-11-30   # rebuild "as of" a date (demo)
    python etl_script.py --mode incremental                # load only what is new/changed

Target database: SQLite file 03_Database_Files/library_dw.db (prototype, as allowed by the
brief).  The DDL files in 03_Database_Files are MySQL-8 compatible; statements tagged
"mysql-only" are skipped here.

Every transformation rule has an id (DQ-01 ... DQ-18) that matches
04_ETL_Files/transformation_rules.xlsx and the rule_id column of etl_error_log.
"""
from __future__ import annotations

import argparse
import hashlib
import logging
import os
import re
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

PKG = Path(__file__).resolve().parents[1]                 # Group09_LibraryDW/
SRC_DIR = PKG / "09_Source_Data"
DDL_DIR = PKG / "03_Database_Files"
DB_PATH = DDL_DIR / "library_dw.db"
LOG_DIR = PKG / "04_ETL_Files" / "logs"

HASH_SALT = os.environ.get("LIBDW_HASH_SALT", "demo-salt-change-in-production")
MIN_DATE = date(2020, 1, 1)
LOAN_POLICY_DAYS = 28
DATE_DIM_RANGE = (date(2023, 1, 1), date(2027, 12, 31))

log = logging.getLogger("etl")

# =========================================================================== reference data
DEPARTMENTS = [  # key, code, name, school
    (0, "UNK", "Unknown", "Unknown"),
    (1, "CS", "Computer Science", "Science & Technology"),
    (2, "ENG", "Engineering", "Science & Technology"),
    (3, "BUS", "Business", "Business & Economics"),
    (4, "HSC", "Health Sciences", "Medicine & Health"),
    (5, "EDU", "Education", "Education, Arts & Humanities"),
    (6, "ART", "Arts & Humanities", "Education, Arts & Humanities"),
]
# DQ-01: every spelling found in the sources -> standard code (keys are normalised text)
DEPT_SYNONYMS = {
    "cs": "CS", "computer science": "CS", "compsci": "CS", "comp sci": "CS",
    "eng": "ENG", "engineering": "ENG", "engr": "ENG",
    "bus": "BUS", "business": "BUS", "business admin": "BUS", "business administration": "BUS",
    "hsc": "HSC", "health sciences": "HSC", "health sci": "HSC", "medicine and health": "HSC",
    "edu": "EDU", "education": "EDU", "educ": "EDU",
    "art": "ART", "arts and humanities": "ART", "arts": "ART", "humanities": "ART",
}
USER_TYPES = [(1, "Student", "Undergraduate"), (2, "Graduate Student", "Graduate"),
              (3, "Faculty", "Academic Staff"), (4, "Staff", "Support Staff")]
USER_TYPE_SYNONYMS = {"student": "Student", "grad student": "Graduate Student",
                      "graduate student": "Graduate Student", "postgrad": "Graduate Student",
                      "faculty": "Faculty", "lecturer": "Faculty", "staff": "Staff"}
RESOURCE_TYPE_SYNONYMS = {"e-book": "E-book", "ebook": "E-book", "journal": "Journal",
                          "article": "Article", "articles": "Article"}
BOOK_CATEGORY_SYNONYMS = {"textbook": "Textbook", "reference": "Reference", "fiction": "Fiction",
                          "research monograph": "Research Monograph"}
PURPOSES = [(1, "Study", 0), (2, "Group Project", 1), (3, "Exam Preparation", 0),
            (4, "Meeting", 1), (5, "Presentation Practice", 1)]
PURPOSE_SYNONYMS = {"study": "Study", "group project": "Group Project", "exam preparation": "Exam Preparation",
                    "exam prep": "Exam Preparation", "meeting": "Meeting",
                    "presentation practice": "Presentation Practice"}
TIME_SLOTS = [  # key, label, start, end, day part, precision
    (1, "08:00-10:00", 8, 10, "Morning", "2-hour"), (2, "10:00-12:00", 10, 12, "Morning", "2-hour"),
    (3, "12:00-14:00", 12, 14, "Afternoon", "2-hour"), (4, "14:00-16:00", 14, 16, "Afternoon", "2-hour"),
    (5, "16:00-18:00", 16, 18, "Evening", "2-hour"), (6, "18:00-20:00", 18, 20, "Evening", "2-hour"),
    (7, "Morning (unspecified)", None, None, "Morning", "Day part"),
    (8, "Afternoon (unspecified)", None, None, "Afternoon", "Day part"),
    (9, "Evening (unspecified)", None, None, "Evening", "Day part"),
]
SLOT_BY_START = {s[2]: s[0] for s in TIME_SLOTS if s[2] is not None}
SLOT_DAYPART = {s[0]: s[4] for s in TIME_SLOTS}
SLOT_WORDS = {"morning": 7, "am": 7, "afternoon": 8, "pm": 8, "evening": 9}

# source-specific date formats (DQ-03). Formats are tried in order; the FIRST is the
# documented format of that source, the rest are tolerated legacy formats.
LOAN_DATE_FORMATS = ["%Y-%m-%d", "%d-%m-%Y"]
ROOM_DATE_FORMATS = ["%Y-%m-%d", "%d-%b-%Y"]
SHEET_DATE_FORMATS = {"2024_H1": "%m/%d/%Y", "2024_H2": "%Y-%d-%m", "2025": "%b %d, %Y", "2026": "%b %d, %Y"}
GENERIC_DATE_FORMATS = ["%Y-%m-%d", "%m/%d/%Y", "%b %d, %Y", "%d-%b-%Y", "%d-%m-%Y", "%Y-%d-%m"]


# =========================================================================== helpers
def norm_text(v) -> str:
    """lower-case, '&' -> 'and', remove dots, collapse spaces (used before synonym lookup)."""
    s = str(v or "").strip().lower().replace("&", " and ").replace(".", " ")
    return re.sub(r"\s+", " ", s).strip()


def is_blank(v) -> bool:
    return v is None or (isinstance(v, float) and np.isnan(v)) or str(v).strip().upper() in ("", "NULL", "NONE", "NAN", "N/A")


_date_cache: dict = {}


def parse_date(v, formats) -> tuple[date | None, str | None]:
    """Return (date, format used) or (None, None).  Cached - sources repeat values a lot."""
    key = (v, tuple(formats))
    if key in _date_cache:
        return _date_cache[key]
    res = (None, None)
    s = str(v).strip()
    for f in formats:
        try:
            res = (datetime.strptime(s, f).date(), f)
            break
        except ValueError:
            continue
    _date_cache[key] = res
    return res


def date_key(d: date | None):
    return None if d is None else d.year * 10000 + d.month * 100 + d.day


def to_number(v):
    """DQ-15: '1,234' -> 1234, '2 hrs' -> 2.0, 'two' -> None."""
    if is_blank(v):
        return None
    s = str(v).strip().lower().replace(",", "")
    s = re.sub(r"\s*(hrs?|hours?|mins?|minutes?)$", "", s)
    try:
        return float(s)
    except ValueError:
        return None


def normalise_isbn(v) -> str | None:
    """DQ-09: keep digits; a 13-digit ISBN starting 978/979 -> '978-XXXXXXXXXX'."""
    digits = re.sub(r"\D", "", str(v or ""))
    if len(digits) == 13 and digits[:3] in ("978", "979"):
        return f"{digits[:3]}-{digits[3:]}"
    return None


ROOM_RE = re.compile(r"^\s*(?:room|r)\s*-?\s*(\d{3})\s*$", re.IGNORECASE)


def normalise_room(v) -> str | None:
    """DQ-11: R101 / R-101 / Room101 / room 101 / r101 -> R101."""
    m = ROOM_RE.match(str(v or ""))
    return f"R{m.group(1)}" if m else None


SLOT_12H = re.compile(r"^\s*(\d{1,2})\s*(am|pm)\s*-\s*(\d{1,2})\s*(am|pm)\s*$", re.IGNORECASE)
SLOT_24H = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\s*$")


def normalise_slot(v) -> int | None:
    """DQ-12: '8AM-10AM' / '08:00-10:00' -> 2-hour slot key; 'Morning'/'AM' -> day-part key."""
    s = str(v or "").strip()
    word = SLOT_WORDS.get(s.lower())
    if word:
        return word
    m = SLOT_12H.match(s)
    if m:
        h = int(m.group(1)) % 12 + (12 if m.group(2).lower() == "pm" else 0)
        return SLOT_BY_START.get(h)
    m = SLOT_24H.match(s)
    if m:
        return SLOT_BY_START.get(int(m.group(1)))
    return None


def student_hash(sid: str) -> str:
    return hashlib.sha256((HASH_SALT + sid).encode()).hexdigest()[:16]


def mask_student(sid: str) -> str:
    return f"STU-****-{sid[-3:]}" if sid else "WALK-IN"


class Issues:
    """Collects row-level data-quality events for etl_error_log and the error log file."""

    def __init__(self):
        self.rows: list[dict] = []

    def add(self, severity, source, record, column, rule, value, action):
        self.rows.append(dict(severity=severity, source_system=source, source_record=str(record),
                              column_name=column, rule_id=rule,
                              bad_value=None if value is None else str(value)[:255], action_taken=action))

    def count(self, source=None, severity=None):
        return sum(1 for r in self.rows if (source is None or r["source_system"] == source)
                   and (severity is None or r["severity"] == severity))


# =========================================================================== database
def run_sql_file(conn: sqlite3.Connection, path: Path) -> int:
    """Execute a DDL file statement by statement, skipping statements tagged mysql-only."""
    stmts, buf = [], []
    for line in path.read_text(encoding="utf-8").splitlines():
        buf.append(line)
        if line.split("--", 1)[0].rstrip().endswith(";"):
            stmts.append("\n".join(buf))
            buf = []
    n = 0
    for st in stmts:
        if "mysql-only" in st:
            continue
        conn.execute(st)
        n += 1
    return n


def insert_df(conn, table: str, df: pd.DataFrame) -> int:
    if df.empty:
        return 0
    cols = list(df.columns)
    sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
    data = [tuple(None if (isinstance(x, float) and np.isnan(x)) or x is pd.NaT else
                  (x.isoformat() if isinstance(x, (date, datetime)) else
                   (int(x) if isinstance(x, (np.integer,)) else (float(x) if isinstance(x, np.floating) else x)))
                  for x in row) for row in df.itertuples(index=False, name=None)]
    conn.executemany(sql, data)
    return len(data)


def scalar(conn, sql, params=()):
    r = conn.execute(sql, params).fetchone()
    return r[0] if r else None


# =========================================================================== EXTRACT
def extract(conn, batch_id: int, src: Path) -> dict:
    """Read every source exactly as text and land it in staging."""
    read = dict(dtype=str, keep_default_na=False)
    loans = pd.read_csv(src / "book_transactions.csv", **read)
    rooms = pd.read_csv(src / "room_bookings.csv", **read)
    sheets = pd.read_excel(src / "digital_usage.xlsx", sheet_name=None, dtype=str)
    digital = []
    for name, df in sheets.items():
        df = df.fillna("")
        df.insert(0, "sheet_row", np.arange(2, len(df) + 2))      # Excel row number (header = 1)
        df.insert(0, "sheet_name", name)
        digital.append(df)
    digital = pd.concat(digital, ignore_index=True)
    students = pd.read_csv(src / "reference" / "student_master.csv", **read)
    catalog = pd.read_csv(src / "reference" / "book_catalog.csv", **read)
    room_master = pd.read_csv(src / "reference" / "room_master.csv", **read)

    for t in ("stg_book_transactions", "stg_digital_usage", "stg_room_bookings",
              "stg_student_master", "stg_book_catalog", "stg_room_master"):
        conn.execute(f"DELETE FROM {t}")
    insert_df(conn, "stg_book_transactions", pd.DataFrame({
        "stg_row_id": np.arange(1, len(loans) + 1), "batch_id": batch_id,
        "transaction_id": loans.TransactionID, "student_id": loans.StudentID, "book_isbn": loans.BookISBN,
        "checkout_date": loans.CheckoutDate, "return_date": loans.ReturnDate,
        "department": loans.Department, "book_category": loans.BookCategory}))
    insert_df(conn, "stg_digital_usage", pd.DataFrame({
        "stg_row_id": np.arange(1, len(digital) + 1), "batch_id": batch_id,
        "sheet_name": digital.sheet_name, "sheet_row": digital.sheet_row, "usage_date": digital.Date,
        "user_type": digital.UserType, "resource_type": digital.ResourceType, "faculty": digital.Faculty,
        "resource_title": digital.ResourceTitle, "download_count": digital.DownloadCount,
        "duration_minutes": digital.Duration_Minutes}))
    insert_df(conn, "stg_room_bookings", pd.DataFrame({
        "stg_row_id": np.arange(1, len(rooms) + 1), "batch_id": batch_id,
        "booking_id": rooms.BookingID, "room_number": rooms.RoomNumber, "booking_date": rooms.BookingDate,
        "time_slot": rooms.TimeSlot, "student_id": rooms.StudentID, "duration_hours": rooms.DurationHours,
        "purpose": rooms.Purpose}))
    insert_df(conn, "stg_student_master", pd.DataFrame({
        "student_id": students.StudentID, "department": students.Department, "level": students.Level,
        "intake_year": students.IntakeYear, "batch_id": batch_id}))
    insert_df(conn, "stg_book_catalog", pd.DataFrame({
        "isbn": catalog.ISBN, "title": catalog.Title, "book_category": catalog.BookCategory,
        "subject_dept": catalog.SubjectDept, "batch_id": batch_id}))
    insert_df(conn, "stg_room_master", pd.DataFrame({
        "room_number": room_master.RoomNumber, "floor_no": room_master.Floor, "capacity": room_master.Capacity,
        "room_type": room_master.RoomType, "has_projector": room_master.HasProjector,
        "has_whiteboard": room_master.HasWhiteboard, "computers": room_master.Computers, "batch_id": batch_id}))
    counts = {"BOOK_LENDING": len(loans), "DIGITAL": len(digital), "ROOM_BOOKING": len(rooms)}
    log.info("Extracted to staging: %s (+ %d students, %d catalogue books, %d rooms)",
             counts, len(students), len(catalog), len(room_master))
    return counts


# =========================================================================== TRANSFORM
class Context:
    """Lookups shared by the three source transformations."""

    def __init__(self, conn, issues: Issues, cutoff: date):
        self.issues = issues
        self.cutoff = cutoff
        self.dept_key = {code: key for key, code, _, _ in DEPARTMENTS}
        m = pd.read_sql("SELECT * FROM stg_student_master", conn)
        m["dept_code"] = m.department.map(lambda v: DEPT_SYNONYMS.get(norm_text(v)))
        self.master = m.set_index("student_id")
        self.catalog = pd.read_sql("SELECT * FROM stg_book_catalog", conn)
        self.catalog["isbn_n"] = self.catalog.isbn.map(normalise_isbn)
        self.room_master = pd.read_sql("SELECT * FROM stg_room_master", conn)
        self.unregistered: dict[str, str] = {}        # student id -> dept code seen in transactions

    def dept_code(self, raw):
        return DEPT_SYNONYMS.get(norm_text(raw))

    def master_dept(self, sid):
        if sid in self.master.index:
            return self.master.at[sid, "dept_code"]
        return None


def transform_loans(conn, ctx: Context, dq: list) -> pd.DataFrame:
    SRC = "BOOK_LENDING"
    iss = ctx.issues
    raw = pd.read_sql("SELECT * FROM stg_book_transactions ORDER BY stg_row_id", conn)
    dq_before = {
        "rows": len(raw),
        "exact duplicate rows (same TransactionID)": int(raw.duplicated("transaction_id").sum()),
        "distinct department spellings": raw.department.replace("", np.nan).nunique(),
        "missing department": int((raw.department.str.strip() == "").sum()),
        "missing / NULL ReturnDate": int(raw.return_date.map(is_blank).sum()),
        "date values not in ISO 8601": int((~raw.checkout_date.str.match(r"^\d{4}-\d{2}-\d{2}$")).sum()),
        "ISBN without hyphen": int((~raw.book_isbn.str.contains("-")).sum()),
        "distinct book category spellings": raw.book_category.nunique(),
    }
    # DQ-06 exact duplicates
    dup_mask = raw.duplicated("transaction_id", keep="first")
    for r in raw[dup_mask].itertuples():
        iss.add("WARNING", SRC, f"TransactionID={r.transaction_id}", "TransactionID", "DQ-06",
                r.transaction_id, "exact duplicate removed (kept first occurrence)")
    df = raw[~dup_mask].copy()

    out = []
    for r in df.itertuples():
        rec = f"TransactionID={r.transaction_id}"
        co, _ = parse_date(r.checkout_date, LOAN_DATE_FORMATS)
        if co is None:
            iss.add("ERROR", SRC, rec, "CheckoutDate", "DQ-03", r.checkout_date, "row rejected: unparseable date")
            continue
        ret = None
        if not is_blank(r.return_date):
            ret, _ = parse_date(r.return_date, LOAN_DATE_FORMATS)
            if ret is None:
                iss.add("ERROR", SRC, rec, "ReturnDate", "DQ-03", r.return_date, "row rejected: unparseable date")
                continue
        if not (MIN_DATE <= co <= date.today()):
            iss.add("ERROR", SRC, rec, "CheckoutDate", "DQ-04", co, "row rejected: date out of range")
            continue
        if ret is not None and ret < co:
            iss.add("ERROR", SRC, rec, "ReturnDate", "DQ-04", f"{r.checkout_date} -> {r.return_date}",
                    "row rejected: return before checkout")
            continue
        if co > ctx.cutoff:
            continue                                       # not yet happened at the as-of date
        if ret is not None and ret > ctx.cutoff:
            ret = None                                     # still on loan at the as-of date
        isbn = normalise_isbn(r.book_isbn)
        if isbn is None:
            iss.add("ERROR", SRC, rec, "BookISBN", "DQ-09", r.book_isbn, "row rejected: invalid ISBN")
            continue
        sid = r.student_id.strip().upper()
        rec_dept = ctx.dept_code(r.department) if r.department.strip() else None
        if r.department.strip() and rec_dept is None:
            iss.add("WARNING", SRC, rec, "Department", "DQ-01", r.department, "unknown spelling -> master data lookup")
        m_dept = ctx.master_dept(sid)
        if sid not in ctx.master.index:
            iss.add("WARNING", SRC, rec, "StudentID", "DQ-14", sid,
                    "student not in registrar master -> created from transaction")
            ctx.unregistered.setdefault(sid, rec_dept or "UNK")
        if rec_dept is None:
            dept = m_dept or "UNK"
            iss.add("WARNING", SRC, rec, "Department", "DQ-02", r.department or "(blank)",
                    f"missing -> looked up from student master: {dept}")
        elif m_dept and m_dept != rec_dept:
            dept = m_dept
            iss.add("WARNING", SRC, rec, "Department", "DQ-02", r.department, f"conflicts with master -> {m_dept}")
        else:
            dept = rec_dept
        cat = BOOK_CATEGORY_SYNONYMS.get(norm_text(r.book_category), "Unclassified")
        out.append(dict(transaction_id=int(r.transaction_id), student_id=sid, isbn=isbn, record_category=cat,
                        checkout_date=co, return_date=ret, dept_code=dept))
    clean = pd.DataFrame(out)
    # DQ-07 logical duplicates: same student + book + checkout date -> keep lowest id
    clean = clean.sort_values("transaction_id")
    ldup = clean.duplicated(["student_id", "isbn", "checkout_date"], keep="first")
    for r in clean[ldup].itertuples():
        iss.add("WARNING", SRC, f"TransactionID={r.transaction_id}", "TransactionID", "DQ-07",
                f"{mask_student(r.student_id)}|{r.isbn}|{r.checkout_date}",
                "logical duplicate (same student, book, date) removed")
    clean = clean[~ldup].reset_index(drop=True)
    clean["loan_duration_days"] = [(rt - c).days if rt is not None else None
                                   for c, rt in zip(clean.checkout_date, clean.return_date)]
    clean["is_returned"] = clean.return_date.notna().astype(int)
    clean["is_overdue"] = [int((not pd.isna(d) and d > LOAN_POLICY_DAYS) or
                               (pd.isna(d) and (ctx.cutoff - c).days > LOAN_POLICY_DAYS))
                           for d, c in zip(clean.loan_duration_days, clean.checkout_date)]
    dq_after = {
        "rows": len(clean), "exact duplicate rows (same TransactionID)": int(clean.transaction_id.duplicated().sum()),
        "distinct department spellings": clean.dept_code.nunique(),
        "missing department": int((clean.dept_code == "UNK").sum()),
        "missing / NULL ReturnDate": int(clean.return_date.isna().sum()),
        "date values not in ISO 8601": 0, "ISBN without hyphen": 0,
        "distinct book category spellings": clean.record_category.nunique(),
    }
    dq.extend((SRC, k, dq_before[k], dq_after[k]) for k in dq_before)
    log.info("Loans: %d raw -> %d clean", len(raw), len(clean))
    return clean


def transform_digital(conn, ctx: Context, dq: list) -> pd.DataFrame:
    SRC = "DIGITAL"
    iss = ctx.issues
    raw = pd.read_sql("SELECT * FROM stg_digital_usage ORDER BY stg_row_id", conn)
    content_cols = ["usage_date", "user_type", "resource_type", "faculty", "resource_title",
                    "download_count", "duration_minutes"]
    dq_before = {
        "rows": len(raw),
        "exact duplicate rows": int(raw.duplicated(["sheet_name"] + content_cols).sum()),
        "distinct date formats": raw.sheet_name.map(lambda n: SHEET_DATE_FORMATS.get(n, "?")).nunique(),
        "distinct faculty spellings": raw.faculty.nunique(),
        "distinct resource type spellings": raw.resource_type.nunique(),
        "distinct user type spellings": raw.user_type.nunique(),
        "missing Duration_Minutes": int(raw.duration_minutes.map(is_blank).sum()),
        "DownloadCount stored with thousands separator": int(raw.download_count.str.contains(",").sum()),
    }
    out = []
    for r in raw.itertuples():
        rec = f"{r.sheet_name}!row{r.sheet_row}"
        fmt = SHEET_DATE_FORMATS.get(r.sheet_name)
        d, used = parse_date(r.usage_date, [fmt] if fmt else GENERIC_DATE_FORMATS)
        if d is None:
            d, used = parse_date(r.usage_date, GENERIC_DATE_FORMATS)
            if d is not None:
                iss.add("WARNING", SRC, rec, "Date", "DQ-03", r.usage_date, f"non-standard format for sheet, parsed as {used}")
        if d is None:
            iss.add("ERROR", SRC, rec, "Date", "DQ-03", r.usage_date, "row rejected: unparseable date")
            continue
        if r.sheet_name[:4].isdigit() and d.year != int(r.sheet_name[:4]):
            iss.add("ERROR", SRC, rec, "Date", "DQ-04", r.usage_date, "row rejected: date outside the sheet's period")
            continue
        if d > ctx.cutoff:
            continue
        cnt = to_number(r.download_count)
        if cnt is None or cnt < 1 or cnt != int(cnt):
            iss.add("ERROR", SRC, rec, "DownloadCount", "DQ-15" if cnt is None else "DQ-16", r.download_count,
                    "row rejected: download count not a positive integer")
            continue
        mins = to_number(r.duration_minutes)
        if mins is not None and not (1 <= mins <= 1440):
            iss.add("WARNING", SRC, rec, "Duration_Minutes", "DQ-16", r.duration_minutes, "out of range -> set NULL")
            mins = None
        ut = USER_TYPE_SYNONYMS.get(norm_text(r.user_type))
        rt = RESOURCE_TYPE_SYNONYMS.get(norm_text(r.resource_type))
        if ut is None or rt is None:
            iss.add("ERROR", SRC, rec, "UserType/ResourceType", "DQ-10", f"{r.user_type}/{r.resource_type}",
                    "row rejected: unknown category")
            continue
        dept = ctx.dept_code(r.faculty)
        if dept is None:
            iss.add("WARNING", SRC, rec, "Faculty", "DQ-01", r.faculty, "unknown faculty -> Unknown department")
            dept = "UNK"
        out.append(dict(sheet_name=r.sheet_name, source_ref=rec, usage_date=d, user_type=ut, resource_type=rt,
                        dept_code=dept, resource_title=r.resource_title.strip(), download_count=int(cnt),
                        reading_minutes=None if mins is None else int(round(mins))))
    clean = pd.DataFrame(out)
    # DQ-06 exact duplicates (identical content in the same sheet, after standardisation)
    key = ["sheet_name", "usage_date", "user_type", "resource_type", "dept_code", "resource_title",
           "download_count", "reading_minutes"]
    dmask = clean.fillna({"reading_minutes": -1}).duplicated(key, keep="first")
    for r in clean[dmask].itertuples():
        iss.add("WARNING", SRC, r.source_ref, "(whole row)", "DQ-06", r.resource_title, "exact duplicate removed")
    clean = clean[~dmask].reset_index(drop=True)
    # DQ-17 missing reading time: keep NULL in reading_minutes, impute type average in *_est
    avg = clean.groupby("resource_type").reading_minutes.mean().round(1)
    clean["is_reading_imputed"] = clean.reading_minutes.isna().astype(int)
    clean["reading_minutes_est"] = clean.reading_minutes.astype(float).fillna(clean.resource_type.map(avg))
    dq_after = {
        "rows": len(clean), "exact duplicate rows": 0, "distinct date formats": 1,
        "distinct faculty spellings": clean.dept_code.nunique(),
        "distinct resource type spellings": clean.resource_type.nunique(),
        "distinct user type spellings": clean.user_type.nunique(),
        "missing Duration_Minutes": int(clean.reading_minutes.isna().sum()),
        "DownloadCount stored with thousands separator": 0,
    }
    dq.extend((SRC, k, dq_before[k], dq_after[k]) for k in dq_before)
    log.info("Digital: %d raw -> %d clean (imputed reading time on %d rows, averages %s)",
             len(raw), len(clean), clean.is_reading_imputed.sum(), avg.to_dict())
    return clean


def transform_rooms(conn, ctx: Context, dq: list) -> pd.DataFrame:
    SRC = "ROOM_BOOKING"
    iss = ctx.issues
    raw = pd.read_sql("SELECT * FROM stg_room_bookings ORDER BY stg_row_id", conn)
    dq_before = {
        "rows": len(raw),
        "exact duplicate rows (same BookingID)": int(raw.duplicated("booking_id").sum()),
        "distinct room number spellings": raw.room_number.nunique(),
        "distinct time slot spellings": raw.time_slot.nunique(),
        "distinct purpose spellings": raw.purpose.nunique(),
        "missing StudentID (walk-ins)": int((raw.student_id.str.strip() == "").sum()),
        "dates not in ISO 8601": int((~raw.booking_date.str.match(r"^\d{4}-\d{2}-\d{2}$")).sum()),
        "DurationHours not numeric": int(raw.duration_hours.map(lambda v: re.fullmatch(r"\d+(\.\d+)?", v) is None).sum()),
    }
    dmask = raw.duplicated("booking_id", keep="first")
    for r in raw[dmask].itertuples():
        iss.add("WARNING", SRC, f"BookingID={r.booking_id}", "BookingID", "DQ-06", r.booking_id,
                "exact duplicate removed (kept first occurrence)")
    df = raw[~dmask]
    known_rooms = set(ctx.room_master.room_number.map(normalise_room))
    out = []
    for r in df.itertuples():
        rec = f"BookingID={r.booking_id}"
        d, _ = parse_date(r.booking_date, ROOM_DATE_FORMATS)
        if d is None:
            iss.add("ERROR", SRC, rec, "BookingDate", "DQ-03", r.booking_date, "row rejected: unparseable date")
            continue
        if not (MIN_DATE <= d <= date.today()):
            iss.add("ERROR", SRC, rec, "BookingDate", "DQ-04", r.booking_date, "row rejected: out of range")
            continue
        if d > ctx.cutoff:
            continue
        room = normalise_room(r.room_number)
        if room is None or room not in known_rooms:
            iss.add("ERROR", SRC, rec, "RoomNumber", "DQ-11", r.room_number, "row rejected: room not in facilities register")
            continue
        slot = normalise_slot(r.time_slot)
        if slot is None:
            iss.add("ERROR", SRC, rec, "TimeSlot", "DQ-12", r.time_slot, "row rejected: unrecognised time slot")
            continue
        hours = to_number(r.duration_hours)
        if hours is None:
            iss.add("ERROR", SRC, rec, "DurationHours", "DQ-15", r.duration_hours, "row rejected: not numeric")
            continue
        if not (0 < hours <= 12):
            iss.add("ERROR", SRC, rec, "DurationHours", "DQ-16", r.duration_hours, "row rejected: outside 0-12 h")
            continue
        purpose = PURPOSE_SYNONYMS.get(norm_text(r.purpose))
        if purpose is None:
            iss.add("WARNING", SRC, rec, "Purpose", "DQ-10", r.purpose, "unknown purpose -> Study")
            purpose = "Study"
        sid = r.student_id.strip().upper() or None
        if sid is None:
            dept = "UNK"                                    # DQ-13 walk-in
        else:
            dept = ctx.master_dept(sid)
            if dept is None:
                iss.add("WARNING", SRC, rec, "StudentID", "DQ-14", sid, "student not in registrar master")
                ctx.unregistered.setdefault(sid, "UNK")
                dept = "UNK"
        out.append(dict(booking_id=int(r.booking_id), booking_date=d, room_number=room, time_slot_key=slot,
                        student_id=sid, dept_code=dept, purpose=purpose, duration_hours=round(hours, 1)))
    clean = pd.DataFrame(out).sort_values("booking_id").reset_index(drop=True)
    # DQ-08 near duplicates: same room + date + student with overlapping slot -> keep lowest id
    drop_ids = set()
    named = clean[clean.student_id.notna()]
    for _, g in named.groupby(["room_number", "booking_date", "student_id"]):
        if len(g) < 2:
            continue
        kept = []
        for r in g.itertuples():
            clash = next((k for k in kept if k.time_slot_key == r.time_slot_key or
                          (SLOT_DAYPART[k.time_slot_key] == SLOT_DAYPART[r.time_slot_key] and
                           (k.time_slot_key >= 7 or r.time_slot_key >= 7))), None)
            if clash is not None:
                drop_ids.add(r.booking_id)
                iss.add("WARNING", SRC, f"BookingID={r.booking_id}", "(row)", "DQ-08",
                        f"same as BookingID={clash.booking_id}", "near duplicate removed")
            else:
                kept.append(r)
    clean = clean[~clean.booking_id.isin(drop_ids)].reset_index(drop=True)
    clean["is_walk_in"] = clean.student_id.isna().astype(int)
    dq_after = {
        "rows": len(clean), "exact duplicate rows (same BookingID)": 0,
        "distinct room number spellings": clean.room_number.nunique(),
        "distinct time slot spellings": clean.time_slot_key.nunique(),
        "distinct purpose spellings": clean.purpose.nunique(),
        "missing StudentID (walk-ins)": int(clean.is_walk_in.sum()),
        "dates not in ISO 8601": 0, "DurationHours not numeric": 0,
    }
    dq.extend((SRC, k, dq_before[k], dq_after[k]) for k in dq_before)
    log.info("Rooms: %d raw -> %d clean (%d near duplicates)", len(raw), len(clean), len(drop_ids))
    return clean


# =========================================================================== LOAD
def build_dim_date(conn):
    d0, d1 = DATE_DIM_RANGE
    rows = []
    d = d0
    while d <= d1:
        iso = d.isocalendar()
        sem = "Semester 1" if d.month >= 9 else ("Semester 2" if d.month <= 5 else "Long Vacation")
        exam = int((d.month == 4 and d.day >= 15) or d.month == 5 or (d.month == 11 and d.day >= 15)
                   or (d.month == 12 and d.day <= 15))
        rows.append(dict(date_key=date_key(d), full_date=d, day_of_month=d.day, day_of_week=d.isoweekday(),
                         day_name=d.strftime("%A"), is_weekend=int(d.isoweekday() >= 6), iso_week=iso[1],
                         iso_year=iso[0], week_label=f"{iso[0]}-W{iso[1]:02d}",
                         week_start_date=d - timedelta(days=d.isoweekday() - 1), month_num=d.month,
                         month_name=d.strftime("%B"), month_label=f"{d.year}-{d.month:02d}",
                         quarter_num=(d.month - 1) // 3 + 1, quarter_label=f"{d.year}-Q{(d.month - 1) // 3 + 1}",
                         year_num=d.year, semester=sem, is_exam_period=exam))
        d += timedelta(days=1)
    insert_df(conn, "dim_date", pd.DataFrame(rows))


def load_static_dims(conn, ctx: Context):
    insert_df(conn, "dim_department", pd.DataFrame(DEPARTMENTS, columns=[
        "department_key", "department_code", "department_name", "school"]))
    insert_df(conn, "dim_user_type", pd.DataFrame(USER_TYPES, columns=["user_type_key", "user_type_name", "academic_level"]))
    insert_df(conn, "dim_booking_purpose", pd.DataFrame(PURPOSES, columns=["purpose_key", "purpose_name", "is_collaborative"]))
    insert_df(conn, "dim_time_slot", pd.DataFrame(TIME_SLOTS, columns=[
        "time_slot_key", "slot_label", "start_hour", "end_hour", "day_part", "slot_precision"]))
    rm = ctx.room_master.copy()
    rm["room_number"] = rm.room_number.map(normalise_room)
    rm["capacity"] = rm.capacity.astype(int)
    band = pd.cut(rm.capacity, [0, 2, 6, 12, 999], labels=["1-2 seats", "3-6 seats", "7-12 seats", "13+ seats"])
    insert_df(conn, "dim_room", pd.DataFrame({
        "room_key": np.arange(1, len(rm) + 1), "room_number": rm.room_number, "floor_no": rm.floor_no.astype(int),
        "capacity": rm.capacity, "capacity_band": band.astype(str), "room_type": rm.room_type,
        "has_projector": rm.has_projector.astype(int), "has_whiteboard": rm.has_whiteboard.astype(int),
        "computers": rm.computers.astype(int)}))
    # unknown student member (walk-ins, missing ids)
    conn.execute("INSERT INTO dim_student VALUES (0, '0000000000000000', 'WALK-IN', 0, 'Unknown', NULL, "
                 "'SYSTEM', '1900-01-01', '9999-12-31', 1)")


def upsert_students(conn, ctx: Context, batch_date: date) -> dict:
    """SCD type 2 on department/level.  Returns student_id -> current student_key."""
    cur = pd.read_sql("SELECT s.student_key, i.student_id, s.department_key, s.student_level "
                      "FROM dim_student s JOIN sec_student_identity i ON i.student_key = s.student_key "
                      "WHERE s.is_current = 1", conn)
    current = {r.student_id: r for r in cur.itertuples()}
    next_key = (scalar(conn, "SELECT MAX(student_key) FROM dim_student") or 0) + 1
    new_rows, ident, changed = [], [], 0
    wanted = [(sid, m.dept_code or "UNK", m.level, int(m.intake_year), "REGISTRAR")
              for sid, m in ctx.master.iterrows()]
    wanted += [(sid, dept, "Unknown", None, "TRANSACTION") for sid, dept in ctx.unregistered.items()
               if sid not in ctx.master.index]
    for sid, dept, level, intake, source in wanted:
        dk = ctx.dept_key[dept]
        old = current.get(sid)
        if old is not None:
            if old.department_key == dk and old.student_level == level:
                continue
            conn.execute("UPDATE dim_student SET valid_to = ?, is_current = 0 WHERE student_key = ?",
                         ((batch_date - timedelta(days=1)).isoformat(), old.student_key))
            changed += 1
        new_rows.append(dict(student_key=next_key, student_hash=student_hash(sid), student_id_masked=mask_student(sid),
                             department_key=dk, student_level=level, intake_year=intake, record_source=source,
                             valid_from=date(1900, 1, 1) if old is None else batch_date, valid_to=date(9999, 12, 31),
                             is_current=1))
        ident.append(dict(student_key=next_key, student_id=sid))
        next_key += 1
    insert_df(conn, "dim_student", pd.DataFrame(new_rows))
    insert_df(conn, "sec_student_identity", pd.DataFrame(ident))
    log.info("dim_student: %d new rows (%d SCD-2 changes)", len(new_rows), changed)
    keys = pd.read_sql("SELECT i.student_id, s.student_key FROM dim_student s JOIN sec_student_identity i "
                       "ON i.student_key = s.student_key WHERE s.is_current = 1", conn)
    return dict(zip(keys.student_id, keys.student_key))


def upsert_books(conn, ctx: Context, loans: pd.DataFrame) -> dict:
    existing = pd.read_sql("SELECT isbn, book_key FROM dim_book", conn)
    have = set(existing.isbn)
    next_key = (scalar(conn, "SELECT MAX(book_key) FROM dim_book") or 0) + 1
    rows = []
    cat = ctx.catalog.dropna(subset=["isbn_n"]).drop_duplicates("isbn_n")
    for r in cat.itertuples():
        if r.isbn_n not in have:
            rows.append(dict(book_key=next_key, isbn=r.isbn_n, title=r.title.strip(),
                             book_category=BOOK_CATEGORY_SYNONYMS.get(norm_text(r.book_category), "Unclassified"),
                             subject_area=r.subject_dept))
            have.add(r.isbn_n)
            next_key += 1
    # DQ-09: ISBNs borrowed but missing from the catalogue get a placeholder member
    for isbn, c in loans.drop_duplicates("isbn")[["isbn", "record_category"]].itertuples(index=False):
        if isbn not in have:
            ctx.issues.add("WARNING", "BOOK_LENDING", f"ISBN={isbn}", "BookISBN", "DQ-09", isbn,
                           "not in catalogue -> placeholder book created")
            rows.append(dict(book_key=next_key, isbn=isbn, title="(title not in catalogue)", book_category=c,
                             subject_area="Unknown"))
            have.add(isbn)
            next_key += 1
    insert_df(conn, "dim_book", pd.DataFrame(rows))
    k = pd.read_sql("SELECT isbn, book_key FROM dim_book", conn)
    return dict(zip(k.isbn, k.book_key))


def upsert_resources(conn, digital: pd.DataFrame) -> dict:
    ex = pd.read_sql("SELECT resource_title, resource_type, resource_key FROM dim_resource", conn)
    have = set(zip(ex.resource_title, ex.resource_type))
    next_key = (scalar(conn, "SELECT MAX(resource_key) FROM dim_resource") or 0) + 1
    rows = []
    for t, ty in digital[["resource_title", "resource_type"]].drop_duplicates().itertuples(index=False):
        if (t, ty) not in have:
            rows.append(dict(resource_key=next_key, resource_title=t, resource_type=ty))
            have.add((t, ty))
            next_key += 1
    insert_df(conn, "dim_resource", pd.DataFrame(rows))
    k = pd.read_sql("SELECT resource_title, resource_type, resource_key FROM dim_resource", conn)
    return {(a, b): c for a, b, c in k.itertuples(index=False)}


def load_facts(conn, ctx, loans, digital, rooms, batch_id, skeys, bkeys, rkeys) -> dict:
    stats = {}
    dk = ctx.dept_key
    # ---------------- fact_book_loan (insert new, update returned) - accumulating snapshot
    loans = loans.assign(student_key=loans.student_id.map(skeys), book_key=loans.isbn.map(bkeys),
                         department_key=loans.dept_code.map(dk),
                         checkout_date_key=loans.checkout_date.map(date_key),
                         return_date_key=loans.return_date.map(lambda d: date_key(d) if d is not None else None))
    existing = pd.read_sql("SELECT transaction_id, is_returned FROM fact_book_loan", conn)
    open_ids = set(existing[existing.is_returned == 0].transaction_id)
    new = loans[~loans.transaction_id.isin(set(existing.transaction_id))]
    next_key = (scalar(conn, "SELECT MAX(loan_key) FROM fact_book_loan") or 0) + 1
    new = new.assign(loan_key=np.arange(next_key, next_key + len(new)), loan_count=1, batch_id=batch_id)
    cols = ["loan_key", "transaction_id", "checkout_date_key", "return_date_key", "student_key", "department_key",
            "book_key", "loan_count", "loan_duration_days", "is_returned", "is_overdue", "batch_id"]
    stats["fact_book_loan_inserted"] = insert_df(conn, "fact_book_loan", new[cols].astype(object))
    upd = loans[loans.transaction_id.isin(open_ids)]
    n_upd = 0
    for r in upd.itertuples():
        cur = conn.execute("UPDATE fact_book_loan SET return_date_key=?, loan_duration_days=?, is_returned=?, "
                           "is_overdue=?, batch_id=? WHERE transaction_id=? AND is_returned=0 AND "
                           "(? = 1 OR is_overdue <> ?)",
                           (r.return_date_key, None if pd.isna(r.loan_duration_days) else int(r.loan_duration_days),
                            int(r.is_returned), int(r.is_overdue), batch_id, int(r.transaction_id),
                            int(r.is_returned), int(r.is_overdue)))
        n_upd += cur.rowcount
    stats["fact_book_loan_updated"] = n_upd

    # ---------------- fact_digital_usage (append rows newer than the watermark)
    wm = scalar(conn, "SELECT last_event_date FROM etl_watermark WHERE source_system='DIGITAL'")
    if wm:
        digital = digital[digital.usage_date > date.fromisoformat(wm)]
    next_key = (scalar(conn, "SELECT MAX(usage_key) FROM fact_digital_usage") or 0) + 1
    dig = pd.DataFrame({
        "usage_key": np.arange(next_key, next_key + len(digital)),
        "date_key": digital.usage_date.map(date_key).values, "department_key": digital.dept_code.map(dk).values,
        "user_type_key": digital.user_type.map({n: k for k, n, _ in USER_TYPES}).values,
        "resource_key": [rkeys[(t, ty)] for t, ty in zip(digital.resource_title, digital.resource_type)],
        "download_count": digital.download_count.values, "reading_minutes": digital.reading_minutes.values,
        "reading_minutes_est": digital.reading_minutes_est.values, "is_reading_imputed": digital.is_reading_imputed.values,
        "source_ref": digital.source_ref.values, "batch_id": batch_id})
    stats["fact_digital_usage_inserted"] = insert_df(conn, "fact_digital_usage", dig.astype(object))

    # ---------------- fact_room_booking (insert unseen booking ids)
    have = set(pd.read_sql("SELECT booking_id FROM fact_room_booking", conn).booking_id)
    rooms = rooms[~rooms.booking_id.isin(have)]
    room_keys = dict(conn.execute("SELECT room_number, room_key FROM dim_room").fetchall())
    next_key = (scalar(conn, "SELECT MAX(booking_key) FROM fact_room_booking") or 0) + 1
    rb = pd.DataFrame({
        "booking_key": np.arange(next_key, next_key + len(rooms)), "booking_id": rooms.booking_id.values,
        "date_key": rooms.booking_date.map(date_key).values, "room_key": rooms.room_number.map(room_keys).values,
        "time_slot_key": rooms.time_slot_key.values,
        "student_key": rooms.student_id.map(lambda s: skeys.get(s, 0) if s else 0).values,
        "department_key": rooms.dept_code.map(dk).values,
        "purpose_key": rooms.purpose.map({n: k for k, n, _ in PURPOSES}).values,
        "booking_count": 1, "duration_hours": rooms.duration_hours.values, "is_walk_in": rooms.is_walk_in.values,
        "batch_id": batch_id})
    stats["fact_room_booking_inserted"] = insert_df(conn, "fact_room_booking", rb.astype(object))
    return stats


def validate(conn) -> list[str]:
    """DQ-18 post-load checks. Any failure aborts the batch (rollback)."""
    problems = []
    fk = conn.execute("PRAGMA foreign_key_check").fetchall()
    if fk:
        problems.append(f"{len(fk)} foreign-key violations, e.g. {fk[:3]}")
    checks = {
        "duplicate transaction_id": "SELECT COUNT(*) - COUNT(DISTINCT transaction_id) FROM fact_book_loan",
        "duplicate booking_id": "SELECT COUNT(*) - COUNT(DISTINCT booking_id) FROM fact_room_booking",
        "loan with NULL surrogate key": "SELECT COUNT(*) FROM fact_book_loan WHERE student_key IS NULL OR book_key IS NULL OR department_key IS NULL",
        "booking with NULL surrogate key": "SELECT COUNT(*) FROM fact_room_booking WHERE room_key IS NULL OR purpose_key IS NULL OR department_key IS NULL",
        "digital with NULL surrogate key": "SELECT COUNT(*) FROM fact_digital_usage WHERE user_type_key IS NULL OR resource_key IS NULL OR department_key IS NULL",
        "negative loan duration": "SELECT COUNT(*) FROM fact_book_loan WHERE loan_duration_days < 0",
        "returned loan without return date": "SELECT COUNT(*) FROM fact_book_loan WHERE is_returned = 1 AND return_date_key IS NULL",
        "more than one current row per student": "SELECT COUNT(*) FROM (SELECT i.student_id FROM dim_student s JOIN sec_student_identity i ON i.student_key=s.student_key WHERE s.is_current=1 GROUP BY i.student_id HAVING COUNT(*)>1) x",
    }
    for name, sql in checks.items():
        n = scalar(conn, sql)
        if n:
            problems.append(f"{name}: {n}")
    return problems


# =========================================================================== orchestration
def write_error_log_file(conn, batch_id: int, path: Path):
    df = pd.read_sql("SELECT * FROM etl_error_log WHERE batch_id = ? ORDER BY error_id", conn, params=(batch_id,))
    b = conn.execute("SELECT * FROM etl_batch_log WHERE batch_id = ?", (batch_id,)).fetchone()
    lines = ["=" * 100, f"LIBRARY DW - ETL ERROR LOG   batch {batch_id}   mode {b[1]}   started {b[2]}   status {b[4]}",
             "=" * 100, "", "SUMMARY BY RULE", "-" * 100]
    summ = df.groupby(["source_system", "rule_id", "severity"]).size().reset_index(name="n")
    for r in summ.itertuples():
        lines.append(f"  {r.source_system:<14} {r.rule_id:<6} {r.severity:<8} {r.n:>6} rows")
    lines += ["", f"  TOTAL: {len(df)} events  ({(df.severity == 'ERROR').sum()} rows rejected, "
                  f"{(df.severity == 'WARNING').sum()} rows corrected / removed as duplicates)", "",
              "DETAIL (first 5 events per source and rule; full list in table etl_error_log)", "-" * 100,
              f"{'time':<20}{'sev':<9}{'source':<14}{'rule':<7}{'record':<26}{'column':<17}{'value':<28}action"]
    for _, g in df.groupby(["source_system", "rule_id"], sort=True):
        for r in g.head(5).itertuples():
            lines.append(f"{r.logged_at:<20}{r.severity:<9}{r.source_system:<14}{r.rule_id:<7}{str(r.source_record)[:25]:<26}"
                         f"{str(r.column_name)[:16]:<17}{str(r.bad_value)[:27]:<28}{r.action_taken}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run(mode: str, cutoff: date | None, db_path: Path, src: Path) -> int:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    if mode == "full" and db_path.exists():
        db_path.unlink()                                   # SQLite equivalent of DROP DATABASE
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    fresh = scalar(conn, "SELECT COUNT(*) FROM sqlite_master WHERE name='fact_book_loan'") == 0
    if mode == "incremental" and fresh:
        raise SystemExit("No warehouse found - run --mode full first.")
    if fresh:
        for f in ["02_create_staging_tables.sql", "03_create_dimension_tables.sql", "04_create_fact_tables.sql",
                  "05_create_indexes.sql", "06_create_olap_views.sql"]:
            n = run_sql_file(conn, DDL_DIR / f)
            log.info("DDL %-34s %3d statements", f, n)
        conn.commit()
    else:
        # recreate staging only (control tables use IF NOT EXISTS and keep their history)
        run_sql_file(conn, DDL_DIR / "02_create_staging_tables.sql")

    batch_id = (scalar(conn, "SELECT MAX(batch_id) FROM etl_batch_log") or 0) + 1
    started = datetime.now()
    conn.execute("INSERT INTO etl_batch_log (batch_id, load_mode, started_at, status) VALUES (?,?,?, 'RUNNING')",
                 (batch_id, mode.upper(), started.isoformat(sep=" ", timespec="seconds")))
    conn.commit()
    fh = logging.FileHandler(LOG_DIR / f"etl_batch_{batch_id:03d}.log", mode="w", encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(message)s"))
    log.addHandler(fh)
    log.info("=== batch %d  mode=%s  cutoff=%s  db=%s", batch_id, mode, cutoff, db_path.name)
    issues = Issues()
    t0 = time.time()
    try:
        extracted = extract(conn, batch_id, src)
        conn.commit()                                      # staging is kept even if the load fails
        ctx = Context(conn, issues, cutoff or date.today())
        dq: list = []
        loans = transform_loans(conn, ctx, dq)
        digital = transform_digital(conn, ctx, dq)
        rooms = transform_rooms(conn, ctx, dq)

        # ---- LOAD (single transaction)
        if fresh:
            build_dim_date(conn)
            load_static_dims(conn, ctx)
            # security catalogue references dim_department, so it is created after it is filled
            log.info("DDL 07_security_rbac.sql  %3d statements", run_sql_file(conn, DDL_DIR / "07_security_rbac.sql"))
        skeys = upsert_students(conn, ctx, cutoff or date.today())
        bkeys = upsert_books(conn, ctx, loans)
        rkeys = upsert_resources(conn, digital)
        stats = load_facts(conn, ctx, loans, digital, rooms, batch_id, skeys, bkeys, rkeys)
        log.info("Load stats: %s", stats)
        problems = validate(conn)
        if problems:
            raise RuntimeError("post-load validation failed: " + "; ".join(problems))
        log.info("Post-load validation passed (FK integrity, uniqueness, keys, SCD consistency)")

        now = datetime.now().isoformat(sep=" ", timespec="seconds")
        start_id = (scalar(conn, "SELECT MAX(error_id) FROM etl_error_log") or 0) + 1
        err = pd.DataFrame(issues.rows)
        if not err.empty:
            err.insert(0, "logged_at", now)
            err.insert(0, "batch_id", batch_id)
            err.insert(0, "error_id", np.arange(start_id, start_id + len(err)))
            insert_df(conn, "etl_error_log", err)
        insert_df(conn, "etl_dq_metrics", pd.DataFrame(
            [(batch_id, s, m, b, a) for s, m, b, a in dq],
            columns=["batch_id", "source_system", "metric", "before_value", "after_value"]))
        # watermarks
        for srcname, nid, ev in [
            ("BOOK_LENDING", scalar(conn, "SELECT MAX(transaction_id) FROM fact_book_loan"), None),
            ("ROOM_BOOKING", scalar(conn, "SELECT MAX(booking_id) FROM fact_room_booking"), None),
            ("DIGITAL", None, scalar(conn, "SELECT MAX(d.full_date) FROM fact_digital_usage f JOIN dim_date d ON d.date_key=f.date_key"))]:
            conn.execute("DELETE FROM etl_watermark WHERE source_system=?", (srcname,))
            conn.execute("INSERT INTO etl_watermark VALUES (?,?,?,?)", (srcname, nid, ev, now))
        loaded = stats["fact_book_loan_inserted"] + stats["fact_digital_usage_inserted"] + stats["fact_room_booking_inserted"]
        rejected = issues.count(severity="ERROR")
        conn.execute("UPDATE etl_batch_log SET finished_at=?, status='SUCCESS', rows_extracted=?, rows_loaded=?, "
                     "rows_rejected=?, message=? WHERE batch_id=?",
                     (now, sum(extracted.values()), loaded, rejected,
                      f"{stats}; cutoff={cutoff}; {time.time() - t0:.1f}s", batch_id))
        conn.execute("INSERT INTO sec_audit_log VALUES ((SELECT COALESCE(MAX(audit_id),0)+1 FROM sec_audit_log), "
                     "?, 'etl_service', 'etl', 'ETL', 'warehouse', ?, ?, 'ALLOWED')",
                     (now, f"batch {batch_id} {mode}", loaded))
        conn.commit()
        log.info("Batch %d SUCCESS in %.1fs: extracted=%s loaded=%d rejected=%d warnings=%d",
                 batch_id, time.time() - t0, extracted, loaded, rejected, issues.count(severity="WARNING"))
        write_error_log_file(conn, batch_id, LOG_DIR / f"error_log_batch_{batch_id:03d}.txt")
        return 0
    except Exception as e:                                 # failure handling: rollback + record
        conn.rollback()
        log.exception("Batch %d FAILED - rolled back: %s", batch_id, e)
        conn.execute("UPDATE etl_batch_log SET finished_at=?, status='FAILED', message=? WHERE batch_id=?",
                     (datetime.now().isoformat(sep=" ", timespec="seconds"), str(e)[:1000], batch_id))
        conn.commit()
        return 1
    finally:
        log.removeHandler(fh)
        fh.close()
        conn.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=["full", "incremental"], default="full")
    ap.add_argument("--cutoff", type=date.fromisoformat, help="load only events up to this date (YYYY-MM-DD)")
    ap.add_argument("--db", type=Path, default=DB_PATH)
    ap.add_argument("--source-dir", type=Path, default=SRC_DIR)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s", stream=sys.stdout)
    sys.exit(run(a.mode, a.cutoff, a.db, a.source_dir))


if __name__ == "__main__":
    main()
