# Group 9 - University Library Analytics Data Warehouse

FA1 group project, Data Mining and Data Warehousing (Rwanda Polytechnic - Huye College), December 2026.

A complete data warehouse that integrates the **Book Lending System** (MySQL), the **Digital Resources** workbook (Excel)
and the **Study Room Booking** export (CSV). It cleans them with 18 documented rules, stores them in a galaxy schema, and
answers the Library Committee's questions through SQL/OLAP and three interactive dashboards.

## Run it
```powershell
pip install pandas numpy openpyxl xlsxwriter matplotlib pillow cryptography
python run_pipeline.py
```
This rebuilds and verifies everything in about a minute: ETL full + incremental load, 25 queries, security tests,
backup/restore test, dashboards and `sample_data.sql`. For MySQL 8, see `03_Database_Files/README.md`.

## Sign in
Every user has their own username and password; what they can do depends on their role (admin, analyst,
head of department).
```powershell
cd 07_Security_Documentation\scripts
python manage_users.py show      # team only: the usernames and initial passwords
python library_portal.py         # sign in; the menu shows only your role's features
```
Passwords are stored only as salted PBKDF2 hashes; 5 wrong passwords lock an account for 15 minutes. The plain
passwords are kept in `user_credentials.json`, which (like `backup.key`) is not in Git or the zip: on a new
computer `python manage_users.py init` creates new ones. The same logins open the Metabase web dashboards
(`06_Dashboards/metabase/METABASE_README.md`).

## Contents (submission checklist)
| # | Deliverable | File(s) |
|---|---|---|
| 01 | Design document (architecture, ERD, ETL flowchart, justifications, data dictionary) | `01_Design_Document.pdf` |
| 02 | Final presentation (22 slides, speaker notes) | `02_Final_Presentation.pptx` |
| 03 | Database files | `01_create_database.sql` ... `07_security_rbac.sql`, `sample_data.sql`, `README.md`, `diagrams/`, `library_dw.db` |
| 04 | ETL files | `etl_script.py`, `data_quality_report.pdf`, `transformation_rules.xlsx`, `error_log_sample.txt`, `etl_flowchart.png`, `logs/` |
| 05 | Analytics package | `business_queries.sql` (25 queries), `query_results.xlsx`, `olap_operations_demo.pdf`, `run_analytics.py`, `charts/` |
| 06 | Dashboards | `executive_dashboard.xlsx/.jpg`, `department_dashboard.xlsx/.jpg`, `operational_dashboard.xlsx/.jpg`, `dashboard_guide.pdf`; `metabase/` - the same dashboards as Metabase web dashboards (setup scripts + screenshots) |
| 07 | Security documentation | `RBAC_policy.pdf`, `security_implementation.pdf`, `backup_recovery_plan.pdf`, `scripts/` (security layer, `library_portal.py` sign-in console, `manage_users.py`, tests, backup tool) |
| 08 | User guide (non-technical) | `08_User_Guide.pdf` |
| 09 | Source data | `book_transactions.csv`, `digital_usage.xlsx`, `room_bookings.csv`, `reference/` |
| 10 | Team contribution report | `10_Team_Contribution_Report.pdf` |

## Key results
* Galaxy schema: 3 fact tables (9,365 loans, 23,286 digital usage rows, 10,494 room bookings) and 9 conformed dimensions.
* 43,925 source rows -> 43,145 clean rows; every duplicate removed; 37 invalid rows rejected and logged.
* Digital downloads +31% and physical loans -14% (Jan-Nov 2026 vs 2025). Rooms peak Tue-Thu 14:00-16:00.
* 21/21 security tests and 3/3 restore tests pass.

> The source data is synthetic, generated to match the brief (seeded, reproducible).
