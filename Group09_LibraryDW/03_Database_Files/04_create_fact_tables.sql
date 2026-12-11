-- =====================================================================================
-- 04_create_fact_tables.sql
-- FACT TABLES - one per business process (Kimball bus architecture).
-- Together with the conformed dimensions they form a GALAXY schema.
--
--   fact_book_loan       grain: one row per book checkout  (accumulating snapshot:
--                        the row is updated when the book is returned)
--   fact_digital_usage   grain: one row per source usage record
--                        (date x user type x department x resource)
--   fact_room_booking    grain: one row per (de-duplicated) room booking
-- =====================================================================================
USE library_dw;   -- mysql-only

DROP TABLE IF EXISTS fact_book_loan;
DROP TABLE IF EXISTS fact_digital_usage;
DROP TABLE IF EXISTS fact_room_booking;

CREATE TABLE fact_book_loan (
    loan_key            INTEGER      NOT NULL PRIMARY KEY,
    transaction_id      INTEGER      NOT NULL UNIQUE,      -- degenerate dimension
    checkout_date_key   INTEGER      NOT NULL,
    return_date_key     INTEGER,                           -- NULL = not returned yet
    student_key         INTEGER      NOT NULL,
    department_key      INTEGER      NOT NULL,
    book_key            INTEGER      NOT NULL,
    loan_count          TINYINT      NOT NULL DEFAULT 1,   -- additive measure
    loan_duration_days  SMALLINT,                          -- NULL while not returned
    is_returned         TINYINT      NOT NULL CHECK (is_returned IN (0,1)),
    is_overdue          TINYINT      NOT NULL CHECK (is_overdue IN (0,1)),   -- > 28 days
    batch_id            INTEGER      NOT NULL,
    CHECK (loan_duration_days IS NULL OR loan_duration_days >= 0),
    FOREIGN KEY (checkout_date_key) REFERENCES dim_date (date_key),
    FOREIGN KEY (return_date_key)   REFERENCES dim_date (date_key),
    FOREIGN KEY (student_key)       REFERENCES dim_student (student_key),
    FOREIGN KEY (department_key)    REFERENCES dim_department (department_key),
    FOREIGN KEY (book_key)          REFERENCES dim_book (book_key)
);

CREATE TABLE fact_digital_usage (
    usage_key               INTEGER      NOT NULL PRIMARY KEY,
    date_key                INTEGER      NOT NULL,
    department_key          INTEGER      NOT NULL,
    user_type_key           INTEGER      NOT NULL,
    resource_key            INTEGER      NOT NULL,
    download_count          INTEGER      NOT NULL CHECK (download_count > 0),
    reading_minutes         INTEGER,                       -- as recorded; NULL = not captured
    reading_minutes_est     DECIMAL(8,1) NOT NULL,         -- recorded value, else imputed average
    is_reading_imputed      TINYINT      NOT NULL CHECK (is_reading_imputed IN (0,1)),
    source_ref              VARCHAR(30)  NOT NULL,         -- sheet!row for lineage
    batch_id                INTEGER      NOT NULL,
    FOREIGN KEY (date_key)       REFERENCES dim_date (date_key),
    FOREIGN KEY (department_key) REFERENCES dim_department (department_key),
    FOREIGN KEY (user_type_key)  REFERENCES dim_user_type (user_type_key),
    FOREIGN KEY (resource_key)   REFERENCES dim_resource (resource_key)
);

CREATE TABLE fact_room_booking (
    booking_key         INTEGER      NOT NULL PRIMARY KEY,
    booking_id          INTEGER      NOT NULL UNIQUE,      -- degenerate dimension
    date_key            INTEGER      NOT NULL,
    room_key            INTEGER      NOT NULL,
    time_slot_key       INTEGER      NOT NULL,
    student_key         INTEGER      NOT NULL,             -- 0 = walk-in / unknown
    department_key      INTEGER      NOT NULL,
    purpose_key         INTEGER      NOT NULL,
    booking_count       TINYINT      NOT NULL DEFAULT 1,
    duration_hours      DECIMAL(4,1) NOT NULL CHECK (duration_hours > 0 AND duration_hours <= 12),
    is_walk_in          TINYINT      NOT NULL CHECK (is_walk_in IN (0,1)),
    batch_id            INTEGER      NOT NULL,
    FOREIGN KEY (date_key)       REFERENCES dim_date (date_key),
    FOREIGN KEY (room_key)       REFERENCES dim_room (room_key),
    FOREIGN KEY (time_slot_key)  REFERENCES dim_time_slot (time_slot_key),
    FOREIGN KEY (student_key)    REFERENCES dim_student (student_key),
    FOREIGN KEY (department_key) REFERENCES dim_department (department_key),
    FOREIGN KEY (purpose_key)    REFERENCES dim_booking_purpose (purpose_key)
);
