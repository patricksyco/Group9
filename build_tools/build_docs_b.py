"""Builds: 06 dashboard_guide.pdf, 07 RBAC_policy.pdf / security_implementation.pdf / backup_recovery_plan.pdf,
08_User_Guide.pdf, 10_Team_Contribution_Report.pdf."""
from __future__ import annotations

import json

import pandas as pd

import doc_common as dc
from doc_common import PAGEBREAK, img, md_table
from pdfkit_lite import render

PKG = dc.PKG
dc.collect_images()
C = dc.conn()
QS, RES = dc.results()
SEC = (PKG / "07_Security_Documentation" / "scripts" / "security_test_results.txt").read_text(encoding="utf-8")
RST = (PKG / "07_Security_Documentation" / "scripts" / "restore_test_results.txt").read_text(encoding="utf-8")
MAN = json.loads((PKG / "07_Security_Documentation" / "scripts" / "backups" / "manifest.json").read_text())
full = [m for m in MAN if m["type"] == "full"][0]
LAST_MONTH = C.execute("SELECT MAX(month_label) FROM v_usage_cube").fetchone()[0]


def pre(text, n=None):
    lines = text.splitlines()
    if n:
        lines = lines[:n]
    return "\n```\n" + "\n".join(lines) + "\n```\n"


# ============================================================================== dashboard guide
def dashboard_guide():
    md = dc.cover("Dashboard Guide", "How to open, read and refresh the three library dashboards") + f"""
# Dashboard guide
## 1. The three dashboards
| Dashboard | File | For | Questions it answers |
|---|---|---|---|
| Executive | `executive_dashboard.xlsx` | Library Director, Committee | How is the library used this year vs last? Is digital replacing print? Which departments use it most? |
| Department | `department_dashboard.xlsx` | Heads of department | How does my department use loans, e-resources and rooms, month by month? How do we rank? Which resource types do we use? |
| Operational | `operational_dashboard.xlsx` | Library staff | What happened this month, day by day? When are rooms busiest? Which rooms are under-used? Which books are overdue? Did last night's data load work? |

A picture (`.jpg`) of each dashboard is supplied for quick viewing and for the presentation.

## 2. Opening a dashboard
1. Open the `.xlsx` file in Microsoft Excel 2019 / 365 (LibreOffice Calc and Google Sheets also work).
2. If Excel shows **"Enable editing"**, click it. The workbooks contain **no macros**, only formulas and charts.
3. Stay on the **Dashboard** sheet. The other sheets (Data, DeptMonth, Daily, ...) hold the numbers behind the charts.
   Do not type in them.

## 3. Using the selectors (yellow cells)
The **yellow cells** are drop-down selectors. Click the cell, click the small arrow, and choose a value. All numbers
and charts update immediately.

| Dashboard | Selector(s) | Effect |
|---|---|---|
| Executive | **Year** (cell C4) | KPI tiles show January up to the last loaded month of that year and compare with the same months of the previous year; the department doughnut shows that year |
| Department | **Department** (C4), **Year** (G4) | KPI tiles, the three monthly charts and the highlighted ranking row follow the department; the pivot and ranking follow the year |
| Operational | **Month** (C4) | KPI tiles, the daily chart, the peak-time heat map and the room table show that month |

{img("executive_dashboard.jpg", "Executive dashboard (year 2026 selected)")}

{PAGEBREAK}
## 4. Reading each dashboard
### Executive dashboard
* **KPI tiles**: physical loans, digital downloads, room bookings, room hours, and estimated reading hours. The small
  line shows the change vs the same months of the previous year (+ = growth).
* **Monthly line charts**: one per service. They are drawn separately because downloads are about 20 times more
  numerous than loans; on one axis the loans line would look flat.
* **Department share doughnut**: share of all activity by department in the selected year.
* **Downloads per physical loan**: a single number per year showing the shift from print to digital.
* **Key insights** box: the main findings in plain words.

### Department dashboard
{img("department_dashboard.jpg", "Department dashboard (Engineering, 2026)")}
* **KPI tiles**: the department's loans, downloads and bookings, with its share of the library total, plus its
  average loan length (loan policy: 28 days).
* **Monthly columns**: seasonality of the department (exam peaks in April-May and November, quiet June-August).
* **Pivot (heat map)**: every department x resource type. Darker = higher within that column, so you can see
  which department leads each resource.
* **Ranking**: the selected department is highlighted in yellow.

{PAGEBREAK}
### Operational dashboard
{img("operational_dashboard.jpg", f"Operational dashboard ({LAST_MONTH} selected)")}
* **Daily chart**: room bookings (green) and loans (blue) per day of the selected month. Gaps are weekends or
  closures.
* **Peak-times heat map**: bookings by weekday and part of day; darkest cells are when to add staff.
* **Room usage**: bookings, hours and utilisation (booked hours / 12 opening hours per day), with data bars.
* **Books not returned**: open loans and those overdue for more than 28 days, by department.
* **Data-load health**: every ETL batch with SUCCESS/FAILED status, rows loaded and rows rejected. If the last batch
  is FAILED, the numbers are from the previous successful load. Tell the data team.

## 5. Refreshing the dashboards (data team)
The dashboards are rebuilt from the warehouse after each ETL run:
```
cd 04_ETL_Files
python etl_script.py --mode incremental
cd ..\\05_Analytics_Package
python run_analytics.py
cd ..\\06_Dashboards
python build_dashboards.py
```
This takes about 20 seconds in total and replaces the four files of this folder.

## 6. Web dashboards in Metabase
The same three dashboards, plus an OLAP and analytics dashboard, are also available as **web dashboards** in
**Metabase** (open-source, web-based). They read the same warehouse, so the numbers are identical to the Excel files.

| Metabase dashboard | Filters at the top | Same content as |
|---|---|---|
| 1. Executive dashboard - Library Director | Year | executive_dashboard.xlsx |
| 2. Department dashboard - heads of department | Department, Year | department_dashboard.xlsx |
| 3. Operational dashboard - library staff | Month | operational_dashboard.xlsx |
| 4. OLAP and analytics - business questions | - | query_results.xlsx (Q02-Q22) |

**Signing in.** Every Metabase dashboard needs a login: there are no public links. Each person signs in with
their own e-mail-style login (`<username>@group9.local`) and the same password as the library portal. What
appears after the login depends on the role:

| Login | Role | Sees after signing in |
|---|---|---|
| `dw_admin@group9.local` | admin | everything, plus Metabase administration |
| `director@group9.local`, `lib_analyst@group9.local` | analyst | dashboards 1-4; may write their own SQL questions |
| `head_cs@group9.local` | head of department | only **My department - Computer Science** |
| `head_eng@group9.local` | head of department | only **My department - Engineering** |

A head of department's dashboard has the department fixed inside its SQL (not a filter), the group has no
access to any other collection and may not write its own queries, so it cannot reach another department's data.
A wrong password is refused, and a head who opens another dashboard's address gets "Sorry, you don't have
permission to see that."

**How to use:**
1. Start Metabase (`06_Dashboards/metabase/start_metabase.ps1`), open http://localhost:3000 in any browser and
   sign in with your own login.
2. Open the collection you are given (**Group 9 - Library DW** for analysts) and choose a dashboard.
3. Change a filter (for example Department = Business). Every card updates at once.
4. Hover over a bar or line point to see its exact value. Click a card title to open the question and its SQL.
5. Use the download icon at the top right to save the dashboard as a PDF.

After each ETL run, `python setup_metabase.py --refresh` re-reads the warehouse. Full setup steps are in
`06_Dashboards/metabase/METABASE_README.md`.

{img("metabase_executive.png", "Metabase - Executive dashboard (Year = 2026)")}

{img("metabase_department.png", "Metabase - Department dashboard (Engineering, 2026)", 470)}

{img("metabase_operational.png", "Metabase - Operational dashboard (2026-11)", 470)}

{img("metabase_olap.png", "Metabase - OLAP and analytics dashboard", 400)}

{img("metabase_dept_computer.png", "Metabase - what head_cs sees after signing in: Computer Science only", 470)}

## 7. Good practice
* Compare like with like: the Executive tiles already compare the same months of each year. Avoid comparing a
  part-year with a full year.
* Downloads, loans and bookings are different units. Compare **trends** (growth %), not raw numbers, across services.
* "Unknown" department = walk-in room bookings (no StudentID). It is excluded from department rankings.
* Report anything that looks wrong (a sudden zero, a missing month) to the data team with the dashboard name,
  selector values and chart.
"""
    (dc.MD_OUT / "dashboard_guide.md").write_text(md, encoding="utf-8")
    print("dashboard_guide.pdf", render(md, PKG / "06_Dashboards" / "dashboard_guide.pdf", "Dashboard Guide", dc.FIG))


# ============================================================================== RBAC policy
def rbac_policy():
    perms = pd.DataFrame([
        ("dim_* (dimensions)", "Read/Write", "Read", "via my_* views only (dim_date direct)"),
        ("fact_* (facts)", "Read/Write", "Read", "via my_* views only (own department rows)"),
        ("v_* (OLAP / detail views)", "Read/Write", "Read", "No (my_* versions instead)"),
        ("my_* (department views)", "Read", "-", "Read (own department)"),
        ("sec_student_identity (real StudentIDs)", "Read (every reveal audited)", "No", "No"),
        ("sec_audit_log", "Read", "No", "No"),
        ("sec_app_user, sec_role_permission", "Read/Write", "No", "No"),
        ("stg_* (staging), etl_* (ETL control)", "Read/Write", "No", "No"),
        ("Create / alter / drop objects", "Yes", "No", "No"),
        ("Grant privileges", "Yes (WITH GRANT OPTION)", "No", "No"),
    ], columns=["Object", "admin", "analyst", "dept_head"])
    users = pd.read_sql("SELECT u.username, u.full_name, u.role_name, COALESCE(d.department_name,'(all)') AS scope "
                        "FROM sec_app_user u LEFT JOIN dim_department d ON d.department_key=u.department_key", C)
    passed = [l for l in SEC.splitlines() if l.startswith("[")]
    md = dc.cover("RBAC Policy", "Role-Based Access Control for the University Library Analytics Data Warehouse") + f"""
# Role-Based Access Control (RBAC) policy
## 1. Purpose and scope
This policy defines **who may see and change which data** in the library data warehouse (`library_dw`). It covers
every table, view, backup and log of the warehouse. It implements the principles of **least privilege**, **need to
know** and **separation of duties**.

## 2. Roles
| Role | Who | Purpose | MySQL role |
|---|---|---|---|
| **admin** | Data-warehouse administrator (data team lead) | Operate, change and recover the warehouse; manage accounts | `dw_admin_role` |
| **analyst** | Library data analyst, Library Director, Committee members | Read-only analysis of all departments, pseudonymised data only | `dw_analyst_role` |
| **dept_head** | Head of an academic department | Read-only analysis of **their own department's rows only** | `dw_dept_head_role` |
| (service) | ETL job `etl_service`, backup job | Load data / take backups; no interactive login | `etl_service` account |

## 3. Permission matrix
{md_table(perms)}
## 4. Row-level security for department heads
A department head never reads base tables. They read **views filtered to their department**:
`my_usage_cube`, `my_loan_detail`, `my_room_booking_detail` (and `my_digital_usage_detail` in the prototype).
* **MySQL**: the views are `SQL SECURITY DEFINER` and filter on the logged-in user through `sec_app_user`
  (`WHERE su.username = SUBSTRING_INDEX(CURRENT_USER(),'@',1)`), so the same view returns different rows for
  different heads (see `07_security_rbac.sql`).
* **Prototype (SQLite)**: `security_layer.py` creates the `my_*` views per session, pinned to the user's
  department, and refuses any other object.

## 5. Sensitive data rules
* The **real StudentID** exists only in `sec_student_identity` (admin only). Every other table uses a surrogate key,
  a salted hash and a **masked ID** (`STU-****-118`). See the security implementation document.
* Reports and dashboards are aggregated; no dashboard lists individual students.
* **Salary or HR data are not stored** in the warehouse (data minimisation). Nobody can access them here.

## 6. Accounts
{md_table(users)}
* One named account per person; shared accounts are not allowed.
* New account: request by the person's manager -> approved by the Library Director -> created by admin with the
  lowest role that covers the need.
* Leavers and role changes: deactivated (`is_active = 0`) the same day; MySQL account locked.
* **Every account signs in with its own username and password.** In MySQL these are the server's own account
  passwords (`CREATE USER ... IDENTIFIED BY`, `REQUIRE SSL`); in the prototype they are checked by
  `security_layer.py` against `sec_user_credential`, which holds only a salted PBKDF2-HMAC-SHA256 hash
  (310,000 iterations), never the password.
* Password rules: at least 10 characters with upper case, lower case, a digit and a symbol, not containing the
  username. Users change their own password from the portal menu; the admin can reset one.
* **5 wrong passwords lock the account for 15 minutes.** The message never says whether the username or the
  password was wrong. Every success, failure, lock, unlock and reset is written to the audit log.
* Initial passwords are created by `manage_users.py` and handed to each person privately. They are kept in
  `user_credentials.json`, which is excluded from Git and from the submission, like the backup key.
* The same accounts and passwords sign in to the **Metabase** web dashboards, where each role sees only its own
  dashboards (dashboard guide, section 6).
* Access review: every semester the admin lists all accounts and roles; the Library Director re-approves them.

## 7. Signing in and what each role can do
`library_portal.py` is the sign-in console of the prototype. After a successful login it shows only the
features of the user's role:

| Role | Menu after signing in |
|---|---|
| admin | library KPIs, all departments, business queries Q01-Q25, audit log, reveal a student, manage accounts (reset password, unlock, disable/enable), full SQL console, change own password |
| analyst | library KPIs, all departments, business queries Q01-Q25, read-only SQL console, change own password |
| dept_head | own department: summary, month by month, book loans, room bookings, e-resources; SQL console on `my_*` views only; change own password |

The menu is only a convenience: every request still passes through the engine-level authorizer, so typing a
forbidden query in the SQL console is refused and logged.

## 8. Monitoring
Every login, query, denial, identity reveal, ETL run, backup and restore is written to `sec_audit_log`. Denials are
reviewed weekly. Repeated denials for the same user are investigated.

## 9. Verification
The policy is tested automatically by `security_demo.py` ({len(passed)} scenarios):
{pre(chr(10).join(passed) + chr(10) + [l for l in SEC.splitlines() if l.startswith("RESULT")][0])}
"""
    (dc.MD_OUT / "RBAC_policy.md").write_text(md, encoding="utf-8")
    print("RBAC_policy.pdf", render(md, PKG / "07_Security_Documentation" / "RBAC_policy.pdf", "RBAC Policy", dc.FIG))


# ============================================================================== security implementation
def security_impl():
    sample = pd.read_sql("SELECT student_key, student_hash, student_id_masked, student_level FROM dim_student "
                         "WHERE student_key BETWEEN 1 AND 4", C)
    audit = pd.read_sql("SELECT audit_id, event_time, username, role_name, action, outcome, rows_returned "
                        "FROM sec_audit_log ORDER BY audit_id DESC LIMIT 10", C)
    md = dc.cover("Security Implementation", "Access control, privacy, encryption and audit - how they are built and tested") + f"""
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
{md_table(sample)}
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
{md_table(audit)}
## 7. Test evidence (security_demo.py)
{pre(SEC, 64)}
## 8. Security policy summary
1. Least privilege: every person gets the lowest role that covers their work.
2. No personal identifier leaves the warehouse in clear text. Reports are aggregated or use masked IDs.
3. All connections are encrypted. The database and its backups are encrypted at rest, with keys stored separately.
4. Every access to data is logged. Logs are kept 12 months and reviewed weekly.
5. Accounts are reviewed every semester; leavers are disabled on their last day.
6. Security incidents (suspected leak, lost backup, repeated denials) are reported to the university IT security
   office within 24 hours.
7. Salary and HR data are out of scope and are not stored.
"""
    (dc.MD_OUT / "security_implementation.md").write_text(md, encoding="utf-8")
    print("security_implementation.pdf", render(md, PKG / "07_Security_Documentation" / "security_implementation.pdf",
                                                "Security Implementation", dc.FIG))


# ============================================================================== backup plan
def backup_plan():
    md = dc.cover("Backup and Recovery Plan", "Backup strategy, disaster recovery and tested restore procedure") + f"""
# Backup and recovery plan
## 1. Objectives
| Measure | Target | Achieved in test |
|---|---|---|
| **RPO** (max. data loss) | 24 hours | 24 h (daily incremental after the nightly ETL); 0 for source data, which can be re-extracted |
| **RTO** (max. downtime) | 1 hour | Database restore < 1 s (prototype); full rebuild from sources ~7 s |
| Backup integrity | 100% verified | SHA-256 of file and content checked before every restore |

## 2. Backup strategy
| Type | What | When | Retention |
|---|---|---|---|
| **Full** | Complete consistent snapshot of the database (online backup API) | Weekly, Sunday 03:30, and before every schema change | 8 weeks |
| **Incremental** | Fact rows written by ETL batches since the **last backup of any type** + all dimension, security and ETL-control tables (small) | Daily, right after the nightly ETL | 14 days |
| **Differential** | Same content, but everything since the **last full** backup | Optional: mid-week (Wednesday) to shorten the restore chain | 2 weeks |
| Source extracts | The 3 source files of each load | Daily (kept by the ETL in staging + file archive) | 90 days |
| Code & DDL | All scripts | Git repository (GitHub) | forever |

The incremental backup is **logical** and uses `batch_id`, which every fact row carries. This is possible because the
warehouse is only changed by the ETL.

**3-2-1 rule**: 3 copies (live + 2 backups), on 2 different media (server disk + university backup storage), 1 copy
off-site (cloud object storage in another region). All copies are encrypted.

## 3. Backup files
Each backup is: compressed (gzip) -> encrypted (AES, Fernet) -> written with an entry in `manifest.json` (type, time,
batch range, sizes, SHA-256 of the file and of the content). Example (full backup): {full['bytes_raw']:,} bytes of
database -> {full['bytes_stored']:,} bytes stored.

Commands (`07_Security_Documentation/scripts/backup_recovery.py`):
```
python backup_recovery.py full            # weekly
python backup_recovery.py incremental     # daily after ETL
python backup_recovery.py differential    # optional
python backup_recovery.py restore --target D:\\restore\\library_dw.db
python backup_recovery.py test            # automated restore test
```
On MySQL the same plan uses `mysqldump --single-transaction` / MySQL Enterprise Backup (or Percona XtraBackup)
for full backups and binary logs for point-in-time recovery.

## 4. Restore procedure
1. **Declare the incident** and stop the ETL schedule (avoid writing into a broken database).
2. Identify the restore point: the last full backup + the latest differential **or** all incrementals after it
   (`manifest.json`).
3. Run `backup_recovery.py restore --target <new file>`. The tool verifies both checksums, decrypts, restores the
   full backup, applies the incrementals in order, and then runs `PRAGMA integrity_check` and the foreign-key check.
4. Compare row counts with the last `etl_batch_log` entry, then switch the applications to the restored database.
5. Re-run `etl_script.py --mode incremental` to reload anything after the restore point (sources are full
   extracts, so nothing is lost).
6. Record the incident and the times in the audit log / incident register.

## 5. Disaster scenarios
| Scenario | Response | Expected recovery |
|---|---|---|
| Accidental delete / bad ETL load | ETL batch rollback already prevents partial loads; otherwise restore last backup + re-run ETL | < 30 min |
| Database file corrupted | Restore full + incrementals | < 30 min |
| Server lost | New server, install DB, restore from off-site copy, re-run ETL | < 4 h (hardware dependent) |
| Ransomware | Restore from the immutable off-site copy; rotate keys and passwords | < 4 h |
| Backup file damaged | Checksum mismatch detected -> use the previous backup set | + time of one ETL run |
| Source system change (e.g. new room-booking format) | Rows rejected and logged, warehouse unaffected; update mapping and re-run | same day |

## 6. Restore test (performed and automated)
`backup_recovery.py test` runs three tests:
1. Full backup -> restore into an empty location -> compare every table (row counts + SHA-256 of content) with the
   live warehouse.
2. Point-in-time chain: a full backup **as of batch 1** + the incremental backup of batch 2 -> restored and compared
   with the live warehouse.
3. A deliberately corrupted backup file must be rejected before any restore.

The test runs weekly after the full backup. Result of the last run:
{pre(RST)}
## 7. Scalability and growth
* The warehouse grows by about 15,000 fact rows per year. MySQL handles this easily; facts can be partitioned by
  year when they reach tens of millions of rows.
* Backups grow linearly. Incrementals stay small because they only contain new batches.
* A new library branch adds a dimension, not new tables to back up. The plan is unchanged.
"""
    (dc.MD_OUT / "backup_recovery_plan.md").write_text(md, encoding="utf-8")
    print("backup_recovery_plan.pdf", render(md, PKG / "07_Security_Documentation" / "backup_recovery_plan.pdf",
                                             "Backup and Recovery Plan", dc.FIG))


# ============================================================================== user guide
def user_guide():
    md = dc.cover("User Guide", "Library analytics for non-technical staff - what the system does and how to use it") + f"""
# User guide
*For the Library Director, library staff, committee members and heads of department. No technical knowledge needed.*

## 1. What is the library data warehouse?
The library runs three separate computer systems:
* the **lending desk** (books borrowed and returned);
* the **e-resources platform** (e-books, journals and articles downloaded);
* the **study-room booking website**.

Each system used to produce its own reports, in its own words and formats. "CS", "CompSci" and "Computer Science"
were counted as three departments, and dates were written in three different ways.

The **data warehouse** is a single, cleaned copy of all three systems. Every night it:
1. collects the new records from the three systems;
2. corrects spelling and format differences (for example all room names become "R101");
3. removes duplicates and sets aside records that are clearly wrong;
4. stores everything in one place, keeping all history since January 2024.

You do not use the warehouse directly. You use the **dashboards** (Excel files) built from it.

## 2. What can it tell me?
| Question | Where to look |
|---|---|
| How much is the library used this year compared with last year? | Executive dashboard - top tiles |
| Are e-resources replacing printed books? | Executive dashboard - "Downloads per physical loan" |
| Which departments use the library most? | Executive dashboard - doughnut; Department dashboard - ranking |
| How does **my** department use the library? | Department dashboard - choose your department |
| When are study rooms busiest? | Operational dashboard - heat map |
| Which rooms are popular, which are empty? | Operational dashboard - room usage |
| Which books are overdue? | Operational dashboard - "Books not returned" |
| Did last night's update work? | Operational dashboard - "Data-load health" |

{PAGEBREAK}
## 3. Who can see what
| You are | You can see | You cannot see |
|---|---|---|
| Library Director / analyst | All departments, all services, all dates | Students' real ID numbers |
| Head of department | Your own department only | Other departments' detailed rows; real ID numbers |
| Library staff | The dashboards you are given | The database itself |
| Data team administrator | Everything (to run and repair the system) | - (but every look at real IDs is recorded) |

**Student privacy.** Students never appear by name or full ID number. Where an ID is needed, it is shown as
`STU-****-118` (only the last three digits). Every access to the system is recorded.

## 4. Getting started
**Your login.** The data team gives you your own **username and password**, privately. Never share them: each
person has their own account, and what you can see depends on it. Five wrong passwords lock the account for
15 minutes; the data team can unlock it or give you a new password. Change the first password yourself
(portal menu "Change my password": at least 10 characters with a capital, a small letter, a digit and a symbol).

1. Ask the data team for the dashboard files (or open them from the shared library drive). A web version of the same
   dashboards runs in **Metabase**: open http://localhost:3000 on the library PC, sign in with
   `yourusername@group9.local` and your password, and open the dashboard you are given (see the Dashboard Guide,
   section 6). A head of department sees only their own department there.
2. Open the file in Excel. If a yellow bar says **Enable Editing**, click it. The files contain no macros and are safe.
3. You arrive on the **Dashboard** sheet. Please do not edit the other sheets; they hold the data.

## 5. Step by step: common tasks
### Task A - See this year's headline figures (Executive dashboard)
1. Open `executive_dashboard.xlsx`.
2. The **Year** cell (yellow, top left) shows the latest year. The five tiles show loans, downloads, room bookings,
   room hours and estimated reading hours **from January up to the latest month**.
3. Under each number, **"+30.6% vs prev."** means 30.6% more than in the same months of last year.
4. To look at another year, click the yellow cell, click the arrow, and choose the year.

{img("executive_dashboard.jpg", "The Executive dashboard", 470)}

{PAGEBREAK}
### Task B - Look at my department (Department dashboard)
1. Open `department_dashboard.xlsx`.
2. Click the yellow **Department** cell and choose your department; choose the **Year** next to it.
3. Read the tiles: your loans, downloads and bookings, and the share of the library total they represent.
4. The three column charts show each month. Peaks in April-May and November are the exam periods.
5. In the **ranking** table at the bottom, your department is highlighted in yellow.
6. The **pivot** table shows every department against every type of resource. The darker the cell, the more that
   department uses that resource compared with the others.

{img("department_dashboard.jpg", "The Department dashboard (Engineering, 2026)", 470)}

### Task C - Plan staffing for the study rooms (Operational dashboard)
1. Open `operational_dashboard.xlsx` and choose a month in the yellow **Month** cell.
2. In the **heat map**, the darkest boxes are the busiest day and time. Across all data, the busiest period is
   **Tuesday-Thursday afternoon (14:00-16:00)**; Sunday mornings are the quietest.
3. In **Room usage**, a long bar means the room is booked most of the day. Small individual pods (R104-R106) are
   used much less than the media and group rooms (R202, R201, R103).

### Task D - Follow up overdue books
1. In the Operational dashboard, look at **Books not returned**.
2. "On loan" = not yet returned. "Overdue >28d" = out for more than the 28-day loan period.
3. Use the lending desk system to contact the borrowers. The dashboard deliberately does not list students.

### Task E - Check that the data is up to date
1. In the Operational dashboard, look at **Data-load health**.
2. Each line is one nightly update. **SUCCESS** means the data is current. **FAILED** means the update did not run
   correctly: the dashboards still show the previous day's correct data. Please tell the data team.

{img("operational_dashboard.jpg", "The Operational dashboard", 470)}

{PAGEBREAK}
## 6. How to read the charts
### Trend lines - "is it going up or down?"
{img("c14_digital_vs_physical.png", "Rolling 12-month usage, indexed: 100 = the 12 months to December 2024", 440)}
* Each line adds up the last 12 months, so seasonal ups and downs (exams, holidays) are smoothed out.
* All three start at 100, so you can compare **growth**, not size: digital is at about 178 (+78%), room bookings
  about 114 (+14%), and book loans about 75 (-25%) since the end of 2024.
* A line that bends down suddenly is worth a question to the data team.

### Heat maps - "when is it busy?"
{img("c03_peak_heatmap.png", "Room bookings by weekday and part of the day (all data)", 330)}
* Rows are days, columns are parts of the day; the **darker** the box, the more bookings.
* The number in each box is the exact count, so you do not need to guess from the colour.
* Use it to plan opening hours and staff rotas: add help on Tuesday-Thursday afternoons; Sunday mornings need little.

{PAGEBREAK}
### Bar charts - "which is biggest?"
{img("c15_room_popularity.png", "Room utilisation: share of opening hours that each room is booked", 440)}
* Bars are sorted, so the most-used room is at the top. The label gives the percentage and the number of seats.
* Dark green = the room has a projector. All five most-used rooms have one: equipment matters more than size.
* The 20-seat seminar room R301 is used less than the 8-seat media room, and the single-seat carrel R106 is the
  least used of all.

### Small multiples - "three services side by side"
{img("c01_monthly_trends.png", "Monthly loans, downloads and room bookings - each with its own scale", 440)}
* The three services are drawn as three separate charts, because downloads are about 15 times more numerous than
  loans. On a single chart, the loans line would be flat at the bottom.
* Read each panel for its shape: all three peak in April-May and November (exams) and drop in June-August.

{PAGEBREAK}
## 7. Understanding the numbers
| Term | Meaning |
|---|---|
| Physical loan | One book borrowed at the lending desk |
| Digital download | One e-book, journal or article downloaded (one record may count several downloads) |
| Room booking | One reservation of a study room (duplicates removed) |
| Room hours | Total hours booked |
| Estimated reading hours | Time spent reading e-resources. Older records have no reading time, so the average for that type of resource is used for them |
| Walk-in | A room booking made without a student ID; counted in totals under department "Unknown" |
| Not returned / overdue | A book with no return date; overdue when out for more than 28 days |
| Utilisation | Hours booked / hours the room is open (12 per day) |
| YTD | Year to date: January up to the latest month loaded |
| Undergraduate / Graduate | From the registrar's records (rooms, loans) or the user type of the e-resources platform |

## 8. What the data tells us so far (Jan 2024 - {LAST_MONTH})
* **Digital is replacing print.** Downloads rose by 30-40% each year, while book loans fell by about 14% per
  year. In 2026 there are about 22 downloads for every book borrowed (9 in 2024).
* **Engineering and Computer Science** are the biggest users. Per student, **Health Sciences** is the most active
  department.
* **Graduate students** borrow about 1.6 times as many books and book rooms about 1.5 times as often as
  undergraduates, and half of their downloads are journals.
* **Rooms with projectors and screens** are the most popular. Single-person pods are used least, which is a candidate
  for conversion to group rooms.
* The system found by itself that e-resource use **dropped by over 90% for two weeks in July 2025** (a platform
  outage), and that room R204 was almost unused in October 2025 (renovation).

{PAGEBREAK}
## 9. Frequently asked questions
**Why do the numbers differ from the old monthly report?** The old report counted duplicates and treated different
spellings as different departments. The warehouse removes about 2% duplicate records and merges the spellings, so
its numbers are lower but correct.

**How up to date is the data?** It is updated every night at 02:00 with the previous day's activity.

**Can I see a list of students?** No. The warehouse is for statistics. Individual cases are handled in the lending
or booking systems.

**I chose a year and some tiles say "no previous year".** The data starts in January 2024, so 2024 has nothing to
compare with.

**Why are some departments "Unknown"?** These are walk-in room bookings without a student ID.

**Can I change the charts?** Yes, in your own copy (File > Save As). The original files are replaced at the next refresh.

**Can it answer a question that is not on a dashboard?** Usually yes: ask the data team. More than 25 ready-made
analyses exist (for example correlations and forecasts).

## 10. Troubleshooting
| Problem | What to do |
|---|---|
| Numbers show `#NAME?` | Use Excel 2019 / Microsoft 365 (older Excel lacks some functions) |
| The drop-down arrow does not appear | Click inside the yellow cell; make sure you clicked **Enable Editing** |
| A chart is empty | Check the selector: a month with no data (e.g. Christmas closure) shows little or nothing |
| "Data-load health" shows FAILED | Data is from the last good update. Inform the data team |
| You need access to another department | Ask the Library Director for approval; the data team changes your role |

## 11. Getting help
| Need | Contact |
|---|---|
| Questions about numbers or a new analysis | Library data team (Group 9): HAKIZIMANA Daniel, MUHIZI SHYAKA Patrick |
| Access, accounts, roles | Data-warehouse administrator (Group 9): NIKUZWE Marie Mercie |
| Suspected privacy or security problem | University IT security office - report within 24 hours |

{PAGEBREAK}
## 12. Quick reference card
| I want to... | Open | Do this |
|---|---|---|
| See this year's totals vs last year | Executive | Read the five tiles at the top (change vs last year underneath) |
| See another year | Executive | Yellow **Year** cell -> choose |
| See my department | Department | Yellow **Department** cell -> choose; yellow **Year** cell -> choose |
| Compare departments | Department | Ranking table and pivot at the bottom |
| See one month day by day | Operational | Yellow **Month** cell -> choose |
| Find the busiest times | Operational | Heat map (darkest boxes) |
| Find under-used rooms | Operational | Room usage table (short bars) |
| Chase overdue books | Operational | "Books not returned" table, then the lending system |
| Check the data is current | Operational | "Data-load health": last line must say SUCCESS |
| Ask a new question | - | Contact the library data team |

**Remember**
* Yellow cells are the only cells you need to touch.
* Numbers are updated every night; history starts in January 2024.
* Students are never shown by name or full ID - this is by design.
* Different services count different things (loans, downloads, bookings): compare their **trends**, not their sizes.
"""
    (dc.MD_OUT / "08_User_Guide.md").write_text(md, encoding="utf-8")
    print("08_User_Guide.pdf", render(md, PKG / "08_User_Guide.pdf", "User Guide", dc.FIG))


# ============================================================================== team report
def team_report():
    m = dc.MEMBERS
    md = dc.cover("Team Contribution Report", "Individual contributions, challenges faced and lessons learned") + f"""
# Team contribution report
## 1. Team and roles
| # | Member | Reg. number | Role (brief section 6) | Main deliverables |
|---|---|---|---|---|
| 1 | {m[0][0]} | {m[0][1]} | {m[0][2]} | Architecture, galaxy schema, ERD, DDL scripts 01-06, indexes, data dictionary, design document |
| 2 | {m[1][0]} | {m[1][1]} | {m[1][2]} | Source profiling, etl_script.py, 18 cleansing rules, staging and ETL control tables, data quality report, error log, transformation rules |
| 3 | {m[2][0]} | {m[2][1]} | {m[2][2]} | 25 business queries, OLAP demo, forecast and anomaly analysis, 3 dashboards, RBAC and security layer, backup and restore, user guide |

## 2. Contribution summary
| Work package | {m[0][0]} | {m[1][0]} | {m[2][0]} |
|---|---|---|---|
| Requirements analysis and planning | 34% | 33% | 33% |
| Architecture and dimensional model | **70%** | 15% | 15% |
| Database DDL, constraints, indexes | **70%** | 20% | 10% |
| Source data analysis and profiling | 20% | **65%** | 15% |
| ETL pipeline and data quality | 15% | **70%** | 15% |
| SQL queries and OLAP | 15% | 15% | **70%** |
| Dashboards and visualisation | 10% | 15% | **75%** |
| Security, RBAC, backup and recovery | 20% | 10% | **70%** |
| Documentation and presentation | 33% | 33% | 34% |

## 3. Individual contributions
### {m[0][0]} ({m[0][1]}) - {m[0][2]}
* Compared Inmon and Kimball and proposed the bottom-up approach with a bus matrix of conformed dimensions.
* Designed the galaxy schema: grain of each fact table, measures, surrogate keys, unknown members, SCD-2 on students,
  role-playing date dimension, pseudonymised student dimension.
* Wrote the portable DDL (MySQL 8 + SQLite) for staging, dimensions, facts, indexes and OLAP views; generated the
  ERD and the data dictionary from the live database.
* Wrote the design document and the schema justification.

### {m[1][0]} ({m[1][1]}) - {m[1][2]}
* Profiled the three sources and recorded every defect (date formats, spellings, duplicates, missing values).
* Built `etl_script.py`: extraction to staging, 18 numbered rules, full and incremental loads, watermarks,
  accumulating-snapshot updates, post-load validation, whole-batch rollback.
* Produced the data quality report (before/after metrics), the transformation rules workbook and the error log.

### {m[2][0]} ({m[2][1]}) - {m[2][2]}
* Wrote the 25 business queries (drill-down, roll-up, slice, dice, pivot, ranking, time series, correlation,
  forecast inputs, anomaly detection) and the analytics runner.
* Built the Executive, Department and Operational dashboards with interactive selectors.
* Implemented RBAC (MySQL GRANTs and the prototype authorizer), masking, audit logging, encrypted backups and the
  automated restore test; wrote the security documents and the user guide.

## 4. Challenges faced and how we solved them
| Challenge | Solution |
|---|---|
| Ambiguous dates: `2024-05-06` could be 5 June or 6 May | Parse by the documented format of each source / Excel sheet, never by guessing; check that the date falls in the sheet's period |
| Three services have different units and grains | Three fact tables (galaxy) plus one integrated view; charts in small multiples instead of one misleading axis |
| Digital platform has no StudentID | Integrate through conformed department and date; correlation at department-month level; documented as a limitation |
| Near-duplicate room bookings written differently | Standardise the time slot first, then match on room + date + student + overlapping slot |
| Weekly usage swings with exams and holidays made naive anomaly detection flag 30 weeks | Compare each week with the same week in other years (seasonal baseline): exactly the real outage is flagged |
| No MySQL server on all laptops | Portable SQL that runs on MySQL 8 and SQLite; MySQL-only statements tagged and skipped by the prototype |
| SQLite has no users or GRANTs | Engine-level authorizer callback implementing the same policy, with automated tests |
| Excel formulas written by Python showed `#NAME?` | Newer functions need the `_xlfn.` prefix (MAXIFS); verified by recalculating in Excel |

## 5. Lessons learned
* **Profile before you design.** Most of the design decisions (date dimension, unknown members, near-duplicate rule)
  came from looking at the actual data.
* **Keep raw data in staging.** Being able to compare raw and clean values made debugging and the quality report easy.
* **Make every rule traceable.** Rule ids shared by the code, the error log and the documentation let a reviewer
  follow any row from source to warehouse.
* **Test what you claim.** Security and backup are proved by scripts (21/21 security scenarios, identical
  restores), not just described.
* **Choose charts for the reader.** Different scales need separate panels; a heat map answers "when" better than a
  table.

## 6. Collaboration
* Weekly meetings (planning, integration, review) plus a shared repository on GitHub (`{dc.GROUP}`).
* Each deliverable had an owner and a reviewer from another role.
* Integration was tested end to end with one command (`run_all.py`) before submission.
"""
    (dc.MD_OUT / "10_Team_Contribution_Report.md").write_text(md, encoding="utf-8")
    print("10_Team_Contribution_Report.pdf", render(md, PKG / "10_Team_Contribution_Report.pdf", "Team Contribution Report", dc.FIG))


if __name__ == "__main__":
    dashboard_guide()
    rbac_policy()
    security_impl()
    backup_plan()
    user_guide()
    team_report()
