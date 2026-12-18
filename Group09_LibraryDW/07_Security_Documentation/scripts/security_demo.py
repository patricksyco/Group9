"""
security_demo.py - test script for the RBAC / row-level security / masking / audit policy.
Runs a fixed list of scenarios, checks each outcome against the expected one and writes
security_test_results.txt (used as evidence in security_implementation.pdf).

    python security_demo.py
"""
import sqlite3
from pathlib import Path

import manage_users
from security_layer import DB, MAX_FAILED_LOGINS, AccessDenied, SecureSession

CREDS = manage_users.init()            # make sure every account has a password (user_credentials.json)


def login(user: str, password: str | None = None) -> SecureSession:
    return SecureSession(user, CREDS[user] if password is None else password)

OUT = Path(__file__).resolve().parent / "security_test_results.txt"

SCENARIOS = [
    # (user, description, sql, expected)
    ("lib_analyst", "Analyst reads the usage cube (aggregate)",
     "SELECT department_name, SUM(activity_count) FROM v_usage_cube GROUP BY department_name", "ALLOWED"),
    ("lib_analyst", "Analyst sees students only in masked form",
     "SELECT student_id_masked, student_level FROM dim_student WHERE student_key BETWEEN 1 AND 3", "ALLOWED"),
    ("lib_analyst", "Analyst tries to read real StudentIDs",
     "SELECT * FROM sec_student_identity LIMIT 5", "DENIED"),
    ("lib_analyst", "Analyst tries a sub-query trick to reach StudentIDs",
     "SELECT (SELECT student_id FROM sec_student_identity LIMIT 1) AS x FROM dim_date LIMIT 1", "DENIED"),
    ("lib_analyst", "Analyst tries to delete fact rows (read-only role)",
     "DELETE FROM fact_book_loan WHERE loan_key = 1", "DENIED"),
    ("lib_analyst", "Analyst tries to read the audit log",
     "SELECT * FROM sec_audit_log", "DENIED"),
    ("director", "Library Director (analyst role) reads executive KPIs",
     "SELECT year_num, service_type, SUM(activity_count) FROM v_usage_cube GROUP BY year_num, service_type", "ALLOWED"),
    ("head_cs", "CS head reads own department usage (row-level filtered view)",
     "SELECT department_name, service_type, SUM(activity_count) FROM my_usage_cube GROUP BY department_name, service_type", "ALLOWED"),
    ("head_cs", "CS head tries to read the whole fact table",
     "SELECT COUNT(*) FROM fact_book_loan", "DENIED"),
    ("head_cs", "CS head tries the unfiltered cube view",
     "SELECT department_name, COUNT(*) FROM v_usage_cube GROUP BY department_name", "DENIED"),
    ("head_eng", "Engineering head reads own loans (masked student ids)",
     "SELECT department_name, COUNT(*), MIN(student_id_masked) FROM my_loan_detail GROUP BY department_name", "ALLOWED"),
    ("dw_admin", "Admin reads identity table",
     "SELECT COUNT(*) FROM sec_student_identity", "ALLOWED"),
    ("dw_admin", "Admin reads the audit log",
     "SELECT action, outcome, COUNT(*) FROM sec_audit_log GROUP BY action, outcome", "ALLOWED"),
]


def main():
    lines = ["SECURITY TEST RESULTS - Library DW (SQLite prototype, engine-level authorizer)", "=" * 90]
    passed = 0
    for user, desc, sql, expected in SCENARIOS:
        s = login(user)
        try:
            cols, rows = s.query(sql)
            outcome, detail = "ALLOWED", f"{len(rows)} rows; first: {rows[:2]}"
        except AccessDenied as e:
            outcome, detail = "DENIED", str(e)
        finally:
            s.close()
        ok = outcome == expected
        passed += ok
        lines += [f"[{'PASS' if ok else 'FAIL'}] {user:<12} {desc}", f"        SQL: {sql}",
                  f"        expected {expected}, got {outcome}: {detail[:160]}", ""]
    # identity reveal
    for user, expected in [("dw_admin", "ALLOWED"), ("lib_analyst", "DENIED")]:
        s = login(user)
        try:
            sid = s.reveal_student(1)
            outcome, detail = "ALLOWED", f"student_key 1 -> {sid[:4]}****{sid[-3:]} (shown masked here)"
        except AccessDenied as e:
            outcome, detail = "DENIED", str(e)
        s.close()
        ok = outcome == expected
        passed += ok
        lines += [f"[{'PASS' if ok else 'FAIL'}] {user:<12} reveal_student(1) - unmask a pseudonymised student",
                  f"        expected {expected}, got {outcome}: {detail}", ""]
    # ---- authentication
    def expect_denied(desc, fn):
        nonlocal passed
        try:
            fn().close()
            lines.extend([f"[FAIL] {desc}", ""])
        except AccessDenied as e:
            passed += 1
            lines.extend([f"[PASS] {desc}", f"        denied: {e}", ""])

    auth_tests = 0
    expect_denied("intruder     unknown user cannot open a session (LOGIN DENIED audited)",
                  lambda: SecureSession("intruder", "Whatever#2026")); auth_tests += 1
    expect_denied("lib_analyst  correct username + wrong password is refused",
                  lambda: login("lib_analyst", "Wrong#Password1")); auth_tests += 1
    expect_denied("head_cs      another user's password does not work (credentials are per user)",
                  lambda: login("head_cs", CREDS["head_eng"])); auth_tests += 1
    # lockout: MAX_FAILED_LOGINS wrong passwords lock the account, even the right password is then refused
    for _ in range(MAX_FAILED_LOGINS):
        try:
            login("head_eng", "Guess#123456")
        except AccessDenied:
            pass
    expect_denied(f"head_eng     after {MAX_FAILED_LOGINS} wrong passwords the account is locked (right password refused)",
                  lambda: login("head_eng")); auth_tests += 1
    a = login("dw_admin")
    a.admin_unlock("head_eng")
    a.close()
    try:
        login("head_eng").close()
        passed += 1
        lines += ["[PASS] head_eng     admin unlocks the account -> the user can sign in again", ""]
    except AccessDenied as e:
        lines += [f"[FAIL] head_eng     still locked after admin unlock: {e}", ""]
    auth_tests += 1
    try:
        an = login("lib_analyst")
        an.admin_reset_password("head_cs", "Hijack#Pass2026")
        lines += ["[FAIL] lib_analyst  analyst could reset another user's password", ""]
    except AccessDenied as e:
        passed += 1
        lines += ["[PASS] lib_analyst  analyst cannot reset another user's password", f"        denied: {e}", ""]
    finally:
        an.close()
    auth_tests += 1
    total = len(SCENARIOS) + 2 + auth_tests
    lines.append(f"RESULT: {passed}/{total} scenarios behaved as the policy requires")
    c = sqlite3.connect(DB)
    lines += ["", "LAST 12 AUDIT LOG ENTRIES (sec_audit_log)", "-" * 90]
    for r in c.execute("SELECT audit_id, event_time, username, role_name, action, outcome, rows_returned, "
                       "substr(statement_text,1,60) FROM sec_audit_log ORDER BY audit_id DESC LIMIT 12"):
        lines.append(" | ".join("" if v is None else str(v) for v in r))
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
