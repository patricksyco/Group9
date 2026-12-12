<p><img src="rp_huye_logo.png" width="640" height="87"></p>

<div class="cover-title">Data Quality Report</div>

<div class="cover-sub">Before / after metrics, rules applied, rejected rows and final checks</div>

<div class="cover-meta"><b>Project:</b> University Library Analytics Data Warehouse<br/><b>Course:</b> Data Mining and Data Warehousing - FA1 Group Work<br/><b>Institution:</b> Rwanda Polytechnic - Huye College<br/><b>Group:</b> Group 9<br/><b>Date:</b> December 2026<br/><b>Batch reported:</b> 2 (INCREMENTAL, 2026-12-12 20:24:17)</div>

<table><tr><th>#</th><th>Name</th><th>Reg. number</th><th>Role</th></tr><tr><td>1</td><td><b>HAKIZIMANA Daniel</b></td><td>26RP00437</td><td>Data Architect & Database Designer</td></tr><tr><td>2</td><td><b>MUHIZI SHYAKA Patrick</b></td><td>26RP20491</td><td>ETL Specialist & Data Quality Manager</td></tr><tr><td>3</td><td><b>NIKUZWE Marie Mercie</b></td><td>26RP00265</td><td>Analytics, Reporting & Security Lead</td></tr></table>


<br clear="all" style="page-break-before: always">


# Data Quality Report
This report is produced from the ETL control tables `etl_dq_metrics` and `etl_error_log` of the latest batch
(2). Because every source is delivered as a full extract, the latest batch profiles the **complete** source data.

## 1. Summary
| Source | Rows extracted | Rows in warehouse | Removed as duplicates | Rejected (errors) |
|---|---|---|---|---|
| BOOK_LENDING | 9,573 | 9,365 | 192 | 16 |
| DIGITAL | 23,540 | 23,286 | 244 | 10 |
| ROOM_BOOKING | 10,812 | 10,494 | 307 | 11 |

**Reconciliation:** for each source, *extracted = loaded + duplicates removed + rejected*. No row disappears without an
entry in the error log.

## 2. Before / after metrics
| Source | Metric | Before | After | Change |
|---|---|---|---|---|
| BOOK_LENDING | ISBN without hyphen | 359 | 0 | -100% |
| BOOK_LENDING | date values not in ISO 8601 | 1859 | 0 | -100% |
| BOOK_LENDING | distinct book category spellings | 8 | 4 | -50% |
| BOOK_LENDING | distinct department spellings | 25 | 6 | -76% |
| BOOK_LENDING | exact duplicate rows (same TransactionID) | 140 | 0 | -100% |
| BOOK_LENDING | missing / NULL ReturnDate | 1417 | 1381 | -3% |
| BOOK_LENDING | missing department | 277 | 0 | -100% |
| BOOK_LENDING | rows | 9573 | 9365 | -2% |
| DIGITAL | DownloadCount stored with thousands separator | 5 | 0 | -100% |
| DIGITAL | distinct date formats | 3 | 1 | -67% |
| DIGITAL | distinct faculty spellings | 25 | 6 | -76% |
| DIGITAL | distinct resource type spellings | 10 | 3 | -70% |
| DIGITAL | distinct user type spellings | 11 | 4 | -64% |
| DIGITAL | exact duplicate rows | 235 | 0 | -100% |
| DIGITAL | missing Duration_Minutes | 4029 | 3972 | -1% |
| DIGITAL | rows | 23,540 | 23,286 | -1% |
| ROOM_BOOKING | DurationHours not numeric | 1097 | 0 | -100% |
| ROOM_BOOKING | dates not in ISO 8601 | 3196 | 0 | -100% |
| ROOM_BOOKING | distinct purpose spellings | 11 | 5 | -55% |
| ROOM_BOOKING | distinct room number spellings | 61 | 12 | -80% |
| ROOM_BOOKING | distinct time slot spellings | 17 | 9 | -47% |
| ROOM_BOOKING | exact duplicate rows (same BookingID) | 209 | 0 | -100% |
| ROOM_BOOKING | missing StudentID (walk-ins) | 905 | 893 | -1% |
| ROOM_BOOKING | rows | 10,812 | 10,494 | -3% |

Reading the table: the **distinct spellings** metrics fall to the size of the controlled vocabulary (6 departments,
12 rooms, 9 time-slot members, 3 resource types). **Duplicates** fall to 0. The remaining "missing" values are
legitimate, are flagged, and are handled as described in section 4.

## 3. Rules applied in this batch
| Source | Rule | Rule name | Severity | Rows |
|---|---|---|---|---|
| BOOK_LENDING | DQ-02 | Missing department -> student master lookup | WARNING | 273 |
| BOOK_LENDING | DQ-03 | Dates to ISO 8601 | ERROR | 4 |
| BOOK_LENDING | DQ-04 | Date range & logical order | ERROR | 12 |
| BOOK_LENDING | DQ-06 | Exact duplicates | WARNING | 140 |
| BOOK_LENDING | DQ-07 | Logical duplicate loans | WARNING | 52 |
| BOOK_LENDING | DQ-14 | Unregistered student | WARNING | 6 |
| DIGITAL | DQ-06 | Exact duplicates | WARNING | 244 |
| DIGITAL | DQ-15 | Numeric conversion | ERROR | 3 |
| DIGITAL | DQ-16 | Numeric range validation | ERROR | 7 |
| ROOM_BOOKING | DQ-06 | Exact duplicates | WARNING | 209 |
| ROOM_BOOKING | DQ-08 | Near-duplicate room bookings | WARNING | 98 |
| ROOM_BOOKING | DQ-11 | Room number standardisation | ERROR | 3 |
| ROOM_BOOKING | DQ-15 | Numeric conversion | ERROR | 4 |
| ROOM_BOOKING | DQ-16 | Numeric range validation | ERROR | 4 |

ERROR = row rejected (not loaded); WARNING = row corrected, completed or removed as a duplicate. The full rule
definitions are in `transformation_rules.xlsx`.


<br clear="all" style="page-break-before: always">


## 4. Missing values
| Field | Missing (after cleansing) | Handling |
|---|---|---|
| ReturnDate (loans) | 1,381 of 9,365 (14.7%) | Kept as NULL, flagged is_returned = 0 ('Not Returned'); counted as overdue after 28 days |
| StudentID (room bookings) | 893 of 10,494 (8.5%) | 'Walk-in / Unknown' student record (key 0), is_walk_in = 1 |
| Duration_Minutes (digital) | 3,972 of 23,286 (17.1%) | reading_minutes NULL; reading_minutes_est = resource-type average; is_reading_imputed = 1 |
| Department (loans) | 277 before -> 0 after | Looked up from the registrar student master |

## 5. Examples - raw value (staging) vs cleansed value (warehouse)
### Book lending
| TransactionID | raw_dept | clean_dept | raw_checkout | clean_checkout | raw_return | status |
|---|---|---|---|---|---|---|
| 1002 | ENG | Engineering | 01-01-2024 | 2024-01-01 | 28-01-2024 | Returned |
| 1003 | Business | Business | 2024-01-01 | 2024-01-01 | 2024-01-06 | Returned |
| 1005 | CS | Computer Science | 01-01-2024 | 2024-01-01 | 15-01-2024 | Returned |
| 1009 | Education | Education | 01-01-2024 | 2024-01-01 | 15-01-2024 | Returned |
| 1038 | HSC | Health Sciences | 03-01-2024 | 2024-01-03 | 07-02-2024 | Returned |
| 1074 | ENG | Engineering | 05-01-2024 | 2024-01-05 | 29-01-2024 | Returned |
| 1117 | CS | Computer Science | 11-01-2024 | 2024-01-11 | 13-02-2024 | Returned |
| 1396 | Educ | Education | 05-02-2024 | 2024-02-05 | 25-02-2024 | Returned |

### Room bookings
| BookingID | raw_room | clean_room | raw_date | clean_date | raw_slot | clean_slot | raw_hours | clean_hours |
|---|---|---|---|---|---|---|---|---|
| 5001 | room 201 | R201 | 2024-01-01 | 2024-01-01 | 14:00-16:00 | 14:00-16:00 | 2 hrs | 2.0 |
| 5002 | Room102 | R102 | 2024-01-01 | 2024-01-01 | 2PM-4PM | 14:00-16:00 | 1.0 | 1.0 |
| 5003 | R103 | R103 | 01-Jan-2024 | 2024-01-01 | 16:00-18:00 | 16:00-18:00 | 3.5 hrs | 3.5 |
| 5004 | R203 | R203 | 01-Jan-2024 | 2024-01-01 | 6PM-8PM | 18:00-20:00 | 2.0 | 2.0 |
| 5006 | R301 | R301 | 2024-01-01 | 2024-01-01 | 4PM-6PM | 16:00-18:00 | 3.0 | 3.0 |
| 5011 | Room104 | R104 | 2024-01-01 | 2024-01-01 | 12:00-14:00 | 12:00-14:00 | 3.0 | 3.0 |
| 5017 | R105 | R105 | 2024-01-02 | 2024-01-02 | 6PM-8PM | 18:00-20:00 | 2 | 2.0 |
| 5025 | R-201 | R201 | 2024-01-03 | 2024-01-03 | 14:00-16:00 | 14:00-16:00 | 2.0 | 2.0 |

### Digital usage
| sheet | raw_date | clean_date | raw_faculty | clean_dept | raw_type | clean_type | raw_count | clean_count |
|---|---|---|---|---|---|---|---|---|
| 2024_H1 | 01/01/2024 | 2024-01-01 | EDU | Education | e-Book | E-book | 10 | 10 |
| 2024_H2 | 2024-01-11 | 2024-11-01 | Engineering | Engineering | Journal | Journal | 18 | 18 |
| 2024_H2 | 2024-02-11 | 2024-11-02 | engineering | Engineering | Ebook | E-book | 15 | 15 |
| 2025 | Feb 06, 2025 | 2025-02-06 | Health Sciences | Health Sciences | Journal | Journal | 1,298 | 1298 |
| 2025 | Apr 28, 2025 | 2025-04-28 | Engineering | Engineering | Articles | Article | 1 | 1 |
| 2025 | Apr 28, 2025 | 2025-04-28 | Computer Science | Computer Science | Ebook | E-book | 2 | 2 |
| 2025 | Jun 09, 2025 | 2025-06-09 | Computer Science | Computer Science | E-book | E-book | 1,186 | 1186 |
| 2026 | Feb 07, 2026 | 2026-02-07 | ART | Arts & Humanities | Journal | Journal | 1 | 1 |
| 2026 | Mar 02, 2026 | 2026-03-02 | BUS | Business | Ebook | E-book | 1,378 | 1378 |


<br clear="all" style="page-break-before: always">


## 6. Rejected rows (sample)
| severity | source_system | source_record | column_name | rule_id | bad_value | action_taken |
|---|---|---|---|---|---|---|
| ERROR | BOOK_LENDING | TransactionID=1546 | CheckoutDate | DQ-03 | 31/02/2024 | row rejected: unparseable date |
| ERROR | BOOK_LENDING | TransactionID=4102 | CheckoutDate | DQ-03 | 31/02/2024 | row rejected: unparseable date |
| ERROR | BOOK_LENDING | TransactionID=7700 | CheckoutDate | DQ-03 | 31/02/2024 | row rejected: unparseable date |
| ERROR | BOOK_LENDING | TransactionID=8480 | CheckoutDate | DQ-03 | 31/02/2024 | row rejected: unparseable date |
| ERROR | BOOK_LENDING | TransactionID=1163 | ReturnDate | DQ-04 | 25-01-2024 -> 15-01-2024 | row rejected: return before checkout |
| ERROR | BOOK_LENDING | TransactionID=1809 | ReturnDate | DQ-04 | 14-03-2024 -> 09-03-2024 | row rejected: return before checkout |
| ERROR | BOOK_LENDING | TransactionID=3413 | ReturnDate | DQ-04 | 2024-09-21 -> 2024-08-23 | row rejected: return before checkout |
| ERROR | BOOK_LENDING | TransactionID=4141 | ReturnDate | DQ-04 | 2024-11-08 -> 2024-11-04 | row rejected: return before checkout |
| ERROR | BOOK_LENDING | TransactionID=4414 | ReturnDate | DQ-04 | 2024-12-22 -> 2024-11-23 | row rejected: return before checkout |
| ERROR | BOOK_LENDING | TransactionID=4685 | ReturnDate | DQ-04 | 2025-01-10 -> 2025-01-02 | row rejected: return before checkout |
| ERROR | BOOK_LENDING | TransactionID=5419 | ReturnDate | DQ-04 | 2025-04-21 -> 2025-03-19 | row rejected: return before checkout |
| ERROR | BOOK_LENDING | TransactionID=5673 | ReturnDate | DQ-04 | 2025-05-14 -> 2025-04-14 | row rejected: return before checkout |
| ERROR | BOOK_LENDING | TransactionID=6116 | ReturnDate | DQ-04 | 2025-06-13 -> 2025-05-16 | row rejected: return before checkout |
| ERROR | BOOK_LENDING | TransactionID=6979 | ReturnDate | DQ-04 | 2025-10-19 -> 2025-09-28 | row rejected: return before checkout |
| ERROR | BOOK_LENDING | TransactionID=7365 | ReturnDate | DQ-04 | 2025-11-11 -> 2025-11-06 | row rejected: return before checkout |
| ERROR | BOOK_LENDING | TransactionID=10320 | ReturnDate | DQ-04 | 2026-11-29 -> 2026-11-24 | row rejected: return before checkout |
| ERROR | ROOM_BOOKING | BookingID=5702 | RoomNumber | DQ-11 | R999 | row rejected: room not in facilities register |
| ERROR | ROOM_BOOKING | BookingID=6722 | RoomNumber | DQ-11 | R999 | row rejected: room not in facilities register |

The complete list is in table `etl_error_log`; a readable extract is in `error_log_sample.txt`.

## 7. Final checks on the warehouse
| Final check on the warehouse | Result |
|---|---|
| Duplicate TransactionID in fact_book_loan | 0 |
| Duplicate BookingID in fact_room_booking | 0 |
| Logical duplicate loans (student+book+date) | 0 |
| Foreign-key violations | 0 |
| Distinct department names in warehouse | 6 |
| Distinct room numbers in warehouse | 12 |
| Dates not in ISO 8601 in dim_date | 0 |
| Loans with negative duration | 0 |

All checks pass: **no duplicate records in the final warehouse**, full referential integrity, and one standard
spelling for every coded value.

## 8. Error handling procedure
1. The data team reads `logs/error_log_batch_NNN.txt` every Monday (or after any FAILED batch).
2. **Rejected rows (ERROR)** are sent back to the owner of the source system (lending, digital platform, room
   booking) with the rule id and bad value. When corrected at source, the next incremental load picks them up
   automatically.
3. **New spellings** (e.g. a new department abbreviation) are added to the synonym table in `etl_script.py` /
   `transformation_rules.xlsx`, then the batch is re-run.
4. **FAILED batch**: the warehouse was rolled back. Read the message in `etl_batch_log`, fix the cause, then re-run
   `etl_script.py --mode incremental` (or `--mode full`).
5. Students missing from the registrar master (DQ-14) are reported to the registrar each month.
