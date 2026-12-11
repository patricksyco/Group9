-- =====================================================================================
-- 06_create_olap_views.sql
-- OLAP LAYER (ROLAP): views that present the galaxy schema as analysis-ready cubes.
--
--   v_library_usage      the integrated "library_usage_fact": all three services in one
--                        shape (service, date, department, level, activity, hours)
--   v_usage_cube         v_library_usage joined to the Date and Department hierarchies -
--                        the base for drill-down, roll-up, slice, dice and pivot queries
--   v_loan_detail        loans with all dimension attributes (pseudonymised student)
--   v_room_booking_detail / v_digital_usage_detail   likewise
-- =====================================================================================
USE library_dw;   -- mysql-only

DROP VIEW IF EXISTS v_usage_cube;
DROP VIEW IF EXISTS v_library_usage;
DROP VIEW IF EXISTS v_loan_detail;
DROP VIEW IF EXISTS v_digital_usage_detail;
DROP VIEW IF EXISTS v_room_booking_detail;

CREATE VIEW v_library_usage AS
SELECT 'Physical Loan'      AS service_type,
       f.checkout_date_key  AS date_key,
       f.department_key,
       s.student_level      AS user_level,
       f.loan_count         AS activity_count,
       CAST(NULL AS DECIMAL(10,2)) AS usage_hours
FROM fact_book_loan f
JOIN dim_student s ON s.student_key = f.student_key
UNION ALL
SELECT 'Digital Download',
       f.date_key,
       f.department_key,
       u.academic_level,
       f.download_count,
       f.reading_minutes_est / 60.0
FROM fact_digital_usage f
JOIN dim_user_type u ON u.user_type_key = f.user_type_key
UNION ALL
SELECT 'Room Booking',
       f.date_key,
       f.department_key,
       CASE WHEN f.is_walk_in = 1 THEN 'Walk-in' ELSE s.student_level END,
       f.booking_count,
       f.duration_hours
FROM fact_room_booking f
JOIN dim_student s ON s.student_key = f.student_key;

CREATE VIEW v_usage_cube AS
SELECT u.service_type,
       u.user_level,
       d.year_num, d.quarter_num, d.quarter_label, d.month_num, d.month_name, d.month_label,
       d.iso_year, d.iso_week, d.week_label, d.week_start_date,
       d.full_date, d.date_key, d.day_name, d.day_of_week, d.is_weekend, d.semester, d.is_exam_period,
       dp.department_code, dp.department_name, dp.school,
       u.activity_count, u.usage_hours
FROM v_library_usage u
JOIN dim_date d        ON d.date_key = u.date_key
JOIN dim_department dp ON dp.department_key = u.department_key;

CREATE VIEW v_loan_detail AS
SELECT f.transaction_id, d.full_date AS checkout_date, r.full_date AS return_date,
       d.year_num, d.quarter_label, d.month_label,
       dp.department_name, s.student_id_masked, s.student_level,
       b.isbn, b.title, b.book_category,
       f.loan_duration_days, f.is_returned, f.is_overdue
FROM fact_book_loan f
JOIN dim_date d        ON d.date_key = f.checkout_date_key
LEFT JOIN dim_date r   ON r.date_key = f.return_date_key
JOIN dim_department dp ON dp.department_key = f.department_key
JOIN dim_student s     ON s.student_key = f.student_key
JOIN dim_book b        ON b.book_key = f.book_key;

CREATE VIEW v_digital_usage_detail AS
SELECT d.full_date AS usage_date, d.year_num, d.quarter_label, d.month_label,
       dp.department_name, u.user_type_name, u.academic_level,
       r.resource_type, r.resource_title,
       f.download_count, f.reading_minutes, f.reading_minutes_est, f.is_reading_imputed
FROM fact_digital_usage f
JOIN dim_date d        ON d.date_key = f.date_key
JOIN dim_department dp ON dp.department_key = f.department_key
JOIN dim_user_type u   ON u.user_type_key = f.user_type_key
JOIN dim_resource r    ON r.resource_key = f.resource_key;

CREATE VIEW v_room_booking_detail AS
SELECT f.booking_id, d.full_date AS booking_date, d.year_num, d.quarter_label, d.month_label,
       d.week_label, d.day_name, d.day_of_week,
       rm.room_number, rm.room_type, rm.capacity, rm.has_projector, rm.computers,
       t.slot_label, t.start_hour, t.day_part, t.slot_precision,
       dp.department_name, s.student_id_masked, s.student_level, p.purpose_name,
       f.duration_hours, f.is_walk_in
FROM fact_room_booking f
JOIN dim_date d             ON d.date_key = f.date_key
JOIN dim_room rm            ON rm.room_key = f.room_key
JOIN dim_time_slot t        ON t.time_slot_key = f.time_slot_key
JOIN dim_department dp      ON dp.department_key = f.department_key
JOIN dim_student s          ON s.student_key = f.student_key
JOIN dim_booking_purpose p  ON p.purpose_key = f.purpose_key;
