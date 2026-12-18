"""
manage_users.py - provisions login credentials for the Library DW prototype.

    python manage_users.py init            give every account a password (keeps existing ones)
    python manage_users.py show            print the usernames and passwords for the demo
    python manage_users.py reset <user>    new random password for one account (and unlock it)

The passwords live ONLY in user_credentials.json next to this script.  That file is a
secret like backup.key: it is git-ignored and left out of the submission zip.  The
database stores only salted PBKDF2 hashes (sec_user_credential).

A full ETL load rebuilds the database, so run_pipeline.py calls "init" afterwards: the same
passwords from user_credentials.json are hashed again with new salts.  On a new machine with
no user_credentials.json, "init" generates fresh passwords - whoever can read the database
file is the DBA anyway and may set them.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

from security_layer import DB, generate_password, set_password

CRED_FILE = Path(__file__).resolve().parent / "user_credentials.json"

DDL = """CREATE TABLE IF NOT EXISTS sec_user_credential (
    username VARCHAR(40) NOT NULL PRIMARY KEY, password_salt VARCHAR(64) NOT NULL,
    password_hash VARCHAR(128) NOT NULL, hash_iterations INTEGER NOT NULL,
    failed_attempts INTEGER NOT NULL DEFAULT 0, locked_until DATETIME,
    password_changed DATETIME NOT NULL, last_login DATETIME,
    FOREIGN KEY (username) REFERENCES sec_app_user (username))"""


def load() -> dict:
    return json.loads(CRED_FILE.read_text(encoding="utf-8")) if CRED_FILE.exists() else {}


def save(creds: dict) -> None:
    CRED_FILE.write_text(json.dumps(creds, indent=2) + "\n", encoding="utf-8")


def accounts(conn) -> list[tuple]:
    return conn.execute("SELECT u.username, u.full_name, u.role_name, COALESCE(d.department_name, '') "
                        "FROM sec_app_user u LEFT JOIN dim_department d ON d.department_key = u.department_key "
                        "ORDER BY CASE u.role_name WHEN 'admin' THEN 0 WHEN 'analyst' THEN 1 ELSE 2 END, u.username"
                        ).fetchall()


def audit(conn, action: str, target: str, text: str) -> None:
    conn.execute("INSERT INTO sec_audit_log VALUES ((SELECT COALESCE(MAX(audit_id),0)+1 FROM sec_audit_log),"
                 "datetime('now','localtime'),'dba_console','admin',?,?,?,1,'ALLOWED')", (action, target, text))


def init(db: Path = DB) -> dict:
    creds = load()
    conn = sqlite3.connect(db)
    conn.execute(DDL)
    have = {r[0] for r in conn.execute("SELECT username FROM sec_user_credential")}
    new = 0
    for user, *_ in accounts(conn):
        fresh = user not in creds
        if fresh:
            creds[user] = generate_password()
            new += 1
        # hash only where the DB has none (e.g. after a full rebuild) or the password is new;
        # a password the user changed in the portal is left alone
        if fresh or user not in have:
            set_password(conn, user, creds[user])
    audit(conn, "PASSWORD", "sec_user_credential", f"credentials provisioned ({new} new)")
    conn.commit()
    conn.close()
    save(creds)
    print(f"credentials ready for {len(creds)} accounts ({new} new) - passwords in {CRED_FILE.name} (git-ignored)")
    return creds


def show() -> None:
    creds = load() or init()
    conn = sqlite3.connect(DB)
    print(f"{'username':<13}{'password':<15}{'role':<11}{'department':<18}full name")
    print("-" * 85)
    for user, name, role, dept in accounts(conn):
        print(f"{user:<13}{creds.get(user, '(none)'):<15}{role:<11}{dept or '-':<18}{name}")
    conn.close()


def reset(user: str) -> None:
    creds = load()
    conn = sqlite3.connect(DB)
    if user not in [a[0] for a in accounts(conn)]:
        sys.exit(f"no such user '{user}'")
    creds[user] = generate_password()
    set_password(conn, user, creds[user])
    audit(conn, "PASSWORD", user, "password reset from DBA console")
    conn.commit()
    conn.close()
    save(creds)
    print(f"{user}: new password {creds[user]} (account unlocked)")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "init"
    if cmd == "init":
        init()
    elif cmd == "show":
        show()
    elif cmd == "reset" and len(sys.argv) == 3:
        reset(sys.argv[2])
    else:
        sys.exit(__doc__)
