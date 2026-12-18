-- =====================================================================================
-- 07_security_rbac.sql
-- ROLE-BASED ACCESS CONTROL, ROW-LEVEL SECURITY, MASKING AND AUDIT
--
-- Part A (portable)  - security catalogue + audit tables. Used by both MySQL and the
--                      SQLite demo (05_Analytics_Package/security_layer.py enforces them).
-- Part B (mysql-only)- native MySQL 8 roles, GRANTs and department-filtered views.
-- =====================================================================================
USE library_dw;   -- mysql-only

-- ------------------------------------------------------------------ Part A: catalogue
DROP TABLE IF EXISTS sec_user_credential;
DROP TABLE IF EXISTS sec_role_permission;
DROP TABLE IF EXISTS sec_app_user;

CREATE TABLE sec_app_user (
    username          VARCHAR(40)  NOT NULL PRIMARY KEY,
    full_name         VARCHAR(80)  NOT NULL,
    role_name         VARCHAR(20)  NOT NULL CHECK (role_name IN ('admin','analyst','dept_head')),
    department_key    INTEGER,                    -- only for dept_head (row-level filter)
    is_active         TINYINT      NOT NULL DEFAULT 1,
    FOREIGN KEY (department_key) REFERENCES dim_department (department_key)
);

-- privilege: SELECT | WRITE ; object_pattern uses SQL LIKE syntax
CREATE TABLE sec_role_permission (
    role_name         VARCHAR(20)  NOT NULL,
    object_pattern    VARCHAR(60)  NOT NULL,
    privilege         VARCHAR(10)  NOT NULL,
    PRIMARY KEY (role_name, object_pattern, privilege)
);

INSERT INTO sec_role_permission VALUES ('admin',     '%',          'SELECT');
INSERT INTO sec_role_permission VALUES ('admin',     '%',          'WRITE');
INSERT INTO sec_role_permission VALUES ('analyst',   'dim\_%',     'SELECT');
INSERT INTO sec_role_permission VALUES ('analyst',   'fact\_%',    'SELECT');
INSERT INTO sec_role_permission VALUES ('analyst',   'v\_%',       'SELECT');
INSERT INTO sec_role_permission VALUES ('dept_head', 'my\_%',      'SELECT');
INSERT INTO sec_role_permission VALUES ('dept_head', 'dim\_date',  'SELECT');

-- Demo accounts (passwords are managed by the DBMS / identity provider, never stored here)
INSERT INTO sec_app_user VALUES ('dw_admin',     'Data Warehouse Administrator', 'admin',     NULL, 1);
INSERT INTO sec_app_user VALUES ('lib_analyst',  'Library Data Analyst',          'analyst',   NULL, 1);
INSERT INTO sec_app_user VALUES ('director',     'Library Director',              'analyst',   NULL, 1);
INSERT INTO sec_app_user VALUES ('head_cs',      'Head of Computer Science',      'dept_head', 1,    1);
INSERT INTO sec_app_user VALUES ('head_eng',     'Head of Engineering',           'dept_head', 2,    1);

-- Login credentials for the prototype access layer (in MySQL the server's own account
-- passwords play this role). Only a salted PBKDF2-HMAC-SHA256 hash is stored - never the
-- password. Filled by 07_Security_Documentation/scripts/manage_users.py init.
CREATE TABLE sec_user_credential (
    username          VARCHAR(40)  NOT NULL PRIMARY KEY,
    password_salt     VARCHAR(64)  NOT NULL,      -- 16 random bytes, hex
    password_hash     VARCHAR(128) NOT NULL,      -- PBKDF2-HMAC-SHA256, hex
    hash_iterations   INTEGER      NOT NULL,
    failed_attempts   INTEGER      NOT NULL DEFAULT 0,
    locked_until      DATETIME,                   -- set after 5 wrong passwords (15 min)
    password_changed  DATETIME     NOT NULL,
    last_login        DATETIME,
    FOREIGN KEY (username) REFERENCES sec_app_user (username)
);

CREATE TABLE IF NOT EXISTS sec_audit_log (
    audit_id          INTEGER      NOT NULL PRIMARY KEY,
    event_time        DATETIME     NOT NULL,
    username          VARCHAR(40)  NOT NULL,
    role_name         VARCHAR(20),
    action            VARCHAR(20)  NOT NULL,      -- LOGIN | QUERY | DENIED | ETL | BACKUP | RESTORE
    object_name       VARCHAR(255),
    statement_text    VARCHAR(2000),
    rows_returned     INTEGER,
    outcome           VARCHAR(20)  NOT NULL       -- ALLOWED | DENIED | ERROR
);

-- ------------------------------------------------------------------ Part B: MySQL roles
CREATE ROLE IF NOT EXISTS 'dw_admin_role', 'dw_analyst_role', 'dw_dept_head_role';   -- mysql-only

-- Admin: full access, may grant to others
GRANT ALL PRIVILEGES ON library_dw.* TO 'dw_admin_role' WITH GRANT OPTION;            -- mysql-only

-- Analyst: read-only on the dimensional model; NO access to identity mapping, staging,
-- ETL internals or the audit log
GRANT SELECT ON library_dw.dim_date               TO 'dw_analyst_role';               -- mysql-only
GRANT SELECT ON library_dw.dim_department         TO 'dw_analyst_role';               -- mysql-only
GRANT SELECT ON library_dw.dim_student            TO 'dw_analyst_role';               -- mysql-only
GRANT SELECT ON library_dw.dim_user_type          TO 'dw_analyst_role';               -- mysql-only
GRANT SELECT ON library_dw.dim_book               TO 'dw_analyst_role';               -- mysql-only
GRANT SELECT ON library_dw.dim_resource           TO 'dw_analyst_role';               -- mysql-only
GRANT SELECT ON library_dw.dim_room               TO 'dw_analyst_role';               -- mysql-only
GRANT SELECT ON library_dw.dim_time_slot          TO 'dw_analyst_role';               -- mysql-only
GRANT SELECT ON library_dw.dim_booking_purpose    TO 'dw_analyst_role';               -- mysql-only
GRANT SELECT ON library_dw.fact_book_loan         TO 'dw_analyst_role';               -- mysql-only
GRANT SELECT ON library_dw.fact_digital_usage     TO 'dw_analyst_role';               -- mysql-only
GRANT SELECT ON library_dw.fact_room_booking      TO 'dw_analyst_role';               -- mysql-only
GRANT SELECT ON library_dw.v_library_usage        TO 'dw_analyst_role';               -- mysql-only
GRANT SELECT ON library_dw.v_usage_cube           TO 'dw_analyst_role';               -- mysql-only
GRANT SELECT ON library_dw.v_loan_detail          TO 'dw_analyst_role';               -- mysql-only
GRANT SELECT ON library_dw.v_digital_usage_detail TO 'dw_analyst_role';               -- mysql-only
GRANT SELECT ON library_dw.v_room_booking_detail  TO 'dw_analyst_role';               -- mysql-only

-- Department head: row-level security through views that filter on the logged-in user.
-- The views run with DEFINER rights, so the head needs no access to the base tables.
CREATE OR REPLACE SQL SECURITY DEFINER VIEW my_usage_cube AS
SELECT c.* FROM v_usage_cube c
JOIN dim_department dp ON dp.department_code = c.department_code
JOIN sec_app_user su   ON su.department_key = dp.department_key
WHERE su.username = SUBSTRING_INDEX(CURRENT_USER(), '@', 1) AND su.is_active = 1;     -- mysql-only

CREATE OR REPLACE SQL SECURITY DEFINER VIEW my_loan_detail AS
SELECT l.* FROM v_loan_detail l
JOIN dim_department dp ON dp.department_name = l.department_name
JOIN sec_app_user su   ON su.department_key = dp.department_key
WHERE su.username = SUBSTRING_INDEX(CURRENT_USER(), '@', 1) AND su.is_active = 1;     -- mysql-only

CREATE OR REPLACE SQL SECURITY DEFINER VIEW my_room_booking_detail AS
SELECT r.* FROM v_room_booking_detail r
JOIN dim_department dp ON dp.department_name = r.department_name
JOIN sec_app_user su   ON su.department_key = dp.department_key
WHERE su.username = SUBSTRING_INDEX(CURRENT_USER(), '@', 1) AND su.is_active = 1;     -- mysql-only

GRANT SELECT ON library_dw.my_usage_cube          TO 'dw_dept_head_role';             -- mysql-only
GRANT SELECT ON library_dw.my_loan_detail         TO 'dw_dept_head_role';             -- mysql-only
GRANT SELECT ON library_dw.my_room_booking_detail TO 'dw_dept_head_role';             -- mysql-only
GRANT SELECT ON library_dw.dim_date               TO 'dw_dept_head_role';             -- mysql-only

-- Named accounts (TLS required = encryption in transit)
CREATE USER IF NOT EXISTS 'dw_admin'@'%'    IDENTIFIED BY 'CHANGE_ME_1' REQUIRE SSL;  -- mysql-only
CREATE USER IF NOT EXISTS 'lib_analyst'@'%' IDENTIFIED BY 'CHANGE_ME_2' REQUIRE SSL;  -- mysql-only
CREATE USER IF NOT EXISTS 'director'@'%'    IDENTIFIED BY 'CHANGE_ME_3' REQUIRE SSL;  -- mysql-only
CREATE USER IF NOT EXISTS 'head_cs'@'%'     IDENTIFIED BY 'CHANGE_ME_4' REQUIRE SSL;  -- mysql-only
CREATE USER IF NOT EXISTS 'head_eng'@'%'    IDENTIFIED BY 'CHANGE_ME_5' REQUIRE SSL;  -- mysql-only
GRANT 'dw_admin_role'     TO 'dw_admin'@'%';                                          -- mysql-only
GRANT 'dw_analyst_role'   TO 'lib_analyst'@'%', 'director'@'%';                       -- mysql-only
GRANT 'dw_dept_head_role' TO 'head_cs'@'%', 'head_eng'@'%';                           -- mysql-only
SET DEFAULT ROLE ALL TO 'dw_admin'@'%', 'lib_analyst'@'%', 'director'@'%', 'head_cs'@'%', 'head_eng'@'%';  -- mysql-only

-- ETL service account: write on staging/dw tables, nothing else
GRANT SELECT, INSERT, UPDATE, DELETE, DROP, CREATE ON library_dw.* TO 'etl_service'@'%';  -- mysql-only

-- Audit: data changes on the identity table are recorded by trigger (SELECTs are logged
-- by the audit_log plugin / application layer, see security_implementation.pdf)
CREATE TRIGGER trg_audit_identity_update AFTER UPDATE ON sec_student_identity FOR EACH ROW
INSERT INTO sec_audit_log (audit_id, event_time, username, role_name, action, object_name, statement_text, rows_returned, outcome)
SELECT COALESCE(MAX(a.audit_id),0)+1, NOW(), CURRENT_USER(), NULL, 'UPDATE',
       'sec_student_identity', CONCAT('student_key=', NEW.student_key), 1, 'ALLOWED'
FROM sec_audit_log a;                                                                 -- mysql-only
