-- =====================================================================================
-- 02_create_staging_tables.sql
-- STAGING AREA + ETL CONTROL TABLES
--
-- Staging tables are a raw "landing zone": every column is text, exactly as extracted
-- from the source (no cleansing).  This lets us (1) keep the original value for audit,
-- (2) profile data quality BEFORE transformation, and (3) re-run transformations
-- without re-extracting.  Staging is truncated at the start of each ETL batch.
--
-- Portable SQL: runs unchanged on MySQL 8 and SQLite 3 (statements marked
-- "mysql-only" are skipped by the SQLite demo runner).
-- =====================================================================================
USE library_dw;   -- mysql-only

DROP TABLE IF EXISTS stg_book_transactions;
DROP TABLE IF EXISTS stg_digital_usage;
DROP TABLE IF EXISTS stg_room_bookings;
DROP TABLE IF EXISTS stg_student_master;
DROP TABLE IF EXISTS stg_book_catalog;
DROP TABLE IF EXISTS stg_room_master;

-- Source 1: MySQL lending system, table book_transactions
CREATE TABLE stg_book_transactions (
    stg_row_id        INTEGER      NOT NULL PRIMARY KEY,   -- row number in the extract
    batch_id          INTEGER      NOT NULL,
    transaction_id    VARCHAR(50),
    student_id        VARCHAR(50),
    book_isbn         VARCHAR(50),
    checkout_date     VARCHAR(50),
    return_date       VARCHAR(50),
    department        VARCHAR(100),
    book_category     VARCHAR(100),
    extracted_at      DATETIME     DEFAULT CURRENT_TIMESTAMP
);

-- Source 2: Excel workbook digital_usage.xlsx (one row per sheet row)
CREATE TABLE stg_digital_usage (
    stg_row_id        INTEGER      NOT NULL PRIMARY KEY,
    batch_id          INTEGER      NOT NULL,
    sheet_name        VARCHAR(30)  NOT NULL,
    sheet_row         INTEGER      NOT NULL,
    usage_date        VARCHAR(50),
    user_type         VARCHAR(100),
    resource_type     VARCHAR(100),
    faculty           VARCHAR(100),
    resource_title    VARCHAR(255),
    download_count    VARCHAR(50),
    duration_minutes  VARCHAR(50),
    extracted_at      DATETIME     DEFAULT CURRENT_TIMESTAMP
);

-- Source 3: CSV export room_bookings.csv
CREATE TABLE stg_room_bookings (
    stg_row_id        INTEGER      NOT NULL PRIMARY KEY,
    batch_id          INTEGER      NOT NULL,
    booking_id        VARCHAR(50),
    room_number       VARCHAR(50),
    booking_date      VARCHAR(50),
    time_slot         VARCHAR(50),
    student_id        VARCHAR(50),
    duration_hours    VARCHAR(50),
    purpose           VARCHAR(100),
    extracted_at      DATETIME     DEFAULT CURRENT_TIMESTAMP
);

-- Reference (master) data
CREATE TABLE stg_student_master (
    student_id        VARCHAR(50),
    department        VARCHAR(100),
    level             VARCHAR(50),
    intake_year       VARCHAR(10),
    batch_id          INTEGER      NOT NULL
);

CREATE TABLE stg_book_catalog (
    isbn              VARCHAR(50),
    title             VARCHAR(255),
    book_category     VARCHAR(100),
    subject_dept      VARCHAR(100),
    batch_id          INTEGER      NOT NULL
);

CREATE TABLE stg_room_master (
    room_number       VARCHAR(50),
    floor_no          VARCHAR(10),
    capacity          VARCHAR(10),
    room_type         VARCHAR(50),
    has_projector     VARCHAR(5),
    has_whiteboard    VARCHAR(5),
    computers         VARCHAR(10),
    batch_id          INTEGER      NOT NULL
);

-- -------------------------------------------------------------------------------------
-- ETL control tables (NOT truncated - they keep the history of every run)
-- -------------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS etl_batch_log (
    batch_id          INTEGER      NOT NULL PRIMARY KEY,
    load_mode         VARCHAR(20)  NOT NULL,          -- FULL | INCREMENTAL
    started_at        DATETIME     NOT NULL,
    finished_at       DATETIME,
    status            VARCHAR(20)  NOT NULL,          -- RUNNING | SUCCESS | FAILED
    rows_extracted    INTEGER      DEFAULT 0,
    rows_loaded       INTEGER      DEFAULT 0,
    rows_rejected     INTEGER      DEFAULT 0,
    message           VARCHAR(1000)
);

CREATE TABLE IF NOT EXISTS etl_error_log (
    error_id          INTEGER      NOT NULL PRIMARY KEY,
    batch_id          INTEGER      NOT NULL,
    logged_at         DATETIME     NOT NULL,
    severity          VARCHAR(10)  NOT NULL,          -- ERROR (row rejected) | WARNING (row fixed)
    source_system     VARCHAR(30)  NOT NULL,
    source_record     VARCHAR(100),                   -- natural id or sheet!row
    column_name       VARCHAR(50),
    rule_id           VARCHAR(10)  NOT NULL,          -- links to transformation_rules.xlsx
    bad_value         VARCHAR(255),
    action_taken      VARCHAR(255)
);

CREATE TABLE IF NOT EXISTS etl_dq_metrics (
    batch_id          INTEGER      NOT NULL,
    source_system     VARCHAR(30)  NOT NULL,
    metric            VARCHAR(100) NOT NULL,
    before_value      DECIMAL(12,2),
    after_value       DECIMAL(12,2),
    PRIMARY KEY (batch_id, source_system, metric)
);

-- High-water marks used by incremental loads
CREATE TABLE IF NOT EXISTS etl_watermark (
    source_system     VARCHAR(30)  NOT NULL PRIMARY KEY,
    last_natural_id   INTEGER,                        -- TransactionID / BookingID
    last_event_date   DATE,                           -- digital usage date
    updated_at        DATETIME     NOT NULL
);
