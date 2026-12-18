<p><img src="rp_huye_logo.png" width="640" height="87"></p>

<div class="cover-title">Security Implementation</div>

<div class="cover-sub">Access control, privacy, encryption and audit - how they are built and tested</div>

<div class="cover-meta"><b>Project:</b> University Library Analytics Data Warehouse<br/><b>Course:</b> Data Mining and Data Warehousing - FA1 Group Work<br/><b>Institution:</b> Rwanda Polytechnic - Huye College<br/><b>Group:</b> Group 9<br/><b>Date:</b> December 2026</div>

<table><tr><th>#</th><th>Name</th><th>Reg. number</th><th>Role</th></tr><tr><td>1</td><td><b>HAKIZIMANA Daniel</b></td><td>26RP00437</td><td>Data Architect & Database Designer</td></tr><tr><td>2</td><td><b>MUHIZI SHYAKA Patrick</b></td><td>26RP20491</td><td>ETL Specialist & Data Quality Manager</td></tr><tr><td>3</td><td><b>NIKUZWE Marie Mercie</b></td><td>26RP00265</td><td>Analytics, Reporting & Security Lead</td></tr></table>


<br clear="all" style="page-break-before: always">


# Security implementation
## 1. Overview
| Control | MySQL 8 production design | SQLite prototype (delivered, tested) |
|---|---|---|
| Authentication | Named accounts with passwords, `REQUIRE SSL`, university identity provider | Username + password per user; salted PBKDF2 hash in `sec_user_credential`; lockout after 5 failures |
| Authorisation (RBAC) | Roles + GRANTs (`07_security_rbac.sql`) | Engine-level **authorizer callback** (`security_layer.py`) |
| Row-level security | DEFINER views filtered by `CURRENT_USER()` | Session views pinned to the user's department |
| Data masking / pseudonymisation | Same tables: hash + masked ID, identity table admin-only | Same |
| Encryption in transit | TLS 1.2+ on every connection | Not applicable (local file) |
| Encryption at rest | InnoDB tablespace encryption (`DEFAULT ENCRYPTION='Y'`, keyring) | Backups AES-encrypted (Fernet: AES-128-CBC + HMAC-SHA256) |
| Audit | `sec_audit_log` + MySQL audit_log plugin | `sec_audit_log` written by the access layer, ETL and backup |
| Integrity | FK/CHECK constraints, post-load validation, checksums on backups | Same |

## 2. Student privacy: pseudonymisation and masking
The StudentID is personal data. It is handled in three layers:
1. **Surrogate key**: facts reference `student_key` (an integer), never the StudentID.
2. **Pseudonym**: `dim_student.student_hash` = first 16 hex characters of SHA-256(secret salt + StudentID). It is
   stable (the same student always gets the same hash), so analysts can count distinct students without knowing who
   they are. The salt is an environment variable (`LIBDW_HASH_SALT`) kept outside the database, so the hash cannot
   be reversed by guessing IDs.
3. **Masked display ID**: `STU-****-118` keeps only the last 3 digits, for support conversations.

The mapping `student_key -> StudentID` is stored only in `sec_student_identity`. Only the admin role can read it,
and only through `reveal_student()`, which writes a `REVEAL` audit record.
| student_key | student_hash | student_id_masked | student_level |
|---|---|---|---|
| 1 | c3ed05f812567d50 | STU-****-001 | Graduate |
| 2 | d0733f9ca3b880fd | STU-****-002 | Undergraduate |
| 3 | 1e6bd347ac445d6b | STU-****-003 | Undergraduate |
| 4 | e9c603504508c7d0 | STU-****-004 | Graduate |

*Walk-ins* use the reserved key 0 ("WALK-IN"), so no fake IDs are invented.

## 3. Access control: how it is enforced
**MySQL**: native roles and GRANTs (`03_Database_Files/07_security_rbac.sql`).
* `dw_analyst_role` gets SELECT on the dimensional tables and views only.
* `dw_dept_head_role` gets SELECT only on the `my_*` DEFINER views.
* Staging, ETL control and identity tables are granted to nobody except admin.

**Prototype**: SQLite has no users, so `security_layer.py` installs SQLite's **authorizer callback**. SQLite calls
it for every table and column the engine reads, and for every write. The decision is therefore made inside the
database engine, after parsing. Sub-queries, aliases or views cannot bypass it (test 4 below tries).
* Non-admin roles: every INSERT/UPDATE/DELETE/DDL/PRAGMA/ATTACH is denied.
* Reads of `sec_*`, `stg_*`, `etl_*` are denied for non-admins, whether direct or hidden in a sub-query.
* Department heads may name only `my_*` views and `dim_date`.

## 4. Authentication (sign-in)
Every session starts with a username **and** a password: `SecureSession(username, password)`.
1. The account must exist in `sec_app_user` and be active.
2. The password is hashed with the stored salt (PBKDF2-HMAC-SHA256, 310,000 iterations) and compared in constant
   time (`hmac.compare_digest`) with the stored hash. The password itself is never stored or logged.
3. A wrong password adds 1 to `failed_attempts`; at 5 the account is locked for 15 minutes (`locked_until`).
   Even the right password is refused while locked. An admin can unlock it.
4. Unknown user, wrong password and missing credential all give the same message, "invalid username or
   password", and an unknown user costs the same hashing time, so an attacker cannot discover valid usernames.
5. Only after a successful login is the authorizer installed with that user's role and department.

`manage_users.py init` gives every account a strong random password and stores the hashes; the passwords go to
`user_credentials.json` (git-ignored, not in the zip) so the team can hand them out. `library_portal.py` is the
interactive sign-in console. The Metabase accounts are created with the same usernames and passwords.

## 5. Encryption
* **In transit**: all MySQL accounts are created `REQUIRE SSL`; dashboards and analysts connect over TLS.
* **At rest (database)**: `ALTER DATABASE library_dw DEFAULT ENCRYPTION='Y'`. Every InnoDB table is encrypted with
  a master key held in the keyring component (not in the data directory).
* **At rest (backups)**: every backup is gzip-compressed and **AES-encrypted** (Fernet) before it is written. The key
  comes from `LIBDW_BACKUP_KEY` / a key vault, never stored next to the backups. A SHA-256 checksum of the file and
  of the content detects tampering (restore test 3).

## 6. Audit logging
`sec_audit_log` records: time, user, role, action (LOGIN, QUERY, DENIED, REVEAL, PASSWORD, UNLOCK, ETL, BACKUP,
RESTORE), object,
statement, rows returned, and outcome. It is written through a separate connection, so a denied query is still
logged. Analysts and department heads cannot read the log; admins review it weekly. Latest entries:
| audit_id | event_time | username | role_name | action | outcome | rows_returned |
|---|---|---|---|---|---|---|
| 51 | 2026-12-18 21:51:16 | backup_service | admin | RESTORE | ALLOWED |  |
| 50 | 2026-12-18 21:51:13 | backup_service | admin | BACKUP | ALLOWED |  |
| 49 | 2026-12-18 21:51:07 | backup_service | admin | BACKUP | ALLOWED |  |
| 48 | 2026-12-18 21:51:03 | lib_analyst | analyst | DENIED | DENIED | 0.0 |
| 47 | 2026-12-18 21:51:03 | lib_analyst | analyst | LOGIN | ALLOWED |  |
| 46 | 2026-12-18 21:51:02 | head_eng | dept_head | LOGIN | ALLOWED |  |
| 45 | 2026-12-18 21:51:01 | dw_admin | admin | UNLOCK | ALLOWED | 1.0 |
| 44 | 2026-12-18 21:51:01 | dw_admin | admin | LOGIN | ALLOWED |  |
| 43 | 2026-12-18 21:50:59 | head_eng | dept_head | LOGIN | DENIED |  |
| 42 | 2026-12-18 21:50:59 | head_eng | dept_head | LOGIN | DENIED |  |

## 7. Test evidence (security_demo.py)

```
SECURITY TEST RESULTS - Library DW (SQLite prototype, engine-level authorizer)
==========================================================================================
[PASS] lib_analyst  Analyst reads the usage cube (aggregate)
        SQL: SELECT department_name, SUM(activity_count) FROM v_usage_cube GROUP BY department_name
        expected ALLOWED, got ALLOWED: 7 rows; first: [('Arts & Humanities', 14622), ('Business', 27756)]

[PASS] lib_analyst  Analyst sees students only in masked form
        SQL: SELECT student_id_masked, student_level FROM dim_student WHERE student_key BETWEEN 1 AND 3
        expected ALLOWED, got ALLOWED: 3 rows; first: [('STU-****-001', 'Graduate'), ('STU-****-002', 'Undergraduate')]

[PASS] lib_analyst  Analyst tries to read real StudentIDs
        SQL: SELECT * FROM sec_student_identity LIMIT 5
        expected DENIED, got DENIED: lib_analyst (analyst): read of sec_student_identity

[PASS] lib_analyst  Analyst tries a sub-query trick to reach StudentIDs
        SQL: SELECT (SELECT student_id FROM sec_student_identity LIMIT 1) AS x FROM dim_date LIMIT 1
        expected DENIED, got DENIED: lib_analyst (analyst): read of sec_student_identity

[PASS] lib_analyst  Analyst tries to delete fact rows (read-only role)
        SQL: DELETE FROM fact_book_loan WHERE loan_key = 1
        expected DENIED, got DENIED: lib_analyst (analyst): DELETE on fact_book_loan (read-only role)

[PASS] lib_analyst  Analyst tries to read the audit log
        SQL: SELECT * FROM sec_audit_log
        expected DENIED, got DENIED: lib_analyst (analyst): read of sec_audit_log

[PASS] director     Library Director (analyst role) reads executive KPIs
        SQL: SELECT year_num, service_type, SUM(activity_count) FROM v_usage_cube GROUP BY year_num, service_type
        expected ALLOWED, got ALLOWED: 9 rows; first: [(2024, 'Digital Download', 33252), (2024, 'Physical Loan', 3649)]

[PASS] head_cs      CS head reads own department usage (row-level filtered view)
        SQL: SELECT department_name, service_type, SUM(activity_count) FROM my_usage_cube GROUP BY department_name, service_type
        expected ALLOWED, got ALLOWED: 3 rows; first: [('Computer Science', 'Digital Download', 31339), ('Computer Science', 'Physical Loan', 2011)]

[PASS] head_cs      CS head tries to read the whole fact table
        SQL: SELECT COUNT(*) FROM fact_book_loan
        expected DENIED, got DENIED: head_cs (dept_head) may not query fact_book_loan

[PASS] head_cs      CS head tries the unfiltered cube view
        SQL: SELECT department_name, COUNT(*) FROM v_usage_cube GROUP BY department_name
        expected DENIED, got DENIED: head_cs (dept_head) may not query v_usage_cube

[PASS] head_eng     Engineering head reads own loans (masked student ids)
        SQL: SELECT department_name, COUNT(*), MIN(student_id_masked) FROM my_loan_detail GROUP BY department_name
        expected ALLOWED, got ALLOWED: 1 rows; first: [('Engineering', 2391, 'STU-****-002')]

[PASS] dw_admin     Admin reads identity table
        SQL: SELECT COUNT(*) FROM sec_student_identity
        expected ALLOWED, got ALLOWED: 1 rows; first: [(845,)]

[PASS] dw_admin     Admin reads the audit log
        SQL: SELECT action, outcome, COUNT(*) FROM sec_audit_log GROUP BY action, outcome
        expected ALLOWED, got ALLOWED: 5 rows; first: [('DENIED', 'DENIED', 6), ('ETL', 'ALLOWED', 2)]

[PASS] dw_admin     reveal_student(1) - unmask a pseudonymised student
        expected ALLOWED, got ALLOWED: student_key 1 -> STU-****001 (shown masked here)

[PASS] lib_analyst  reveal_student(1) - unmask a pseudonymised student
        expected DENIED, got DENIED: only admin may reveal student identities

[PASS] intruder     unknown user cannot open a session (LOGIN DENIED audited)
        denied: invalid username or password

[PASS] lib_analyst  correct username + wrong password is refused
```

## 8. Security policy summary
1. Least privilege: every person gets the lowest role that covers their work.
2. No personal identifier leaves the warehouse in clear text. Reports are aggregated or use masked IDs.
3. All connections are encrypted. The database and its backups are encrypted at rest, with keys stored separately.
4. Every access to data is logged. Logs are kept 12 months and reviewed weekly.
5. Accounts are reviewed every semester; leavers are disabled on their last day.
6. Security incidents (suspected leak, lost backup, repeated denials) are reported to the university IT security
   office within 24 hours.
7. Salary and HR data are out of scope and are not stored.
