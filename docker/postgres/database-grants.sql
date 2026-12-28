-- Rights inside one database. Run as the postgres superuser, connected to that database.
-- Used on first start for each database, and before restoring a backup into a new one.

BEGIN;

SELECT current_database() AS this_database \gset

REVOKE ALL ON DATABASE :"this_database" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"this_database"
    TO app_migrator, app_user, app_provisioner, app_readonly;

ALTER SCHEMA public OWNER TO app_migrator;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO app_user, app_provisioner, app_readonly;

-- Applied automatically to everything app_migrator creates later. A new table can be read and
-- added to, but changing it needs an explicit grant in its migration.
ALTER DEFAULT PRIVILEGES FOR ROLE app_migrator IN SCHEMA public
    GRANT SELECT, INSERT ON TABLES TO app_user;
ALTER DEFAULT PRIVILEGES FOR ROLE app_migrator IN SCHEMA public
    GRANT USAGE ON SEQUENCES TO app_user;
ALTER DEFAULT PRIVILEGES FOR ROLE app_migrator IN SCHEMA public
    GRANT SELECT ON TABLES TO app_readonly;
ALTER DEFAULT PRIVILEGES FOR ROLE app_migrator IN SCHEMA public
    GRANT SELECT ON SEQUENCES TO app_readonly;
ALTER DEFAULT PRIVILEGES FOR ROLE app_migrator
    REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;

COMMIT;
