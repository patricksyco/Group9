<p><img src="rp_huye_logo.png" width="640" height="87"></p>

<div class="cover-title">Team Contribution Report</div>

<div class="cover-sub">Individual contributions, challenges faced and lessons learned</div>

<div class="cover-meta"><b>Project:</b> University Library Analytics Data Warehouse<br/><b>Course:</b> Data Mining and Data Warehousing - FA1 Group Work<br/><b>Institution:</b> Rwanda Polytechnic - Huye College<br/><b>Group:</b> Group 9<br/><b>Date:</b> December 2026</div>

<table><tr><th>#</th><th>Name</th><th>Reg. number</th><th>Role</th></tr><tr><td>1</td><td><b>HAKIZIMANA Daniel</b></td><td>26RP00437</td><td>Data Architect & Database Designer</td></tr><tr><td>2</td><td><b>MUHIZI SHYAKA Patrick</b></td><td>26RP20491</td><td>ETL Specialist & Data Quality Manager</td></tr><tr><td>3</td><td><b>NIKUZWE Marie Mercie</b></td><td>26RP00265</td><td>Analytics, Reporting & Security Lead</td></tr></table>


<br clear="all" style="page-break-before: always">


# Team contribution report
## 1. Team and roles
| # | Member | Reg. number | Role (brief section 6) | Main deliverables |
|---|---|---|---|---|
| 1 | HAKIZIMANA Daniel | 26RP00437 | Data Architect & Database Designer | Architecture, galaxy schema, ERD, DDL scripts 01-06, indexes, data dictionary, design document |
| 2 | MUHIZI SHYAKA Patrick | 26RP20491 | ETL Specialist & Data Quality Manager | Source profiling, etl_script.py, 18 cleansing rules, staging and ETL control tables, data quality report, error log, transformation rules |
| 3 | NIKUZWE Marie Mercie | 26RP00265 | Analytics, Reporting & Security Lead | 25 business queries, OLAP demo, forecast and anomaly analysis, 3 dashboards, RBAC and security layer, backup and restore, user guide |

## 2. Contribution summary
| Work package | HAKIZIMANA Daniel | MUHIZI SHYAKA Patrick | NIKUZWE Marie Mercie |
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
### HAKIZIMANA Daniel (26RP00437) - Data Architect & Database Designer
* Compared Inmon and Kimball and proposed the bottom-up approach with a bus matrix of conformed dimensions.
* Designed the galaxy schema: grain of each fact table, measures, surrogate keys, unknown members, SCD-2 on students,
  role-playing date dimension, pseudonymised student dimension.
* Wrote the portable DDL (MySQL 8 + SQLite) for staging, dimensions, facts, indexes and OLAP views; generated the
  ERD and the data dictionary from the live database.
* Wrote the design document and the schema justification.

### MUHIZI SHYAKA Patrick (26RP20491) - ETL Specialist & Data Quality Manager
* Profiled the three sources and recorded every defect (date formats, spellings, duplicates, missing values).
* Built `etl_script.py`: extraction to staging, 18 numbered rules, full and incremental loads, watermarks,
  accumulating-snapshot updates, post-load validation, whole-batch rollback.
* Produced the data quality report (before/after metrics), the transformation rules workbook and the error log.

### NIKUZWE Marie Mercie (26RP00265) - Analytics, Reporting & Security Lead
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
* **Test what you claim.** Security and backup are proved by scripts (16/16 security scenarios, identical
  restores), not just described.
* **Choose charts for the reader.** Different scales need separate panels; a heat map answers "when" better than a
  table.

## 6. Collaboration
* Weekly meetings (planning, integration, review) plus a shared repository on GitHub (`Group 9`).
* Each deliverable had an owner and a reviewer from another role.
* Integration was tested end to end with one command (`run_all.py`) before submission.
