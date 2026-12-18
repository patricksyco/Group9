<p><img src="rp_huye_logo.png" width="640" height="87"></p>

<div class="cover-title">Backup and Recovery Plan</div>

<div class="cover-sub">Backup strategy, disaster recovery and tested restore procedure</div>

<div class="cover-meta"><b>Project:</b> University Library Analytics Data Warehouse<br/><b>Course:</b> Data Mining and Data Warehousing - FA1 Group Work<br/><b>Institution:</b> Rwanda Polytechnic - Huye College<br/><b>Group:</b> Group 9<br/><b>Date:</b> December 2026</div>

<table><tr><th>#</th><th>Name</th><th>Reg. number</th><th>Role</th></tr><tr><td>1</td><td><b>HAKIZIMANA Daniel</b></td><td>26RP00437</td><td>Data Architect & Database Designer</td></tr><tr><td>2</td><td><b>MUHIZI SHYAKA Patrick</b></td><td>26RP20491</td><td>ETL Specialist & Data Quality Manager</td></tr><tr><td>3</td><td><b>NIKUZWE Marie Mercie</b></td><td>26RP00265</td><td>Analytics, Reporting & Security Lead</td></tr></table>


<br clear="all" style="page-break-before: always">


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
batch range, sizes, SHA-256 of the file and of the content). Example (full backup): 10,178,560 bytes of
database -> 4,004,792 bytes stored.

Commands (`07_Security_Documentation/scripts/backup_recovery.py`):
```
python backup_recovery.py full            # weekly
python backup_recovery.py incremental     # daily after ETL
python backup_recovery.py differential    # optional
python backup_recovery.py restore --target D:\restore\library_dw.db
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

```
RESTORE TEST - Library DW
==========================================================================================
run at 2026-12-18 21:51:04

TEST 1  full backup full_20261218_215105.db.gz.enc: 10,186,752 bytes -> 4,005,752 stored (gzip + AES), 2.11 s
        restore time 1.34 s; 20 tables compared (row counts + SHA-256 of content): IDENTICAL - PASS

TEST 2  point-in-time chain: full backup as of batch 1 + incremental incremental_20261218_215113.json.gz.enc (batches 2..2: {'fact_book_loan': 418, 'fact_digital_usage': 1254, 'fact_room_booking': 535})
        applied ['full_20261218_215110.db.gz.enc', 'incremental_20261218_215113.json.gz.enc']
        restore time 1.99 s; result vs live warehouse: IDENTICAL - PASS

TEST 3  corrupted backup file rejected before restore - PASS (tampered_full_20261218_215105.db.gz.enc: file checksum mismatch - backup corrupted)

TABLE FINGERPRINTS (rows, content hash) of the live warehouse
------------------------------------------------------------------------------------------
  dim_book                         152 rows  ee7acd9731514d57
  dim_booking_purpose                5 rows  bc4830e23049b66a
  dim_date                       1,826 rows  96c2b81d5bbf0e2b
  dim_department                     7 rows  dfc1d93ff185c4c6
  dim_resource                     152 rows  2a0aa19cce3f1c3a
  dim_room                          12 rows  33188ea77fc7c78d
  dim_student                      846 rows  cd3b60a7e063b078
  dim_time_slot                      9 rows  6eb73dc42450cb37
  dim_user_type                      4 rows  460835e1bc6e58ca
  etl_batch_log                      2 rows  33041fc67a634400
  etl_dq_metrics                    48 rows  41afa4d212982ed2
  etl_error_log                  2,084 rows  6fb40bffaedbff0a
  etl_watermark                      3 rows  d54bc6a30f59d5cb
  fact_book_loan                 9,365 rows  1bc710f8b1e4b438
  fact_digital_usage            23,286 rows  752695171862c94f
  fact_room_booking             10,494 rows  7157e9bff7fe1d73
  sec_app_user                       5 rows  2815a2c0b516cc64
  sec_role_permission                7 rows  8223199f251458b8
  sec_student_identity             845 rows  3da824d9f55ffe53
  sec_user_credential                5 rows  69263cd7f082145f

OVERALL: PASS
```

## 7. Scalability and growth
* The warehouse grows by about 15,000 fact rows per year. MySQL handles this easily; facts can be partitioned by
  year when they reach tens of millions of rows.
* Backups grow linearly. Incrementals stay small because they only contain new batches.
* A new library branch adds a dimension, not new tables to back up. The plan is unchanged.
