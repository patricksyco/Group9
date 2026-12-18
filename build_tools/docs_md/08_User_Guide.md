<p><img src="rp_huye_logo.png" width="640" height="87"></p>

<div class="cover-title">User Guide</div>

<div class="cover-sub">Library analytics for non-technical staff - what the system does and how to use it</div>

<div class="cover-meta"><b>Project:</b> University Library Analytics Data Warehouse<br/><b>Course:</b> Data Mining and Data Warehousing - FA1 Group Work<br/><b>Institution:</b> Rwanda Polytechnic - Huye College<br/><b>Group:</b> Group 9<br/><b>Date:</b> December 2026</div>

<table><tr><th>#</th><th>Name</th><th>Reg. number</th><th>Role</th></tr><tr><td>1</td><td><b>HAKIZIMANA Daniel</b></td><td>26RP00437</td><td>Data Architect & Database Designer</td></tr><tr><td>2</td><td><b>MUHIZI SHYAKA Patrick</b></td><td>26RP20491</td><td>ETL Specialist & Data Quality Manager</td></tr><tr><td>3</td><td><b>NIKUZWE Marie Mercie</b></td><td>26RP00265</td><td>Analytics, Reporting & Security Lead</td></tr></table>


<br clear="all" style="page-break-before: always">


# User guide
*For the Library Director, library staff, committee members and heads of department. No technical knowledge needed.*

## 1. What is the library data warehouse?
The library runs three separate computer systems:
* the **lending desk** (books borrowed and returned);
* the **e-resources platform** (e-books, journals and articles downloaded);
* the **study-room booking website**.

Each system used to produce its own reports, in its own words and formats. "CS", "CompSci" and "Computer Science"
were counted as three departments, and dates were written in three different ways.

The **data warehouse** is a single, cleaned copy of all three systems. Every night it:
1. collects the new records from the three systems;
2. corrects spelling and format differences (for example all room names become "R101");
3. removes duplicates and sets aside records that are clearly wrong;
4. stores everything in one place, keeping all history since January 2024.

You do not use the warehouse directly. You use the **dashboards** (Excel files) built from it.

## 2. What can it tell me?
| Question | Where to look |
|---|---|
| How much is the library used this year compared with last year? | Executive dashboard - top tiles |
| Are e-resources replacing printed books? | Executive dashboard - "Downloads per physical loan" |
| Which departments use the library most? | Executive dashboard - doughnut; Department dashboard - ranking |
| How does **my** department use the library? | Department dashboard - choose your department |
| When are study rooms busiest? | Operational dashboard - heat map |
| Which rooms are popular, which are empty? | Operational dashboard - room usage |
| Which books are overdue? | Operational dashboard - "Books not returned" |
| Did last night's update work? | Operational dashboard - "Data-load health" |


<br clear="all" style="page-break-before: always">


## 3. Who can see what
| You are | You can see | You cannot see |
|---|---|---|
| Library Director / analyst | All departments, all services, all dates | Students' real ID numbers |
| Head of department | Your own department only | Other departments' detailed rows; real ID numbers |
| Library staff | The dashboards you are given | The database itself |
| Data team administrator | Everything (to run and repair the system) | - (but every look at real IDs is recorded) |

**Student privacy.** Students never appear by name or full ID number. Where an ID is needed, it is shown as
`STU-****-118` (only the last three digits). Every access to the system is recorded.

## 4. Getting started
**Your login.** The data team gives you your own **username and password**, privately. Never share them: each
person has their own account, and what you can see depends on it. Five wrong passwords lock the account for
15 minutes; the data team can unlock it or give you a new password. Change the first password yourself
(portal menu "Change my password": at least 10 characters with a capital, a small letter, a digit and a symbol).

1. Ask the data team for the dashboard files (or open them from the shared library drive). A web version of the same
   dashboards runs in **Metabase**: open http://localhost:3000 on the library PC, sign in with
   `yourusername@group9.local` and your password, and open the dashboard you are given (see the Dashboard Guide,
   section 6). A head of department sees only their own department there.
2. Open the file in Excel. If a yellow bar says **Enable Editing**, click it. The files contain no macros and are safe.
3. You arrive on the **Dashboard** sheet. Please do not edit the other sheets; they hold the data.

## 5. Step by step: common tasks
### Task A - See this year's headline figures (Executive dashboard)
1. Open `executive_dashboard.xlsx`.
2. The **Year** cell (yellow, top left) shows the latest year. The five tiles show loans, downloads, room bookings,
   room hours and estimated reading hours **from January up to the latest month**.
3. Under each number, **"+30.6% vs prev."** means 30.6% more than in the same months of last year.
4. To look at another year, click the yellow cell, click the arrow, and choose the year.


<img src="executive_dashboard.jpg" width="470"/>

<p class="caption">The Executive dashboard</p>



<br clear="all" style="page-break-before: always">


### Task B - Look at my department (Department dashboard)
1. Open `department_dashboard.xlsx`.
2. Click the yellow **Department** cell and choose your department; choose the **Year** next to it.
3. Read the tiles: your loans, downloads and bookings, and the share of the library total they represent.
4. The three column charts show each month. Peaks in April-May and November are the exam periods.
5. In the **ranking** table at the bottom, your department is highlighted in yellow.
6. The **pivot** table shows every department against every type of resource. The darker the cell, the more that
   department uses that resource compared with the others.


<img src="department_dashboard.jpg" width="470"/>

<p class="caption">The Department dashboard (Engineering, 2026)</p>


### Task C - Plan staffing for the study rooms (Operational dashboard)
1. Open `operational_dashboard.xlsx` and choose a month in the yellow **Month** cell.
2. In the **heat map**, the darkest boxes are the busiest day and time. Across all data, the busiest period is
   **Tuesday-Thursday afternoon (14:00-16:00)**; Sunday mornings are the quietest.
3. In **Room usage**, a long bar means the room is booked most of the day. Small individual pods (R104-R106) are
   used much less than the media and group rooms (R202, R201, R103).

### Task D - Follow up overdue books
1. In the Operational dashboard, look at **Books not returned**.
2. "On loan" = not yet returned. "Overdue >28d" = out for more than the 28-day loan period.
3. Use the lending desk system to contact the borrowers. The dashboard deliberately does not list students.

### Task E - Check that the data is up to date
1. In the Operational dashboard, look at **Data-load health**.
2. Each line is one nightly update. **SUCCESS** means the data is current. **FAILED** means the update did not run
   correctly: the dashboards still show the previous day's correct data. Please tell the data team.


<img src="operational_dashboard.jpg" width="470"/>

<p class="caption">The Operational dashboard</p>



<br clear="all" style="page-break-before: always">


## 6. How to read the charts
### Trend lines - "is it going up or down?"

<img src="c14_digital_vs_physical.png" width="440"/>

<p class="caption">Rolling 12-month usage, indexed: 100 = the 12 months to December 2024</p>

* Each line adds up the last 12 months, so seasonal ups and downs (exams, holidays) are smoothed out.
* All three start at 100, so you can compare **growth**, not size: digital is at about 178 (+78%), room bookings
  about 114 (+14%), and book loans about 75 (-25%) since the end of 2024.
* A line that bends down suddenly is worth a question to the data team.

### Heat maps - "when is it busy?"

<img src="c03_peak_heatmap.png" width="330"/>

<p class="caption">Room bookings by weekday and part of the day (all data)</p>

* Rows are days, columns are parts of the day; the **darker** the box, the more bookings.
* The number in each box is the exact count, so you do not need to guess from the colour.
* Use it to plan opening hours and staff rotas: add help on Tuesday-Thursday afternoons; Sunday mornings need little.


<br clear="all" style="page-break-before: always">


### Bar charts - "which is biggest?"

<img src="c15_room_popularity.png" width="440"/>

<p class="caption">Room utilisation: share of opening hours that each room is booked</p>

* Bars are sorted, so the most-used room is at the top. The label gives the percentage and the number of seats.
* Dark green = the room has a projector. All five most-used rooms have one: equipment matters more than size.
* The 20-seat seminar room R301 is used less than the 8-seat media room, and the single-seat carrel R106 is the
  least used of all.

### Small multiples - "three services side by side"

<img src="c01_monthly_trends.png" width="440"/>

<p class="caption">Monthly loans, downloads and room bookings - each with its own scale</p>

* The three services are drawn as three separate charts, because downloads are about 15 times more numerous than
  loans. On a single chart, the loans line would be flat at the bottom.
* Read each panel for its shape: all three peak in April-May and November (exams) and drop in June-August.


<br clear="all" style="page-break-before: always">


## 7. Understanding the numbers
| Term | Meaning |
|---|---|
| Physical loan | One book borrowed at the lending desk |
| Digital download | One e-book, journal or article downloaded (one record may count several downloads) |
| Room booking | One reservation of a study room (duplicates removed) |
| Room hours | Total hours booked |
| Estimated reading hours | Time spent reading e-resources. Older records have no reading time, so the average for that type of resource is used for them |
| Walk-in | A room booking made without a student ID; counted in totals under department "Unknown" |
| Not returned / overdue | A book with no return date; overdue when out for more than 28 days |
| Utilisation | Hours booked / hours the room is open (12 per day) |
| YTD | Year to date: January up to the latest month loaded |
| Undergraduate / Graduate | From the registrar's records (rooms, loans) or the user type of the e-resources platform |

## 8. What the data tells us so far (Jan 2024 - 2026-11)
* **Digital is replacing print.** Downloads rose by 30-40% each year, while book loans fell by about 14% per
  year. In 2026 there are about 22 downloads for every book borrowed (9 in 2024).
* **Engineering and Computer Science** are the biggest users. Per student, **Health Sciences** is the most active
  department.
* **Graduate students** borrow about 1.6 times as many books and book rooms about 1.5 times as often as
  undergraduates, and half of their downloads are journals.
* **Rooms with projectors and screens** are the most popular. Single-person pods are used least, which is a candidate
  for conversion to group rooms.
* The system found by itself that e-resource use **dropped by over 90% for two weeks in July 2025** (a platform
  outage), and that room R204 was almost unused in October 2025 (renovation).


<br clear="all" style="page-break-before: always">


## 9. Frequently asked questions
**Why do the numbers differ from the old monthly report?** The old report counted duplicates and treated different
spellings as different departments. The warehouse removes about 2% duplicate records and merges the spellings, so
its numbers are lower but correct.

**How up to date is the data?** It is updated every night at 02:00 with the previous day's activity.

**Can I see a list of students?** No. The warehouse is for statistics. Individual cases are handled in the lending
or booking systems.

**I chose a year and some tiles say "no previous year".** The data starts in January 2024, so 2024 has nothing to
compare with.

**Why are some departments "Unknown"?** These are walk-in room bookings without a student ID.

**Can I change the charts?** Yes, in your own copy (File > Save As). The original files are replaced at the next refresh.

**Can it answer a question that is not on a dashboard?** Usually yes: ask the data team. More than 25 ready-made
analyses exist (for example correlations and forecasts).

## 10. Troubleshooting
| Problem | What to do |
|---|---|
| Numbers show `#NAME?` | Use Excel 2019 / Microsoft 365 (older Excel lacks some functions) |
| The drop-down arrow does not appear | Click inside the yellow cell; make sure you clicked **Enable Editing** |
| A chart is empty | Check the selector: a month with no data (e.g. Christmas closure) shows little or nothing |
| "Data-load health" shows FAILED | Data is from the last good update. Inform the data team |
| You need access to another department | Ask the Library Director for approval; the data team changes your role |

## 11. Getting help
| Need | Contact |
|---|---|
| Questions about numbers or a new analysis | Library data team (Group 9): HAKIZIMANA Daniel, MUHIZI SHYAKA Patrick |
| Access, accounts, roles | Data-warehouse administrator (Group 9): NIKUZWE Marie Mercie |
| Suspected privacy or security problem | University IT security office - report within 24 hours |


<br clear="all" style="page-break-before: always">


## 12. Quick reference card
| I want to... | Open | Do this |
|---|---|---|
| See this year's totals vs last year | Executive | Read the five tiles at the top (change vs last year underneath) |
| See another year | Executive | Yellow **Year** cell -> choose |
| See my department | Department | Yellow **Department** cell -> choose; yellow **Year** cell -> choose |
| Compare departments | Department | Ranking table and pivot at the bottom |
| See one month day by day | Operational | Yellow **Month** cell -> choose |
| Find the busiest times | Operational | Heat map (darkest boxes) |
| Find under-used rooms | Operational | Room usage table (short bars) |
| Chase overdue books | Operational | "Books not returned" table, then the lending system |
| Check the data is current | Operational | "Data-load health": last line must say SUCCESS |
| Ask a new question | - | Contact the library data team |

**Remember**
* Yellow cells are the only cells you need to touch.
* Numbers are updated every night; history starts in January 2024.
* Students are never shown by name or full ID - this is by design.
* Different services count different things (loans, downloads, bookings): compare their **trends**, not their sizes.
