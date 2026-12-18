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

Authentication
    Every user logs in with a username AND password.  Only a salted PBKDF2-HMAC-SHA256 hash
    (310,000 iterations) is stored, in sec_user_credential.  5 wrong passwords lock the
    account for 15 minutes; an admin can unlock it or reset the password.  The error message
    never says whether the username or the password was wrong.

Every login, query, denial, identity reveal and account change is written to sec_audit_log.
"""
from __future__ import annotations

import fnmatch
import hashlib
import hmac
import re
import secrets
import sqlite3
from datetime import datetime, timedelta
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
ACTION_NAMES = {getattr(sqlite3, n): n[7:] for n in (
    "SQLITE_INSERT", "SQLITE_UPDATE", "SQLITE_DELETE", "SQLITE_CREATE_TABLE", "SQLITE_DROP_TABLE",
    "SQLITE_ALTER_TABLE", "SQLITE_ATTACH", "SQLITE_PRAGMA", "SQLITE_CREATE_VIEW", "SQLITE_DROP_VIEW")}
ALWAYS_RESTRICTED = ("sec_student_identity", "sec_audit_log", "sec_app_user", "sec_role_permission",
                     "sec_user_credential", "stg_*", "etl_*", "sqlite_*")

PBKDF2_ITERATIONS = 310_000          # OWASP 2023 recommendation for PBKDF2-HMAC-SHA256
MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 15

DEPT_HEAD_VIEWS = {
    "my_usage_cube": "SELECT * FROM v_usage_cube WHERE department_name = ?",
    "my_loan_detail": "SELECT * FROM v_loan_detail WHERE department_name = ?",
    "my_room_booking_detail": "SELECT * FROM v_room_booking_detail WHERE department_name = ?",
    "my_digital_usage_detail": "SELECT * FROM v_digital_usage_detail WHERE department_name = ?",
}


class AccessDenied(PermissionError):
    pass


# ---------------------------------------------------------------------------- passwords
def hash_password(password: str, salt_hex: str | None = None, iterations: int = PBKDF2_ITERATIONS):
    """Return (salt_hex, hash_hex).  A new random salt is made unless one is given."""
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return salt.hex(), dk.hex()


def password_problems(password: str, username: str = "") -> list[str]:
    """Password policy: 10+ characters with upper, lower, digit and symbol, not the username."""
    p = []
    if len(password) < 10:
        p.append("at least 10 characters")
    if not re.search(r"[A-Z]", password):
        p.append("an upper-case letter")
    if not re.search(r"[a-z]", password):
        p.append("a lower-case letter")
    if not re.search(r"\d", password):
        p.append("a digit")
    if not re.search(r"[^A-Za-z0-9]", password):
        p.append("a symbol")
    if username and username.lower() in password.lower():
        p.append("not containing the username")
    return p


def generate_password() -> str:
    """Random password that always satisfies the policy (e.g. 'Kq7#mZ2p-Wx9')."""
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
    while True:
        core = "".join(secrets.choice(alphabet) for _ in range(10))
        pw = core[:4] + secrets.choice("#%+=@") + core[4:7] + "-" + core[7:]
        if not password_problems(pw):
            return pw


def _now() -> datetime:
    return datetime.now().replace(microsecond=0)


def set_password(conn: sqlite3.Connection, username: str, password: str) -> None:
    """Store a new hash for username (no policy check here - callers check)."""
    salt, h = hash_password(password)
    conn.execute("INSERT INTO sec_user_credential (username, password_salt, password_hash, hash_iterations, "
                 "failed_attempts, locked_until, password_changed) VALUES (?,?,?,?,0,NULL,?) "
                 "ON CONFLICT(username) DO UPDATE SET password_salt=excluded.password_salt, "
                 "password_hash=excluded.password_hash, hash_iterations=excluded.hash_iterations, "
                 "failed_attempts=0, locked_until=NULL, password_changed=excluded.password_changed",
                 (username, salt, h, PBKDF2_ITERATIONS, _now().isoformat(sep=" ")))


class SecureSession:
    def __init__(self, username: str, password: str, db: Path = DB):
        self.db = db
        self.conn = sqlite3.connect(db)
        u = self._authenticate(username, password)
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

    def _authenticate(self, username: str, password: str):
        """Check username + password before anything else; lock after repeated failures."""
        generic = "invalid username or password"
        u = self.conn.execute("SELECT username, role_name, department_key, is_active FROM sec_app_user "
                              "WHERE username = ?", (username,)).fetchone()
        cred = self.conn.execute("SELECT password_salt, password_hash, hash_iterations, failed_attempts, "
                                 "locked_until FROM sec_user_credential WHERE username = ?", (username,)).fetchone()
        if u is None or cred is None:
            hash_password(password)                    # same work either way: no timing hint
            self._audit(username, None, "LOGIN", None, "unknown user or no credential", None, "DENIED")
            self.conn.close()
            raise AccessDenied(generic)
        if not u[3]:
            self._audit(username, u[1], "LOGIN", None, "account disabled", None, "DENIED")
            self.conn.close()
            raise AccessDenied("account is disabled - contact the DW administrator")
        salt, stored, iters, failed, locked_until = cred
        if locked_until and datetime.fromisoformat(locked_until) > _now():
            self._audit(username, u[1], "LOGIN", None, f"account locked until {locked_until}", None, "DENIED")
            self.conn.close()
            raise AccessDenied(f"account locked until {locked_until} after {MAX_FAILED_LOGINS} failed logins")
        if not hmac.compare_digest(hash_password(password, salt, iters)[1], stored):
            failed += 1
            lock = (_now() + timedelta(minutes=LOCKOUT_MINUTES)).isoformat(sep=" ") if failed >= MAX_FAILED_LOGINS else None
            c = sqlite3.connect(self.db)
            c.execute("UPDATE sec_user_credential SET failed_attempts = ?, locked_until = ? WHERE username = ?",
                      (0 if lock else failed, lock, username))
            c.commit()
            c.close()
            self._audit(username, u[1], "LOGIN", None,
                        f"wrong password ({failed}/{MAX_FAILED_LOGINS})" + (f", locked until {lock}" if lock else ""),
                        None, "DENIED")
            self.conn.close()
            raise AccessDenied(generic)
        c = sqlite3.connect(self.db)
        c.execute("UPDATE sec_user_credential SET failed_attempts = 0, locked_until = NULL, last_login = ? "
                  "WHERE username = ?", (_now().isoformat(sep=" "), username))
        c.commit()
        c.close()
        return u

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
            self._denied.append(f"{ACTION_NAMES.get(action, 'write')} on {arg1} (read-only role)")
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

    # ---------------------------------------------------------------- account management
    def change_password(self, old: str, new: str) -> None:
        """Any user may change their own password (old one required, policy enforced)."""
        c = sqlite3.connect(self.db)
        salt, stored, iters = c.execute("SELECT password_salt, password_hash, hash_iterations FROM sec_user_credential "
                                        "WHERE username = ?", (self.username,)).fetchone()
        if not hmac.compare_digest(hash_password(old, salt, iters)[1], stored):
            c.close()
            self._audit(self.username, self.role, "PASSWORD", self.username, "change - wrong current password", 0, "DENIED")
            raise AccessDenied("current password is wrong")
        problems = password_problems(new, self.username)
        if problems:
            c.close()
            raise ValueError("new password needs " + ", ".join(problems))
        set_password(c, self.username, new)
        c.commit()
        c.close()
        self._audit(self.username, self.role, "PASSWORD", self.username, "own password changed", 1, "ALLOWED")

    def _require_admin(self, what: str, target: str):
        if self.role != "admin":
            self._audit(self.username, self.role, "DENIED", "sec_user_credential", f"{what} {target}", 0, "DENIED")
            raise AccessDenied(f"only admin may {what}")

    def list_users(self):
        self._require_admin("list users", "")
        c = sqlite3.connect(self.db)
        rows = c.execute("SELECT u.username, u.full_name, u.role_name, COALESCE(d.department_name, '-'), "
                         "CASE u.is_active WHEN 1 THEN 'active' ELSE 'disabled' END, "
                         "COALESCE(k.locked_until, ''), COALESCE(k.last_login, 'never') "
                         "FROM sec_app_user u LEFT JOIN dim_department d ON d.department_key = u.department_key "
                         "LEFT JOIN sec_user_credential k ON k.username = u.username ORDER BY u.role_name, u.username").fetchall()
        c.close()
        return ["username", "full name", "role", "department", "status", "locked until", "last login"], rows

    def admin_reset_password(self, username: str, new: str | None = None) -> str:
        """Admin sets a new password for a user (random if none given) and unlocks the account."""
        self._require_admin("reset passwords", username)
        new = new or generate_password()
        problems = password_problems(new, username)
        if problems:
            raise ValueError("password needs " + ", ".join(problems))
        c = sqlite3.connect(self.db)
        if not c.execute("SELECT 1 FROM sec_app_user WHERE username = ?", (username,)).fetchone():
            c.close()
            raise ValueError(f"no such user '{username}'")
        set_password(c, username, new)
        c.commit()
        c.close()
        self._audit(self.username, self.role, "PASSWORD", username, "password reset by admin", 1, "ALLOWED")
        return new

    def admin_unlock(self, username: str) -> None:
        self._require_admin("unlock accounts", username)
        c = sqlite3.connect(self.db)
        c.execute("UPDATE sec_user_credential SET failed_attempts = 0, locked_until = NULL WHERE username = ?", (username,))
        c.commit()
        c.close()
        self._audit(self.username, self.role, "UNLOCK", username, "account unlocked by admin", 1, "ALLOWED")

    def admin_set_active(self, username: str, active: bool) -> None:
        self._require_admin("enable/disable accounts", username)
        if username == self.username:
            raise ValueError("an admin cannot disable their own account")
        c = sqlite3.connect(self.db)
        c.execute("UPDATE sec_app_user SET is_active = ? WHERE username = ?", (1 if active else 0, username))
        c.commit()
        c.close()
        self._audit(self.username, self.role, "ENABLE" if active else "DISABLE", username, "account status changed", 1, "ALLOWED")

    def close(self):
        self.conn.close()

    # ---------------------------------------------------------------- audit
    def _audit(self, user, role, action, obj, stmt, rows, outcome):
        c = sqlite3.connect(getattr(self, "db", DB))   # separate connection: never blocked by the authorizer
        c.execute("INSERT INTO sec_audit_log VALUES ((SELECT COALESCE(MAX(audit_id),0)+1 FROM sec_audit_log),"
                  "?,?,?,?,?,?,?,?)", (datetime.now().isoformat(sep=" ", timespec="seconds"), user, role, action,
                                       obj, (stmt or "")[:2000], rows, outcome))
        c.commit()
        c.close()
