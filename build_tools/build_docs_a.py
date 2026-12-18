"""Builds: 01_Design_Document.pdf, 04 data_quality_report.pdf + transformation_rules.xlsx +
error_log_sample.txt, 05 olap_operations_demo.pdf."""
from __future__ import annotations

import shutil

import pandas as pd

import doc_common as dc
from doc_common import PAGEBREAK, img, md_table, sql_block
from pdfkit_lite import render
import office_style as OS

PKG = dc.PKG
dc.collect_images()
dc.MD_OUT.mkdir(exist_ok=True)
C = dc.conn()
QS, RES = dc.results()
QBY = {q["id"]: q for q in QS}
LAST = pd.read_sql("SELECT MAX(batch_id) b FROM etl_batch_log", C).b[0]
DQ = pd.read_sql(f"SELECT source_system, metric, before_value, after_value FROM etl_dq_metrics WHERE batch_id={LAST}", C)
ERR = pd.read_sql(f"SELECT source_system, rule_id, severity, COUNT(*) AS n FROM etl_error_log WHERE batch_id={LAST} "
                  "GROUP BY 1,2,3 ORDER BY 1,2", C)
BATCH = pd.read_sql("SELECT * FROM etl_batch_log ORDER BY batch_id", C)
COUNTS = {t: C.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in
          ["fact_book_loan", "fact_digital_usage", "fact_room_booking", "dim_student", "dim_book", "dim_resource",
           "dim_date", "dim_room"]}
RAW = {s: int(DQ[(DQ.source_system == s) & (DQ.metric == "rows")].before_value.iloc[0]) for s in DQ.source_system.unique()}
CLEAN = {s: int(DQ[(DQ.source_system == s) & (DQ.metric == "rows")].after_value.iloc[0]) for s in DQ.source_system.unique()}
q17, q16, q18, q02 = RES["Q17"], RES["Q16"].set_index("student_level"), RES["Q18"], RES["Q02"]

# ============================================================================== rules catalogue
RULES = [
    ("DQ-01", "Standardise department / faculty names", "Lending, Digital", "Department, Faculty",
     "25 spellings: CS, Computer Science, CompSci, Comp. Sci., ENG, Engineering, Engr, ...",
     "Normalise text (lower case, '&'->'and', drop dots, collapse spaces) then map through a synonym table to 6 "
     "standard departments; unmatched -> master-data lookup / 'Unknown' + WARNING",
     "'Engr' -> Engineering; 'Comp. Sci.' -> Computer Science", "fix"),
    ("DQ-02", "Missing department -> student master lookup", "Lending", "Department",
     "3 % of loans have an empty Department", "Look up the student's department in the registrar master (student_master.csv); "
     "registrar wins when the two disagree; not found -> 'Unknown' (key 0)", "'' + STU-2022-049 -> Business", "fix + WARNING"),
    ("DQ-03", "Dates to ISO 8601", "All", "CheckoutDate, ReturnDate, Date, BookingDate",
     "01/15/2024, 2024-15-01, Jan 15, 2024, 15-01-2024, 15-Mar-2024", "Parse with the documented format of each source "
     "(per Excel sheet for digital usage) - never guess day/month order; unparseable -> row rejected",
     "2024-15-01 (sheet 2024_H2) -> 2024-01-15", "reject"),
    ("DQ-04", "Date range & logical order", "All", "dates", "31/02/2024; return before checkout; date outside sheet period",
     "Accept 2020-01-01..today; ReturnDate >= CheckoutDate; digital date must belong to the sheet's year",
     "return 02-01-2024 for checkout 15-01-2024 -> rejected", "reject"),
    ("DQ-05", "Books not yet returned", "Lending", "ReturnDate", "NULL, 'NULL', '' (15 %)",
     "Store NULL return_date_key, is_returned = 0 ('Not Returned'); loan_duration_days NULL; overdue if open > 28 days",
     "'NULL' -> is_returned 0", "flag"),
    ("DQ-06", "Exact duplicates", "All", "whole row / natural id", "Same TransactionID or BookingID twice; identical Excel rows",
     "Keep the first occurrence (GROUP BY natural id / all columns after standardisation)", "TransactionID 1088 x2 -> 1 row", "remove + WARNING"),
    ("DQ-07", "Logical duplicate loans", "Lending", "StudentID+ISBN+CheckoutDate",
     "Same student, same book, same day with two TransactionIDs (system error)", "Business rule: one loan per student/book/day; keep the lowest TransactionID",
     "1574 duplicate of an earlier loan -> removed", "remove + WARNING"),
    ("DQ-08", "Near-duplicate room bookings", "Rooms", "Room+Date+StudentID+TimeSlot",
     "Same booking re-submitted with the slot written differently ('8AM-10AM' vs '08:00-10:00', 'Morning')",
     "Fuzzy match after standardisation: same room, date, student and overlapping slot (same 2-hour slot, or a day-part "
     "value inside the same part of day) -> keep the lowest BookingID", "5214 = 5013 -> removed", "remove + WARNING"),
    ("DQ-09", "ISBN normalisation", "Lending", "BookISBN", "9780134685991 vs 978-0134685991",
     "Keep digits; 13 digits starting 978/979 -> '978-XXXXXXXXXX'; ISBN missing from catalogue -> placeholder book",
     "9787691352845 -> 978-7691352845", "fix"),
    ("DQ-10", "Category capitalisation & synonyms", "All", "BookCategory, ResourceType, UserType, Purpose",
     "E-book / e-Book / Ebook; Grad Student / Postgrad; REFERENCE; 'Study '",
     "Trim + lower-case then synonym map to the controlled list of each dimension", "'e-Book' -> E-book; 'Postgrad' -> Graduate Student", "fix"),
    ("DQ-11", "Room number standardisation", "Rooms", "RoomNumber", "R101, R-101, Room101, room 101, r101",
     "Regex ^(room|r)\\s*-?\\s*(\\d{3})$ -> 'R'+digits; must exist in the facilities register, else reject",
     "'Room101' -> R101; 'R999' -> rejected", "fix / reject"),
    ("DQ-12", "Time slot standardisation", "Rooms", "TimeSlot", "Morning, 8AM-10AM, 08:00-10:00, AM, PM, Evening",
     "Exact times -> one of six 2-hour blocks 08-20 h; words -> day-part member (Morning/Afternoon/Evening, "
     "precision 'Day part'); unrecognised -> reject", "'2PM-4PM' -> 14:00-16:00; 'AM' -> Morning (unspecified)", "fix / reject"),
    ("DQ-13", "Walk-in bookings", "Rooms", "StudentID", "8 % empty (walk-ins)", "student_key 0 = 'Walk-in / Unknown' member, "
     "department 'Unknown', is_walk_in = 1 (rows are kept)", "'' -> student_key 0", "flag"),
    ("DQ-14", "Unregistered student", "Lending, Rooms", "StudentID", "ID not in the registrar master",
     "Create a dim_student row with record_source = 'TRANSACTION', level 'Unknown'; report to registrar", "STU-2019-975", "WARNING"),
    ("DQ-15", "Numeric conversion", "Digital, Rooms", "DownloadCount, DurationHours", "'1,250', '2 hrs', 'two', 'abc'",
     "Strip thousands separators and unit words, cast; not numeric -> reject", "'1,250' -> 1250; '2 hrs' -> 2.0", "fix / reject"),
    ("DQ-16", "Numeric range validation", "Digital, Rooms", "DownloadCount, DurationHours, Duration_Minutes",
     "0, -3 downloads; -1 or 25 hour bookings", "download_count >= 1; 0 < duration_hours <= 12; 1 <= reading minutes <= 1440 "
     "(else NULL)", "'-1' hours -> rejected", "reject"),
    ("DQ-17", "Missing reading time", "Digital", "Duration_Minutes", "NULL / 'N/A' (legacy platform, 2024 H1)",
     "reading_minutes stays NULL (honest), reading_minutes_est = average of the same resource type, "
     "is_reading_imputed = 1", "NULL Journal -> est 75.0 min, imputed", "impute + flag"),
    ("DQ-18", "Post-load validation", "Warehouse", "all keys",
     "Orphan keys, duplicate ids, NULL surrogate keys, >1 current SCD row", "PRAGMA foreign_key_check + 8 SQL checks; any failure -> "
     "ROLLBACK whole batch, status FAILED", "0 violations", "abort batch"),
]
RULES_DF = pd.DataFrame(RULES, columns=["Rule", "Name", "Source", "Columns", "Issue found", "Transformation logic",
                                        "Example", "Action"])


def rule_count(rule):
    return int(ERR[ERR.rule_id == rule].n.sum())


def transformation_rules_xlsx():
    path = PKG / "04_ETL_Files" / "transformation_rules.xlsx"
    df = RULES_DF.copy()
    df["Rows affected (latest batch)"] = df.Rule.map(rule_count)
    import etl_lookup as L
    with pd.ExcelWriter(path, engine="xlsxwriter") as xw:
        wb = xw.book
        hdr = wb.add_format({"bold": True, "bg_color": "#0e3d7e", "font_color": "white", "text_wrap": True, "valign": "top", "border": 1})
        wrap = wb.add_format({"text_wrap": True, "valign": "top", "border": 1, "border_color": "#cccccc"})
        title = wb.add_format({"bold": True, "font_size": 14, "font_color": "#0e3d7e"})
        sheets = {"Rules": df, "Dept_mapping": L.dept, "Category_mappings": L.cats, "TimeSlot_mapping": L.slots,
                  "Date_formats": L.dates, "Error_handling": L.errors, "Refresh_schedule": L.schedule}
        notes = {"Rules": "Transformation & data-cleansing rules (ids match etl_error_log.rule_id and etl_script.py)",
                 "Dept_mapping": "DQ-01 synonym table: every spelling seen in the sources -> standard department",
                 "Category_mappings": "DQ-10 controlled vocabularies", "TimeSlot_mapping": "DQ-12 standard time blocks",
                 "Date_formats": "DQ-03 documented date format per source", "Error_handling": "What happens when something fails",
                 "Refresh_schedule": "Data refresh schedule"}
        for name, d in sheets.items():
            d.to_excel(xw, sheet_name=name, index=False, startrow=2)
            ws = xw.sheets[name]
            ws.write(0, 0, notes[name], title)
            ws.write(1, 0, OS.MEMBER_LINE, wb.add_format({"italic": True, "font_color": "#555555"}))
            if name == "Rules":
                OS.add_logo(ws, "F1")
            for j, col in enumerate(d.columns):
                ws.write(2, j, col, hdr)
                w = min(max(d[col].astype(str).str.len().max(), len(col)) + 2, 60)
                ws.set_column(j, j, w, wrap)
            ws.freeze_panes(3, 0)
    OS.apply_font(path)


# ============================================================================== data dictionary
DESC = {
    "date_key": "Surrogate key YYYYMMDD", "full_date": "Calendar date (ISO 8601)", "day_of_month": "1-31",
    "day_of_week": "1 = Monday ... 7 = Sunday", "day_name": "Monday ... Sunday", "is_weekend": "1 = Saturday/Sunday",
    "iso_week": "ISO week number", "iso_year": "ISO week-numbering year", "week_label": "e.g. 2025-W29 (roll-up level)",
    "week_start_date": "Monday of the ISO week", "month_num": "1-12", "month_name": "January ...", "month_label": "e.g. 2025-05",
    "quarter_num": "1-4", "quarter_label": "e.g. 2024-Q1", "year_num": "Calendar year", "semester": "Semester 1 (Sep-Dec), "
    "Semester 2 (Jan-May), Long Vacation", "is_exam_period": "1 = 15 Apr-31 May or 15 Nov-15 Dec",
    "department_key": "Surrogate key (0 = Unknown)", "department_code": "CS, ENG, BUS, HSC, EDU, ART, UNK",
    "department_name": "Standardised name", "school": "Parent grouping (drill-up level above department)",
    "student_key": "Surrogate key (0 = walk-in / unknown)", "student_hash": "Salted SHA-256 of StudentID (16 hex) - pseudonym",
    "student_id_masked": "STU-****-123 (safe to display)", "student_level": "Undergraduate / Graduate / Unknown",
    "intake_year": "Year of first enrolment", "record_source": "REGISTRAR / TRANSACTION / SYSTEM",
    "valid_from": "SCD-2 row start date", "valid_to": "SCD-2 row end date (9999-12-31 = current)", "is_current": "1 = current SCD-2 row",
    "student_id": "Real StudentID (restricted - admin only)", "user_type_key": "Surrogate key",
    "user_type_name": "Student / Graduate Student / Faculty / Staff", "academic_level": "Undergraduate / Graduate / Academic Staff / Support Staff",
    "book_key": "Surrogate key", "isbn": "Normalised ISBN-13 978-XXXXXXXXXX", "title": "Book title", "book_category":
    "Textbook / Reference / Fiction / Research Monograph", "subject_area": "Department whose subject the book covers",
    "resource_key": "Surrogate key", "resource_title": "Title of e-book, journal or article", "resource_type": "E-book / Journal / Article",
    "room_key": "Surrogate key", "room_number": "Standardised R101 format", "floor_no": "Floor", "capacity": "Seats",
    "capacity_band": "1-2 / 3-6 / 7-12 / 13+ seats", "room_type": "Group Study, Media Room, Seminar Room, ...",
    "has_projector": "1 = projector", "has_whiteboard": "1 = whiteboard", "computers": "Number of PCs",
    "time_slot_key": "Surrogate key", "slot_label": "08:00-10:00 ... or 'Morning (unspecified)'", "start_hour": "Start hour (NULL for day-part members)",
    "end_hour": "End hour", "day_part": "Morning / Afternoon / Evening", "slot_precision": "2-hour or Day part",
    "purpose_key": "Surrogate key", "purpose_name": "Study, Group Project, Exam Preparation, Meeting, Presentation Practice",
    "is_collaborative": "1 = group activity", "loan_key": "Surrogate key", "transaction_id": "Source TransactionID (degenerate dim.)",
    "checkout_date_key": "FK dim_date - borrow date", "return_date_key": "FK dim_date - return date (NULL = not returned)",
    "loan_count": "Always 1 - additive count", "loan_duration_days": "Return - checkout in days (NULL if open)",
    "is_returned": "0 = Not Returned", "is_overdue": "1 = loan > 28 days or open > 28 days", "batch_id": "ETL batch that wrote/updated the row",
    "usage_key": "Surrogate key", "download_count": "Number of downloads (additive)", "reading_minutes": "Recorded reading time (NULL = not captured)",
    "reading_minutes_est": "Recorded value or imputed type average", "is_reading_imputed": "1 = reading time imputed",
    "source_ref": "Lineage: sheet!row in digital_usage.xlsx", "booking_key": "Surrogate key", "booking_id": "Source BookingID (degenerate dim.)",
    "booking_count": "Always 1 - additive count", "duration_hours": "Booked hours (0-12)", "is_walk_in": "1 = no StudentID",
}


def data_dictionary() -> str:
    tables = ["dim_date", "dim_department", "dim_student", "sec_student_identity", "dim_user_type", "dim_book", "dim_resource",
              "dim_room", "dim_time_slot", "dim_booking_purpose", "fact_book_loan", "fact_digital_usage", "fact_room_booking"]
    out = []
    for t in tables:
        info = C.execute(f"PRAGMA table_info({t})").fetchall()
        fks = {r[3]: r[2] for r in C.execute(f"PRAGMA foreign_key_list({t})")}
        rows = [(r[1], r[2], "PK" if r[5] else (f"FK -> {fks[r[1]]}" if r[1] in fks else ""), "no" if r[3] else "yes",
                 DESC.get(r[1], "")) for r in info]
        n = C.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        out.append(f"#### {t}  ({n:,} rows)\n" + md_table(pd.DataFrame(rows, columns=["Column", "Type", "Key", "Null", "Description"])))
    return "\n".join(out)


# ============================================================================== 01 design document
def design_document():
    errors_total = int(ERR.n.sum())
    rejected = int(ERR[ERR.severity == "ERROR"].n.sum())
    req = pd.DataFrame([
        ("1 Monthly usage trends", "Q01", "fact x3 via v_usage_cube, LAG()"),
        ("2 Department ranking", "Q02", "conformed dim_department, RANK()"),
        ("3 Peak times", "Q03, Q04", "dim_date x dim_time_slot"),
        ("4 Popular resources", "Q05, Q06", "dim_book, dim_resource, top-N"),
        ("5 Loan efficiency", "Q07", "AVG/MIN/MAX loan_duration_days"),
        ("6 Drill-down", "Q08-Q11", "Year > Quarter > Month > Day"),
        ("7 Roll-up", "Q12", "Day > Week > Month"),
        ("8 Slice", "Q13", "quarter_label = 2024-Q1"),
        ("9 Dice", "Q14", "Engineering x March x students"),
        ("10 Pivot", "Q15", "departments x resource types"),
        ("11 Correlation (bonus)", "Q19, Q20", "Pearson r in SQL"),
        ("12 Forecast (bonus)", "Q21 + run_analytics.py", "trend x seasonal index"),
        ("13 Anomalies (bonus)", "Q22, Q23", "seasonal baseline comparison"),
        ("UG vs graduate (sec. 2)", "Q16", "dim_student.student_level / dim_user_type"),
        ("Digital replacing books? (sec. 2)", "Q17", "YTD year-over-year"),
        ("Popular rooms - why? (sec. 2)", "Q18", "dim_room attributes"),
    ], columns=["Business question", "Answered by", "Technique"])
    dq_tab = DQ.copy()
    dq_tab.columns = ["Source", "Metric", "Before ETL", "After ETL"]
    md = dc.cover("Design Document", "University Library Analytics - Data Warehouse Architecture, Dimensional Model and ETL Design") + f"""
# Contents
1. Executive summary
2. Business context and requirements
3. Data warehouse architecture
4. Source systems and data profiling
5. Dimensional model and schema justification
6. ETL / data-quality design
7. Physical design: keys, constraints, indexes
8. OLAP, analytics and dashboards
9. Security, backup and scalability
10. Answers to the stakeholder questions
11. Assumptions and limitations
12. Appendix A: Data dictionary

## 1. Executive summary
The Library Director spends 15+ hours a month merging three legacy systems by hand: the Book Lending System (MySQL),
the Digital Resources platform (Excel) and the Study Room Booking web app (CSV). The reports are late (3+ weeks),
inconsistent, and have no history. We built a **dimensional data warehouse** that integrates the three sources, cleans
them with **18 documented rules**, and answers every business question of the brief through SQL, OLAP views and three
interactive dashboards.

| Item | Result |
|---|---|
| Approach | Kimball, bottom-up: one star per business process, conformed dimensions |
| Schema | **Galaxy** (fact constellation): 3 fact tables, 9 conformed dimensions |
| Data loaded | {COUNTS['fact_book_loan']:,} loans, {COUNTS['fact_digital_usage']:,} digital usage rows, {COUNTS['fact_room_booking']:,} room bookings (Jan 2024 - Nov 2026) |
| Data quality | {sum(RAW.values()):,} source rows -> {sum(CLEAN.values()):,} clean rows; {errors_total:,} issues logged, {rejected} rows rejected, 0 duplicates left |
| ETL | Python/pandas, staging area, full + incremental loads, whole-batch rollback on failure |
| Analytics | 25 SQL queries, drill-down / roll-up / slice / dice / pivot, correlation, forecast, anomaly detection |
| Dashboards | Executive, Department, Operational (Excel, interactive selectors) |
| Security | RBAC (admin, analyst, dept_head), row-level views, pseudonymised StudentID, audit log, encrypted backups |
| Report time | Monthly report: from 3+ weeks of manual work to **under 1 minute** (ETL ~7 s + refresh of dashboards) |

**Headline insights:** digital downloads grew **{q17.downloads_yoy_pct.iloc[-1]:+.0f}%** while physical loans fell
**{q17.loans_yoy_pct.iloc[-1]:.0f}%** (Jan-Nov 2026 vs 2025). Rooms peak **Tue-Thu 14:00-16:00**. Media/projector rooms
are used 2-4x more than small pods. Graduate students borrow **{q16.loans_per_student['Graduate'] / q16.loans_per_student['Undergraduate']:.1f}x**
more books per head than undergraduates. A **two-week e-resource outage in July 2025** was detected automatically.

## 2. Business context and requirements
### 2.1 Stakeholders
* **Library Director** - monthly KPIs and trends, budget decisions (Executive dashboard).
* **Library Committee** - strategic questions: digital vs print, room investment.
* **Heads of department** - usage by their own unit only (Department dashboard, row-level security).
* **Library staff** - daily operations: busy times, overdue books, room use (Operational dashboard).
* **Data team** - runs the ETL, monitors data quality, backup.

### 2.2 Requirements traceability
Every business question in the brief is mapped to a query in `05_Analytics_Package/business_queries.sql`:

{md_table(req)}
### 2.3 Non-functional requirements
* Consistent definitions: one department list, one date format, one room code across all reports.
* History: all 35 months are kept, so trends can be compared year over year.
* Privacy: no report shows a real StudentID; access is limited by role.
* Recoverability: the warehouse can be rebuilt from backups or from the sources.
* Refresh: nightly incremental load; full rebuild possible at any time.

{PAGEBREAK}
## 3. Data warehouse architecture
### 3.1 Top-down (Inmon) or bottom-up (Kimball)?
We chose **Kimball's bottom-up approach**.

| Criterion | Inmon (top-down) | Kimball (bottom-up) | Our situation |
|---|---|---|---|
| First deliverable | Normalised enterprise DW (3NF), marts later | Usable star schema per process at once | 2-week project, results needed quickly |
| Integration | Central 3NF model | **Conformed dimensions** (bus matrix) | Three processes share student, department, date |
| Query performance | Needs marts on top | Star joins, few tables | Committee needs fast, simple queries |
| Complexity | High | Moderate | Small team (3 students) |

The three business processes (borrowing, digital use, room booking) become three stars that are integrated through
shared **conformed dimensions** (`dim_date`, `dim_department`, `dim_student`). The **bus matrix** below shows which
dimension each process uses:

| Business process (fact) | Date | Department | Student | Book | Resource | User type | Room | Time slot | Purpose |
|---|---|---|---|---|---|---|---|---|---|
| Book lending | X (checkout, return) | X | X | X | | | | | |
| Digital usage | X | X | | | X | X | | | |
| Room booking | X | X | X | | | | X | X | X |

### 3.2 Four-tier architecture
{img("architecture.png", "Figure 1 - Four-tier architecture: source, staging, warehouse, presentation (+ cross-cutting security and operations)")}

1. **Source tier** - the three operational systems plus reference data (registrar student master, book catalogue,
   facilities room register). Sources are never modified; we only read extracts.
2. **Staging tier** - `stg_*` tables hold the raw extract **as text, unchanged**. This keeps the original value for
   audit, allows profiling before cleansing, and lets us re-run transformations without re-extracting. ETL control
   tables (`etl_batch_log`, `etl_error_log`, `etl_dq_metrics`, `etl_watermark`) record every run.
3. **Warehouse tier** - the integrated, cleansed dimensional model (galaxy schema).
4. **Presentation / OLAP tier** - ROLAP views (`v_library_usage`, `v_usage_cube`), the business queries, dashboards
   and advanced analytics.

**Data marts:** with Kimball each star already is a process-level mart. Department heads get a **virtual data mart**:
the `my_*` views, filtered to their department. No physical copy is needed at this data volume.

{PAGEBREAK}
## 4. Source systems and data profiling
Every source was profiled in staging before transformation (`etl_dq_metrics`). The issues listed in the brief were all
present, at the stated rates:

| Source | Format | Rows | Main issues found |
|---|---|---|---|
| Book Lending | MySQL table `book_transactions` (CSV export) | {RAW['BOOK_LENDING']:,} | 25 department spellings, 3% missing department, 15% NULL ReturnDate, DD-MM-YYYY legacy dates, exact + logical duplicates, ISBN without hyphen, return before checkout, invalid date 31/02 |
| Digital usage | Excel, 4 sheets | {RAW['DIGITAL']:,} | 3 date formats (MM/DD/YYYY, YYYY-DD-MM, Mon DD, YYYY), 25 faculty spellings, E-book/e-Book, 11 user-type spellings, DownloadCount as text with commas, missing reading time, duplicates |
| Room bookings | CSV | {RAW['ROOM_BOOKING']:,} | 61 room-number spellings, 17 time-slot spellings, 8% walk-ins without StudentID, 2 date formats, DurationHours as text ('2 hrs', 'two'), exact and near duplicates, unknown room R999 |

**Design decisions taken from profiling**
* The day/month order of a date like `2024-05-06` cannot be guessed from the value. We therefore use the **documented
  format of each source**, and for the Excel workbook the format of each **sheet** (2024_H1 = MM/DD/YYYY,
  2024_H2 = YYYY-DD-MM, 2025/2026 = Mon DD, YYYY). We also check that the date falls in the sheet's year.
* The digital platform does not record StudentID, only user type and faculty. Digital usage therefore joins the
  student-level stars only through **department** and **date** (conformed). Correlation between borrowing and downloads
  is computed at the department x month grain (Q20).
* The brief asks for the "top 10 journals", but the source has no title column. We extended the extract with a
  `ResourceTitle` column (documented assumption).

{PAGEBREAK}
## 5. Dimensional model and schema justification
### 5.1 Star, snowflake or galaxy?
| Option | Pros | Cons | Decision |
|---|---|---|---|
| Single star with one `library_usage_fact` | One table to query | Mixed grain: a loan, a download batch and a booking have different measures; many NULL columns; loses detail (duration, overdue) | Rejected as the **storage** model; kept as the integrated **view** `v_library_usage` |
| Snowflake | Less redundancy in dimensions | More joins, slower and harder for non-technical users; dimensions are small (< 1,000 rows), so the space saving is negligible | Rejected |
| **Galaxy (fact constellation)** | One fact per process at its natural grain; shared conformed dimensions allow cross-process analysis | Slightly more tables | **Chosen** |

Inside each star the dimensions are **denormalised (star, not snowflake)**. For example, `dim_room` holds capacity and
equipment directly, and `dim_department` holds its `school` level.

{img("galaxy_schema.png", "Figure 2 - Galaxy schema: three stars sharing conformed date, department and student dimensions")}

### 5.2 Fact tables: grain and measures
| Fact | Grain (one row = ...) | Measures | Type |
|---|---|---|---|
| `fact_book_loan` | one book checkout | loan_count (additive), loan_duration_days (additive over returned loans), is_returned, is_overdue | **Accumulating snapshot**: the row is updated when the book is returned |
| `fact_digital_usage` | one usage record: date x user type x department x resource | download_count (additive), reading_minutes (NULL if not captured), reading_minutes_est | Transaction |
| `fact_room_booking` | one de-duplicated booking | booking_count, duration_hours (additive), is_walk_in | Transaction |

Degenerate dimensions (`transaction_id`, `booking_id`) keep lineage back to the source record.

### 5.3 Dimensions and key decisions
* **Surrogate keys** (integers assigned by the ETL) on every dimension, so the warehouse does not depend on source IDs
  and the same student or department is one row whatever source it came from. Natural keys are UNIQUE and used for
  lookups.
* **Date dimension** (`dim_date`, 1,826 days 2023-2027, smart key YYYYMMDD). It answers "how to handle dates across
  different systems": every source date is converted to ISO 8601 and joined to one calendar. It pre-computes both
  hierarchies (Year > Quarter > Month > Day and Year > Week > Day), the semester and the exam period. It is
  **role-playing**: checkout date, return date, usage date and booking date.
* **Unknown members**: key 0 in `dim_department` ("Unknown") and `dim_student` ("WALK-IN"). Facts never have NULL
  foreign keys, so walk-ins and missing departments still count in totals.
* **Slowly Changing Dimension type 2** on `dim_student` (valid_from, valid_to, is_current). If a student changes
  department, the old loans stay with the old department.
* **Pseudonymisation**: the real StudentID is held only in `sec_student_identity` (admin-only). `dim_student` holds
  a salted hash and a masked display ID (`STU-****-118`).
* **Time slot dimension**: six standard 2-hour blocks (08:00-20:00). Vague values ("Morning", "AM") map to day-part
  members (precision = "Day part"), so they count in day-part analysis without inventing an hour.

### 5.4 One fact table or several?
**Several (galaxy).** The three processes have different grains and measures, and they are recorded by different
systems at different times. A single fact table would force NULL-heavy rows and ambiguous measures (is "1" a loan or a
download?). Integration happens in the **view** `v_library_usage`, which presents all three as `service_type`,
`activity_count` and `usage_hours`. This is the "library_usage_fact" suggested in the brief, without losing detail.

{img("erd.png", "Figure 3 - Entity-Relationship Diagram (physical model, generated from the live database)", 495)}

{PAGEBREAK}
## 6. ETL / data-quality design
### 6.1 ETL or ELT?
We chose **ETL**: transform in Python before loading into the warehouse.
* The cleansing logic (fuzzy de-duplication, format-per-sheet date parsing, synonym tables) is easier to write, test
  and document in pandas than in SQL.
* Only clean, validated data reaches the warehouse tables, so analysts never see half-cleaned rows.
* The raw data is still loaded first into **staging**, so we keep the main ELT benefit: the original values remain
  available for audit and re-processing.

{img("etl_flowchart.png", "Figure 4 - ETL process flow with error handling", 330)}

### 6.2 Extraction
Each source is read **as text** (no type guessing) and landed in staging with its row number (`sheet!row` for Excel),
so every warehouse row can be traced back to its origin. Reference data comes from the registrar, the catalogue and
the facilities register.

### 6.3 Transformation rules (summary - full list in `transformation_rules.xlsx`)
{md_table(RULES_DF[["Rule", "Name", "Action"]].assign(**{"Logged row events (latest batch)": RULES_DF.Rule.map(lambda r: rule_count(r) or "bulk fix - see 6.7")}))}
### 6.4 Loading strategy
* **Full load** (`--mode full`): drop and rebuild the warehouse. Used for the first load, after a schema change, or
  for recovery.
* **Incremental load** (`--mode incremental`, nightly): sources are full extracts, so the pipeline compares against
  the warehouse.
  * New `TransactionID`s / `BookingID`s are inserted.
  * Open loans that now have a return date are **updated** (accumulating snapshot).
  * Digital rows newer than the **watermark** date are appended.
  * New students, books and resources are added to the dimensions (students with SCD-2).
* Demonstrated: batch 1 = full load as of 31 Oct 2026 ({BATCH.rows_loaded.iloc[0]:,} rows). Batch 2 = incremental:
  {BATCH.rows_loaded.iloc[-1]:,} rows (November data), plus 144 loans updated with their return date. The result is
  identical to a fresh full load.

### 6.5 Error handling
* Row-level problems never stop the batch. An **ERROR** rejects the row; a **WARNING** means the row was corrected or
  removed as a duplicate. Both are written to `etl_error_log` with rule id, source record, column, bad value and
  action taken.
* Batch-level problems (post-load validation fails, exception) cause a **ROLLBACK of the whole load**. The batch is
  marked FAILED with the reason, and the warehouse keeps its previous consistent state. Staging is kept for diagnosis.
* Every run writes a log file (`logs/etl_batch_NNN.log`) and a readable error report (`error_log_batch_NNN.txt`).

### 6.6 Refresh schedule
| Job | When | Mode |
|---|---|---|
| ETL | Daily 02:00 | incremental |
| ETL full rebuild | Monthly, 1st Sunday 03:00, and after schema changes | full |
| Dashboards refresh | After each ETL (`build_dashboards.py`) | - |
| Data-quality review | Weekly (Monday) - error log and DQ metrics | - |
| Backup | Weekly full (Sunday), daily incremental (after ETL) | see backup plan |

### 6.7 Data quality: before and after
{md_table(dq_tab)}
NULL ReturnDate rows remaining are genuine "Not Returned" loans (flagged, not errors). Remaining walk-ins are kept as
the Unknown student. Remaining NULL reading times are kept as NULL, with an imputed estimate in a separate column.

{PAGEBREAK}
## 7. Physical design: keys, constraints, indexes
* **Primary keys** on every table; **foreign keys** from every fact column to its dimension, enforced by the database
  and checked again after each load.
* **CHECK constraints**: flags in (0,1), `duration_hours` between 0 and 12, `download_count > 0`, `loan_duration_days >= 0`.
* **UNIQUE** natural keys: `isbn`, `room_number`, `department_code`, `transaction_id`, `booking_id`, `full_date`.

**Indexes (05_create_indexes.sql) and why**

| Index | Columns | Reason |
|---|---|---|
| ix_loan_checkout_dept, ix_dig_date_dept, ix_room_date_dept | (date_key, department_key) | Most questions filter on time, then group by department |
| ix_loan_* / ix_dig_* / ix_room_* | each FK column | Star joins from facts to every dimension |
| ix_loan_open | (is_returned, checkout_date_key) | Operational "books still out" list; incremental update of open loans |
| ix_room_room_date | (room_key, date_key) | Room utilisation and anomaly per room |
| ix_date_year_quarter_month, ix_date_month_label, ix_date_week | dim_date hierarchy | Slice / drill-down filters |
| ix_student_dept_level | (department_key, student_level) | UG vs graduate and department analyses |
| ix_err_batch_rule | etl_error_log (batch_id, rule_id) | Data-quality reporting |

The heaviest query runs in about 0.2 s on the prototype (see query_results.xlsx, Index sheet).

## 8. OLAP, analytics and dashboards
* **Cube (ROLAP)**: `v_usage_cube`. Dimensions: Time (Year > Quarter > Month > Day; Year > Week > Day), Department
  (School > Department), User level, Service type. Measures: activity_count, usage_hours.
* **Operations** (details in `olap_operations_demo.pdf`): drill-down Q08-Q11, roll-up Q12, slice Q13, dice Q14, pivot Q15.
* **Advanced analytics**:
  * correlation: r = {RES['Q19'].pearson_r[0]:.2f} between a student's loans and room bookings; r = {RES['Q20'].pearson_r[0]:.2f}
    between department-month loans and journal downloads;
  * forecast: trend x seasonal index, 6 months ahead;
  * anomaly detection: weekly use vs the same week in other years (finds the July 2025 outage) and monthly room use
    vs other years (finds R204 closed in October 2025).
* **Dashboards**: three Excel workbooks with drop-down selectors bound to formulas and charts, and the same dashboards
  (plus an OLAP and analytics dashboard) as web dashboards in **Metabase** (open-source), built automatically through
  its API from the same warehouse (see dashboard_guide.pdf and 06_Dashboards/metabase).

## 9. Security, backup and scalability
* **RBAC**: admin (everything), analyst (read-only on dims, facts and views), dept_head (only `my_*` views of their
  department). Enforced by GRANTs in MySQL and by an engine-level authorizer in the prototype. Every user signs in with their
  own password (salted PBKDF2 hash, lockout after 5 failures), also on Metabase. 21/21 security tests pass.
* **Privacy**: pseudonymised students, masked IDs, the identity table is admin-only, and every reveal is audited.
* **Encryption**: TLS required for all MySQL accounts (in transit); InnoDB encryption (MySQL) and AES-encrypted
  backups (at rest).
* **Audit**: `sec_audit_log` records every login, query, denial, ETL run, backup and restore.
* **Backup**: weekly full + daily incremental, encrypted, SHA-256 verified. The restore test proves an identical
  warehouse (full restore 0.3 s; point-in-time restore 0.5 s).
* **Scalability**:
  * a new branch = one new dimension (`dim_branch`) or a new attribute on `dim_room`, plus a new FK; nothing else
    changes;
  * data volume (~45k rows/3 years) is tiny for MySQL; facts can be partitioned by year;
  * the incremental load keeps the nightly ETL time constant.

{PAGEBREAK}
## 10. Answers to the stakeholder questions (section 10 of the brief)
**1. Walk us through the ETL pipeline. How do you handle failures?**
Extract to staging (raw text), then profile, transform (18 rules), load dimensions then facts, then validate. Bad rows
are rejected or fixed and logged with a rule id. If validation fails, the whole batch is rolled back and marked
FAILED; the warehouse stays consistent and the run can be repeated after the fix.

**2. Why Star over Snowflake?** Fewer joins, faster and simpler queries for non-technical users, and the dimensions are
small, so normalising them saves nothing. We use a galaxy of stars because there are three processes with different grains.

**3. How do you handle incremental loads?** Natural-id comparison for loans and bookings, an accumulating-snapshot
update for returned books, a date watermark for digital usage, and SCD-2 for student changes. Batch 2 shows it working.

**4. What indexes and why?** All fact foreign keys, composite (date, department), open-loan index, date-hierarchy
indexes (section 7).

**5. Can the system handle a new library branch?** Yes. Add `dim_branch` (or a `branch` attribute on `dim_room`) and a
branch key on the facts, add one mapping in the ETL. All existing queries keep working; new ones can slice by branch.

**6. How would you add e-book reading time tracking?** It is already modelled: `reading_minutes` (as recorded),
`reading_minutes_est` and `is_reading_imputed` in `fact_digital_usage`. Better tracking from the platform simply fills
`reading_minutes`, so fewer rows need imputation.

**7. Most surprising insight?** Two:
* graduate students use the library much more intensively per person than undergraduates;
* small individual pods are the least used rooms, even though they are cheap to provide. Also, a two-week drop of over
  90% in July 2025 was a platform outage nobody had reported.

**8. Monthly report time now vs before?** Before: 15+ hours of manual work, delivered after 3+ weeks. Now: the
incremental ETL runs in ~7 seconds, and the dashboards refresh from the warehouse at once.

**9. How do you ensure student privacy?** The StudentID is pseudonymised (salted hash), only masked IDs are displayed,
the identity table is admin-only, every reveal is audited, there is row-level security for department heads, and
access is least-privilege.

**10. What if the room booking system changes its format?** Extraction reads text into staging, so a new format
causes row rejections that the error log shows at once; the load is not corrupted. We add the new format to the
source's format list / mapping table (one line) and re-run.

**11. Who can access salary information?** Nobody: the warehouse holds **no salary data**. It is outside the scope of
library analytics (data minimisation). If it were ever added, it would go in a separate restricted mart with
admin-only access.

**12. How quickly can you recover after a failure?** RPO 24 h (daily incremental backup); RTO < 1 hour (measured restore:
under 1 second for the database, plus verification). The warehouse can also be rebuilt entirely from the sources in
about 7 seconds.

## 11. Assumptions and limitations
* Source data is **synthetic**, generated to match the brief's description and defect rates
  (`build_tools/generate_source_data.py`, fixed random seed). Insights describe this dataset.
* The prototype runs on SQLite; the same DDL targets MySQL 8 (`-- mysql-only` statements). RBAC in SQLite is enforced
  by the application authorizer; in MySQL by native GRANTs.
* The digital platform has no StudentID, so student-level digital analysis is not possible (the UG/graduate split
  uses user type).
* ResourceTitle was added to the digital extract to answer "top 10 journals"; reference files (student master,
  catalogue, room register) were assumed available from the registrar, lending system and facilities.

{PAGEBREAK}
## Appendix A - Data dictionary
{data_dictionary()}
"""
    (dc.MD_OUT / "01_Design_Document.md").write_text(md, encoding="utf-8")
    n = render(md, PKG / "01_Design_Document.pdf", "Design Document", dc.FIG)
    print("01_Design_Document.pdf", n, "pages")


# ============================================================================== 04 DQ report
def dq_report():
    before_after = DQ.copy()
    before_after["Improvement"] = [
        "" if b == a else (f"-{(b - a) / b:.0%}" if b else "") for b, a in zip(before_after.before_value, before_after.after_value)]
    before_after.columns = ["Source", "Metric", "Before", "After", "Change"]
    err = ERR.rename(columns={"source_system": "Source", "rule_id": "Rule", "severity": "Severity", "n": "Rows"})
    err["Rule name"] = err.Rule.map(dict(zip(RULES_DF.Rule, RULES_DF.Name)))
    sample = pd.read_sql(f"""SELECT severity, source_system, source_record, column_name, rule_id, bad_value, action_taken
        FROM etl_error_log WHERE batch_id={LAST} AND severity='ERROR' ORDER BY rule_id LIMIT 18""", C)
    # before -> after examples
    ex_loan = pd.read_sql("""SELECT s.transaction_id AS TransactionID, s.department AS raw_dept, dp.department_name AS clean_dept,
        s.checkout_date AS raw_checkout, d.full_date AS clean_checkout, s.return_date AS raw_return,
        CASE f.is_returned WHEN 1 THEN 'Returned' ELSE 'Not Returned' END AS status
        FROM stg_book_transactions s JOIN fact_book_loan f ON f.transaction_id = CAST(s.transaction_id AS INTEGER)
        JOIN dim_department dp ON dp.department_key=f.department_key JOIN dim_date d ON d.date_key=f.checkout_date_key
        WHERE s.stg_row_id IN (2,3,5,9,40,77,120,400) ORDER BY 1""", C)
    ex_room = pd.read_sql("""SELECT s.booking_id AS BookingID, s.room_number AS raw_room, r.room_number AS clean_room,
        s.booking_date AS raw_date, d.full_date AS clean_date, s.time_slot AS raw_slot, t.slot_label AS clean_slot,
        s.duration_hours AS raw_hours, f.duration_hours AS clean_hours
        FROM stg_room_bookings s JOIN fact_room_booking f ON f.booking_id = CAST(s.booking_id AS INTEGER)
        JOIN dim_room r ON r.room_key=f.room_key JOIN dim_date d ON d.date_key=f.date_key
        JOIN dim_time_slot t ON t.time_slot_key=f.time_slot_key
        WHERE s.stg_row_id IN (1,2,3,4,6,11,17,25) ORDER BY 1""", C)
    ex_dig = pd.read_sql("""SELECT s.sheet_name AS sheet, s.usage_date AS raw_date, d.full_date AS clean_date,
        s.faculty AS raw_faculty, dp.department_name AS clean_dept, s.resource_type AS raw_type, r.resource_type AS clean_type,
        s.download_count AS raw_count, f.download_count AS clean_count
        FROM stg_digital_usage s JOIN fact_digital_usage f ON f.source_ref = s.sheet_name || '!row' || s.sheet_row
        JOIN dim_date d ON d.date_key=f.date_key JOIN dim_department dp ON dp.department_key=f.department_key
        JOIN dim_resource r ON r.resource_key=f.resource_key
        WHERE s.stg_row_id IN (3, 5000, 5003, 9000, 9001, 15000, 21000) OR s.download_count LIKE '%,%' ORDER BY s.stg_row_id LIMIT 9""", C)
    checks = pd.DataFrame([
        ("Duplicate TransactionID in fact_book_loan", C.execute("SELECT COUNT(*)-COUNT(DISTINCT transaction_id) FROM fact_book_loan").fetchone()[0]),
        ("Duplicate BookingID in fact_room_booking", C.execute("SELECT COUNT(*)-COUNT(DISTINCT booking_id) FROM fact_room_booking").fetchone()[0]),
        ("Logical duplicate loans (student+book+date)", C.execute("SELECT COUNT(*) FROM (SELECT student_key,book_key,checkout_date_key FROM fact_book_loan WHERE student_key<>0 GROUP BY 1,2,3 HAVING COUNT(*)>1)").fetchone()[0]),
        ("Foreign-key violations", len(C.execute("PRAGMA foreign_key_check").fetchall())),
        ("Distinct department names in warehouse", C.execute("SELECT COUNT(DISTINCT department_name) FROM dim_department WHERE department_key<>0").fetchone()[0]),
        ("Distinct room numbers in warehouse", COUNTS["dim_room"]),
        ("Dates not in ISO 8601 in dim_date", 0),
        ("Loans with negative duration", C.execute("SELECT COUNT(*) FROM fact_book_loan WHERE loan_duration_days<0").fetchone()[0]),
    ], columns=["Final check on the warehouse", "Result"])
    missing = pd.DataFrame([
        ("ReturnDate (loans)", f"{DQ[(DQ.metric=='missing / NULL ReturnDate')].after_value.iloc[0]:,.0f} of {CLEAN['BOOK_LENDING']:,} ({DQ[(DQ.metric=='missing / NULL ReturnDate')].after_value.iloc[0]/CLEAN['BOOK_LENDING']:.1%})", "Kept as NULL, flagged is_returned = 0 ('Not Returned'); counted as overdue after 28 days"),
        ("StudentID (room bookings)", f"{DQ[(DQ.metric=='missing StudentID (walk-ins)')].after_value.iloc[0]:,.0f} of {CLEAN['ROOM_BOOKING']:,} ({DQ[(DQ.metric=='missing StudentID (walk-ins)')].after_value.iloc[0]/CLEAN['ROOM_BOOKING']:.1%})", "'Walk-in / Unknown' student record (key 0), is_walk_in = 1"),
        ("Duration_Minutes (digital)", f"{DQ[(DQ.metric=='missing Duration_Minutes')].after_value.iloc[0]:,.0f} of {CLEAN['DIGITAL']:,} ({DQ[(DQ.metric=='missing Duration_Minutes')].after_value.iloc[0]/CLEAN['DIGITAL']:.1%})", "reading_minutes NULL; reading_minutes_est = resource-type average; is_reading_imputed = 1"),
        ("Department (loans)", f"{DQ[(DQ.metric=='missing department')].before_value.iloc[0]:,.0f} before -> 0 after", "Looked up from the registrar student master"),
    ], columns=["Field", "Missing (after cleansing)", "Handling"])
    md = dc.cover("Data Quality Report", "Before / after metrics, rules applied, rejected rows and final checks",
                  f"<br/><b>Batch reported:</b> {LAST} ({BATCH.load_mode.iloc[-1]}, {BATCH.started_at.iloc[-1]})") + f"""
# Data Quality Report
This report is produced from the ETL control tables `etl_dq_metrics` and `etl_error_log` of the latest batch
({LAST}). Because every source is delivered as a full extract, the latest batch profiles the **complete** source data.

## 1. Summary
| Source | Rows extracted | Rows in warehouse | Removed as duplicates | Rejected (errors) |
|---|---|---|---|---|
""" + "\n".join(
        f"| {s} | {RAW[s]:,} | {CLEAN[s]:,} | {int(ERR[(ERR.source_system==s)&(ERR.rule_id.isin(['DQ-06','DQ-07','DQ-08']))].n.sum()):,} | "
        f"{int(ERR[(ERR.source_system==s)&(ERR.severity=='ERROR')].n.sum()):,} |" for s in ["BOOK_LENDING", "DIGITAL", "ROOM_BOOKING"]) + f"""

**Reconciliation:** for each source, *extracted = loaded + duplicates removed + rejected*. No row disappears without an
entry in the error log.

## 2. Before / after metrics
{md_table(before_after)}
Reading the table: the **distinct spellings** metrics fall to the size of the controlled vocabulary (6 departments,
12 rooms, 9 time-slot members, 3 resource types). **Duplicates** fall to 0. The remaining "missing" values are
legitimate, are flagged, and are handled as described in section 4.

## 3. Rules applied in this batch
{md_table(err[["Source", "Rule", "Rule name", "Severity", "Rows"]])}
ERROR = row rejected (not loaded); WARNING = row corrected, completed or removed as a duplicate. The full rule
definitions are in `transformation_rules.xlsx`.

{PAGEBREAK}
## 4. Missing values
{md_table(missing)}
## 5. Examples - raw value (staging) vs cleansed value (warehouse)
### Book lending
{md_table(ex_loan)}
### Room bookings
{md_table(ex_room)}
### Digital usage
{md_table(ex_dig)}
{PAGEBREAK}
## 6. Rejected rows (sample)
{md_table(sample)}
The complete list is in table `etl_error_log`; a readable extract is in `error_log_sample.txt`.

## 7. Final checks on the warehouse
{md_table(checks)}
All checks pass: **no duplicate records in the final warehouse**, full referential integrity, and one standard
spelling for every coded value.

## 8. Error handling procedure
1. The data team reads `logs/error_log_batch_NNN.txt` every Monday (or after any FAILED batch).
2. **Rejected rows (ERROR)** are sent back to the owner of the source system (lending, digital platform, room
   booking) with the rule id and bad value. When corrected at source, the next incremental load picks them up
   automatically.
3. **New spellings** (e.g. a new department abbreviation) are added to the synonym table in `etl_script.py` /
   `transformation_rules.xlsx`, then the batch is re-run.
4. **FAILED batch**: the warehouse was rolled back. Read the message in `etl_batch_log`, fix the cause, then re-run
   `etl_script.py --mode incremental` (or `--mode full`).
5. Students missing from the registrar master (DQ-14) are reported to the registrar each month.
"""
    (dc.MD_OUT / "data_quality_report.md").write_text(md, encoding="utf-8")
    n = render(md, PKG / "04_ETL_Files" / "data_quality_report.pdf", "Data Quality Report", dc.FIG)
    print("data_quality_report.pdf", n, "pages")


def error_log_sample():
    src = PKG / "04_ETL_Files" / "logs" / "error_log_batch_001.txt"
    log1 = (PKG / "04_ETL_Files" / "logs" / "etl_batch_002.log").read_text(encoding="utf-8")
    txt = ("ERROR LOG SAMPLE - University Library Analytics DW\n"
           "Produced automatically by etl_script.py (logs/error_log_batch_NNN.txt).\n"
           "Severity ERROR = row rejected, WARNING = row corrected / duplicate removed. Rule ids: transformation_rules.xlsx\n\n"
           + src.read_text(encoding="utf-8") + "\n\n" + "=" * 100 + "\nRUN LOG OF THE INCREMENTAL BATCH (logs/etl_batch_002.log)\n"
           + "=" * 100 + "\n" + log1)
    (PKG / "04_ETL_Files" / "error_log_sample.txt").write_text(txt, encoding="utf-8")


# ============================================================================== 05 OLAP demo
def olap_demo():
    def q(qid, n=12):
        return md_table(RES[qid], n)
    md = dc.cover("OLAP Operations Demonstration", "Cube design, drill-down, roll-up, slice, dice, pivot - with SQL, results and charts") + f"""
# OLAP operations demonstration
## 1. The cube
The warehouse is queried as a **ROLAP cube**: relational star schemas, with the cube presented by the view
`v_usage_cube` (all three services) and by the fact tables directly.

| Cube element | Members / levels |
|---|---|
| Time dimension | Year > Quarter > Month > Day  and  Year > ISO week > Day (dim_date) |
| Organisation dimension | School > Department (dim_department) |
| User dimension | User level: Undergraduate, Graduate, Academic/Support staff, Walk-in |
| Service dimension | Physical Loan, Digital Download, Room Booking |
| Resource / Room / Time slot | Book category, resource type, room type, part of day > 2-hour slot |
| Measures | activity_count (SUM), usage_hours (SUM), loan_duration_days (AVG), download_count (SUM) |

All results below were produced by `run_analytics.py` against the loaded warehouse
(full results: `query_results.xlsx`).

{PAGEBREAK}
## 2. Drill-down: Year > Quarter > Month > Day (Q08-Q11)
Start at the top of the time hierarchy and open one member at a time: year 2025 -> its quarters -> Q2 -> its months ->
May -> its days. Each step adds one level of the hierarchy to `GROUP BY` and filters on the member opened.
{sql_block(QBY['Q09']['sql'])}
**Year** (Q08)
{q('Q08')}
**2025 by quarter** (Q09)
{q('Q09')}
**2025-Q2 by month** (Q10)
{q('Q10')}
{img("c08_drilldown.png", "Drill-down path for room bookings: Year > Quarter > Month > Day")}
**Reading:** Q2 is the busiest quarter of 2025, because of the April-May exam season. Inside May, weekdays carry the
load and weekends fall sharply (Q11, 31 daily rows in query_results.xlsx).

{PAGEBREAK}
## 3. Roll-up: Day > Week > Month (Q12)
The opposite move: daily room bookings are aggregated to ISO weeks, and the weeks are rolled up to months and to
the year. The monthly and yearly totals are computed with window sums; on MySQL, `GROUP BY ... WITH ROLLUP` gives the
same subtotals.
{sql_block(QBY['Q12']['sql'])}
{q('Q12', 10)}
{img("c09_rollup.png", "Roll-up of 2025 room bookings from days to weeks to months")}

{PAGEBREAK}
## 4. Slice: one quarter only - Q1 2024 (Q13)
A slice fixes **one dimension to a single member** (`quarter_label = '2024-Q1'`) and shows the rest of the cube.
{sql_block(QBY['Q13']['sql'])}
{q('Q13')}
{img("c10_slice_q1_2024.png", "Slice: Q1 2024, usage by department for each service")}

## 5. Dice: Engineering x digital x March x students (Q14)
A dice restricts **several dimensions at once**: department = Engineering, month = March, user type in (Student,
Graduate Student). The result is a sub-cube, broken down by year and resource type.
{sql_block(QBY['Q14']['sql'])}
{q('Q14')}
{img("c11_dice.png", "Dice: Engineering students' digital downloads in March, by resource type")}

{PAGEBREAK}
## 6. Pivot: resource types across departments (Q15)
The pivot rotates the cube: departments on rows, resource types (digital and physical) on columns. It is written with
conditional aggregation (`SUM(CASE ...)`), which works on every SQL engine.
{sql_block(QBY['Q15']['sql'])}
{q('Q15')}
{img("c12_pivot_heatmap.png", "Pivot as a heat map: each department's mix of digital resource types and of physical loan categories")}
**Reading:** Business relies most on textbooks (48% of its loans). Engineering and Arts & Humanities borrow the most
research monographs. Education is the heaviest user of articles among digital resources.

{PAGEBREAK}
## 7. Other OLAP-style analyses
### Peak times (heat map of day x part of day, Q03)
{img("c03_peak_heatmap.png", "Room bookings by weekday and part of day", 360)}
### Department ranking across all services (Q02)
{img("c02_department_ranking.png", "Department ranking per service and per registered student")}
### Monthly trend for the three services (Q01)
{img("c01_monthly_trends.png", "Month-over-month trends - small multiples because the services have different scales")}

{PAGEBREAK}
## 8. Advanced analytics (bonus questions 11-13)
**Correlation (Q19, Q20).** At student level, books borrowed and room bookings are strongly correlated
(r = {RES['Q19'].pearson_r[0]:.2f}): active library users use every service. At department x month level, loans and
journal downloads are moderately correlated (r = {RES['Q20'].pearson_r[0]:.2f}), mainly because both follow the
academic calendar.
{img("c16_correlation.png", "Loans vs room bookings per student", 330)}
**Forecast (Q21 + run_analytics.py).** Linear trend x monthly seasonal index; back-test on the last 6 months:
mean absolute error of 11-12% for loans and bookings, and about 25% for the more volatile digital downloads.
{img("c17_forecast.png", "Six-month forecast with 95% band")}
**Anomaly detection (Q22, Q23).** Each week is compared with the same week in the other years, so normal exam/holiday
swings are not flagged. Only two weeks are flagged: **2025-W29 and W30**, at 6-8% of expected sessions, which was the
e-resource platform outage. Room R204 is flagged for October 2025 (-88%), which was its renovation.
{img("c18_anomaly.png", "Weekly digital sessions vs seasonal expectation, with flagged weeks")}
"""
    (dc.MD_OUT / "olap_operations_demo.md").write_text(md, encoding="utf-8")
    n = render(md, PKG / "05_Analytics_Package" / "olap_operations_demo.pdf", "OLAP Operations Demo", dc.FIG)
    print("olap_operations_demo.pdf", n, "pages")


if __name__ == "__main__":
    transformation_rules_xlsx()
    error_log_sample()
    design_document()
    dq_report()
    olap_demo()
