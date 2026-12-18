// Speaker notes for 02_Final_Presentation.pptx - one entry per slide, in slide order.
// Presenters follow the roles of section 6 of the brief:
//   HAKIZIMANA Daniel (26RP00437)      - Data Architect & Database Designer     -> slides 1-6, 20-21
//   MUHIZI SHYAKA Patrick (26RP20491)  - ETL Specialist & Data Quality Manager  -> slides 7-9, 17
//   NIKUZWE Marie Mercie (26RP00265)   - Analytics, Reporting & Security Lead  -> slides 10-16, 18-19
// Total speaking time about 25 minutes, leaving 5 minutes for questions.

module.exports = [

// 1 - Title
`PRESENTER: HAKIZIMANA Daniel (about 1 minute)

SAY: "Good morning. We are Group 9: HAKIZIMANA Daniel, MUHIZI SHYAKA Patrick and NIKUZWE Marie Mercie. Our project is the University Library Analytics data warehouse."

EXPLAIN:
- The library runs three separate systems: book lending, digital resources and study-room booking.
- We combined them into one data warehouse so that the Library Director and the Committee can get reliable answers in minutes instead of weeks.

ROLES (point to each member):
- Daniel designed the architecture and the database.
- Patrick built the ETL pipeline and managed data quality.
- Marie Mercie built the analytics, the dashboards and the security.

AGENDA: the problem, our design, ETL and data quality, insights from the data, a short dashboard demo, security and backup, then questions.

TRANSITION: "Let us start with the problem the library has today."`,

// 2 - Problem
`PRESENTER: HAKIZIMANA Daniel (about 1.5 minutes)

SAY: "Today the Library Director builds the monthly report by hand."

EXPLAIN THE FOUR NUMBERS (left to right):
- 15+ hours of manual work every month.
- 3+ weeks before a report is ready: too late for decisions.
- 25 different spellings for only 6 departments, for example "CS", "CompSci" and "Computer Science".
- 61 spellings for only 12 room numbers: "R101", "R-101", "Room101" and so on.
Because of this, the same department is counted as several departments, and reports contradict each other.

THE THREE SOURCES (bottom row):
1. Book Lending, a MySQL database: about 9,600 records.
2. Digital Resources, an Excel workbook with 4 sheets and 3 different date formats: about 23,500 records.
3. Study Room Booking, a CSV export from a web application: about 10,800 records.

KEY MESSAGE: the Committee cannot answer basic questions such as "which departments use the library most?" or "is digital replacing printed books?", and there is no history to see trends.

TRANSITION: "Here is how we solved it."`,

// 3 - Solution
`PRESENTER: HAKIZIMANA Daniel (about 1.5 minutes)

SAY: "Our answer is a four-tier data warehouse. Read the diagram from left to right."

EXPLAIN EACH TIER:
1. SOURCE tier: the three systems plus reference lists (registrar student list, book catalogue, room register). We only read them; we never change them.
2. STAGING tier: each extract is copied here exactly as it arrived, as plain text. This keeps the original values for checking and lets us re-run the cleaning without extracting again.
3. WAREHOUSE tier: the cleaned data, organised in a dimensional model (facts and dimensions).
4. PRESENTATION tier: views, 25 SQL queries, three dashboards and advanced analytics.
The two bars at the bottom apply to every tier: security (roles, masking, audit) and operations (nightly loads, backups).

RIGHT-HAND BOX (summary): Kimball approach, galaxy schema with 3 fact tables and 9 dimensions, ETL in Python with 18 numbered rules, 25 queries, 3 dashboards, and security with encrypted backups.

TRANSITION: "I will now explain the design decisions in more detail."`,

// 4 - Section: Design
`PRESENTER: HAKIZIMANA Daniel (about 15 seconds)

SAY: "This part covers three design decisions: the architecture approach (Kimball or Inmon), the schema type (galaxy, star or snowflake), and how we define the grain, the keys and the date dimension."`,

// 5 - Galaxy schema
`PRESENTER: HAKIZIMANA Daniel (about 2 minutes)

SAY: "We chose Kimball's bottom-up approach and a galaxy schema."

WHY KIMBALL (not Inmon):
- Inmon first builds a large normalised enterprise warehouse and adds data marts later, which takes too long for a 2-week project.
- Kimball delivers a usable star schema for each business process immediately. The stars are linked through shared, "conformed" dimensions.

WHAT THE DIAGRAM SHOWS:
- Three orange boxes = three fact tables, one per business process: book loans, digital usage and room bookings.
- Green boxes = conformed dimensions shared by several facts: date, department and student. Because they are shared, we can compare the three services by department and by month.
- Blue boxes = dimensions used by only one fact: book, resource, user type, room, time slot and booking purpose.

WHY GALAXY (right-hand cards):
- The three processes have different grains and measures. One single fact table would mix them and be full of empty (NULL) columns.
- We did not use a snowflake because the dimensions are small; extra joins would only make queries slower and harder for users.
- The brief's "library_usage_fact" exists as a view (v_library_usage) that combines the three facts.

LIKELY QUESTION: "Why star rather than snowflake?" Answer: simpler and faster queries, and normalising tiny dimensions saves almost no space.`,

// 6 - Fact tables / grain
`PRESENTER: HAKIZIMANA Daniel (about 1.5 minutes)

SAY: "The grain is what one row of a fact table represents. Defining it first avoids double counting."

THE TABLE:
- fact_book_loan: one row per book checkout, 9,365 rows. It is an "accumulating snapshot": when the book is returned, the same row is updated with the return date and the loan duration.
- fact_digital_usage: one row per usage record (date, user type, department, resource), 23,286 rows.
- fact_room_booking: one row per booking after duplicates are removed, 10,494 rows.

KEY DIMENSIONS (bottom):
- dim_date: one row per day for 2023-2027. It holds year, quarter, month, week, semester and exam period, which makes drill-down easy. This is how we handle dates from different systems: every date is converted to the standard YYYY-MM-DD format and linked to this one calendar.
- dim_student: student numbers are hidden. We store a coded (hashed) value and a masked ID such as STU-****-118. Key 0 is used for walk-in bookings without a student number.
- dim_department: the 6 standard departments plus "Unknown".
- dim_time_slot: six standard 2-hour slots, plus "Morning", "Afternoon" and "Evening" for vague entries.

Every dimension uses a surrogate (system-generated) key, so the warehouse does not depend on the source systems' IDs.

TRANSITION: "Patrick will now explain how the data gets into this model."`,

// 7 - Section: ETL
`PRESENTER: MUHIZI SHYAKA Patrick (about 15 seconds)

SAY: "Thank you, Daniel. I will explain the ETL pipeline: how we extract, clean and load the data, how we handle errors, and how we measure data quality."`,

// 8 - Pipeline
`PRESENTER: MUHIZI SHYAKA Patrick (about 2 minutes)

SAY: "ETL means Extract, Transform, Load. We transform the data before loading it, so only clean data reaches the warehouse."

THE FIVE STEPS:
1. EXTRACT: read all sources as plain text, so nothing is guessed or lost.
2. STAGE: store the raw rows in staging tables and keep them for audit.
3. CLEANSE: remove duplicates, standardise names, convert all dates to YYYY-MM-DD and check values. There are 18 numbered rules, DQ-01 to DQ-18.
4. LOAD: first the dimensions (new students, books and resources), then the facts.
5. VALIDATE: check foreign keys, duplicates and missing keys. If any check fails, the whole load is cancelled (rolled back).

DEMONSTRATED RUNS (left box):
- Batch 1 was a full load of the data up to 31 October 2026: 41,082 rows.
- Batch 2 was an incremental load: it added 2,063 new rows (November) and updated 144 loans whose books had been returned. The result is identical to a fresh full load, and each run takes about 7 seconds.

FAILURE HANDLING (right box):
- ERROR: the row is rejected and logged (37 rows in the last batch).
- WARNING: the row was corrected or a duplicate removed (1,022).
- If the batch fails, everything is rolled back, the batch is marked FAILED, and the warehouse stays as it was.

LIKELY QUESTION: "How do you handle failures?" Use the right-hand box.`,

// 9 - Data quality
`PRESENTER: MUHIZI SHYAKA Patrick (about 2 minutes)

SAY: "This slide shows data quality before and after the ETL. The numbers come from the ETL's own measurements."

CHART (grey = before, green = after):
- Department and faculty names: 25 spellings became the 6 real departments.
- Room numbers: 61 spellings became the 12 real rooms.
- Time slots: 17 spellings became 9 standard slots.
- Resource types: 10 became 3 (E-book, Journal, Article). Purposes: 11 became 5.

RIGHT-HAND NUMBERS:
- 584 exact duplicate rows were removed, plus logical duplicates (same student, same book, same day) and near duplicates (the same room booking typed twice in different formats).
- 5,055 dates that were not in the standard format were converted. The Excel file alone had three formats, so we read each sheet with its documented format instead of guessing.
- 0 foreign-key errors after loading.

MISSING VALUES:
- A missing return date means "Not Returned"; it is flagged, not treated as an error.
- Walk-in bookings without a student number go to the "Unknown" student.
- Missing reading time is kept empty, with an estimate in a separate column.

TRANSITION: "Marie Mercie will now show what the clean data tells us."`,

// 10 - Section: Analytics
`PRESENTER: NIKUZWE Marie Mercie (about 15 seconds)

SAY: "Thank you, Patrick. I will present the OLAP operations, the main insights from 35 months of data, and the advanced analytics: correlation, forecasting and anomaly detection."`,

// 11 - OLAP
`PRESENTER: NIKUZWE Marie Mercie (about 2 minutes)

SAY: "OLAP lets us look at the same data at different levels and from different angles. Our cube is the view v_usage_cube."

THE CHART (drill-down, left to right):
- Year: room bookings for 2024, 2025 and 2026.
- We open 2025 into its quarters. Q2 (highlighted) is the busiest because of the April-May exams.
- We open Q2 into months: April, May, June.
- We open May into days. Weekends are low and weekdays high.

THE FIVE OPERATIONS (cards):
1. Drill-down (queries Q08-Q11): from year down to day.
2. Roll-up (Q12): the opposite, from days up to weeks and months.
3. Slice (Q13): fix one dimension, here only the first quarter of 2024.
4. Dice (Q14): restrict several dimensions at once: Engineering students, digital downloads, in March.
5. Pivot (Q15): rotate the cube, with departments as rows and resource types as columns.
All 25 queries and their results are in query_results.xlsx and the OLAP demo document.

TRANSITION: "Now the most important business questions."`,

// 12 - Digital vs print
`PRESENTER: NIKUZWE Marie Mercie (about 1.5 minutes)

SAY: "The Committee asked whether digital resources are replacing physical books. The answer is clearly yes."

HOW TO READ THE CHART:
- Each bar shows how many digital downloads happen for every physical book loan.
- For a fair comparison we use the same months each year (January to November), because 2026 is not finished.
- 9 downloads per loan in 2024, 14.7 in 2025 and 22.2 in 2026: more than double in two years.

RIGHT-HAND NUMBERS:
- Digital downloads +31% compared with the same period last year.
- Physical loans -14%.

RECOMMENDATION: move part of the print budget to e-resources, starting with journals, which graduate students use most.`,

// 13 - Peak times
`PRESENTER: NIKUZWE Marie Mercie (about 1.5 minutes)

SAY: "Peak times for the study rooms."

HEAT MAP (left):
- Rows are weekdays and columns are parts of the day. The darker the box, the more bookings.
- The darkest boxes are Wednesday and Thursday afternoons, about 770 bookings each over the period.
- Weekends, especially Sunday morning, are very quiet.

BAR CHART (right):
- Bookings per exact 2-hour slot. 14:00-16:00 is the busiest slot, with 1,974 bookings, a quarter of all bookings that have an exact time.
- Bookings recorded only as "Morning" or "PM" are counted in the heat map but not here, because we cannot place them on an exact hour.

RECOMMENDATION: more staff and longer opening hours on Tuesday-Thursday afternoons and during exam months.`,

// 14 - Rooms
`PRESENTER: NIKUZWE Marie Mercie (about 1.5 minutes)

SAY: "Which rooms are popular, and why?"

THE CHART:
- Utilisation = hours booked divided by hours open (12 hours a day).
- R202 Media Room is the most used (30.9%), followed by R201 (28.2%) and R103 (23.9%).

WHY (right box):
- All five most-used rooms have a projector. Equipment matters more than size.
- The 20-seat seminar room R301 is used only 12.8% of the time, less than the 8-seat media room.
- The individual pods and the silent carrel (R104-R106) are the least used, about 7-11%.

RECOMMENDATION: convert under-used pods into small group rooms with a screen or projector.`,

// 15 - Departments, UG vs graduate
`PRESENTER: NIKUZWE Marie Mercie (about 1.5 minutes)

SAY: "Which departments use the library most? It depends on how you measure."

THE CHART:
- In total volume, Engineering and Computer Science are the largest users, because they have the most students.
- Here we divide by the number of registered students. Per student, Health Sciences is the most active (about 209 activities per student) and Engineering is last (178).

UNDERGRADUATE vs GRADUATE (right):
- A graduate student borrows 1.6 times as many books as an undergraduate, and books rooms about 1.5 times as often.
- Half of graduate downloads are journals, against 24% for undergraduates.

MEANING: graduate programmes rely on research journals, which supports the e-resource recommendation.`,

// 16 - Advanced analytics
`PRESENTER: NIKUZWE Marie Mercie (about 2 minutes)

SAY: "These were the bonus questions: correlation, forecasting and anomaly detection."

ANOMALY DETECTION (top chart):
- The grey line is what we expect for each week, based on the same week in other years. This avoids false alarms during exams and holidays.
- The orange line is the actual digital usage.
- Only two weeks are flagged: weeks 29 and 30 of 2025 (July), at only 6-8% of the expected level. That was an outage of the e-resource platform that nobody had reported.
- A second check found room R204 almost unused in October 2025 (-88%), during its renovation.

CORRELATION (r = 0.87):
- Students who borrow more books also book more rooms. Active library users use every service.

FORECAST (bottom charts):
- Trend multiplied by a seasonal pattern, 6 months ahead (dashed lines).
- Tested on past data, the error is about 11-12% for loans and bookings.
- Digital use will keep growing and loans will keep falling.

TRANSITION: "Patrick will now show the dashboards live."`,

// 17 - Dashboards
`PRESENTER: MUHIZI SHYAKA Patrick (about 3 minutes, including the live demo)

SAY: "We built three dashboards, one for each audience, in Excel, so no extra software is needed."

THE THREE DASHBOARDS:
1. EXECUTIVE, for the Library Director: year-to-date KPIs compared with last year, monthly trends and the share of each department.
2. DEPARTMENT, for heads of department: choose a department and a year to see its loans, downloads and bookings, its rank and its resource mix.
3. OPERATIONAL, for library staff: choose a month to see daily activity, peak times, room use, overdue books and whether last night's data load succeeded.

LIVE DEMO STEPS:
1. Open executive_dashboard.xlsx and change the yellow Year cell from 2026 to 2025. All tiles and the doughnut update.
2. Open department_dashboard.xlsx and change Engineering to Education.
3. Open operational_dashboard.xlsx and choose 2025-07 to show the outage month.

KEY POINT: the yellow cells are drop-down lists that drive formulas. There are no macros, so the files open safely, and they are refreshed after each nightly ETL in about 20 seconds.

TRANSITION: "Next, a quick look at the same dashboards on the web."`,

// 17b - Metabase
`PRESENTER: MUHIZI SHYAKA Patrick (about 1.5 minutes)

SAY: "We also built the dashboards as web dashboards in Metabase, an open-source business-intelligence tool that runs in the browser."

EXPLAIN:
- Metabase reads exactly the same warehouse, so every number matches the Excel dashboards (for example 2,558 loans and 56,732 downloads in 2026).
- There are four dashboards: Executive (Year filter), Department (Department and Year filters), Operational (Month filter), and an OLAP and analytics dashboard that answers the business questions.
- Left screenshot: the Executive dashboard with the KPI cards and monthly trends. Right: the Operational dashboard with daily activity, peak times, room use and data-load health.
- We did not build these by hand. A script (setup_metabase.py) creates them through Metabase's API: 37 SQL questions, the filters and the colours. They can be rebuilt in seconds after a change.

ADVANTAGES OVER EXCEL: it runs in any browser, several people can use it at the same time, you can hover over a chart for exact values or click a card to see its SQL, and it exports to PDF.

LIVE DEMO (if time allows): open http://localhost:3000 and sign in as director@group9.local. Open the Department dashboard and change the Department filter to Business. Then sign out and sign in as head_cs@group9.local: only the Computer Science dashboard is visible.

NOTE: every dashboard needs a login; there are no public links.

TRANSITION: "Marie Mercie will explain how the data is protected."`,

// 18 - Security
`PRESENTER: NIKUZWE Marie Mercie (about 2 minutes)

SAY: "Security follows the principle of least privilege: each person sees only what they need."

SIGNING IN: every user has their own username and password. Only a salted, hashed version of the password is stored (PBKDF2). Five wrong passwords lock the account for 15 minutes. The same login works in the Metabase web dashboards, where a head of department sees only a dashboard of their own department.

THE THREE ROLES:
1. ADMIN: full access, including real student numbers when necessary, and every such access is recorded.
2. ANALYST (data analyst, Library Director): read-only on all departments, but student numbers are always masked.
3. DEPARTMENT HEAD: sees only their own department, through filtered views.

STUDENT PRIVACY:
- The real student number is kept in one table that only the admin can read.
- Everywhere else we use a coded value and a masked ID such as STU-****-118.
- Connections are encrypted (TLS), and the database and the backups are encrypted at rest.
- An audit log records every login, query, refused access, data load and backup.
- The warehouse stores no salary data, so nobody can access salaries through it.

PROOF (right): 21 out of 21 automated security tests pass. These include an analyst trying to read student numbers through a hidden sub-query, an analyst trying to delete data, a department head trying to see other departments, a wrong password, one user's password used for another account, and the lockout after 5 wrong passwords. All were blocked.

LIKELY QUESTION: "How do you protect student privacy?" Use this slide.`,

// 19 - Backup
`PRESENTER: NIKUZWE Marie Mercie (about 1.5 minutes)

SAY: "If something goes wrong, we can recover quickly, and we have tested it."

THE SCHEDULE (top):
- Sunday: full backup.
- Monday to Saturday: incremental backup after each nightly load (only what changed).
- Wednesday (optional): a differential backup, to shorten recovery.
- Weekly: an automated restore test.
Every backup is compressed, encrypted and protected by a checksum.

THE TARGETS:
- RPO 24 hours: at most one day of warehouse data can be lost, and even that can be re-loaded from the sources.
- RTO under 1 hour: the measured restore took less than one second on our prototype.
- 3 of 3 restore tests pass: full restore, point-in-time restore (full plus incremental), and a deliberately damaged backup file, which was correctly refused.

We also follow the 3-2-1 rule: three copies, on two types of storage, with one copy off-site.

TRANSITION: "Daniel will conclude."`,

// 20 - Conclusion
`PRESENTER: HAKIZIMANA Daniel (about 1.5 minutes)

SAY: "To conclude: monthly reporting goes from three weeks to under a minute."

BEFORE vs NOW:
- Before: 15+ hours of manual merging, reports after 3+ weeks, contradictory numbers, no history.
- Now: the data is loaded automatically every night in about 7 seconds, the dashboards refresh themselves, there is one clean and audited version of the truth, and 35 months of history give trends, forecasts and alerts.

OUR FOUR RECOMMENDATIONS TO THE COMMITTEE:
1. Shift part of the print budget to e-resources, starting with journals for graduate programmes.
2. Add staff on Tuesday-Thursday afternoons and during exam months.
3. Convert under-used pods into equipped group rooms.
4. Ask the e-resource vendor for outage alerts and for usage data linked to student numbers, so digital use can be analysed per student.`,

// 21 - Thank you
`PRESENTER: HAKIZIMANA Daniel (opens the questions; each member answers for their own part)

SAY: "Thank you for your attention. We are happy to take your questions, and we can run any part of the system live."

WHAT WE CAN DEMONSTRATE IF ASKED:
- ETL run: python etl_script.py --mode incremental (Patrick).
- Any business query from business_queries.sql (Marie Mercie).
- Security tests: python security_demo.py (Marie Mercie).
- Restore test: python backup_recovery.py test (Marie Mercie).

PREPARED ANSWERS: the 12 stakeholder questions from the brief are answered in section 10 of the Design Document. Short version:
- New library branch? Add one branch dimension; existing reports keep working.
- E-book reading time? Already modelled in fact_digital_usage.
- Booking system changes its format? Unknown values are rejected and logged without breaking the load; we add the new format to the mapping table.
- Who can see salaries? Nobody; there is no salary data in the warehouse.

All files are in the GitHub repository Group9 and in Group09_LibraryDW.zip.`,
];
