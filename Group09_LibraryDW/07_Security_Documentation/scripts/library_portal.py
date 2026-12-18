"""
library_portal.py - login console for the Library DW prototype.

    python library_portal.py

Each user signs in with their own username and password (see manage_users.py).  After the
login the menu shows only the features of that user's role:

    admin      KPIs, any department, audit log, reveal a student, user accounts, SQL console
    analyst    KPIs, usage by department, the 25 business queries, read-only SQL console
    dept_head  their OWN department only (usage, loans, rooms, e-resources), SQL on my_* views

The menu is only a convenience: every request still goes through SecureSession, so the
engine-level authorizer, the department filter and the audit log apply to everything,
including what a user types in the SQL console.
"""
from __future__ import annotations

import getpass
import re
import sys
from pathlib import Path

from security_layer import AccessDenied, SecureSession

QUERIES_FILE = Path(__file__).resolve().parents[2] / "05_Analytics_Package" / "business_queries.sql"
MAX_TRIES = 3


# ------------------------------------------------------------------------ helpers
def ask(prompt: str) -> str:
    try:
        return input(prompt).strip()
    except EOFError:
        return "0"


def ask_password(prompt: str = "Password: ") -> str:
    if sys.stdin.isatty():
        return getpass.getpass(prompt)        # typed characters are not shown
    return ask(prompt)                         # piped input (automated tests)


def show(cols, rows, limit: int = 25) -> None:
    if not cols:
        print("  (done)")
        return
    data = [[("" if v is None else f"{v:,.1f}" if isinstance(v, float) else f"{v:,}" if isinstance(v, int)
              and not str(cols[i]).endswith(("year_num", "_key", "_id")) and "year" not in str(cols[i]) else str(v))
             for i, v in enumerate(r)] for r in rows[:limit]]
    width = [min(28, max(len(str(c)), *(len(r[i]) for r in data))) if data else len(str(c)) for i, c in enumerate(cols)]
    print("  " + " | ".join(str(c)[:w].ljust(w) for c, w in zip(cols, width)))
    print("  " + "-+-".join("-" * w for w in width))
    for r in data:
        print("  " + " | ".join(v[:w].rjust(w) if v.replace(",", "").replace(".", "").replace("-", "").isdigit()
                                else v[:w].ljust(w) for v, w in zip(r, width)))
    more = f" (showing first {limit})" if len(rows) > limit else ""
    print(f"  {len(rows)} row(s){more}")


def run(s: SecureSession, sql: str, params=()) -> None:
    try:
        show(*s.query(sql, params))
    except AccessDenied as e:
        print(f"  ACCESS DENIED - {e}  (recorded in the audit log)")
    except Exception as e:                     # bad SQL typed in the console
        print(f"  error: {e}")


def year_prompt() -> str:
    y = ask("  Year [2026]: ") or "2026"
    return y if re.fullmatch(r"20\d\d", y) else "2026"


def business_queries() -> list[tuple[str, str, str]]:
    text = QUERIES_FILE.read_text(encoding="utf-8")
    parts = re.split(r"(?m)^-- @(Q\d+) \| (.*)$", text)[1:]
    out = []
    for i in range(0, len(parts), 3):
        sql = "\n".join(l for l in parts[i + 2].splitlines() if not l.startswith("--")).strip().rstrip(";")
        out.append((parts[i], parts[i + 1].strip(), sql))
    return out


# ------------------------------------------------------------------------ features
KPI_SQL = ("SELECT service_type, SUM(activity_count) AS activity, ROUND(SUM(usage_hours), 0) AS hours "
           "FROM v_usage_cube WHERE year_num = ? GROUP BY service_type ORDER BY activity DESC")
DEPT_SQL = ("SELECT department_name, "
            "SUM(CASE WHEN service_type='Physical Loan' THEN activity_count ELSE 0 END) AS loans, "
            "SUM(CASE WHEN service_type='Digital Download' THEN activity_count ELSE 0 END) AS downloads, "
            "SUM(CASE WHEN service_type='Room Booking' THEN activity_count ELSE 0 END) AS room_bookings "
            "FROM {src} WHERE year_num = ? AND department_code <> 'UNK' GROUP BY department_name ORDER BY department_name")


def f_kpis(s):
    run(s, KPI_SQL, (int(year_prompt()),))


def f_departments(s):
    run(s, DEPT_SQL.format(src="v_usage_cube"), (int(year_prompt()),))


def f_business_query(s):
    qs = business_queries()
    for qid, title, _ in qs:
        print(f"  {qid}  {title[:90]}")
    pick = ask("  Query number (e.g. 7): ")
    match = [q for q in qs if q[0] == f"Q{int(pick):02d}"] if pick.isdigit() else []
    if not match:
        print("  no such query")
        return
    print(f"\n  {match[0][0]} - {match[0][1]}")
    run(s, match[0][2])


def f_sql_console(s):
    print("  Type one SQL statement (blank line to return). Your role's permissions apply.")
    while True:
        sql = ask("  SQL> ")
        if not sql or sql == "0":
            return
        run(s, sql)


def f_audit(s):
    run(s, "SELECT audit_id, event_time, username, role_name, action, outcome, substr(statement_text,1,40) AS detail "
           "FROM sec_audit_log ORDER BY audit_id DESC LIMIT 20")


def f_reveal(s):
    k = ask("  student_key to reveal: ")
    if not k.isdigit():
        return
    try:
        sid = s.reveal_student(int(k))
        print(f"  student_key {k} -> StudentID {sid}   (this reveal is audited)")
    except AccessDenied as e:
        print(f"  ACCESS DENIED - {e}")


def f_users(s):
    while True:
        show(*s.list_users())
        print("\n  1 Reset a password   2 Unlock an account   3 Disable an account   4 Enable an account   0 Back")
        c = ask("  Choice: ")
        if c not in ("1", "2", "3", "4"):
            return
        user = ask("  Username: ")
        try:
            if c == "1":
                print(f"  New password for {user}: {s.admin_reset_password(user)}  (give it to the user privately)")
            elif c == "2":
                s.admin_unlock(user)
                print(f"  {user} unlocked")
            else:
                s.admin_set_active(user, c == "4")
                print(f"  {user} {'enabled' if c == '4' else 'disabled'}")
        except (AccessDenied, ValueError) as e:
            print(f"  {e}")


def f_my_summary(s):
    y = int(year_prompt())
    print(f"  Department: {s.department}")
    run(s, "SELECT service_type, SUM(activity_count) AS activity, ROUND(SUM(usage_hours), 0) AS hours "
           "FROM my_usage_cube WHERE year_num = ? GROUP BY service_type ORDER BY activity DESC", (y,))


def f_my_monthly(s):
    y = int(year_prompt())
    run(s, "SELECT month_label, "
           "SUM(CASE WHEN service_type='Physical Loan' THEN activity_count ELSE 0 END) AS loans, "
           "SUM(CASE WHEN service_type='Digital Download' THEN activity_count ELSE 0 END) AS downloads, "
           "SUM(CASE WHEN service_type='Room Booking' THEN activity_count ELSE 0 END) AS room_bookings "
           "FROM my_usage_cube WHERE year_num = ? GROUP BY month_label ORDER BY month_label", (y,))


def f_my_books(s):
    y = int(year_prompt())
    run(s, "SELECT book_category, COUNT(*) AS loans, ROUND(AVG(loan_duration_days), 1) AS avg_days, "
           "SUM(is_overdue) AS overdue FROM my_loan_detail WHERE year_num = ? GROUP BY book_category ORDER BY loans DESC", (y,))


def f_my_rooms(s):
    y = int(year_prompt())
    run(s, "SELECT room_type, COUNT(*) AS bookings, ROUND(SUM(duration_hours), 0) AS hours "
           "FROM my_room_booking_detail WHERE year_num = ? GROUP BY room_type ORDER BY bookings DESC", (y,))


def f_my_resources(s):
    y = int(year_prompt())
    run(s, "SELECT resource_type, SUM(download_count) AS downloads, ROUND(SUM(reading_minutes)/60.0, 0) AS reading_hours "
           "FROM my_digital_usage_detail WHERE year_num = ? GROUP BY resource_type ORDER BY downloads DESC", (y,))


def f_password(s):
    old = ask_password("  Current password: ")
    new = ask_password("  New password (10+ chars, upper, lower, digit, symbol): ")
    if ask_password("  Repeat new password: ") != new:
        print("  passwords do not match")
        return
    try:
        s.change_password(old, new)
        print("  password changed")
    except (AccessDenied, ValueError) as e:
        print(f"  {e}")


MENUS = {
    "admin": [("Library KPIs for a year", f_kpis), ("Usage by department (all departments)", f_departments),
              ("Business queries Q01-Q25", f_business_query), ("Audit log (last 20 events)", f_audit),
              ("Reveal a pseudonymised student", f_reveal), ("Manage user accounts", f_users),
              ("SQL console (full access)", f_sql_console), ("Change my password", f_password)],
    "analyst": [("Library KPIs for a year", f_kpis), ("Usage by department (all departments)", f_departments),
                ("Business queries Q01-Q25", f_business_query), ("SQL console (read-only, dim_/fact_/v_ only)", f_sql_console),
                ("Change my password", f_password)],
    "dept_head": [("My department - summary", f_my_summary), ("My department - month by month", f_my_monthly),
                  ("My department - book loans by category", f_my_books), ("My department - room bookings", f_my_rooms),
                  ("My department - e-resources", f_my_resources), ("SQL console (my_* views only)", f_sql_console),
                  ("Change my password", f_password)],
}


# ------------------------------------------------------------------------ main
def login() -> SecureSession | None:
    print("=" * 66)
    print("  University Library Data Warehouse - Group 9 - Sign in")
    print("=" * 66)
    for attempt in range(1, MAX_TRIES + 1):
        user = ask("Username: ")
        if not user or user == "0":
            return None
        try:
            return SecureSession(user, ask_password())
        except AccessDenied as e:
            print(f"  Sign-in failed: {e}" + (f"  ({MAX_TRIES - attempt} tries left)" if attempt < MAX_TRIES else ""))
    print("Too many failed attempts - goodbye.")
    return None


def main():
    s = login()
    if s is None:
        sys.exit(1)
    menu = MENUS[s.role]
    who = f"{s.username} ({s.role}" + (f", {s.department})" if s.department else ")")
    print(f"\nWelcome, {who}")
    try:
        while True:
            print(f"\n--- {who} " + "-" * max(0, 50 - len(who)))
            for i, (label, _) in enumerate(menu, 1):
                print(f"  {i}. {label}")
            print("  0. Sign out")
            c = ask("Choice: ")
            if not c.isdigit() or int(c) == 0:
                break
            if 1 <= int(c) <= len(menu):
                print()
                menu[int(c) - 1][1](s)
    finally:
        s.close()
        print("Signed out.")


if __name__ == "__main__":
    main()
