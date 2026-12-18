<p><img src="rp_huye_logo.png" width="640" height="87"></p>

<div class="cover-title">RBAC Policy</div>

<div class="cover-sub">Role-Based Access Control for the University Library Analytics Data Warehouse</div>

<div class="cover-meta"><b>Project:</b> University Library Analytics Data Warehouse<br/><b>Course:</b> Data Mining and Data Warehousing - FA1 Group Work<br/><b>Institution:</b> Rwanda Polytechnic - Huye College<br/><b>Group:</b> Group 9<br/><b>Date:</b> December 2026</div>

<table><tr><th>#</th><th>Name</th><th>Reg. number</th><th>Role</th></tr><tr><td>1</td><td><b>HAKIZIMANA Daniel</b></td><td>26RP00437</td><td>Data Architect & Database Designer</td></tr><tr><td>2</td><td><b>MUHIZI SHYAKA Patrick</b></td><td>26RP20491</td><td>ETL Specialist & Data Quality Manager</td></tr><tr><td>3</td><td><b>NIKUZWE Marie Mercie</b></td><td>26RP00265</td><td>Analytics, Reporting & Security Lead</td></tr></table>


<br clear="all" style="page-break-before: always">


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
| Object | admin | analyst | dept_head |
|---|---|---|---|
| dim_* (dimensions) | Read/Write | Read | via my_* views only (dim_date direct) |
| fact_* (facts) | Read/Write | Read | via my_* views only (own department rows) |
| v_* (OLAP / detail views) | Read/Write | Read | No (my_* versions instead) |
| my_* (department views) | Read | - | Read (own department) |
| sec_student_identity (real StudentIDs) | Read (every reveal audited) | No | No |
| sec_audit_log | Read | No | No |
| sec_app_user, sec_role_permission | Read/Write | No | No |
| stg_* (staging), etl_* (ETL control) | Read/Write | No | No |
| Create / alter / drop objects | Yes | No | No |
| Grant privileges | Yes (WITH GRANT OPTION) | No | No |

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
| username | full_name | role_name | scope |
|---|---|---|---|
| dw_admin | Data Warehouse Administrator | admin | (all) |
| lib_analyst | Library Data Analyst | analyst | (all) |
| director | Library Director | analyst | (all) |
| head_cs | Head of Computer Science | dept_head | Computer Science |
| head_eng | Head of Engineering | dept_head | Engineering |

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
The policy is tested automatically by `security_demo.py` (21 scenarios):

```
[PASS] lib_analyst  Analyst reads the usage cube (aggregate)
[PASS] lib_analyst  Analyst sees students only in masked form
[PASS] lib_analyst  Analyst tries to read real StudentIDs
[PASS] lib_analyst  Analyst tries a sub-query trick to reach StudentIDs
[PASS] lib_analyst  Analyst tries to delete fact rows (read-only role)
[PASS] lib_analyst  Analyst tries to read the audit log
[PASS] director     Library Director (analyst role) reads executive KPIs
[PASS] head_cs      CS head reads own department usage (row-level filtered view)
[PASS] head_cs      CS head tries to read the whole fact table
[PASS] head_cs      CS head tries the unfiltered cube view
[PASS] head_eng     Engineering head reads own loans (masked student ids)
[PASS] dw_admin     Admin reads identity table
[PASS] dw_admin     Admin reads the audit log
[PASS] dw_admin     reveal_student(1) - unmask a pseudonymised student
[PASS] lib_analyst  reveal_student(1) - unmask a pseudonymised student
[PASS] intruder     unknown user cannot open a session (LOGIN DENIED audited)
[PASS] lib_analyst  correct username + wrong password is refused
[PASS] head_cs      another user's password does not work (credentials are per user)
[PASS] head_eng     after 5 wrong passwords the account is locked (right password refused)
[PASS] head_eng     admin unlocks the account -> the user can sign in again
[PASS] lib_analyst  analyst cannot reset another user's password
RESULT: 21/21 scenarios behaved as the policy requires
```

