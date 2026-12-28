-- Runs once, as the postgres superuser, when the data volume is empty.
-- Creates the four application roles, the application database and the test database.

-- A failed CREATE ROLE would otherwise write its password to the server log.
SET log_min_error_statement = 'panic';

\getenv db_name DB_NAME
\set test_db_name :db_name _test
\getenv migrator_password DB_MIGRATOR_PASSWORD
\getenv app_password DB_PASSWORD
\getenv readonly_password DB_READONLY_PASSWORD

-- Owns the tables. Used by migrations, test data, reset and restore.
CREATE ROLE app_migrator LOGIN PASSWORD :'migrator_password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 5;

-- The running web process: 10 connections per worker, up to 4 workers during a restart, 5 spare.
CREATE ROLE app_user LOGIN PASSWORD :'app_password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 45;

-- Administrator commands. Cannot log in until the team approves those commands.
CREATE ROLE app_provisioner NOLOGIN
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 2;

-- Backups and inspection. May log in only at the end of this file.
CREATE ROLE app_readonly NOLOGIN PASSWORD :'readonly_password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 5;

-- Safety limits. A session can change its own, so these are not a security boundary.
ALTER ROLE app_user SET lock_timeout = '5s';
ALTER ROLE app_user SET statement_timeout = '15s';
ALTER ROLE app_user SET idle_in_transaction_session_timeout = '10s';
ALTER ROLE app_user SET transaction_timeout = '30s';
ALTER ROLE app_migrator SET lock_timeout = '5s';
ALTER ROLE app_readonly SET default_transaction_read_only = on;

CREATE DATABASE :"db_name";
CREATE DATABASE :"test_db_name";

\connect :"db_name"
\ir /opt/lost-items/database-grants.sql
\ir /opt/lost-items/default-rights.sql

\connect :"test_db_name"
\ir /opt/lost-items/database-grants.sql
\ir /opt/lost-items/default-rights.sql

-- The health check logs in as this role, so it passes only if everything above succeeded.
ALTER ROLE app_readonly LOGIN;
