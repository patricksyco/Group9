<p><img src="rp_huye_logo.png" width="640" height="87"></p>

<div class="cover-title">OLAP Operations Demonstration</div>

<div class="cover-sub">Cube design, drill-down, roll-up, slice, dice, pivot - with SQL, results and charts</div>

<div class="cover-meta"><b>Project:</b> University Library Analytics Data Warehouse<br/><b>Course:</b> Data Mining and Data Warehousing - FA1 Group Work<br/><b>Institution:</b> Rwanda Polytechnic - Huye College<br/><b>Group:</b> Group 9<br/><b>Date:</b> December 2026</div>

<table><tr><th>#</th><th>Name</th><th>Reg. number</th><th>Role</th></tr><tr><td>1</td><td><b>HAKIZIMANA Daniel</b></td><td>26RP00437</td><td>Data Architect & Database Designer</td></tr><tr><td>2</td><td><b>MUHIZI SHYAKA Patrick</b></td><td>26RP20491</td><td>ETL Specialist & Data Quality Manager</td></tr><tr><td>3</td><td><b>NIKUZWE Marie Mercie</b></td><td>26RP00265</td><td>Analytics, Reporting & Security Lead</td></tr></table>


<br clear="all" style="page-break-before: always">


# OLAP operations demonstration
## 1. The cube
The warehouse is queried as a **ROLAP cube**: relational star schemas, with the cube presented by the view
`v_usage_cube` (all three services) and by the fact tables directly.

| Cube element | Members / levels |
|---|---|
| Time dimension | Year > Quarter > Month > Day  and  Year > ISO week > Day (dim_date) |
| Organisation dimension | School > Department (dim_department) |
| User dimension | User level: Undergraduate, Graduate, Academic/Support staff, Walk-in |
| Service dimension | Physical Loan, Digital Download, Room Booking |
| Resource / Room / Time slot | Book category, resource type, room type, part of day > 2-hour slot |
| Measures | activity_count (SUM), usage_hours (SUM), loan_duration_days (AVG), download_count (SUM) |

All results below were produced by `run_analytics.py` against the loaded warehouse
(full results: `query_results.xlsx`).


<br clear="all" style="page-break-before: always">


## 2. Drill-down: Year > Quarter > Month > Day (Q08-Q11)
Start at the top of the time hierarchy and open one member at a time: year 2025 -> its quarters -> Q2 -> its months ->
May -> its days. Each step adds one level of the hierarchy to `GROUP BY` and filters on the member opened.

```sql
SELECT quarter_label,
       SUM(CASE WHEN service_type = 'Physical Loan'    THEN activity_count ELSE 0 END) AS physical_loans,
       SUM(CASE WHEN service_type = 'Digital Download' THEN activity_count ELSE 0 END) AS digital_downloads,
       SUM(CASE WHEN service_type = 'Room Booking'     THEN activity_count ELSE 0 END) AS room_bookings
FROM v_usage_cube
WHERE year_num = 2025
GROUP BY quarter_label
ORDER BY quarter_label;
```

**Year** (Q08)
| year_num | physical_loans | digital_downloads | room_bookings |
|---|---|---|---|
| 2024 | 3649 | 33,252 | 3327 |
| 2025 | 3158 | 46,030 | 3566 |
| 2026 | 2558 | 56,732 | 3601 |

**2025 by quarter** (Q09)
| quarter_label | physical_loans | digital_downloads | room_bookings |
|---|---|---|---|
| 2025-Q1 | 856 | 12,353 | 941 |
| 2025-Q2 | 970 | 13,919 | 1035 |
| 2025-Q3 | 510 | 6577 | 542 |
| 2025-Q4 | 822 | 13,181 | 1048 |

**2025-Q2 by month** (Q10)
| month_label | month_name | physical_loans | digital_downloads | room_bookings |
|---|---|---|---|---|
| 2025-04 | April | 394 | 5059 | 426 |
| 2025-05 | May | 416 | 5480 | 458 |
| 2025-06 | June | 160 | 3380 | 151 |


<img src="c08_drilldown.png" width="495"/>

<p class="caption">Drill-down path for room bookings: Year > Quarter > Month > Day</p>

**Reading:** Q2 is the busiest quarter of 2025, because of the April-May exam season. Inside May, weekdays carry the
load and weekends fall sharply (Q11, 31 daily rows in query_results.xlsx).


<br clear="all" style="page-break-before: always">


## 3. Roll-up: Day > Week > Month (Q12)
The opposite move: daily room bookings are aggregated to ISO weeks, and the weeks are rolled up to months and to
the year. The monthly and yearly totals are computed with window sums; on MySQL, `GROUP BY ... WITH ROLLUP` gives the
same subtotals.

```sql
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
```

| week_label | week_start | month_label | days_with_bookings | week_bookings | week_hours | avg_daily_bookings | month_bookings_rollup | year_bookings_rollup |
|---|---|---|---|---|---|---|---|---|
| 2025-W01 | 2024-12-30 | 2025-01 | 5 | 40 | 91.0 | 8.0 | 321 | 3566 |
| 2025-W02 | 2025-01-06 | 2025-01 | 7 | 76 | 196.0 | 10.9 | 321 | 3566 |
| 2025-W03 | 2025-01-13 | 2025-01 | 7 | 80 | 202.0 | 11.4 | 321 | 3566 |
| 2025-W04 | 2025-01-20 | 2025-01 | 7 | 59 | 140.0 | 8.4 | 321 | 3566 |
| 2025-W05 | 2025-01-27 | 2025-01 | 7 | 66 | 155.5 | 9.4 | 321 | 3566 |
| 2025-W06 | 2025-02-03 | 2025-02 | 6 | 72 | 158.0 | 12.0 | 309 | 3566 |
| 2025-W07 | 2025-02-10 | 2025-02 | 7 | 72 | 160.5 | 10.3 | 309 | 3566 |
| 2025-W08 | 2025-02-17 | 2025-02 | 7 | 73 | 189.0 | 10.4 | 309 | 3566 |
| 2025-W09 | 2025-02-24 | 2025-02 | 7 | 92 | 232.5 | 13.1 | 309 | 3566 |
| 2025-W10 | 2025-03-03 | 2025-03 | 7 | 71 | 171.0 | 10.1 | 381 | 3566 |

<p class="small">... 43 more rows (full result in query_results.xlsx)</p>


<img src="c09_rollup.png" width="495"/>

<p class="caption">Roll-up of 2025 room bookings from days to weeks to months</p>



<br clear="all" style="page-break-before: always">


## 4. Slice: one quarter only - Q1 2024 (Q13)
A slice fixes **one dimension to a single member** (`quarter_label = '2024-Q1'`) and shows the rest of the cube.

```sql
SELECT department_name,
       SUM(CASE WHEN service_type = 'Physical Loan'    THEN activity_count ELSE 0 END) AS physical_loans,
       SUM(CASE WHEN service_type = 'Digital Download' THEN activity_count ELSE 0 END) AS digital_downloads,
       SUM(CASE WHEN service_type = 'Room Booking'     THEN activity_count ELSE 0 END) AS room_bookings,
       SUM(activity_count)                                                             AS total
FROM v_usage_cube
WHERE quarter_label = '2024-Q1'
GROUP BY department_name
ORDER BY total DESC;
```

| department_name | physical_loans | digital_downloads | room_bookings | total |
|---|---|---|---|---|
| Engineering | 286 | 1798 | 201 | 2285 |
| Computer Science | 213 | 1593 | 170 | 1976 |
| Business | 161 | 1459 | 164 | 1784 |
| Health Sciences | 150 | 1110 | 124 | 1384 |
| Education | 160 | 811 | 106 | 1077 |
| Arts & Humanities | 102 | 880 | 82 | 1064 |
| Unknown | 0 | 0 | 74 | 74 |


<img src="c10_slice_q1_2024.png" width="495"/>

<p class="caption">Slice: Q1 2024, usage by department for each service</p>


## 5. Dice: Engineering x digital x March x students (Q14)
A dice restricts **several dimensions at once**: department = Engineering, month = March, user type in (Student,
Graduate Student). The result is a sub-cube, broken down by year and resource type.

```sql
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
```

| year_num | user_type_name | resource_type | downloads | distinct_titles | avg_reading_min |
|---|---|---|---|---|---|
| 2024 | Graduate Student | Journal | 96 | 6 | 74.8 |
| 2024 | Graduate Student | E-book | 36 | 5 | 74.3 |
| 2024 | Graduate Student | Article | 22 | 4 | 40.5 |
| 2024 | Student | E-book | 184 | 9 | 74.3 |
| 2024 | Student | Article | 151 | 8 | 40.5 |
| 2024 | Student | Journal | 103 | 6 | 74.8 |
| 2025 | Graduate Student | Journal | 109 | 6 | 75.6 |
| 2025 | Graduate Student | Article | 48 | 3 | 35.6 |
| 2025 | Graduate Student | E-book | 37 | 6 | 67.3 |
| 2025 | Student | E-book | 294 | 10 | 70.2 |
| 2025 | Student | Article | 210 | 8 | 35.9 |
| 2025 | Student | Journal | 128 | 6 | 77.7 |

<p class="small">... 6 more rows (full result in query_results.xlsx)</p>


<img src="c11_dice.png" width="495"/>

<p class="caption">Dice: Engineering students' digital downloads in March, by resource type</p>



<br clear="all" style="page-break-before: always">


## 6. Pivot: resource types across departments (Q15)
The pivot rotates the cube: departments on rows, resource types (digital and physical) on columns. It is written with
conditional aggregation (`SUM(CASE ...)`), which works on every SQL engine.

```sql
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
```

| department_name | ebook_downloads | journal_downloads | article_downloads | textbook_loans | reference_loans | monograph_loans | fiction_loans | total |
|---|---|---|---|---|---|---|---|---|
| Engineering | 11,505 | 10,878 | 10,973 | 777 | 439 | 1072 | 103 | 35,747 |
| Computer Science | 11,582 | 11,101 | 8656 | 482 | 648 | 807 | 74 | 33,350 |
| Business | 9810 | 7832 | 6631 | 820 | 581 | 207 | 87 | 25,968 |
| Health Sciences | 6821 | 8176 | 6094 | 480 | 202 | 460 | 58 | 22,291 |
| Education | 4729 | 4290 | 4088 | 368 | 515 | 250 | 42 | 14,282 |
| Arts & Humanities | 4530 | 4566 | 3752 | 328 | 114 | 417 | 34 | 13,741 |


<img src="c12_pivot_heatmap.png" width="495"/>

<p class="caption">Pivot as a heat map: each department's mix of digital resource types and of physical loan categories</p>

**Reading:** Business relies most on textbooks (48% of its loans). Engineering and Arts & Humanities borrow the most
research monographs. Education is the heaviest user of articles among digital resources.


<br clear="all" style="page-break-before: always">


## 7. Other OLAP-style analyses
### Peak times (heat map of day x part of day, Q03)

<img src="c03_peak_heatmap.png" width="360"/>

<p class="caption">Room bookings by weekday and part of day</p>

### Department ranking across all services (Q02)

<img src="c02_department_ranking.png" width="495"/>

<p class="caption">Department ranking per service and per registered student</p>

### Monthly trend for the three services (Q01)

<img src="c01_monthly_trends.png" width="495"/>

<p class="caption">Month-over-month trends - small multiples because the services have different scales</p>



<br clear="all" style="page-break-before: always">


## 8. Advanced analytics (bonus questions 11-13)
**Correlation (Q19, Q20).** At student level, books borrowed and room bookings are strongly correlated
(r = 0.87): active library users use every service. At department x month level, loans and
journal downloads are moderately correlated (r = 0.43), mainly because both follow the
academic calendar.

<img src="c16_correlation.png" width="330"/>

<p class="caption">Loans vs room bookings per student</p>

**Forecast (Q21 + run_analytics.py).** Linear trend x monthly seasonal index; back-test on the last 6 months:
mean absolute error of 11-12% for loans and bookings, and about 25% for the more volatile digital downloads.

<img src="c17_forecast.png" width="495"/>

<p class="caption">Six-month forecast with 95% band</p>

**Anomaly detection (Q22, Q23).** Each week is compared with the same week in the other years, so normal exam/holiday
swings are not flagged. Only two weeks are flagged: **2025-W29 and W30**, at 6-8% of expected sessions, which was the
e-resource platform outage. Room R204 is flagged for October 2025 (-88%), which was its renovation.

<img src="c18_anomaly.png" width="495"/>

<p class="caption">Weekly digital sessions vs seasonal expectation, with flagged weeks</p>

