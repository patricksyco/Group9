-- =====================================================================================
-- 01_create_database.sql
-- University Library Analytics Data Warehouse  (target: MySQL 8.0+)
-- Creates the database, the character set, and the technical (service) accounts.
-- Role/permission grants live in 07_security_rbac.sql.
--
-- NOTE for the SQLite demo build: etl_script.py does not run this file - for SQLite the
-- database is simply the file library_dw.db, which the ETL creates in --mode full.
-- =====================================================================================

DROP DATABASE IF EXISTS library_dw;

CREATE DATABASE library_dw
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE library_dw;

-- Encryption at rest for every InnoDB table created in this schema
-- (requires the keyring component to be configured on the server - see
--  07_Security_Documentation/security_implementation.pdf)
ALTER DATABASE library_dw DEFAULT ENCRYPTION = 'Y';

-- Service account used by the ETL job (connects over TLS only)
CREATE USER IF NOT EXISTS 'etl_service'@'%' IDENTIFIED BY 'CHANGE_ME_ETL' REQUIRE SSL;
