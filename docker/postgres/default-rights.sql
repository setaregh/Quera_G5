-- Rights that every new table, sequence and function receives. Run as the postgres superuser.
--
-- Used on first start only, never before restoring a backup. A backup contains these defaults and
-- every exact right, but restoring only adds rights. With the defaults already in place, the web
-- role would also be able to read password hashes in the restored copy.

BEGIN;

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
