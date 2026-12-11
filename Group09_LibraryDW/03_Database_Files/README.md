# 03 – Database files: setup instructions

University Library Analytics data warehouse. Galaxy schema (3 fact tables, 9 conformed dimensions).

| File | What it does |
|---|---|
| `01_create_database.sql` | MySQL only: creates database `library_dw` (utf8mb4, encryption at rest), ETL service account |
| `02_create_staging_tables.sql` | Raw landing tables `stg_*` (all text) + ETL control tables `etl_batch_log`, `etl_error_log`, `etl_dq_metrics`, `etl_watermark` |
| `03_create_dimension_tables.sql` | `dim_date`, `dim_department`, `dim_student`, `dim_user_type`, `dim_book`, `dim_resource`, `dim_room`, `dim_time_slot`, `dim_booking_purpose`, and the restricted `sec_student_identity` |
| `04_create_fact_tables.sql` | `fact_book_loan`, `fact_digital_usage`, `fact_room_booking` |
| `05_create_indexes.sql` | 21 indexes: every fact foreign key, plus composite (date, department) indexes |
| `06_create_olap_views.sql` | OLAP layer: `v_library_usage` (integrated usage fact), `v_usage_cube`, and detail views |
| `07_security_rbac.sql` | RBAC: security catalogue + audit table (portable); MySQL roles, GRANTs and per-department DEFINER views (MySQL only) |
| `sample_data.sql` | 25 raw staging rows per source + all cleansed dimension and fact rows (3 MB) |
| `export_sample_data.py` | Regenerates `sample_data.sql` from the loaded warehouse |
| `library_dw.db` | The loaded warehouse as an SQLite file (built by the ETL) |

The SQL is written once and runs on **both** MySQL 8 and SQLite 3. Statements that only exist in MySQL
(`USE`, `CREATE ROLE`, `GRANT`, …) end with the comment `-- mysql-only`; the SQLite runner skips them.

## Option A – SQLite prototype (what the demo uses; nothing to install)

Requirements: Python 3.10+ with `pandas numpy openpyxl xlsxwriter matplotlib cryptography`.

```powershell
cd 04_ETL_Files
python etl_script.py --mode full --cutoff 2026-10-31   # first load, "as of" 31 Oct 2026
python etl_script.py --mode incremental               # loads November 2026 + returned books
```

The ETL creates `03_Database_Files/library_dw.db`, runs files 02–07 in order, loads all data and validates it.
To inspect the database, open the file in [DB Browser for SQLite](https://sqlitebrowser.org/) or run
`python -c "import sqlite3; ..."`.

## Option B – MySQL 8

```powershell
mysql -u root -p < 01_create_database.sql
mysql -u root -p library_dw < 02_create_staging_tables.sql
mysql -u root -p library_dw < 03_create_dimension_tables.sql
mysql -u root -p library_dw < 04_create_fact_tables.sql
mysql -u root -p library_dw < 05_create_indexes.sql
mysql -u root -p library_dw < 06_create_olap_views.sql
mysql -u root -p library_dw < sample_data.sql
mysql -u root -p library_dw < 07_security_rbac.sql
```

Notes
* `07` must run **after** the data, because `sec_app_user` references `dim_department`.
* `01` turns on `DEFAULT ENCRYPTION='Y'`. This needs a keyring component configured in the server. On a classroom
  server without one, comment that line out.
* Change every `CHANGE_ME_*` password before use.
* Test the result: `SELECT service_type, SUM(activity_count) FROM v_usage_cube GROUP BY service_type;` must return
  Physical Loan 9,365 · Digital Download 136,014 · Room Booking 10,494 (155,873 in total for the shipped dataset).

## Schema at a glance

```
                dim_date (role-playing: checkout / return / usage / booking date)
                    |
 dim_book ── fact_book_loan ── dim_student ── fact_room_booking ── dim_room
                    |              |                 |   \── dim_time_slot
             dim_department ───────┴─────────────────┤   \── dim_booking_purpose
                    |                                |
          fact_digital_usage ── dim_resource         (dim_department, dim_date and
                    |                                 dim_student are shared = conformed)
              dim_user_type
```
