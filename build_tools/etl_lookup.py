"""Mapping tables for transformation_rules.xlsx, taken from etl_script.py itself (single source of truth)."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Group09_LibraryDW" / "04_ETL_Files"))
import etl_script as E  # noqa: E402

names = {code: name for _, code, name, _ in E.DEPARTMENTS}
dept = pd.DataFrame([(k, v, names[v]) for k, v in E.DEPT_SYNONYMS.items()],
                    columns=["Spelling (normalised)", "Code", "Standard department"])
cats = pd.concat([
    pd.DataFrame([("BookCategory", k, v) for k, v in E.BOOK_CATEGORY_SYNONYMS.items()]),
    pd.DataFrame([("ResourceType", k, v) for k, v in E.RESOURCE_TYPE_SYNONYMS.items()]),
    pd.DataFrame([("UserType", k, v) for k, v in E.USER_TYPE_SYNONYMS.items()]),
    pd.DataFrame([("Purpose", k, v) for k, v in E.PURPOSE_SYNONYMS.items()]),
]).set_axis(["Field", "Source value (normalised)", "Standard value"], axis=1)
slots = pd.DataFrame(E.TIME_SLOTS, columns=["Key", "Standard slot", "Start hour", "End hour", "Day part", "Precision"])
slots["Accepted source spellings"] = [
    "8AM-10AM, 08:00-10:00", "10AM-12PM, 10:00-12:00", "12PM-2PM, 12:00-14:00", "2PM-4PM, 14:00-16:00",
    "4PM-6PM, 16:00-18:00", "6PM-8PM, 18:00-20:00", "Morning, AM", "Afternoon, PM", "Evening"]
dates = pd.DataFrame([
    ("Book lending", "book_transactions.csv", "%Y-%m-%d (current) ; %d-%m-%Y (records migrated before Jul 2024)", "2024-01-15 ; 15-01-2024"),
    ("Digital", "sheet 2024_H1", "%m/%d/%Y", "01/15/2024"),
    ("Digital", "sheet 2024_H2", "%Y-%d-%m", "2024-15-01"),
    ("Digital", "sheets 2025, 2026", "%b %d, %Y", "Jan 15, 2025"),
    ("Room booking", "room_bookings.csv", "%Y-%m-%d ; %d-%b-%Y", "2024-03-15 ; 15-Mar-2024"),
    ("Warehouse", "all", "ISO 8601 %Y-%m-%d, joined to dim_date (YYYYMMDD key)", "2024-01-15"),
], columns=["Source", "File / sheet", "Accepted format(s)", "Example"])
errors = pd.DataFrame([
    ("Row fails a validation rule", "Row rejected, ERROR in etl_error_log (rule, record, column, value)", "Source owner corrects; next load picks it up"),
    ("Row has a fixable defect", "Row corrected, WARNING in etl_error_log", "None - review trend weekly"),
    ("Duplicate", "Removed, WARNING with the kept/removed id", "None"),
    ("Unknown spelling / code", "Mapped to Unknown + WARNING", "Add spelling to synonym table, re-run"),
    ("Source file missing or unreadable", "Exception -> batch FAILED, nothing loaded", "Restore the file, re-run"),
    ("Post-load validation fails (FK, duplicates, keys)", "ROLLBACK whole batch, status FAILED + reason", "Fix cause, re-run incremental (or full)"),
    ("Database unavailable / disk full", "Batch FAILED; warehouse unchanged (transaction)", "Fix infrastructure; restore from backup if damaged"),
], columns=["Situation", "Automatic behaviour", "Human action"])
schedule = pd.DataFrame([
    ("Incremental ETL", "Daily 02:00", "etl_script.py --mode incremental", "~7 s"),
    ("Dashboard refresh", "Daily after ETL", "build_dashboards.py + run_analytics.py", "~15 s"),
    ("Full rebuild", "Monthly (1st Sunday 03:00) / after schema change", "etl_script.py --mode full", "~7 s"),
    ("Incremental backup", "Daily after ETL", "backup_recovery.py incremental", "< 1 s"),
    ("Full backup + restore test", "Weekly, Sunday", "backup_recovery.py full / test", "~3 s"),
    ("Data-quality review", "Weekly, Monday", "read error_log_batch_NNN.txt", "15 min"),
], columns=["Job", "When", "Command", "Duration (prototype)"])
