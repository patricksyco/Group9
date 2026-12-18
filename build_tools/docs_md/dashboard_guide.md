<p><img src="rp_huye_logo.png" width="640" height="87"></p>

<div class="cover-title">Dashboard Guide</div>

<div class="cover-sub">How to open, read and refresh the three library dashboards</div>

<div class="cover-meta"><b>Project:</b> University Library Analytics Data Warehouse<br/><b>Course:</b> Data Mining and Data Warehousing - FA1 Group Work<br/><b>Institution:</b> Rwanda Polytechnic - Huye College<br/><b>Group:</b> Group 9<br/><b>Date:</b> December 2026</div>

<table><tr><th>#</th><th>Name</th><th>Reg. number</th><th>Role</th></tr><tr><td>1</td><td><b>HAKIZIMANA Daniel</b></td><td>26RP00437</td><td>Data Architect & Database Designer</td></tr><tr><td>2</td><td><b>MUHIZI SHYAKA Patrick</b></td><td>26RP20491</td><td>ETL Specialist & Data Quality Manager</td></tr><tr><td>3</td><td><b>NIKUZWE Marie Mercie</b></td><td>26RP00265</td><td>Analytics, Reporting & Security Lead</td></tr></table>


<br clear="all" style="page-break-before: always">


# Dashboard guide
## 1. The three dashboards
| Dashboard | File | For | Questions it answers |
|---|---|---|---|
| Executive | `executive_dashboard.xlsx` | Library Director, Committee | How is the library used this year vs last? Is digital replacing print? Which departments use it most? |
| Department | `department_dashboard.xlsx` | Heads of department | How does my department use loans, e-resources and rooms, month by month? How do we rank? Which resource types do we use? |
| Operational | `operational_dashboard.xlsx` | Library staff | What happened this month, day by day? When are rooms busiest? Which rooms are under-used? Which books are overdue? Did last night's data load work? |

A picture (`.jpg`) of each dashboard is supplied for quick viewing and for the presentation.

## 2. Opening a dashboard
1. Open the `.xlsx` file in Microsoft Excel 2019 / 365 (LibreOffice Calc and Google Sheets also work).
2. If Excel shows **"Enable editing"**, click it. The workbooks contain **no macros**, only formulas and charts.
3. Stay on the **Dashboard** sheet. The other sheets (Data, DeptMonth, Daily, ...) hold the numbers behind the charts.
   Do not type in them.

## 3. Using the selectors (yellow cells)
The **yellow cells** are drop-down selectors. Click the cell, click the small arrow, and choose a value. All numbers
and charts update immediately.

| Dashboard | Selector(s) | Effect |
|---|---|---|
| Executive | **Year** (cell C4) | KPI tiles show January up to the last loaded month of that year and compare with the same months of the previous year; the department doughnut shows that year |
| Department | **Department** (C4), **Year** (G4) | KPI tiles, the three monthly charts and the highlighted ranking row follow the department; the pivot and ranking follow the year |
| Operational | **Month** (C4) | KPI tiles, the daily chart, the peak-time heat map and the room table show that month |


<img src="executive_dashboard.jpg" width="495"/>

<p class="caption">Executive dashboard (year 2026 selected)</p>



<br clear="all" style="page-break-before: always">


## 4. Reading each dashboard
### Executive dashboard
* **KPI tiles**: physical loans, digital downloads, room bookings, room hours, and estimated reading hours. The small
  line shows the change vs the same months of the previous year (+ = growth).
* **Monthly line charts**: one per service. They are drawn separately because downloads are about 20 times more
  numerous than loans; on one axis the loans line would look flat.
* **Department share doughnut**: share of all activity by department in the selected year.
* **Downloads per physical loan**: a single number per year showing the shift from print to digital.
* **Key insights** box: the main findings in plain words.

### Department dashboard

<img src="department_dashboard.jpg" width="495"/>

<p class="caption">Department dashboard (Engineering, 2026)</p>

* **KPI tiles**: the department's loans, downloads and bookings, with its share of the library total, plus its
  average loan length (loan policy: 28 days).
* **Monthly columns**: seasonality of the department (exam peaks in April-May and November, quiet June-August).
* **Pivot (heat map)**: every department x resource type. Darker = higher within that column, so you can see
  which department leads each resource.
* **Ranking**: the selected department is highlighted in yellow.


<br clear="all" style="page-break-before: always">


### Operational dashboard

<img src="operational_dashboard.jpg" width="495"/>

<p class="caption">Operational dashboard (2026-11 selected)</p>

* **Daily chart**: room bookings (green) and loans (blue) per day of the selected month. Gaps are weekends or
  closures.
* **Peak-times heat map**: bookings by weekday and part of day; darkest cells are when to add staff.
* **Room usage**: bookings, hours and utilisation (booked hours / 12 opening hours per day), with data bars.
* **Books not returned**: open loans and those overdue for more than 28 days, by department.
* **Data-load health**: every ETL batch with SUCCESS/FAILED status, rows loaded and rows rejected. If the last batch
  is FAILED, the numbers are from the previous successful load. Tell the data team.

## 5. Refreshing the dashboards (data team)
The dashboards are rebuilt from the warehouse after each ETL run:
```
cd 04_ETL_Files
python etl_script.py --mode incremental
cd ..\05_Analytics_Package
python run_analytics.py
cd ..\06_Dashboards
python build_dashboards.py
```
This takes about 20 seconds in total and replaces the four files of this folder.

## 6. Web dashboards in Metabase
The same three dashboards, plus an OLAP and analytics dashboard, are also available as **web dashboards** in
**Metabase** (open-source, web-based). They read the same warehouse, so the numbers are identical to the Excel files.

| Metabase dashboard | Filters at the top | Same content as |
|---|---|---|
| 1. Executive dashboard - Library Director | Year | executive_dashboard.xlsx |
| 2. Department dashboard - heads of department | Department, Year | department_dashboard.xlsx |
| 3. Operational dashboard - library staff | Month | operational_dashboard.xlsx |
| 4. OLAP and analytics - business questions | - | query_results.xlsx (Q02-Q22) |

**Signing in.** Every Metabase dashboard needs a login: there are no public links. Each person signs in with
their own e-mail-style login (`<username>@group9.local`) and the same password as the library portal. What
appears after the login depends on the role:

| Login | Role | Sees after signing in |
|---|---|---|
| `dw_admin@group9.local` | admin | everything, plus Metabase administration |
| `director@group9.local`, `lib_analyst@group9.local` | analyst | dashboards 1-4; may write their own SQL questions |
| `head_cs@group9.local` | head of department | only **My department - Computer Science** |
| `head_eng@group9.local` | head of department | only **My department - Engineering** |

A head of department's dashboard has the department fixed inside its SQL (not a filter), the group has no
access to any other collection and may not write its own queries, so it cannot reach another department's data.
A wrong password is refused, and a head who opens another dashboard's address gets "Sorry, you don't have
permission to see that."

**How to use:**
1. Start Metabase (`06_Dashboards/metabase/start_metabase.ps1`), open http://localhost:3000 in any browser and
   sign in with your own login.
2. Open the collection you are given (**Group 9 - Library DW** for analysts) and choose a dashboard.
3. Change a filter (for example Department = Business). Every card updates at once.
4. Hover over a bar or line point to see its exact value. Click a card title to open the question and its SQL.
5. Use the download icon at the top right to save the dashboard as a PDF.

After each ETL run, `python setup_metabase.py --refresh` re-reads the warehouse. Full setup steps are in
`06_Dashboards/metabase/METABASE_README.md`.


<img src="metabase_executive.png" width="495"/>

<p class="caption">Metabase - Executive dashboard (Year = 2026)</p>



<img src="metabase_department.png" width="470"/>

<p class="caption">Metabase - Department dashboard (Engineering, 2026)</p>



<img src="metabase_operational.png" width="470"/>

<p class="caption">Metabase - Operational dashboard (2026-11)</p>



<img src="metabase_olap.png" width="400"/>

<p class="caption">Metabase - OLAP and analytics dashboard</p>



<img src="metabase_dept_computer.png" width="470"/>

<p class="caption">Metabase - what head_cs sees after signing in: Computer Science only</p>


## 7. Good practice
* Compare like with like: the Executive tiles already compare the same months of each year. Avoid comparing a
  part-year with a full year.
* Downloads, loans and bookings are different units. Compare **trends** (growth %), not raw numbers, across services.
* "Unknown" department = walk-in room bookings (no StudentID). It is excluded from department rankings.
* Report anything that looks wrong (a sudden zero, a missing month) to the data team with the dashboard name,
  selector values and chart.
