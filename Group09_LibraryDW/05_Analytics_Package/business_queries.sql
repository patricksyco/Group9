-- =====================================================================================
-- business_queries.sql  -  University Library Analytics: business intelligence queries
--
-- 25 queries answering the 13 business questions of the brief (Level 1, 2, 3) plus the
-- questions of section 2 (undergraduate vs graduate, digital vs physical, room
-- popularity) and the operational metrics used by the dashboards.
--
-- Portable SQL: runs unchanged on MySQL 8 and SQLite 3.35+ (window functions, CTEs,
-- SQRT).  No vendor date functions are needed: every time attribute is pre-computed in
-- dim_date, which is the point of a date dimension.
--
-- Each query starts with a header line "-- @Qnn | title" so that run_analytics.py can
-- execute them one by one and write each result to query_results.xlsx.
-- =====================================================================================


-- @Q01 | Monthly usage trends - physical loans vs digital downloads vs room bookings (MoM %)
-- Business Q1. Aggregation + time series + LAG() for month-over-month change.
WITH monthly AS (
    SELECT month_label,
           SUM(CASE WHEN service_type = 'Physical Loan'    THEN activity_count ELSE 0 END) AS physical_loans,
           SUM(CASE WHEN service_type = 'Digital Download' THEN activity_count ELSE 0 END) AS digital_downloads,
           SUM(CASE WHEN service_type = 'Room Booking'     THEN activity_count ELSE 0 END) AS room_bookings
    FROM v_usage_cube
    GROUP BY month_label
)
SELECT month_label,
       physical_loans,
       ROUND(100.0 * (physical_loans - LAG(physical_loans) OVER (ORDER BY month_label))
             / LAG(physical_loans) OVER (ORDER BY month_label), 1)       AS loans_mom_pct,
       digital_downloads,
       ROUND(100.0 * (digital_downloads - LAG(digital_downloads) OVER (ORDER BY month_label))
             / LAG(digital_downloads) OVER (ORDER BY month_label), 1)    AS downloads_mom_pct,
       room_bookings,
       ROUND(100.0 * (room_bookings - LAG(room_bookings) OVER (ORDER BY month_label))
             / LAG(room_bookings) OVER (ORDER BY month_label), 1)        AS bookings_mom_pct
FROM monthly
ORDER BY month_label;


-- @Q02 | Department ranking by total library resource usage
-- Business Q2. Joins the three facts through the conformed department dimension.
-- Different services have different units, so we rank on the total AND on usage per
-- registered student (fairer to small departments).
WITH usage AS (
    SELECT department_name,
           SUM(CASE WHEN service_type = 'Physical Loan'    THEN activity_count ELSE 0 END) AS loans,
           SUM(CASE WHEN service_type = 'Digital Download' THEN activity_count ELSE 0 END) AS downloads,
           SUM(CASE WHEN service_type = 'Room Booking'     THEN activity_count ELSE 0 END) AS room_bookings,
           SUM(activity_count) AS total_activity
    FROM v_usage_cube
    WHERE department_code <> 'UNK'
    GROUP BY department_name
),
students AS (
    SELECT dp.department_name, COUNT(*) AS registered_students
    FROM dim_student s JOIN dim_department dp ON dp.department_key = s.department_key
    WHERE s.is_current = 1 AND s.record_source = 'REGISTRAR'
    GROUP BY dp.department_name
)
SELECT RANK() OVER (ORDER BY u.total_activity DESC)                         AS usage_rank,
       u.department_name, u.loans, u.downloads, u.room_bookings, u.total_activity,
       ROUND(100.0 * u.total_activity / SUM(u.total_activity) OVER (), 1)   AS share_pct,
       s.registered_students,
       ROUND(1.0 * u.total_activity / s.registered_students, 1)             AS activity_per_student,
       RANK() OVER (ORDER BY 1.0 * u.total_activity / s.registered_students DESC) AS per_student_rank
FROM usage u
JOIN students s ON s.department_name = u.department_name
ORDER BY usage_rank;


-- @Q03 | Peak times - room bookings by day of week and part of day (heat map)
-- Business Q3. Two-dimensional aggregation over dim_date x dim_time_slot.
SELECT d.day_of_week, d.day_name,
       SUM(CASE WHEN t.day_part = 'Morning'   THEN f.booking_count ELSE 0 END) AS morning,
       SUM(CASE WHEN t.day_part = 'Afternoon' THEN f.booking_count ELSE 0 END) AS afternoon,
       SUM(CASE WHEN t.day_part = 'Evening'   THEN f.booking_count ELSE 0 END) AS evening,
       SUM(f.booking_count)                                                    AS total_bookings,
       RANK() OVER (ORDER BY SUM(f.booking_count) DESC)                        AS busiest_day_rank
FROM fact_room_booking f
JOIN dim_date d      ON d.date_key = f.date_key
JOIN dim_time_slot t ON t.time_slot_key = f.time_slot_key
GROUP BY d.day_of_week, d.day_name
ORDER BY d.day_of_week;


-- @Q04 | Peak hours - bookings per 2-hour time slot (bookings with an exact slot only)
-- Business Q3 (hour level). 'Morning'/'AM'-type records cannot be placed on an hour and
-- are reported in Q03 at day-part level instead.
SELECT t.slot_label, t.day_part,
       COUNT(*)                                             AS bookings,
       ROUND(SUM(f.duration_hours), 1)                      AS booked_hours,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)   AS share_pct,
       RANK() OVER (ORDER BY COUNT(*) DESC)                 AS slot_rank
FROM fact_room_booking f
JOIN dim_time_slot t ON t.time_slot_key = f.time_slot_key
WHERE t.slot_precision = '2-hour'
GROUP BY t.slot_label, t.day_part, t.start_hour
ORDER BY t.start_hour;


-- @Q05 | Top 10 most borrowed books
-- Business Q4 (physical). Ranking query.
SELECT RANK() OVER (ORDER BY COUNT(*) DESC) AS book_rank,
       b.title, b.book_category, b.subject_area, b.isbn,
       COUNT(*)                              AS times_borrowed,
       COUNT(DISTINCT f.student_key)         AS distinct_borrowers,
       ROUND(AVG(f.loan_duration_days), 1)   AS avg_loan_days
FROM fact_book_loan f
JOIN dim_book b ON b.book_key = f.book_key
GROUP BY b.book_key, b.title, b.book_category, b.subject_area, b.isbn
ORDER BY times_borrowed DESC, b.title
LIMIT 10;


-- @Q06 | Top 10 most downloaded journals
-- Business Q4 (digital).
SELECT RANK() OVER (ORDER BY SUM(f.download_count) DESC) AS journal_rank,
       r.resource_title,
       SUM(f.download_count)                  AS downloads,
       COUNT(DISTINCT f.department_key)       AS departments_using,
       ROUND(AVG(f.reading_minutes), 1)       AS avg_recorded_reading_min
FROM fact_digital_usage f
JOIN dim_resource r ON r.resource_key = f.resource_key
WHERE r.resource_type = 'Journal'
GROUP BY r.resource_key, r.resource_title
ORDER BY downloads DESC
LIMIT 10;


-- @Q07 | Efficiency - average loan duration by department and book category
-- Business Q5. AVG / MIN / MAX on returned loans only (open loans have no duration yet).
SELECT dp.department_name, b.book_category,
       COUNT(*)                                       AS returned_loans,
       ROUND(AVG(f.loan_duration_days), 1)            AS avg_loan_days,
       MIN(f.loan_duration_days)                      AS min_days,
       MAX(f.loan_duration_days)                      AS max_days,
       ROUND(100.0 * SUM(f.is_overdue) / COUNT(*), 1) AS overdue_pct
FROM fact_book_loan f
JOIN dim_department dp ON dp.department_key = f.department_key
JOIN dim_book b        ON b.book_key = f.book_key
WHERE f.is_returned = 1
GROUP BY dp.department_name, b.book_category
ORDER BY dp.department_name, b.book_category;


-- @Q08 | DRILL-DOWN level 1 - usage by YEAR
-- Business Q6. (The brief says "revenue"; the library has no revenue, so the measure is
-- usage volume.)  Start of the Year > Quarter > Month > Day path.
SELECT year_num,
       SUM(CASE WHEN service_type = 'Physical Loan'    THEN activity_count ELSE 0 END) AS physical_loans,
       SUM(CASE WHEN service_type = 'Digital Download' THEN activity_count ELSE 0 END) AS digital_downloads,
       SUM(CASE WHEN service_type = 'Room Booking'     THEN activity_count ELSE 0 END) AS room_bookings
FROM v_usage_cube
GROUP BY year_num
ORDER BY year_num;


-- @Q09 | DRILL-DOWN level 2 - 2025 by QUARTER
SELECT quarter_label,
       SUM(CASE WHEN service_type = 'Physical Loan'    THEN activity_count ELSE 0 END) AS physical_loans,
       SUM(CASE WHEN service_type = 'Digital Download' THEN activity_count ELSE 0 END) AS digital_downloads,
       SUM(CASE WHEN service_type = 'Room Booking'     THEN activity_count ELSE 0 END) AS room_bookings
FROM v_usage_cube
WHERE year_num = 2025
GROUP BY quarter_label
ORDER BY quarter_label;


-- @Q10 | DRILL-DOWN level 3 - 2025-Q2 by MONTH
SELECT month_label, month_name,
       SUM(CASE WHEN service_type = 'Physical Loan'    THEN activity_count ELSE 0 END) AS physical_loans,
       SUM(CASE WHEN service_type = 'Digital Download' THEN activity_count ELSE 0 END) AS digital_downloads,
       SUM(CASE WHEN service_type = 'Room Booking'     THEN activity_count ELSE 0 END) AS room_bookings
FROM v_usage_cube
WHERE year_num = 2025 AND quarter_num = 2
GROUP BY month_label, month_name
ORDER BY month_label;


-- @Q11 | DRILL-DOWN level 4 - May 2025 by DAY
SELECT full_date, day_name, is_exam_period,
       SUM(CASE WHEN service_type = 'Physical Loan'    THEN activity_count ELSE 0 END) AS physical_loans,
       SUM(CASE WHEN service_type = 'Digital Download' THEN activity_count ELSE 0 END) AS digital_downloads,
       SUM(CASE WHEN service_type = 'Room Booking'     THEN activity_count ELSE 0 END) AS room_bookings
FROM v_usage_cube
WHERE month_label = '2025-05'
GROUP BY full_date, day_name, is_exam_period
ORDER BY full_date;


-- @Q12 | ROLL-UP - daily room bookings aggregated to WEEK and MONTH (2025)
-- Business Q7. Day -> Week -> Month hierarchy.  Each row is a week; the monthly totals
-- are rolled up with a window SUM (same result as GROUP BY ... WITH ROLLUP in MySQL).
WITH daily AS (
    SELECT d.full_date, d.week_label, d.week_start_date, d.month_label, COUNT(*) AS bookings,
           SUM(f.duration_hours) AS hours
    FROM fact_room_booking f JOIN dim_date d ON d.date_key = f.date_key
    WHERE d.year_num = 2025
    GROUP BY d.full_date, d.week_label, d.week_start_date, d.month_label
),
weekly AS (
    SELECT week_label, MIN(week_start_date) AS week_start, MIN(month_label) AS month_label,
           COUNT(*) AS days_with_bookings, SUM(bookings) AS week_bookings, ROUND(SUM(hours), 1) AS week_hours
    FROM daily
    GROUP BY week_label
)
SELECT w.week_label, w.week_start, w.month_label, w.days_with_bookings,
       w.week_bookings, w.week_hours,
       ROUND(1.0 * w.week_bookings / w.days_with_bookings, 1)          AS avg_daily_bookings,
       SUM(w.week_bookings) OVER (PARTITION BY w.month_label)          AS month_bookings_rollup,
       SUM(w.week_bookings) OVER ()                                    AS year_bookings_rollup
FROM weekly w
ORDER BY w.week_label;


-- @Q13 | SLICE - Q1 2024 only, usage by department and service
-- Business Q8. One dimension (time) fixed to a single member: 2024-Q1.
SELECT department_name,
       SUM(CASE WHEN service_type = 'Physical Loan'    THEN activity_count ELSE 0 END) AS physical_loans,
       SUM(CASE WHEN service_type = 'Digital Download' THEN activity_count ELSE 0 END) AS digital_downloads,
       SUM(CASE WHEN service_type = 'Room Booking'     THEN activity_count ELSE 0 END) AS room_bookings,
       SUM(activity_count)                                                             AS total
FROM v_usage_cube
WHERE quarter_label = '2024-Q1'
GROUP BY department_name
ORDER BY total DESC;


-- @Q14 | DICE - Engineering x digital downloads x March (both years), by user type and resource type
-- Business Q9. Several dimensions restricted at once -> a sub-cube.
SELECT d.year_num, u.user_type_name, r.resource_type,
       SUM(f.download_count)             AS downloads,
       COUNT(DISTINCT f.resource_key)    AS distinct_titles,
       ROUND(AVG(f.reading_minutes_est), 1) AS avg_reading_min
FROM fact_digital_usage f
JOIN dim_date d        ON d.date_key = f.date_key
JOIN dim_department dp ON dp.department_key = f.department_key
JOIN dim_user_type u   ON u.user_type_key = f.user_type_key
JOIN dim_resource r    ON r.resource_key = f.resource_key
WHERE dp.department_name = 'Engineering'
  AND d.month_num = 3
  AND u.user_type_name IN ('Student', 'Graduate Student')
GROUP BY d.year_num, u.user_type_name, r.resource_type
ORDER BY d.year_num, u.user_type_name, downloads DESC;


-- @Q15 | PIVOT - resource types (digital and physical) across departments, matrix format
-- Business Q10. Rows = departments, columns = resource types.
SELECT dp.department_name,
       SUM(CASE WHEN x.resource = 'E-book'             THEN x.qty ELSE 0 END) AS ebook_downloads,
       SUM(CASE WHEN x.resource = 'Journal'            THEN x.qty ELSE 0 END) AS journal_downloads,
       SUM(CASE WHEN x.resource = 'Article'            THEN x.qty ELSE 0 END) AS article_downloads,
       SUM(CASE WHEN x.resource = 'Textbook'           THEN x.qty ELSE 0 END) AS textbook_loans,
       SUM(CASE WHEN x.resource = 'Reference'          THEN x.qty ELSE 0 END) AS reference_loans,
       SUM(CASE WHEN x.resource = 'Research Monograph' THEN x.qty ELSE 0 END) AS monograph_loans,
       SUM(CASE WHEN x.resource = 'Fiction'            THEN x.qty ELSE 0 END) AS fiction_loans,
       SUM(x.qty)                                                             AS total
FROM (
    SELECT f.department_key, r.resource_type AS resource, f.download_count AS qty
    FROM fact_digital_usage f JOIN dim_resource r ON r.resource_key = f.resource_key
    UNION ALL
    SELECT f.department_key, b.book_category, f.loan_count
    FROM fact_book_loan f JOIN dim_book b ON b.book_key = f.book_key
) x
JOIN dim_department dp ON dp.department_key = x.department_key
WHERE dp.department_code <> 'UNK'
GROUP BY dp.department_name
ORDER BY total DESC;


-- @Q16 | Undergraduate vs graduate usage patterns
-- Section 2 question. Per-student intensity, so the smaller graduate group is comparable.
WITH lvl AS (
    SELECT student_level, COUNT(*) AS students
    FROM dim_student WHERE is_current = 1 AND record_source = 'REGISTRAR' GROUP BY student_level
),
loans AS (
    SELECT s.student_level, COUNT(*) AS loans, AVG(f.loan_duration_days) AS avg_days
    FROM fact_book_loan f JOIN dim_student s ON s.student_key = f.student_key GROUP BY s.student_level
),
rooms AS (
    SELECT s.student_level, COUNT(*) AS bookings, AVG(f.duration_hours) AS avg_hours,
           AVG(CASE WHEN p.is_collaborative = 1 THEN 1.0 ELSE 0.0 END) AS collab_share
    FROM fact_room_booking f
    JOIN dim_student s ON s.student_key = f.student_key
    JOIN dim_booking_purpose p ON p.purpose_key = f.purpose_key
    GROUP BY s.student_level
),
digital AS (
    SELECT CASE u.academic_level WHEN 'Undergraduate' THEN 'Undergraduate' ELSE 'Graduate' END AS student_level,
           SUM(f.download_count) AS downloads,
           SUM(CASE WHEN r.resource_type = 'Journal' THEN f.download_count ELSE 0 END) AS journal_downloads
    FROM fact_digital_usage f
    JOIN dim_user_type u ON u.user_type_key = f.user_type_key
    JOIN dim_resource r  ON r.resource_key = f.resource_key
    WHERE u.academic_level IN ('Undergraduate', 'Graduate')
    GROUP BY CASE u.academic_level WHEN 'Undergraduate' THEN 'Undergraduate' ELSE 'Graduate' END
)
SELECT l.student_level, l.students,
       lo.loans, ROUND(1.0 * lo.loans / l.students, 2)            AS loans_per_student,
       ROUND(lo.avg_days, 1)                                      AS avg_loan_days,
       ro.bookings, ROUND(1.0 * ro.bookings / l.students, 2)      AS bookings_per_student,
       ROUND(ro.avg_hours, 2)                                     AS avg_booking_hours,
       ROUND(100 * ro.collab_share, 1)                            AS collaborative_booking_pct,
       dg.downloads, ROUND(1.0 * dg.downloads / l.students, 1)    AS downloads_per_student,
       ROUND(100.0 * dg.journal_downloads / dg.downloads, 1)      AS journal_share_pct
FROM lvl l
JOIN loans lo  ON lo.student_level = l.student_level
JOIN rooms ro  ON ro.student_level = l.student_level
JOIN digital dg ON dg.student_level = l.student_level
ORDER BY l.student_level DESC;


-- @Q17 | Are digital resources replacing physical books? - year-to-date comparison
-- Section 2 question. The latest year is incomplete, so every year is compared over the
-- same months (January up to the last loaded month).  Digital share and growth vs last year.
WITH last_m AS (
    SELECT MAX(month_num) AS m FROM v_usage_cube
    WHERE year_num = (SELECT MAX(year_num) FROM v_usage_cube)
),
y AS (
    SELECT c.year_num,
           SUM(CASE WHEN c.service_type = 'Physical Loan'    THEN c.activity_count ELSE 0 END) AS physical_loans,
           SUM(CASE WHEN c.service_type = 'Digital Download' THEN c.activity_count ELSE 0 END) AS digital_downloads
    FROM v_usage_cube c CROSS JOIN last_m
    WHERE c.month_num <= last_m.m
    GROUP BY c.year_num
)
SELECT year_num, physical_loans, digital_downloads,
       ROUND(1.0 * digital_downloads / physical_loans, 1)                                           AS downloads_per_loan,
       ROUND(100.0 * (physical_loans - LAG(physical_loans) OVER (ORDER BY year_num))
             / LAG(physical_loans) OVER (ORDER BY year_num), 1)                                     AS loans_yoy_pct,
       ROUND(100.0 * (digital_downloads - LAG(digital_downloads) OVER (ORDER BY year_num))
             / LAG(digital_downloads) OVER (ORDER BY year_num), 1)                                  AS downloads_yoy_pct
FROM y
ORDER BY year_num;


-- @Q18 | Which study rooms are most popular - and why?
-- Section 2 question. Popularity joined with room attributes (capacity, equipment) and
-- utilisation = booked hours / hours available (12 h x opening days).
WITH open_days AS (
    SELECT COUNT(DISTINCT date_key) AS n FROM fact_room_booking
)
SELECT RANK() OVER (ORDER BY COUNT(*) DESC)                        AS popularity_rank,
       rm.room_number, rm.room_type, rm.capacity, rm.has_projector, rm.computers,
       COUNT(*)                                                    AS bookings,
       ROUND(SUM(f.duration_hours), 1)                             AS booked_hours,
       ROUND(100.0 * SUM(f.duration_hours) / (12 * o.n), 1)        AS utilisation_pct,
       ROUND(100.0 * AVG(CASE WHEN p.is_collaborative = 1 THEN 1.0 ELSE 0 END), 1) AS collaborative_pct,
       ROUND(AVG(f.duration_hours), 2)                             AS avg_hours_per_booking
FROM fact_room_booking f
JOIN dim_room rm ON rm.room_key = f.room_key
JOIN dim_booking_purpose p ON p.purpose_key = f.purpose_key
CROSS JOIN open_days o
GROUP BY rm.room_number, rm.room_type, rm.capacity, rm.has_projector, rm.computers, o.n
ORDER BY bookings DESC;


-- @Q19 | ADVANCED - correlation: do students who borrow more also book rooms more? (student level)
-- Bonus Q11. Pearson r computed in SQL. Digital usage carries no StudentID in the source,
-- so at student level we correlate loans with room bookings; Q20 covers loans vs downloads.
WITH per_student AS (
    SELECT s.student_key,
           (SELECT COUNT(*) FROM fact_book_loan f    WHERE f.student_key = s.student_key) AS x,
           (SELECT COUNT(*) FROM fact_room_booking f WHERE f.student_key = s.student_key) AS y
    FROM dim_student s
    WHERE s.student_key <> 0 AND s.is_current = 1
)
SELECT COUNT(*)                         AS students,
       ROUND(AVG(x), 2)                 AS avg_loans,
       ROUND(AVG(y), 2)                 AS avg_room_bookings,
       ROUND((AVG(x * y) - AVG(x) * AVG(y))
             / (SQRT(AVG(x * x) - AVG(x) * AVG(x)) * SQRT(AVG(y * y) - AVG(y) * AVG(y))), 3) AS pearson_r
FROM per_student;


-- @Q20 | ADVANCED - correlation: loans vs journal downloads (department x month)
-- Bonus Q11. The finest common grain of the two facts is department-month.
WITH l AS (
    SELECT f.department_key, d.month_label, COUNT(*) AS loans
    FROM fact_book_loan f JOIN dim_date d ON d.date_key = f.checkout_date_key
    GROUP BY f.department_key, d.month_label
),
j AS (
    SELECT f.department_key, d.month_label, SUM(f.download_count) AS journals
    FROM fact_digital_usage f
    JOIN dim_date d ON d.date_key = f.date_key
    JOIN dim_resource r ON r.resource_key = f.resource_key
    WHERE r.resource_type = 'Journal'
    GROUP BY f.department_key, d.month_label
),
p AS (
    SELECT l.loans * 1.0 AS x, j.journals * 1.0 AS y
    FROM l JOIN j ON j.department_key = l.department_key AND j.month_label = l.month_label
    WHERE l.department_key <> 0
)
SELECT COUNT(*) AS dept_months,
       ROUND((AVG(x * y) - AVG(x) * AVG(y))
             / (SQRT(AVG(x * x) - AVG(x) * AVG(x)) * SQRT(AVG(y * y) - AVG(y) * AVG(y))), 3) AS pearson_r
FROM p;


-- @Q21 | ADVANCED - forecast inputs: linear trend of monthly usage per service
-- Bonus Q12. Least-squares slope/intercept in SQL (t = month index). run_analytics.py
-- adds monthly seasonal indices to produce the 6-month forecast.
WITH m AS (
    SELECT service_type, month_label, SUM(activity_count) AS y
    FROM v_usage_cube GROUP BY service_type, month_label
),
t AS (
    SELECT service_type, month_label, y,
           ROW_NUMBER() OVER (PARTITION BY service_type ORDER BY month_label) * 1.0 AS x
    FROM m
)
SELECT service_type, COUNT(*) AS months,
       ROUND((COUNT(*) * SUM(x * y) - SUM(x) * SUM(y)) / (COUNT(*) * SUM(x * x) - SUM(x) * SUM(x)), 2) AS slope_per_month,
       ROUND(AVG(y) - (COUNT(*) * SUM(x * y) - SUM(x) * SUM(y)) / (COUNT(*) * SUM(x * x) - SUM(x) * SUM(x)) * AVG(x), 1) AS intercept,
       ROUND(AVG(y), 1) AS avg_monthly
FROM t
GROUP BY service_type;


-- @Q22 | ADVANCED - anomaly detection: weekly digital usage vs the same week in other years
-- Bonus Q13. Library usage is strongly seasonal (exams, vacations), so each ISO week is
-- compared with the SAME week of the other years, after scaling by the year-over-year
-- growth of the service.  Ratio < 0.5 = DROP, > 2.0 = SPIKE.
-- Finds the July-2025 e-resource platform outage.
WITH w AS (
    SELECT d.iso_year, d.iso_week, d.week_label, MIN(d.week_start_date) AS week_start,
           COUNT(*) AS sessions, SUM(f.download_count) AS downloads
    FROM fact_digital_usage f JOIN dim_date d ON d.date_key = f.date_key
    GROUP BY d.iso_year, d.iso_week, d.week_label
),
yr AS (                                   -- average weekly sessions per year (growth factor)
    SELECT iso_year, AVG(sessions * 1.0) AS year_avg FROM w GROUP BY iso_year
),
cmp AS (
    SELECT a.week_label, a.week_start, a.sessions, a.downloads,
           AVG(b.sessions * ya.year_avg / yb.year_avg) AS expected_sessions
    FROM w a
    JOIN yr ya ON ya.iso_year = a.iso_year
    JOIN w b   ON b.iso_week = a.iso_week AND b.iso_year <> a.iso_year
    JOIN yr yb ON yb.iso_year = b.iso_year
    WHERE a.week_start > (SELECT MIN(week_start) FROM w)          -- skip partial first/last weeks
      AND a.week_start < (SELECT MAX(week_start) FROM w)
    GROUP BY a.week_label, a.week_start, a.sessions, a.downloads
)
SELECT week_label, week_start, sessions, downloads, ROUND(expected_sessions, 1) AS expected_sessions,
       ROUND(sessions / expected_sessions, 2) AS ratio,
       CASE WHEN sessions < 0.5 * expected_sessions THEN 'DROP'
            WHEN sessions > 2.0 * expected_sessions THEN 'SPIKE' END AS flag
FROM cmp
ORDER BY week_label;


-- @Q23 | ADVANCED - anomaly detection: rooms with a sudden drop in monthly bookings
-- Bonus Q13. Each room-month is compared with the same room in the same calendar month of
-- the other years (seasonality-aware baseline). Flags falls of more than 75 %.
WITH months AS (
    SELECT DISTINCT year_num, month_num, month_label FROM dim_date
    WHERE date_key BETWEEN (SELECT MIN(date_key) FROM fact_room_booking)
                       AND (SELECT MAX(date_key) FROM fact_room_booking)
),
rm AS (
    SELECT r.room_number, m.year_num, m.month_num, m.month_label, COUNT(f.booking_key) AS bookings
    FROM dim_room r
    CROSS JOIN months m
    LEFT JOIN fact_room_booking f ON f.room_key = r.room_key
         AND f.date_key BETWEEN m.year_num * 10000 + m.month_num * 100 + 1
                            AND m.year_num * 10000 + m.month_num * 100 + 31
    GROUP BY r.room_number, m.year_num, m.month_num, m.month_label
),
cmp AS (
    SELECT a.room_number, a.month_label, a.bookings, AVG(b.bookings * 1.0) AS baseline
    FROM rm a
    JOIN rm b ON b.room_number = a.room_number AND b.month_num = a.month_num AND b.year_num <> a.year_num
    GROUP BY a.room_number, a.month_label, a.bookings
)
SELECT room_number, month_label, bookings, ROUND(baseline, 1) AS same_month_other_years,
       ROUND(100.0 * (bookings - baseline) / baseline, 1) AS change_pct, 'DROP' AS flag
FROM cmp
WHERE baseline >= 12 AND bookings < 0.25 * baseline
ORDER BY change_pct;


-- @Q24 | OPERATIONAL - books currently on loan and overdue, by department
-- Supports the Operational dashboard. Loans with no return date are flagged "Not Returned".
SELECT dp.department_name,
       SUM(CASE WHEN f.is_returned = 0 THEN 1 ELSE 0 END)                     AS on_loan_now,
       SUM(CASE WHEN f.is_returned = 0 AND f.is_overdue = 1 THEN 1 ELSE 0 END) AS not_returned_overdue,
       ROUND(100.0 * SUM(CASE WHEN f.is_returned = 0 AND f.is_overdue = 1 THEN 1 ELSE 0 END)
             / SUM(CASE WHEN f.is_returned = 0 THEN 1 ELSE 0 END), 1)          AS overdue_share_pct,
       MIN(CASE WHEN f.is_returned = 0 THEN d.full_date END)                  AS oldest_open_checkout
FROM fact_book_loan f
JOIN dim_department dp ON dp.department_key = f.department_key
JOIN dim_date d        ON d.date_key = f.checkout_date_key
GROUP BY dp.department_name
ORDER BY not_returned_overdue DESC;


-- @Q25 | EXECUTIVE KPIs - current year-to-date vs same period last year
-- Supports the Executive dashboard.
WITH bounds AS (
    SELECT MAX(year_num) AS last_year,
           (SELECT MAX(month_num) FROM v_usage_cube WHERE year_num = (SELECT MAX(year_num) FROM v_usage_cube)) AS last_month
    FROM v_usage_cube
)
SELECT CASE WHEN c.year_num = b.last_year THEN 'current_ytd' ELSE 'previous_ytd' END AS period,
       c.year_num,
       SUM(CASE WHEN c.service_type = 'Physical Loan'    THEN c.activity_count ELSE 0 END) AS physical_loans,
       SUM(CASE WHEN c.service_type = 'Digital Download' THEN c.activity_count ELSE 0 END) AS digital_downloads,
       SUM(CASE WHEN c.service_type = 'Room Booking'     THEN c.activity_count ELSE 0 END) AS room_bookings,
       ROUND(SUM(CASE WHEN c.service_type = 'Room Booking'     THEN c.usage_hours ELSE 0 END), 0) AS room_hours,
       ROUND(SUM(CASE WHEN c.service_type = 'Digital Download' THEN c.usage_hours ELSE 0 END), 0) AS est_reading_hours
FROM v_usage_cube c CROSS JOIN bounds b
WHERE c.year_num >= b.last_year - 1 AND c.month_num <= b.last_month
GROUP BY CASE WHEN c.year_num = b.last_year THEN 'current_ytd' ELSE 'previous_ytd' END, c.year_num
ORDER BY c.year_num;
