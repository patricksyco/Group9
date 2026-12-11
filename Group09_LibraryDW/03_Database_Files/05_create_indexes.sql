-- =====================================================================================
-- 05_create_indexes.sql
-- Index strategy
--   * Every fact foreign key is indexed -> fast star joins.
--   * Composite (date_key, department_key) indexes serve the most common pattern in the
--     business questions: "filter/group by time, then by department".
--   * Natural/business keys in dimensions are UNIQUE (declared in 03) - used by the ETL
--     lookups (natural key -> surrogate key).
--   * Date attributes used for slicing (year, quarter, month) are indexed in dim_date.
-- =====================================================================================
USE library_dw;   -- mysql-only

-- dim_date: hierarchy columns used in WHERE / GROUP BY
CREATE INDEX ix_date_year_quarter_month ON dim_date (year_num, quarter_num, month_num);
CREATE INDEX ix_date_month_label        ON dim_date (month_label);
CREATE INDEX ix_date_week               ON dim_date (iso_year, iso_week);

-- dim_student
CREATE INDEX ix_student_dept_level      ON dim_student (department_key, student_level);
CREATE INDEX ix_student_hash            ON dim_student (student_hash);

-- fact_book_loan
CREATE INDEX ix_loan_checkout_dept      ON fact_book_loan (checkout_date_key, department_key);
CREATE INDEX ix_loan_return_date        ON fact_book_loan (return_date_key);
CREATE INDEX ix_loan_student            ON fact_book_loan (student_key);
CREATE INDEX ix_loan_book               ON fact_book_loan (book_key);
CREATE INDEX ix_loan_dept               ON fact_book_loan (department_key);
CREATE INDEX ix_loan_open               ON fact_book_loan (is_returned, checkout_date_key);

-- fact_digital_usage
CREATE INDEX ix_dig_date_dept           ON fact_digital_usage (date_key, department_key);
CREATE INDEX ix_dig_dept                ON fact_digital_usage (department_key);
CREATE INDEX ix_dig_user_type           ON fact_digital_usage (user_type_key);
CREATE INDEX ix_dig_resource            ON fact_digital_usage (resource_key);

-- fact_room_booking
CREATE INDEX ix_room_date_dept          ON fact_room_booking (date_key, department_key);
CREATE INDEX ix_room_room_date          ON fact_room_booking (room_key, date_key);
CREATE INDEX ix_room_slot               ON fact_room_booking (time_slot_key);
CREATE INDEX ix_room_student            ON fact_room_booking (student_key);
CREATE INDEX ix_room_dept               ON fact_room_booking (department_key);

-- ETL control
CREATE INDEX ix_err_batch_rule          ON etl_error_log (batch_id, rule_id);
