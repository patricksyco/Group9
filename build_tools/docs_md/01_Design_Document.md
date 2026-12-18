<p><img src="rp_huye_logo.png" width="640" height="87"></p>

<div class="cover-title">Design Document</div>

<div class="cover-sub">University Library Analytics - Data Warehouse Architecture, Dimensional Model and ETL Design</div>

<div class="cover-meta"><b>Project:</b> University Library Analytics Data Warehouse<br/><b>Course:</b> Data Mining and Data Warehousing - FA1 Group Work<br/><b>Institution:</b> Rwanda Polytechnic - Huye College<br/><b>Group:</b> Group 9<br/><b>Date:</b> December 2026</div>

<table><tr><th>#</th><th>Name</th><th>Reg. number</th><th>Role</th></tr><tr><td>1</td><td><b>HAKIZIMANA Daniel</b></td><td>26RP00437</td><td>Data Architect & Database Designer</td></tr><tr><td>2</td><td><b>MUHIZI SHYAKA Patrick</b></td><td>26RP20491</td><td>ETL Specialist & Data Quality Manager</td></tr><tr><td>3</td><td><b>NIKUZWE Marie Mercie</b></td><td>26RP00265</td><td>Analytics, Reporting & Security Lead</td></tr></table>


<br clear="all" style="page-break-before: always">


# Contents
1. Executive summary
2. Business context and requirements
3. Data warehouse architecture
4. Source systems and data profiling
5. Dimensional model and schema justification
6. ETL / data-quality design
7. Physical design: keys, constraints, indexes
8. OLAP, analytics and dashboards
9. Security, backup and scalability
10. Answers to the stakeholder questions
11. Assumptions and limitations
12. Appendix A: Data dictionary

## 1. Executive summary
The Library Director spends 15+ hours a month merging three legacy systems by hand: the Book Lending System (MySQL),
the Digital Resources platform (Excel) and the Study Room Booking web app (CSV). The reports are late (3+ weeks),
inconsistent, and have no history. We built a **dimensional data warehouse** that integrates the three sources, cleans
them with **18 documented rules**, and answers every business question of the brief through SQL, OLAP views and three
interactive dashboards.

| Item | Result |
|---|---|
| Approach | Kimball, bottom-up: one star per business process, conformed dimensions |
| Schema | **Galaxy** (fact constellation): 3 fact tables, 9 conformed dimensions |
| Data loaded | 9,365 loans, 23,286 digital usage rows, 10,494 room bookings (Jan 2024 - Nov 2026) |
| Data quality | 43,925 source rows -> 43,145 clean rows; 1,059 issues logged, 37 rows rejected, 0 duplicates left |
| ETL | Python/pandas, staging area, full + incremental loads, whole-batch rollback on failure |
| Analytics | 25 SQL queries, drill-down / roll-up / slice / dice / pivot, correlation, forecast, anomaly detection |
| Dashboards | Executive, Department, Operational (Excel, interactive selectors) |
| Security | RBAC (admin, analyst, dept_head), row-level views, pseudonymised StudentID, audit log, encrypted backups |
| Report time | Monthly report: from 3+ weeks of manual work to **under 1 minute** (ETL ~7 s + refresh of dashboards) |

**Headline insights:** digital downloads grew **+31%** while physical loans fell
**-14%** (Jan-Nov 2026 vs 2025). Rooms peak **Tue-Thu 14:00-16:00**. Media/projector rooms
are used 2-4x more than small pods. Graduate students borrow **1.6x**
more books per head than undergraduates. A **two-week e-resource outage in July 2025** was detected automatically.

## 2. Business context and requirements
### 2.1 Stakeholders
* **Library Director** - monthly KPIs and trends, budget decisions (Executive dashboard).
* **Library Committee** - strategic questions: digital vs print, room investment.
* **Heads of department** - usage by their own unit only (Department dashboard, row-level security).
* **Library staff** - daily operations: busy times, overdue books, room use (Operational dashboard).
* **Data team** - runs the ETL, monitors data quality, backup.

### 2.2 Requirements traceability
Every business question in the brief is mapped to a query in `05_Analytics_Package/business_queries.sql`:

| Business question | Answered by | Technique |
|---|---|---|
| 1 Monthly usage trends | Q01 | fact x3 via v_usage_cube, LAG() |
| 2 Department ranking | Q02 | conformed dim_department, RANK() |
| 3 Peak times | Q03, Q04 | dim_date x dim_time_slot |
| 4 Popular resources | Q05, Q06 | dim_book, dim_resource, top-N |
| 5 Loan efficiency | Q07 | AVG/MIN/MAX loan_duration_days |
| 6 Drill-down | Q08-Q11 | Year > Quarter > Month > Day |
| 7 Roll-up | Q12 | Day > Week > Month |
| 8 Slice | Q13 | quarter_label = 2024-Q1 |
| 9 Dice | Q14 | Engineering x March x students |
| 10 Pivot | Q15 | departments x resource types |
| 11 Correlation (bonus) | Q19, Q20 | Pearson r in SQL |
| 12 Forecast (bonus) | Q21 + run_analytics.py | trend x seasonal index |
| 13 Anomalies (bonus) | Q22, Q23 | seasonal baseline comparison |
| UG vs graduate (sec. 2) | Q16 | dim_student.student_level / dim_user_type |
| Digital replacing books? (sec. 2) | Q17 | YTD year-over-year |
| Popular rooms - why? (sec. 2) | Q18 | dim_room attributes |

### 2.3 Non-functional requirements
* Consistent definitions: one department list, one date format, one room code across all reports.
* History: all 35 months are kept, so trends can be compared year over year.
* Privacy: no report shows a real StudentID; access is limited by role.
* Recoverability: the warehouse can be rebuilt from backups or from the sources.
* Refresh: nightly incremental load; full rebuild possible at any time.


<br clear="all" style="page-break-before: always">


## 3. Data warehouse architecture
### 3.1 Top-down (Inmon) or bottom-up (Kimball)?
We chose **Kimball's bottom-up approach**.

| Criterion | Inmon (top-down) | Kimball (bottom-up) | Our situation |
|---|---|---|---|
| First deliverable | Normalised enterprise DW (3NF), marts later | Usable star schema per process at once | 2-week project, results needed quickly |
| Integration | Central 3NF model | **Conformed dimensions** (bus matrix) | Three processes share student, department, date |
| Query performance | Needs marts on top | Star joins, few tables | Committee needs fast, simple queries |
| Complexity | High | Moderate | Small team (3 students) |

The three business processes (borrowing, digital use, room booking) become three stars that are integrated through
shared **conformed dimensions** (`dim_date`, `dim_department`, `dim_student`). The **bus matrix** below shows which
dimension each process uses:

| Business process (fact) | Date | Department | Student | Book | Resource | User type | Room | Time slot | Purpose |
|---|---|---|---|---|---|---|---|---|---|
| Book lending | X (checkout, return) | X | X | X | | | | | |
| Digital usage | X | X | | | X | X | | | |
| Room booking | X | X | X | | | | X | X | X |

### 3.2 Four-tier architecture

<img src="architecture.png" width="495"/>

<p class="caption">Figure 1 - Four-tier architecture: source, staging, warehouse, presentation (+ cross-cutting security and operations)</p>


1. **Source tier** - the three operational systems plus reference data (registrar student master, book catalogue,
   facilities room register). Sources are never modified; we only read extracts.
2. **Staging tier** - `stg_*` tables hold the raw extract **as text, unchanged**. This keeps the original value for
   audit, allows profiling before cleansing, and lets us re-run transformations without re-extracting. ETL control
   tables (`etl_batch_log`, `etl_error_log`, `etl_dq_metrics`, `etl_watermark`) record every run.
3. **Warehouse tier** - the integrated, cleansed dimensional model (galaxy schema).
4. **Presentation / OLAP tier** - ROLAP views (`v_library_usage`, `v_usage_cube`), the business queries, dashboards
   and advanced analytics.

**Data marts:** with Kimball each star already is a process-level mart. Department heads get a **virtual data mart**:
the `my_*` views, filtered to their department. No physical copy is needed at this data volume.


<br clear="all" style="page-break-before: always">


## 4. Source systems and data profiling
Every source was profiled in staging before transformation (`etl_dq_metrics`). The issues listed in the brief were all
present, at the stated rates:

| Source | Format | Rows | Main issues found |
|---|---|---|---|
| Book Lending | MySQL table `book_transactions` (CSV export) | 9,573 | 25 department spellings, 3% missing department, 15% NULL ReturnDate, DD-MM-YYYY legacy dates, exact + logical duplicates, ISBN without hyphen, return before checkout, invalid date 31/02 |
| Digital usage | Excel, 4 sheets | 23,540 | 3 date formats (MM/DD/YYYY, YYYY-DD-MM, Mon DD, YYYY), 25 faculty spellings, E-book/e-Book, 11 user-type spellings, DownloadCount as text with commas, missing reading time, duplicates |
| Room bookings | CSV | 10,812 | 61 room-number spellings, 17 time-slot spellings, 8% walk-ins without StudentID, 2 date formats, DurationHours as text ('2 hrs', 'two'), exact and near duplicates, unknown room R999 |

**Design decisions taken from profiling**
* The day/month order of a date like `2024-05-06` cannot be guessed from the value. We therefore use the **documented
  format of each source**, and for the Excel workbook the format of each **sheet** (2024_H1 = MM/DD/YYYY,
  2024_H2 = YYYY-DD-MM, 2025/2026 = Mon DD, YYYY). We also check that the date falls in the sheet's year.
* The digital platform does not record StudentID, only user type and faculty. Digital usage therefore joins the
  student-level stars only through **department** and **date** (conformed). Correlation between borrowing and downloads
  is computed at the department x month grain (Q20).
* The brief asks for the "top 10 journals", but the source has no title column. We extended the extract with a
  `ResourceTitle` column (documented assumption).


<br clear="all" style="page-break-before: always">


## 5. Dimensional model and schema justification
### 5.1 Star, snowflake or galaxy?
| Option | Pros | Cons | Decision |
|---|---|---|---|
| Single star with one `library_usage_fact` | One table to query | Mixed grain: a loan, a download batch and a booking have different measures; many NULL columns; loses detail (duration, overdue) | Rejected as the **storage** model; kept as the integrated **view** `v_library_usage` |
| Snowflake | Less redundancy in dimensions | More joins, slower and harder for non-technical users; dimensions are small (< 1,000 rows), so the space saving is negligible | Rejected |
| **Galaxy (fact constellation)** | One fact per process at its natural grain; shared conformed dimensions allow cross-process analysis | Slightly more tables | **Chosen** |

Inside each star the dimensions are **denormalised (star, not snowflake)**. For example, `dim_room` holds capacity and
equipment directly, and `dim_department` holds its `school` level.


<img src="galaxy_schema.png" width="495"/>

<p class="caption">Figure 2 - Galaxy schema: three stars sharing conformed date, department and student dimensions</p>


### 5.2 Fact tables: grain and measures
| Fact | Grain (one row = ...) | Measures | Type |
|---|---|---|---|
| `fact_book_loan` | one book checkout | loan_count (additive), loan_duration_days (additive over returned loans), is_returned, is_overdue | **Accumulating snapshot**: the row is updated when the book is returned |
| `fact_digital_usage` | one usage record: date x user type x department x resource | download_count (additive), reading_minutes (NULL if not captured), reading_minutes_est | Transaction |
| `fact_room_booking` | one de-duplicated booking | booking_count, duration_hours (additive), is_walk_in | Transaction |

Degenerate dimensions (`transaction_id`, `booking_id`) keep lineage back to the source record.

### 5.3 Dimensions and key decisions
* **Surrogate keys** (integers assigned by the ETL) on every dimension, so the warehouse does not depend on source IDs
  and the same student or department is one row whatever source it came from. Natural keys are UNIQUE and used for
  lookups.
* **Date dimension** (`dim_date`, 1,826 days 2023-2027, smart key YYYYMMDD). It answers "how to handle dates across
  different systems": every source date is converted to ISO 8601 and joined to one calendar. It pre-computes both
  hierarchies (Year > Quarter > Month > Day and Year > Week > Day), the semester and the exam period. It is
  **role-playing**: checkout date, return date, usage date and booking date.
* **Unknown members**: key 0 in `dim_department` ("Unknown") and `dim_student` ("WALK-IN"). Facts never have NULL
  foreign keys, so walk-ins and missing departments still count in totals.
* **Slowly Changing Dimension type 2** on `dim_student` (valid_from, valid_to, is_current). If a student changes
  department, the old loans stay with the old department.
* **Pseudonymisation**: the real StudentID is held only in `sec_student_identity` (admin-only). `dim_student` holds
  a salted hash and a masked display ID (`STU-****-118`).
* **Time slot dimension**: six standard 2-hour blocks (08:00-20:00). Vague values ("Morning", "AM") map to day-part
  members (precision = "Day part"), so they count in day-part analysis without inventing an hour.

### 5.4 One fact table or several?
**Several (galaxy).** The three processes have different grains and measures, and they are recorded by different
systems at different times. A single fact table would force NULL-heavy rows and ambiguous measures (is "1" a loan or a
download?). Integration happens in the **view** `v_library_usage`, which presents all three as `service_type`,
`activity_count` and `usage_hours`. This is the "library_usage_fact" suggested in the brief, without losing detail.


<img src="erd.png" width="495"/>

<p class="caption">Figure 3 - Entity-Relationship Diagram (physical model, generated from the live database)</p>



<br clear="all" style="page-break-before: always">


## 6. ETL / data-quality design
### 6.1 ETL or ELT?
We chose **ETL**: transform in Python before loading into the warehouse.
* The cleansing logic (fuzzy de-duplication, format-per-sheet date parsing, synonym tables) is easier to write, test
  and document in pandas than in SQL.
* Only clean, validated data reaches the warehouse tables, so analysts never see half-cleaned rows.
* The raw data is still loaded first into **staging**, so we keep the main ELT benefit: the original values remain
  available for audit and re-processing.


<img src="etl_flowchart.png" width="330"/>

<p class="caption">Figure 4 - ETL process flow with error handling</p>


### 6.2 Extraction
Each source is read **as text** (no type guessing) and landed in staging with its row number (`sheet!row` for Excel),
so every warehouse row can be traced back to its origin. Reference data comes from the registrar, the catalogue and
the facilities register.

### 6.3 Transformation rules (summary - full list in `transformation_rules.xlsx`)
| Rule | Name | Action | Logged row events (latest batch) |
|---|---|---|---|
| DQ-01 | Standardise department / faculty names | fix | bulk fix - see 6.7 |
| DQ-02 | Missing department -> student master lookup | fix + WARNING | 273 |
| DQ-03 | Dates to ISO 8601 | reject | 4 |
| DQ-04 | Date range & logical order | reject | 12 |
| DQ-05 | Books not yet returned | flag | bulk fix - see 6.7 |
| DQ-06 | Exact duplicates | remove + WARNING | 593 |
| DQ-07 | Logical duplicate loans | remove + WARNING | 52 |
| DQ-08 | Near-duplicate room bookings | remove + WARNING | 98 |
| DQ-09 | ISBN normalisation | fix | bulk fix - see 6.7 |
| DQ-10 | Category capitalisation & synonyms | fix | bulk fix - see 6.7 |
| DQ-11 | Room number standardisation | fix / reject | 3 |
| DQ-12 | Time slot standardisation | fix / reject | bulk fix - see 6.7 |
| DQ-13 | Walk-in bookings | flag | bulk fix - see 6.7 |
| DQ-14 | Unregistered student | WARNING | 6 |
| DQ-15 | Numeric conversion | fix / reject | 7 |
| DQ-16 | Numeric range validation | reject | 11 |
| DQ-17 | Missing reading time | impute + flag | bulk fix - see 6.7 |
| DQ-18 | Post-load validation | abort batch | bulk fix - see 6.7 |

### 6.4 Loading strategy
* **Full load** (`--mode full`): drop and rebuild the warehouse. Used for the first load, after a schema change, or
  for recovery.
* **Incremental load** (`--mode incremental`, nightly): sources are full extracts, so the pipeline compares against
  the warehouse.
  * New `TransactionID`s / `BookingID`s are inserted.
  * Open loans that now have a return date are **updated** (accumulating snapshot).
  * Digital rows newer than the **watermark** date are appended.
  * New students, books and resources are added to the dimensions (students with SCD-2).
* Demonstrated: batch 1 = full load as of 31 Oct 2026 (41,082 rows). Batch 2 = incremental:
  2,063 rows (November data), plus 144 loans updated with their return date. The result is
  identical to a fresh full load.

### 6.5 Error handling
* Row-level problems never stop the batch. An **ERROR** rejects the row; a **WARNING** means the row was corrected or
  removed as a duplicate. Both are written to `etl_error_log` with rule id, source record, column, bad value and
  action taken.
* Batch-level problems (post-load validation fails, exception) cause a **ROLLBACK of the whole load**. The batch is
  marked FAILED with the reason, and the warehouse keeps its previous consistent state. Staging is kept for diagnosis.
* Every run writes a log file (`logs/etl_batch_NNN.log`) and a readable error report (`error_log_batch_NNN.txt`).

### 6.6 Refresh schedule
| Job | When | Mode |
|---|---|---|
| ETL | Daily 02:00 | incremental |
| ETL full rebuild | Monthly, 1st Sunday 03:00, and after schema changes | full |
| Dashboards refresh | After each ETL (`build_dashboards.py`) | - |
| Data-quality review | Weekly (Monday) - error log and DQ metrics | - |
| Backup | Weekly full (Sunday), daily incremental (after ETL) | see backup plan |

### 6.7 Data quality: before and after
| Source | Metric | Before ETL | After ETL |
|---|---|---|---|
| BOOK_LENDING | ISBN without hyphen | 359 | 0 |
| BOOK_LENDING | date values not in ISO 8601 | 1859 | 0 |
| BOOK_LENDING | distinct book category spellings | 8 | 4 |
| BOOK_LENDING | distinct department spellings | 25 | 6 |
| BOOK_LENDING | exact duplicate rows (same TransactionID) | 140 | 0 |
| BOOK_LENDING | missing / NULL ReturnDate | 1417 | 1381 |
| BOOK_LENDING | missing department | 277 | 0 |
| BOOK_LENDING | rows | 9573 | 9365 |
| DIGITAL | DownloadCount stored with thousands separator | 5 | 0 |
| DIGITAL | distinct date formats | 3 | 1 |
| DIGITAL | distinct faculty spellings | 25 | 6 |
| DIGITAL | distinct resource type spellings | 10 | 3 |
| DIGITAL | distinct user type spellings | 11 | 4 |
| DIGITAL | exact duplicate rows | 235 | 0 |
| DIGITAL | missing Duration_Minutes | 4029 | 3972 |
| DIGITAL | rows | 23,540 | 23,286 |
| ROOM_BOOKING | DurationHours not numeric | 1097 | 0 |
| ROOM_BOOKING | dates not in ISO 8601 | 3196 | 0 |
| ROOM_BOOKING | distinct purpose spellings | 11 | 5 |
| ROOM_BOOKING | distinct room number spellings | 61 | 12 |
| ROOM_BOOKING | distinct time slot spellings | 17 | 9 |
| ROOM_BOOKING | exact duplicate rows (same BookingID) | 209 | 0 |
| ROOM_BOOKING | missing StudentID (walk-ins) | 905 | 893 |
| ROOM_BOOKING | rows | 10,812 | 10,494 |

NULL ReturnDate rows remaining are genuine "Not Returned" loans (flagged, not errors). Remaining walk-ins are kept as
the Unknown student. Remaining NULL reading times are kept as NULL, with an imputed estimate in a separate column.


<br clear="all" style="page-break-before: always">


## 7. Physical design: keys, constraints, indexes
* **Primary keys** on every table; **foreign keys** from every fact column to its dimension, enforced by the database
  and checked again after each load.
* **CHECK constraints**: flags in (0,1), `duration_hours` between 0 and 12, `download_count > 0`, `loan_duration_days >= 0`.
* **UNIQUE** natural keys: `isbn`, `room_number`, `department_code`, `transaction_id`, `booking_id`, `full_date`.

**Indexes (05_create_indexes.sql) and why**

| Index | Columns | Reason |
|---|---|---|
| ix_loan_checkout_dept, ix_dig_date_dept, ix_room_date_dept | (date_key, department_key) | Most questions filter on time, then group by department |
| ix_loan_* / ix_dig_* / ix_room_* | each FK column | Star joins from facts to every dimension |
| ix_loan_open | (is_returned, checkout_date_key) | Operational "books still out" list; incremental update of open loans |
| ix_room_room_date | (room_key, date_key) | Room utilisation and anomaly per room |
| ix_date_year_quarter_month, ix_date_month_label, ix_date_week | dim_date hierarchy | Slice / drill-down filters |
| ix_student_dept_level | (department_key, student_level) | UG vs graduate and department analyses |
| ix_err_batch_rule | etl_error_log (batch_id, rule_id) | Data-quality reporting |

The heaviest query runs in about 0.2 s on the prototype (see query_results.xlsx, Index sheet).

## 8. OLAP, analytics and dashboards
* **Cube (ROLAP)**: `v_usage_cube`. Dimensions: Time (Year > Quarter > Month > Day; Year > Week > Day), Department
  (School > Department), User level, Service type. Measures: activity_count, usage_hours.
* **Operations** (details in `olap_operations_demo.pdf`): drill-down Q08-Q11, roll-up Q12, slice Q13, dice Q14, pivot Q15.
* **Advanced analytics**:
  * correlation: r = 0.87 between a student's loans and room bookings; r = 0.43
    between department-month loans and journal downloads;
  * forecast: trend x seasonal index, 6 months ahead;
  * anomaly detection: weekly use vs the same week in other years (finds the July 2025 outage) and monthly room use
    vs other years (finds R204 closed in October 2025).
* **Dashboards**: three Excel workbooks with drop-down selectors bound to formulas and charts, and the same dashboards
  (plus an OLAP and analytics dashboard) as web dashboards in **Metabase** (open-source), built automatically through
  its API from the same warehouse (see dashboard_guide.pdf and 06_Dashboards/metabase).

## 9. Security, backup and scalability
* **RBAC**: admin (everything), analyst (read-only on dims, facts and views), dept_head (only `my_*` views of their
  department). Enforced by GRANTs in MySQL and by an engine-level authorizer in the prototype. Every user signs in with their
  own password (salted PBKDF2 hash, lockout after 5 failures), also on Metabase. 21/21 security tests pass.
* **Privacy**: pseudonymised students, masked IDs, the identity table is admin-only, and every reveal is audited.
* **Encryption**: TLS required for all MySQL accounts (in transit); InnoDB encryption (MySQL) and AES-encrypted
  backups (at rest).
* **Audit**: `sec_audit_log` records every login, query, denial, ETL run, backup and restore.
* **Backup**: weekly full + daily incremental, encrypted, SHA-256 verified. The restore test proves an identical
  warehouse (full restore 0.3 s; point-in-time restore 0.5 s).
* **Scalability**:
  * a new branch = one new dimension (`dim_branch`) or a new attribute on `dim_room`, plus a new FK; nothing else
    changes;
  * data volume (~45k rows/3 years) is tiny for MySQL; facts can be partitioned by year;
  * the incremental load keeps the nightly ETL time constant.


<br clear="all" style="page-break-before: always">


## 10. Answers to the stakeholder questions (section 10 of the brief)
**1. Walk us through the ETL pipeline. How do you handle failures?**
Extract to staging (raw text), then profile, transform (18 rules), load dimensions then facts, then validate. Bad rows
are rejected or fixed and logged with a rule id. If validation fails, the whole batch is rolled back and marked
FAILED; the warehouse stays consistent and the run can be repeated after the fix.

**2. Why Star over Snowflake?** Fewer joins, faster and simpler queries for non-technical users, and the dimensions are
small, so normalising them saves nothing. We use a galaxy of stars because there are three processes with different grains.

**3. How do you handle incremental loads?** Natural-id comparison for loans and bookings, an accumulating-snapshot
update for returned books, a date watermark for digital usage, and SCD-2 for student changes. Batch 2 shows it working.

**4. What indexes and why?** All fact foreign keys, composite (date, department), open-loan index, date-hierarchy
indexes (section 7).

**5. Can the system handle a new library branch?** Yes. Add `dim_branch` (or a `branch` attribute on `dim_room`) and a
branch key on the facts, add one mapping in the ETL. All existing queries keep working; new ones can slice by branch.

**6. How would you add e-book reading time tracking?** It is already modelled: `reading_minutes` (as recorded),
`reading_minutes_est` and `is_reading_imputed` in `fact_digital_usage`. Better tracking from the platform simply fills
`reading_minutes`, so fewer rows need imputation.

**7. Most surprising insight?** Two:
* graduate students use the library much more intensively per person than undergraduates;
* small individual pods are the least used rooms, even though they are cheap to provide. Also, a two-week drop of over
  90% in July 2025 was a platform outage nobody had reported.

**8. Monthly report time now vs before?** Before: 15+ hours of manual work, delivered after 3+ weeks. Now: the
incremental ETL runs in ~7 seconds, and the dashboards refresh from the warehouse at once.

**9. How do you ensure student privacy?** The StudentID is pseudonymised (salted hash), only masked IDs are displayed,
the identity table is admin-only, every reveal is audited, there is row-level security for department heads, and
access is least-privilege.

**10. What if the room booking system changes its format?** Extraction reads text into staging, so a new format
causes row rejections that the error log shows at once; the load is not corrupted. We add the new format to the
source's format list / mapping table (one line) and re-run.

**11. Who can access salary information?** Nobody: the warehouse holds **no salary data**. It is outside the scope of
library analytics (data minimisation). If it were ever added, it would go in a separate restricted mart with
admin-only access.

**12. How quickly can you recover after a failure?** RPO 24 h (daily incremental backup); RTO < 1 hour (measured restore:
under 1 second for the database, plus verification). The warehouse can also be rebuilt entirely from the sources in
about 7 seconds.

## 11. Assumptions and limitations
* Source data is **synthetic**, generated to match the brief's description and defect rates
  (`build_tools/generate_source_data.py`, fixed random seed). Insights describe this dataset.
* The prototype runs on SQLite; the same DDL targets MySQL 8 (`-- mysql-only` statements). RBAC in SQLite is enforced
  by the application authorizer; in MySQL by native GRANTs.
* The digital platform has no StudentID, so student-level digital analysis is not possible (the UG/graduate split
  uses user type).
* ResourceTitle was added to the digital extract to answer "top 10 journals"; reference files (student master,
  catalogue, room register) were assumed available from the registrar, lending system and facilities.


<br clear="all" style="page-break-before: always">


## Appendix A - Data dictionary
#### dim_date  (1,826 rows)
| Column | Type | Key | Null | Description |
|---|---|---|---|---|
| date_key | INTEGER | PK | no | Surrogate key YYYYMMDD |
| full_date | DATE |  | no | Calendar date (ISO 8601) |
| day_of_month | TINYINT |  | no | 1-31 |
| day_of_week | TINYINT |  | no | 1 = Monday ... 7 = Sunday |
| day_name | VARCHAR(10) |  | no | Monday ... Sunday |
| is_weekend | TINYINT |  | no | 1 = Saturday/Sunday |
| iso_week | TINYINT |  | no | ISO week number |
| iso_year | SMALLINT |  | no | ISO week-numbering year |
| week_label | VARCHAR(10) |  | no | e.g. 2025-W29 (roll-up level) |
| week_start_date | DATE |  | no | Monday of the ISO week |
| month_num | TINYINT |  | no | 1-12 |
| month_name | VARCHAR(10) |  | no | January ... |
| month_label | VARCHAR(7) |  | no | e.g. 2025-05 |
| quarter_num | TINYINT |  | no | 1-4 |
| quarter_label | VARCHAR(7) |  | no | e.g. 2024-Q1 |
| year_num | SMALLINT |  | no | Calendar year |
| semester | VARCHAR(20) |  | no | Semester 1 (Sep-Dec), Semester 2 (Jan-May), Long Vacation |
| is_exam_period | TINYINT |  | no | 1 = 15 Apr-31 May or 15 Nov-15 Dec |

#### dim_department  (7 rows)
| Column | Type | Key | Null | Description |
|---|---|---|---|---|
| department_key | INTEGER | PK | no | Surrogate key (0 = Unknown) |
| department_code | VARCHAR(10) |  | no | CS, ENG, BUS, HSC, EDU, ART, UNK |
| department_name | VARCHAR(60) |  | no | Standardised name |
| school | VARCHAR(60) |  | no | Parent grouping (drill-up level above department) |

#### dim_student  (846 rows)
| Column | Type | Key | Null | Description |
|---|---|---|---|---|
| student_key | INTEGER | PK | no | Surrogate key (0 = walk-in / unknown) |
| student_hash | CHAR(16) |  | no | Salted SHA-256 of StudentID (16 hex) - pseudonym |
| student_id_masked | VARCHAR(20) |  | no | STU-****-123 (safe to display) |
| department_key | INTEGER | FK -> dim_department | no | Surrogate key (0 = Unknown) |
| student_level | VARCHAR(20) |  | no | Undergraduate / Graduate / Unknown |
| intake_year | SMALLINT |  | yes | Year of first enrolment |
| record_source | VARCHAR(20) |  | no | REGISTRAR / TRANSACTION / SYSTEM |
| valid_from | DATE |  | no | SCD-2 row start date |
| valid_to | DATE |  | no | SCD-2 row end date (9999-12-31 = current) |
| is_current | TINYINT |  | no | 1 = current SCD-2 row |

#### sec_student_identity  (845 rows)
| Column | Type | Key | Null | Description |
|---|---|---|---|---|
| student_key | INTEGER | PK | no | Surrogate key (0 = walk-in / unknown) |
| student_id | VARCHAR(20) |  | no | Real StudentID (restricted - admin only) |

#### dim_user_type  (4 rows)
| Column | Type | Key | Null | Description |
|---|---|---|---|---|
| user_type_key | INTEGER | PK | no | Surrogate key |
| user_type_name | VARCHAR(30) |  | no | Student / Graduate Student / Faculty / Staff |
| academic_level | VARCHAR(30) |  | no | Undergraduate / Graduate / Academic Staff / Support Staff |

#### dim_book  (152 rows)
| Column | Type | Key | Null | Description |
|---|---|---|---|---|
| book_key | INTEGER | PK | no | Surrogate key |
| isbn | VARCHAR(17) |  | no | Normalised ISBN-13 978-XXXXXXXXXX |
| title | VARCHAR(255) |  | no | Book title |
| book_category | VARCHAR(30) |  | no | Textbook / Reference / Fiction / Research Monograph |
| subject_area | VARCHAR(60) |  | no | Department whose subject the book covers |

#### dim_resource  (152 rows)
| Column | Type | Key | Null | Description |
|---|---|---|---|---|
| resource_key | INTEGER | PK | no | Surrogate key |
| resource_title | VARCHAR(255) |  | no | Title of e-book, journal or article |
| resource_type | VARCHAR(20) |  | no | E-book / Journal / Article |

#### dim_room  (12 rows)
| Column | Type | Key | Null | Description |
|---|---|---|---|---|
| room_key | INTEGER | PK | no | Surrogate key |
| room_number | VARCHAR(10) |  | no | Standardised R101 format |
| floor_no | TINYINT |  | no | Floor |
| capacity | SMALLINT |  | no | Seats |
| capacity_band | VARCHAR(20) |  | no | 1-2 / 3-6 / 7-12 / 13+ seats |
| room_type | VARCHAR(30) |  | no | Group Study, Media Room, Seminar Room, ... |
| has_projector | TINYINT |  | no | 1 = projector |
| has_whiteboard | TINYINT |  | no | 1 = whiteboard |
| computers | SMALLINT |  | no | Number of PCs |

#### dim_time_slot  (9 rows)
| Column | Type | Key | Null | Description |
|---|---|---|---|---|
| time_slot_key | INTEGER | PK | no | Surrogate key |
| slot_label | VARCHAR(20) |  | no | 08:00-10:00 ... or 'Morning (unspecified)' |
| start_hour | TINYINT |  | yes | Start hour (NULL for day-part members) |
| end_hour | TINYINT |  | yes | End hour |
| day_part | VARCHAR(10) |  | no | Morning / Afternoon / Evening |
| slot_precision | VARCHAR(10) |  | no | 2-hour or Day part |

#### dim_booking_purpose  (5 rows)
| Column | Type | Key | Null | Description |
|---|---|---|---|---|
| purpose_key | INTEGER | PK | no | Surrogate key |
| purpose_name | VARCHAR(40) |  | no | Study, Group Project, Exam Preparation, Meeting, Presentation Practice |
| is_collaborative | TINYINT |  | no | 1 = group activity |

#### fact_book_loan  (9,365 rows)
| Column | Type | Key | Null | Description |
|---|---|---|---|---|
| loan_key | INTEGER | PK | no | Surrogate key |
| transaction_id | INTEGER |  | no | Source TransactionID (degenerate dim.) |
| checkout_date_key | INTEGER | FK -> dim_date | no | FK dim_date - borrow date |
| return_date_key | INTEGER | FK -> dim_date | yes | FK dim_date - return date (NULL = not returned) |
| student_key | INTEGER | FK -> dim_student | no | Surrogate key (0 = walk-in / unknown) |
| department_key | INTEGER | FK -> dim_department | no | Surrogate key (0 = Unknown) |
| book_key | INTEGER | FK -> dim_book | no | Surrogate key |
| loan_count | TINYINT |  | no | Always 1 - additive count |
| loan_duration_days | SMALLINT |  | yes | Return - checkout in days (NULL if open) |
| is_returned | TINYINT |  | no | 0 = Not Returned |
| is_overdue | TINYINT |  | no | 1 = loan > 28 days or open > 28 days |
| batch_id | INTEGER |  | no | ETL batch that wrote/updated the row |

#### fact_digital_usage  (23,286 rows)
| Column | Type | Key | Null | Description |
|---|---|---|---|---|
| usage_key | INTEGER | PK | no | Surrogate key |
| date_key | INTEGER | FK -> dim_date | no | Surrogate key YYYYMMDD |
| department_key | INTEGER | FK -> dim_department | no | Surrogate key (0 = Unknown) |
| user_type_key | INTEGER | FK -> dim_user_type | no | Surrogate key |
| resource_key | INTEGER | FK -> dim_resource | no | Surrogate key |
| download_count | INTEGER |  | no | Number of downloads (additive) |
| reading_minutes | INTEGER |  | yes | Recorded reading time (NULL = not captured) |
| reading_minutes_est | DECIMAL(8,1) |  | no | Recorded value or imputed type average |
| is_reading_imputed | TINYINT |  | no | 1 = reading time imputed |
| source_ref | VARCHAR(30) |  | no | Lineage: sheet!row in digital_usage.xlsx |
| batch_id | INTEGER |  | no | ETL batch that wrote/updated the row |

#### fact_room_booking  (10,494 rows)
| Column | Type | Key | Null | Description |
|---|---|---|---|---|
| booking_key | INTEGER | PK | no | Surrogate key |
| booking_id | INTEGER |  | no | Source BookingID (degenerate dim.) |
| date_key | INTEGER | FK -> dim_date | no | Surrogate key YYYYMMDD |
| room_key | INTEGER | FK -> dim_room | no | Surrogate key |
| time_slot_key | INTEGER | FK -> dim_time_slot | no | Surrogate key |
| student_key | INTEGER | FK -> dim_student | no | Surrogate key (0 = walk-in / unknown) |
| department_key | INTEGER | FK -> dim_department | no | Surrogate key (0 = Unknown) |
| purpose_key | INTEGER | FK -> dim_booking_purpose | no | Surrogate key |
| booking_count | TINYINT |  | no | Always 1 - additive count |
| duration_hours | DECIMAL(4,1) |  | no | Booked hours (0-12) |
| is_walk_in | TINYINT |  | no | 1 = no StudentID |
| batch_id | INTEGER |  | no | ETL batch that wrote/updated the row |

