"""
Generate the three legacy source extracts for the University Library Analytics project.

The data is synthetic but deliberately "dirty": it contains every data-quality issue
listed in the project scenario (sections 4 and 7), at roughly the stated rates, so the
ETL pipeline has real problems to solve.

Outputs (in Group09_LibraryDW/09_Source_Data/):
    book_transactions.csv        Source 1  - export of MySQL table book_transactions
    digital_usage.xlsx           Source 2  - Excel workbook, 4 sheets, 3 date formats
    room_bookings.csv            Source 3  - CSV export of the room booking web app
    reference/student_master.csv Registrar master data (department + level lookup)
    reference/book_catalog.csv   Lending-system catalogue (ISBN -> title, category)
    reference/room_master.csv    Facilities register (room capacity / equipment)

Run:  python build_tools/generate_source_data.py
The random seed is fixed, so every run produces identical files.
"""
from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 20261201
rng = np.random.default_rng(SEED)
random.seed(SEED)

ROOT = Path(__file__).resolve().parents[1] / "Group09_LibraryDW" / "09_Source_Data"
REF = ROOT / "reference"
ROOT.mkdir(parents=True, exist_ok=True)
REF.mkdir(parents=True, exist_ok=True)

START, END = date(2024, 1, 1), date(2026, 11, 30)
DAYS = [START + timedelta(d) for d in range((END - START).days + 1)]

# --------------------------------------------------------------------------- departments
DEPTS = {
    # code: (canonical name, share of students, spelling variants used by legacy systems)
    "CS":  ("Computer Science",  0.22, ["CS", "Computer Science", "CompSci", "computer science", "Comp. Sci."]),
    "ENG": ("Engineering",       0.25, ["ENG", "Engineering", "Engr", "engineering", "Eng."]),
    "BUS": ("Business",          0.18, ["BUS", "Business", "Business Admin", "Bus."]),
    "HSC": ("Health Sciences",   0.15, ["HSC", "Health Sciences", "Health Sci", "Medicine & Health"]),
    "EDU": ("Education",         0.10, ["EDU", "Education", "Educ"]),
    "ART": ("Arts & Humanities", 0.10, ["ART", "Arts & Humanities", "Arts", "Humanities"]),
}
DEPT_CODES = list(DEPTS)
DEPT_P = np.array([DEPTS[c][1] for c in DEPT_CODES])
DEPT_P = DEPT_P / DEPT_P.sum()


def dept_variant(code: str) -> str:
    variants = DEPTS[code][2]
    # canonical-ish spellings dominate, odd ones are rarer
    w = np.array([0.35, 0.30] + [0.35 / (len(variants) - 2)] * (len(variants) - 2))
    return variants[rng.choice(len(variants), p=w / w.sum())]


# --------------------------------------------------------------------------- calendar effects
def season(d: date) -> float:
    """Academic-calendar multiplier: semesters busy, exams peak, long vacation quiet."""
    m = d.month
    base = {1: 0.9, 2: 1.0, 3: 1.05, 4: 1.25, 5: 1.35, 6: 0.55, 7: 0.40, 8: 0.45,
            9: 0.95, 10: 1.05, 11: 1.30, 12: 0.85}[m]
    if m == 12 and d.day > 18:          # Christmas closure
        base *= 0.2
    return base


DOW = [1.10, 1.15, 1.20, 1.15, 0.95, 0.45, 0.25]   # Mon..Sun


def years_since_start(d: date) -> float:
    return (d - START).days / 365.0


# --------------------------------------------------------------------------- students
students = []
for intake in range(2020, 2026):
    for n in range(1, 141):
        code = DEPT_CODES[rng.choice(len(DEPT_CODES), p=DEPT_P)]
        level = "Graduate" if rng.random() < 0.20 else "Undergraduate"
        activity = float(rng.lognormal(0, 0.6)) * (1.5 if level == "Graduate" else 1.0)
        students.append({"StudentID": f"STU-{intake}-{n:03d}", "DeptCode": code,
                         "Department": DEPTS[code][0], "Level": level,
                         "IntakeYear": intake, "_activity": activity})
stu_df = pd.DataFrame(students)
stu_w = stu_df["_activity"].to_numpy()
stu_w = stu_w / stu_w.sum()
stu_df[["StudentID", "Department", "Level", "IntakeYear"]].to_csv(REF / "student_master.csv", index=False)

# --------------------------------------------------------------------------- book catalogue
ADJ = ["Applied", "Modern", "Introduction to", "Principles of", "Advanced", "Fundamentals of",
       "Practical", "Essential", "Foundations of", "Topics in"]
SUBJ = {
    "CS":  ["Algorithms", "Data Mining", "Database Systems", "Machine Learning", "Operating Systems",
            "Computer Networks", "Software Engineering", "Data Warehousing", "Cyber Security", "Python Programming"],
    "ENG": ["Thermodynamics", "Fluid Mechanics", "Structural Analysis", "Circuit Theory", "Control Systems",
            "Engineering Mathematics", "Materials Science", "Surveying", "Power Systems", "Hydraulics"],
    "BUS": ["Accounting", "Marketing", "Microeconomics", "Corporate Finance", "Business Statistics",
            "Management", "Entrepreneurship", "Supply Chain Management", "Business Law", "Taxation"],
    "HSC": ["Anatomy", "Physiology", "Pharmacology", "Public Health", "Nursing Practice",
            "Epidemiology", "Biochemistry", "Nutrition", "Microbiology", "Clinical Medicine"],
    "EDU": ["Pedagogy", "Curriculum Design", "Educational Psychology", "Assessment Methods",
            "Classroom Management", "Inclusive Education", "Teaching Mathematics", "Early Childhood Learning"],
    "ART": ["World History", "Philosophy", "Linguistics", "African Literature", "Media Studies",
            "Creative Writing", "Sociology", "Ethics"],
}
FICTION = ["The Silent River", "Hills of a Thousand Mornings", "A Quiet Harvest", "The Last Lantern",
           "Echoes of Kigali", "Paper Birds", "The Long Rains", "Shadows on the Lake", "City of Drums",
           "The Clockmaker's Daughter", "Salt and Sky", "The Orchard Letters", "Night Train to Huye",
           "Borrowed Time", "The Glass Garden", "Under the Mango Tree", "River of Stars", "The Ninth Door",
           "A House of Many Windows", "The Cartographer"]

books = []
isbn_seen = set()


def new_isbn() -> str:
    while True:
        body = f"{rng.integers(0, 10**10):010d}"
        if body not in isbn_seen:
            isbn_seen.add(body)
            return f"978-{body}"


for code, subjects in SUBJ.items():
    for s in subjects:
        books.append({"ISBN": new_isbn(), "Title": f"{rng.choice(ADJ)} {s}", "BookCategory": "Textbook",
                      "SubjectDept": DEPTS[code][0]})
        if rng.random() < 0.6:
            books.append({"ISBN": new_isbn(), "Title": f"Handbook of {s}", "BookCategory": "Reference",
                          "SubjectDept": DEPTS[code][0]})
        if rng.random() < 0.5:
            books.append({"ISBN": new_isbn(), "Title": f"Research Methods in {s}",
                          "BookCategory": "Research Monograph", "SubjectDept": DEPTS[code][0]})
for t in FICTION:
    books.append({"ISBN": new_isbn(), "Title": t, "BookCategory": "Fiction", "SubjectDept": "General"})
for t in ["Oxford Dictionary of English", "Atlas of the World", "Encyclopaedia of Science",
          "Statistical Tables", "Citation Style Guide", "Thesaurus of Synonyms"]:
    books.append({"ISBN": new_isbn(), "Title": t, "BookCategory": "Reference", "SubjectDept": "General"})
book_df = pd.DataFrame(books)
# Zipf-like popularity: a few titles are borrowed far more often than the rest
pop = 1.0 / np.arange(1, len(book_df) + 1) ** 0.85
rng.shuffle(pop)
book_df["_pop"] = pop
book_df[["ISBN", "Title", "BookCategory", "SubjectDept"]].to_csv(REF / "book_catalog.csv", index=False)

# --------------------------------------------------------------------------- rooms
rooms = [
    # number, floor, capacity, type, projector, whiteboard, computers, popularity weight
    ("R101", 1, 4,  "Group Study",      0, 1, 0, 1.0),
    ("R102", 1, 4,  "Group Study",      0, 1, 0, 0.9),
    ("R103", 1, 6,  "Group Study",      1, 1, 0, 1.6),
    ("R104", 1, 2,  "Individual Pod",   0, 0, 1, 0.8),
    ("R105", 1, 2,  "Individual Pod",   0, 0, 1, 0.7),
    ("R106", 1, 1,  "Silent Carrel",    0, 0, 0, 0.5),
    ("R201", 2, 8,  "Group Study",      1, 1, 1, 1.9),
    ("R202", 2, 8,  "Media Room",       1, 1, 4, 2.2),
    ("R203", 2, 6,  "Group Study",      0, 1, 0, 1.0),
    ("R204", 2, 10, "Seminar Room",     1, 1, 1, 1.3),
    ("R301", 3, 20, "Seminar Room",     1, 1, 1, 0.9),
    ("R302", 3, 12, "Training Lab",     1, 1, 12, 1.2),
]
room_df = pd.DataFrame(rooms, columns=["RoomNumber", "Floor", "Capacity", "RoomType", "HasProjector",
                                       "HasWhiteboard", "Computers", "_w"])
room_df.drop(columns="_w").to_csv(REF / "room_master.csv", index=False)

# =========================================================================== SOURCE 1 - book loans
LOAN_DAYS = {"Textbook": (21, 9), "Reference": (5, 3), "Fiction": (16, 6), "Research Monograph": (25, 10)}
loans = []
for d in DAYS:
    # physical borrowing slowly declines (-12 % / year) - digital is taking over
    lam = 13.0 * season(d) * DOW[d.weekday()] * (1 - 0.12 * years_since_start(d))
    for _ in range(rng.poisson(max(lam, 0))):
        s = stu_df.iloc[rng.choice(len(stu_df), p=stu_w)]
        # students mostly borrow books of their own department
        if rng.random() < 0.7:
            pool = book_df[book_df.SubjectDept == s.Department]
        else:
            pool = book_df
        bw = pool["_pop"].to_numpy()
        b = pool.iloc[rng.choice(len(pool), p=bw / bw.sum())]
        mu, sd = LOAN_DAYS[b.BookCategory]
        if s.Level == "Graduate":
            mu *= 1.3
        dur = int(max(1, rng.normal(mu, sd)))
        ret = d + timedelta(dur)
        not_returned = ret > END or rng.random() < 0.13
        loans.append({"CheckoutDate": d, "ReturnDate": None if not_returned else ret,
                      "StudentID": s.StudentID, "DeptCode": s.DeptCode,
                      "BookISBN": b.ISBN, "BookCategory": b.BookCategory})

loan_df = pd.DataFrame(loans).sort_values("CheckoutDate").reset_index(drop=True)
loan_df.insert(0, "TransactionID", range(1001, 1001 + len(loan_df)))


def fmt_loan_date(d: date | None, legacy: bool) -> str:
    if d is None:
        return "NULL" if rng.random() < 0.5 else ""
    # records migrated from the pre-July-2024 system keep the old DD-MM-YYYY text format
    return d.strftime("%d-%m-%Y") if legacy else d.isoformat()


rows = []
for r in loan_df.itertuples():
    legacy = r.CheckoutDate < date(2024, 7, 1) and rng.random() < 0.85
    dept = "" if rng.random() < 0.03 else dept_variant(r.DeptCode)      # 3 % missing department
    isbn = r.BookISBN.replace("-", "") if rng.random() < 0.04 else r.BookISBN
    cat = r.BookCategory if rng.random() > 0.05 else r.BookCategory.upper()
    rows.append([r.TransactionID, r.StudentID, isbn, fmt_loan_date(r.CheckoutDate, legacy),
                 fmt_loan_date(r.ReturnDate, legacy), dept, cat])

# --- inject further defects ---------------------------------------------------------
n = len(rows)
bad = rng.choice(n, 12, replace=False)                 # return before checkout (keying error)
for i in bad:
    co = rows[i][3]
    if co and rows[i][4] not in ("", "NULL"):
        rows[i][4], rows[i][3] = rows[i][3], rows[i][4]
for i in rng.choice(n, 6, replace=False):              # student not in registrar master
    rows[i][1] = f"STU-2019-{rng.integers(900, 999)}"
for i in rng.choice(n, 4, replace=False):              # unparseable date
    rows[i][3] = "31/02/2024"
exact_dups = [list(rows[i]) for i in rng.choice(n, int(n * 0.015), replace=False)]
next_id = 1001 + n
logical_dups = []
for i in rng.choice(n, int(n * 0.005), replace=False):  # same student+book+date, new id
    dup = list(rows[i])
    dup[0] = next_id
    next_id += 1
    logical_dups.append(dup)
rows = rows + exact_dups + logical_dups
random.shuffle(rows)
rows.sort(key=lambda x: x[0])

with open(ROOT / "book_transactions.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["TransactionID", "StudentID", "BookISBN", "CheckoutDate", "ReturnDate", "Department", "BookCategory"])
    w.writerows(rows)

# =========================================================================== SOURCE 2 - digital
journals = [f"Journal of {s}" for subs in SUBJ.values() for s in subs[:6]]
ebooks = [f"{a} {s} (e-book)" for subs in SUBJ.values() for s in subs for a in ["Introduction to"]]
articles = [f"Review: Advances in {s} {y}" for subs in SUBJ.values() for s in subs[:5] for y in (2022, 2023)]
dept_of = {}
for code, subs in SUBJ.items():
    for s in subs:
        dept_of[s] = code
RES = {"Journal": journals, "E-book": ebooks, "Article": articles}
RES_VARIANTS = {"Journal": ["Journal", "journal", "JOURNAL"],
                "E-book": ["E-book", "e-Book", "Ebook", "eBook"],
                "Article": ["Article", "article", "Articles"]}
UT = [("Student", 0.55, ["Student", "student", "STUDENT"]),
      ("Graduate Student", 0.20, ["Grad Student", "Graduate Student", "Postgrad"]),
      ("Faculty", 0.17, ["Faculty", "faculty", "Lecturer"]),
      ("Staff", 0.08, ["Staff", "staff"])]
title_pop = {t: 1.0 / (i + 1) ** 0.7 for lst in RES.values() for i, t in enumerate(random.sample(lst, len(lst)))}

dig = []
for d in DAYS:
    growth = 1 + 0.40 * years_since_start(d)            # digital grows +40 % / year
    lam = 16.0 * season(d) * (0.6 + 0.4 * DOW[d.weekday()]) * growth
    if date(2025, 7, 14) <= d <= date(2025, 7, 27):     # e-resource platform outage (anomaly)
        lam *= 0.08
    for _ in range(rng.poisson(lam)):
        ut_i = rng.choice(4, p=[u[1] for u in UT])
        rtype = rng.choice(["E-book", "Journal", "Article"],
                           p=[0.45, 0.25, 0.30] if ut_i == 0 else [0.25, 0.45, 0.30])
        code = DEPT_CODES[rng.choice(len(DEPT_CODES), p=DEPT_P)]
        pool = [t for t in RES[rtype] if any(s in t for s in SUBJ[code])] or RES[rtype]
        pw = np.array([title_pop[t] for t in pool])
        title = pool[rng.choice(len(pool), p=pw / pw.sum())]
        cnt = int(rng.geometric(0.18))
        if rng.random() < 0.0004:
            cnt = int(rng.integers(1000, 1400))           # bulk course-pack download (rare)
        mins = int(max(5, rng.normal(40 if rtype == "Article" else 75, 25)))
        dig.append([d, UT[ut_i][2][rng.choice(len(UT[ut_i][2]))], RES_VARIANTS[rtype][rng.choice(len(RES_VARIANTS[rtype]))],
                    dept_variant(code), title, cnt, mins])

dig_df = pd.DataFrame(dig, columns=["Date", "UserType", "ResourceType", "Faculty", "ResourceTitle",
                                    "DownloadCount", "Duration_Minutes"])
# Duration_Minutes missing ~25 % overall: the legacy platform (2024 H1) never recorded it
legacy_mask = dig_df.Date < date(2024, 7, 1)
miss = legacy_mask.to_numpy() | (rng.random(len(dig_df)) < 0.04)
dig_df["Duration_Minutes"] = dig_df["Duration_Minutes"].astype(object)
dig_df.loc[miss, "Duration_Minutes"] = None
for i in rng.choice(len(dig_df), 15, replace=False):
    dig_df.at[i, "Duration_Minutes"] = "N/A"
# DownloadCount stored as text, with thousands separators for big numbers
dig_df["DownloadCount"] = [f"{c:,}" if c >= 1000 else (str(c) if rng.random() < 0.3 else c)
                           for c in dig_df.DownloadCount]
for i in rng.choice(len(dig_df), 10, replace=False):    # impossible values
    dig_df.at[i, "DownloadCount"] = rng.choice(["0", "-3", "abc"])
dups = dig_df.sample(frac=0.01, random_state=SEED)       # exact duplicate rows
dig_df = pd.concat([dig_df, dups]).sort_values("Date", kind="stable").reset_index(drop=True)

sheets = {
    "2024_H1": (dig_df.Date < date(2024, 7, 1), lambda d: d.strftime("%m/%d/%Y")),      # 01/15/2024
    "2024_H2": ((dig_df.Date >= date(2024, 7, 1)) & (dig_df.Date < date(2025, 1, 1)),
                lambda d: d.strftime("%Y-%d-%m")),                                      # 2024-15-01
    "2025":    ((dig_df.Date >= date(2025, 1, 1)) & (dig_df.Date < date(2026, 1, 1)),
                lambda d: d.strftime("%b %d, %Y")),                                     # Jan 15, 2024
    "2026":    (dig_df.Date >= date(2026, 1, 1), lambda d: d.strftime("%b %d, %Y")),
}
with pd.ExcelWriter(ROOT / "digital_usage.xlsx", engine="openpyxl") as xw:
    for name, (mask, fmt) in sheets.items():
        part = dig_df[mask].copy()
        part["Date"] = part["Date"].map(fmt)
        part.to_excel(xw, sheet_name=name, index=False)

# =========================================================================== SOURCE 3 - rooms
SLOTS = [(8, "8AM-10AM", "08:00-10:00"), (10, "10AM-12PM", "10:00-12:00"), (12, "12PM-2PM", "12:00-14:00"),
         (14, "2PM-4PM", "14:00-16:00"), (16, "4PM-6PM", "16:00-18:00"), (18, "6PM-8PM", "18:00-20:00")]
SLOT_W = np.array([0.10, 0.20, 0.13, 0.25, 0.20, 0.12])
BLOCK_WORD = {8: ["Morning", "AM"], 10: ["Morning", "AM"], 12: ["Afternoon", "PM"], 14: ["Afternoon", "PM"],
              16: ["Evening"], 18: ["Evening"]}
PURPOSES = [("Study", 0.42), ("Group Project", 0.30), ("Exam Preparation", 0.14), ("Meeting", 0.09),
            ("Presentation Practice", 0.05)]
PURPOSE_VARIANTS = {"Study": ["Study", "study", "Study "], "Group Project": ["Group Project", "group project", "Group project"],
                    "Exam Preparation": ["Exam Preparation", "Exam prep"], "Meeting": ["Meeting", "meeting"],
                    "Presentation Practice": ["Presentation Practice"]}
rw = room_df["_w"].to_numpy()
rw = rw / rw.sum()

bk = []
for d in DAYS:
    lam = 11.0 * season(d) ** 1.3 * DOW[d.weekday()] * (1 + 0.08 * years_since_start(d))
    for _ in range(rng.poisson(lam)):
        room = room_df.iloc[rng.choice(len(room_df), p=rw)]
        if room.RoomNumber == "R204" and date(2025, 10, 6) <= d <= date(2025, 10, 31):
            continue                                       # closed for renovation (anomaly)
        si = rng.choice(6, p=SLOT_W)
        start, a, b = SLOTS[si]
        r = rng.random()
        slot_txt = a if r < 0.45 else (b if r < 0.75 else rng.choice(BLOCK_WORD[start]))
        dur = rng.choice([1.0, 1.5, 2.0, 2.0, 2.0, 3.0, 3.5, 4.0])
        p_i = rng.choice(len(PURPOSES), p=[p[1] for p in PURPOSES])
        if d.month in (4, 5, 11) and rng.random() < 0.25:
            p_i = 2                                        # exam season
        purpose = PURPOSES[p_i][0]
        sid = None if rng.random() < 0.08 else stu_df.iloc[rng.choice(len(stu_df), p=stu_w)].StudentID
        bk.append([d, room.RoomNumber, slot_txt, sid, dur, purpose])

rows = []
for i, (d, rn, slot, sid, dur, purpose) in enumerate(bk):
    num = rn[1:]
    rn_txt = rng.choice([rn, f"R-{num}", f"Room{num}", f"room {num}", rn.lower()], p=[0.5, 0.2, 0.15, 0.08, 0.07])
    d_txt = d.isoformat() if rng.random() < 0.7 else d.strftime("%d-%b-%Y")
    dur_txt = rng.choice([f"{dur:.1f}", f"{dur:g}", f"{dur:g} hrs"], p=[0.6, 0.3, 0.1])
    pv = PURPOSE_VARIANTS[purpose]
    rows.append([5001 + i, rn_txt, d_txt, slot, sid or "", dur_txt, pv[rng.choice(len(pv))]])
n = len(rows)
for i in rng.choice(n, 8, replace=False):
    rows[i][5] = rng.choice(["-1", "25", "two"])           # invalid durations
for i in rng.choice(n, 3, replace=False):
    rows[i][1] = "R999"                                     # room not in facilities register
exact = [list(rows[i]) for i in rng.choice(n, int(n * 0.02), replace=False)]
near = []
nid = 5001 + n
SLOT_ALT = {a: b for _, a, b in SLOTS} | {b: a for _, a, b in SLOTS}
for i in rng.choice(n, int(n * 0.01), replace=False):      # re-submitted booking, slot written differently
    dup = list(rows[i])
    dup[0] = nid
    nid += 1
    dup[3] = SLOT_ALT.get(dup[3], dup[3])
    near.append(dup)
rows = rows + exact + near
rows.sort(key=lambda x: x[0])
with open(ROOT / "room_bookings.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["BookingID", "RoomNumber", "BookingDate", "TimeSlot", "StudentID", "DurationHours", "Purpose"])
    w.writerows(rows)

print(f"students={len(stu_df)} books={len(book_df)} rooms={len(room_df)}")
print(f"book_transactions rows={len(loan_df) + len(exact_dups) + len(logical_dups)}")
print(f"digital_usage rows={len(dig_df)}")
print(f"room_bookings rows={len(rows)}")
