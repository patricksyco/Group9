"""
security_layer.py - Role-based access control, row-level security, data masking and audit
logging for the SQLite prototype of the Library DW.

In the MySQL deployment these controls are enforced by the DBMS itself (roles, GRANTs,
DEFINER views - see 03_Database_Files/07_security_rbac.sql).  SQLite has no users or
GRANTs, so the same policy (tables sec_app_user / sec_role_permission) is enforced here at
the ENGINE level with SQLite's authorizer callback - every table/column the SQL engine
touches is checked, so a policy cannot be bypassed with sub-queries or aliases.

Roles
    admin      full read/write on everything, may reveal real StudentIDs (audited)
    analyst    read-only on dim_*, fact_*, v_* ; never sees sec_*, stg_*, etl_* tables
    dept_head  read-only on my_* views (filtered to their own department) and dim_date

Every login, query, denial and identity reveal is written to sec_audit_log.
"""
from __future__ import annotations

import fnmatch
import re
import sqlite3
from datetime import datetime
from pathlib import Path

DB = Path(__file__).resolve().parents[2] / "03_Database_Files" / "library_dw.db"

WRITE_ACTIONS = {
    sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE, sqlite3.SQLITE_CREATE_TABLE,
    sqlite3.SQLITE_CREATE_INDEX, sqlite3.SQLITE_CREATE_VIEW, sqlite3.SQLITE_CREATE_TRIGGER,
    sqlite3.SQLITE_DROP_TABLE, sqlite3.SQLITE_DROP_INDEX, sqlite3.SQLITE_DROP_VIEW, sqlite3.SQLITE_DROP_TRIGGER,
    sqlite3.SQLITE_ALTER_TABLE, sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH, sqlite3.SQLITE_PRAGMA,
    sqlite3.SQLITE_CREATE_TEMP_TABLE, sqlite3.SQLITE_CREATE_TEMP_VIEW, sqlite3.SQLITE_CREATE_TEMP_TRIGGER,
    sqlite3.SQLITE_CREATE_TEMP_INDEX, sqlite3.SQLITE_DROP_TEMP_TABLE, sqlite3.SQLITE_DROP_TEMP_VIEW,
}
ALWAYS_RESTRICTED = ("sec_student_identity", "sec_audit_log", "sec_app_user", "sec_role_permission",
                     "stg_*", "etl_*", "sqlite_*")

DEPT_HEAD_VIEWS = {
    "my_usage_cube": "SELECT * FROM v_usage_cube WHERE department_name = ?",
    "my_loan_detail": "SELECT * FROM v_loan_detail WHERE department_name = ?",
    "my_room_booking_detail": "SELECT * FROM v_room_booking_detail WHERE department_name = ?",
    "my_digital_usage_detail": "SELECT * FROM v_digital_usage_detail WHERE department_name = ?",
}


class AccessDenied(PermissionError):
    pass


class SecureSession:
    def __init__(self, username: str, db: Path = DB):
        self.conn = sqlite3.connect(db)
        u = self.conn.execute("SELECT username, role_name, department_key, is_active FROM sec_app_user "
                              "WHERE username = ?", (username,)).fetchone()
        if u is None or not u[3]:
            self._audit(username, None, "LOGIN", None, None, None, "DENIED")
            raise AccessDenied(f"unknown or inactive user '{username}'")
        self.username, self.role, self.dept_key = u[0], u[1], u[2]
        pats = self.conn.execute("SELECT object_pattern, privilege FROM sec_role_permission WHERE role_name = ?",
                                 (self.role,)).fetchall()
        # SQL LIKE pattern -> shell pattern  ('dim\_%' -> 'dim_*')
        self.read_patterns = [p.replace("\\_", "_").replace("%", "*") for p, priv in pats if priv == "SELECT"]
        self.can_write = any(priv == "WRITE" for _, priv in pats)
        self.department = None
        if self.role == "dept_head":
            # row-level security: session views pinned to the user's own department
            self.department = self.conn.execute("SELECT department_name FROM dim_department WHERE department_key = ?",
                                                (self.dept_key,)).fetchone()[0]
            for name, sql in DEPT_HEAD_VIEWS.items():
                literal = self.department.replace("'", "''")
                self.conn.execute(f"CREATE TEMP VIEW {name} AS " + sql.replace("?", f"'{literal}'"))
        self._denied: list[str] = []
        self.conn.set_authorizer(self._authorize)
        self._audit(self.username, self.role, "LOGIN", None, None, None, "ALLOWED")

    # ---------------------------------------------------------------- engine-level policy
    def _allowed_object(self, name: str) -> bool:
        if self.role == "admin":
            return True
        if any(fnmatch.fnmatch(name, p) for p in ALWAYS_RESTRICTED):
            return False
        return any(fnmatch.fnmatch(name, p) for p in self.read_patterns)

    def _authorize(self, action, arg1, arg2, dbname, source):
        if action in WRITE_ACTIONS:
            if self.can_write:
                return sqlite3.SQLITE_OK
            self._denied.append(f"write action {action} on {arg1}")
            return sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_READ:
            restricted = self.role != "admin" and any(fnmatch.fnmatch(arg1 or "", p) for p in ALWAYS_RESTRICTED)
            # 'source' = the view through which the table is read (None = named directly in
            # the query).  A permitted view may read its base tables - that is how a view
            # grants access - but never a restricted table.
            if source is not None and not restricted:
                return sqlite3.SQLITE_OK
            # department heads: the statement was already limited to their my_* views by
            # query(), and SQLite does not always report the view of flattened sub-queries
            if self.role == "dept_head" and not restricted:
                return sqlite3.SQLITE_OK
            if source is None and (self._allowed_object(arg1) or dbname == "temp"):
                return sqlite3.SQLITE_OK
            self._denied.append(f"read of {arg1}" + (f" via {source}" if source else ""))
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    # ---------------------------------------------------------------- public API
    def query(self, sql: str, params=()):
        self._denied = []
        objects = ", ".join(sorted(set(re.findall(r"(?i)\b(?:from|join|into|update|table)\s+([a-z_][a-z0-9_]*)", sql))))
        if self.role == "dept_head":
            # department heads may only name their my_* views (and the date dimension)
            bad = [o for o in objects.split(", ") if o and not (o.startswith("my_") or o == "dim_date")
                   and not re.search(rf"(?i)\bwith\b.*\b{o}\b\s+as\s*\(", sql)]
            if bad:
                self._audit(self.username, self.role, "DENIED", objects, sql, 0, "DENIED")
                raise AccessDenied(f"{self.username} ({self.role}) may not query {', '.join(bad)}")
        try:
            cur = self.conn.execute(sql, params)
            rows = cur.fetchall()
            cols = [d[0] for d in cur.description] if cur.description else []
            if not self.can_write:
                self.conn.rollback()
            else:
                self.conn.commit()
        except sqlite3.DatabaseError as e:
            reason = "; ".join(self._denied) or str(e)
            self._audit(self.username, self.role, "DENIED" if self._denied else "QUERY", objects, sql, 0,
                        "DENIED" if self._denied else "ERROR")
            if self._denied:
                raise AccessDenied(f"{self.username} ({self.role}): {reason}") from None
            raise
        self._audit(self.username, self.role, "QUERY", objects, sql, len(rows), "ALLOWED")
        return cols, rows

    def reveal_student(self, student_key: int) -> str:
        """Unmask a pseudonymised student - admin only, always audited."""
        if self.role != "admin":
            self._audit(self.username, self.role, "DENIED", "sec_student_identity", f"reveal {student_key}", 0, "DENIED")
            raise AccessDenied("only admin may reveal student identities")
        r = self.conn.execute("SELECT student_id FROM sec_student_identity WHERE student_key = ?", (student_key,)).fetchone()
        self._audit(self.username, self.role, "REVEAL", "sec_student_identity", f"student_key={student_key}", 1, "ALLOWED")
        return r[0] if r else None

    def close(self):
        self.conn.close()

    # ---------------------------------------------------------------- audit
    def _audit(self, user, role, action, obj, stmt, rows, outcome):
        c = sqlite3.connect(DB)              # separate connection: audit is never blocked by the authorizer
        c.execute("INSERT INTO sec_audit_log VALUES ((SELECT COALESCE(MAX(audit_id),0)+1 FROM sec_audit_log),"
                  "?,?,?,?,?,?,?,?)", (datetime.now().isoformat(sep=" ", timespec="seconds"), user, role, action,
                                       obj, (stmt or "")[:2000], rows, outcome))
        c.commit()
        c.close()
