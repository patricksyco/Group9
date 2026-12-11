-- =====================================================================================
-- 03_create_dimension_tables.sql
-- CONFORMED DIMENSIONS (shared by all three fact tables -> galaxy / fact-constellation)
--
-- Surrogate keys are integers assigned by the ETL (never the source ids), so that
--   * source systems can change their ids without breaking history,
--   * the same student/department is one row whichever source it came from,
--   * key 0 is reserved for the "Unknown" member (walk-ins, missing departments).
-- dim_date uses the "smart" key YYYYMMDD, the Kimball convention for date dimensions.
-- =====================================================================================
USE library_dw;   -- mysql-only

-- facts first, because they reference the dimensions
DROP TABLE IF EXISTS fact_book_loan;
DROP TABLE IF EXISTS fact_digital_usage;
DROP TABLE IF EXISTS fact_room_booking;
DROP TABLE IF EXISTS sec_student_identity;
DROP TABLE IF EXISTS dim_student;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_department;
DROP TABLE IF EXISTS dim_user_type;
DROP TABLE IF EXISTS dim_book;
DROP TABLE IF EXISTS dim_resource;
DROP TABLE IF EXISTS dim_room;
DROP TABLE IF EXISTS dim_time_slot;
DROP TABLE IF EXISTS dim_booking_purpose;

-- ------------------------------------------------------------------- DATE (role-playing)
-- Used as checkout date, return date, download date and booking date.
-- Every hierarchy level needed for drill-down / roll-up is pre-computed:
--   Year > Quarter > Month > Day        and        Year > Week > Day
CREATE TABLE dim_date (
    date_key          INTEGER      NOT NULL PRIMARY KEY,   -- 20240115
    full_date         DATE         NOT NULL UNIQUE,
    day_of_month      TINYINT      NOT NULL,
    day_of_week       TINYINT      NOT NULL,               -- 1 = Monday ... 7 = Sunday
    day_name          VARCHAR(10)  NOT NULL,
    is_weekend        TINYINT      NOT NULL CHECK (is_weekend IN (0,1)),
    iso_week          TINYINT      NOT NULL,
    iso_year          SMALLINT     NOT NULL,
    week_label        VARCHAR(10)  NOT NULL,               -- 2024-W03
    week_start_date   DATE         NOT NULL,               -- Monday of that week
    month_num         TINYINT      NOT NULL,
    month_name        VARCHAR(10)  NOT NULL,
    month_label       VARCHAR(7)   NOT NULL,               -- 2024-01
    quarter_num       TINYINT      NOT NULL,
    quarter_label     VARCHAR(7)   NOT NULL,               -- 2024-Q1
    year_num          SMALLINT     NOT NULL,
    semester          VARCHAR(20)  NOT NULL,               -- Semester 1 / Semester 2 / Long Vacation
    is_exam_period    TINYINT      NOT NULL CHECK (is_exam_period IN (0,1))
);

-- ------------------------------------------------------------------- DEPARTMENT
CREATE TABLE dim_department (
    department_key    INTEGER      NOT NULL PRIMARY KEY,
    department_code   VARCHAR(10)  NOT NULL UNIQUE,        -- CS, ENG, ...
    department_name   VARCHAR(60)  NOT NULL,               -- standardised name
    school            VARCHAR(60)  NOT NULL                -- higher level of the hierarchy
);

-- ------------------------------------------------------------------- STUDENT
-- Pseudonymised: the real StudentID is NOT stored here (see sec_student_identity).
-- Slowly Changing Dimension type 2 columns keep history if a student changes department.
CREATE TABLE dim_student (
    student_key       INTEGER      NOT NULL PRIMARY KEY,
    student_hash      CHAR(16)     NOT NULL,               -- salted SHA-256, stable join id
    student_id_masked VARCHAR(20)  NOT NULL,               -- STU-****-118
    department_key    INTEGER      NOT NULL,
    student_level     VARCHAR(20)  NOT NULL,               -- Undergraduate | Graduate | Unknown
    intake_year       SMALLINT,
    record_source     VARCHAR(20)  NOT NULL,               -- REGISTRAR | TRANSACTION | SYSTEM
    valid_from        DATE         NOT NULL,
    valid_to          DATE         NOT NULL,
    is_current        TINYINT      NOT NULL CHECK (is_current IN (0,1)),
    FOREIGN KEY (department_key) REFERENCES dim_department (department_key)
);

-- Restricted mapping table: surrogate key <-> real StudentID. Admin role only.
CREATE TABLE sec_student_identity (
    student_key       INTEGER      NOT NULL PRIMARY KEY,
    student_id        VARCHAR(20)  NOT NULL,               -- several keys per id after an SCD-2 change
    FOREIGN KEY (student_key) REFERENCES dim_student (student_key)
);

-- ------------------------------------------------------------------- USER TYPE (digital)
CREATE TABLE dim_user_type (
    user_type_key     INTEGER      NOT NULL PRIMARY KEY,
    user_type_name    VARCHAR(30)  NOT NULL UNIQUE,        -- Student, Graduate Student, Faculty, Staff
    academic_level    VARCHAR(30)  NOT NULL                -- Undergraduate | Graduate | Academic Staff | Support Staff
);

-- ------------------------------------------------------------------- BOOK (physical)
CREATE TABLE dim_book (
    book_key          INTEGER      NOT NULL PRIMARY KEY,
    isbn              VARCHAR(17)  NOT NULL UNIQUE,        -- 978-XXXXXXXXXX
    title             VARCHAR(255) NOT NULL,
    book_category     VARCHAR(30)  NOT NULL,               -- Textbook, Reference, Fiction, Research Monograph
    subject_area      VARCHAR(60)  NOT NULL
);

-- ------------------------------------------------------------------- DIGITAL RESOURCE
CREATE TABLE dim_resource (
    resource_key      INTEGER      NOT NULL PRIMARY KEY,
    resource_title    VARCHAR(255) NOT NULL,
    resource_type     VARCHAR(20)  NOT NULL,               -- E-book, Journal, Article
    UNIQUE (resource_title, resource_type)
);

-- ------------------------------------------------------------------- ROOM
CREATE TABLE dim_room (
    room_key          INTEGER      NOT NULL PRIMARY KEY,
    room_number       VARCHAR(10)  NOT NULL UNIQUE,        -- standardised R101
    floor_no          TINYINT      NOT NULL,
    capacity          SMALLINT     NOT NULL,
    capacity_band     VARCHAR(20)  NOT NULL,               -- 1-2 / 3-6 / 7-12 / 13+
    room_type         VARCHAR(30)  NOT NULL,
    has_projector     TINYINT      NOT NULL,
    has_whiteboard    TINYINT      NOT NULL,
    computers         SMALLINT     NOT NULL
);

-- ------------------------------------------------------------------- TIME SLOT
-- Standard 2-hour blocks 08:00-20:00.  Source values that only name a part of the day
-- ("Morning", "AM", "PM") map to a day-part-level member (precision = 'Day part').
CREATE TABLE dim_time_slot (
    time_slot_key     INTEGER      NOT NULL PRIMARY KEY,
    slot_label        VARCHAR(20)  NOT NULL UNIQUE,        -- 08:00-10:00 | Morning (unspecified)
    start_hour        TINYINT,                             -- NULL for day-part members
    end_hour          TINYINT,
    day_part          VARCHAR(10)  NOT NULL,               -- Morning | Afternoon | Evening
    slot_precision    VARCHAR(10)  NOT NULL                -- 2-hour | Day part
);

-- ------------------------------------------------------------------- BOOKING PURPOSE
CREATE TABLE dim_booking_purpose (
    purpose_key       INTEGER      NOT NULL PRIMARY KEY,
    purpose_name      VARCHAR(40)  NOT NULL UNIQUE,
    is_collaborative  TINYINT      NOT NULL
);
