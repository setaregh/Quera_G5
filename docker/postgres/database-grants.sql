-- Who may connect to a database and use its schema. Run as the postgres superuser, connected to it.
-- Used on first start for each database, and before restoring a backup into a new one.

BEGIN;

SELECT current_database() AS this_database \gset

REVOKE ALL ON DATABASE :"this_database" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"this_database"
    TO app_migrator, app_user, app_provisioner, app_readonly;

ALTER SCHEMA public OWNER TO app_migrator;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO app_user, app_provisioner, app_readonly;

COMMIT;
