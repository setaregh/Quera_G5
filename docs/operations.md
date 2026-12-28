# Operations

How to run the backend outside a developer's machine, and what to do when something fails.

## Start

**There is no complete production setup yet.** The PostgreSQL container in `compose.yaml` publishes no
port, so a backend outside of it cannot connect. It also has no TLS certificate, and in production the
backend refuses an unencrypted connection. Before the first real deployment, the team has to choose:

- **A managed PostgreSQL service.** Create the roles there with the SQL files in `docker/postgres/`. The
  commands for backup and restore refuse to run, so use the tools of the service.
- **The container.** It then needs a certificate, and the backend needs a container of its own in the
  same network.

With a database that the backend can reach:

1. Fill in `.env` and `.env.admin`, with `APP_ENV=production` and `DB_SSL=verify-full`, or `require`
   if the certificate cannot be checked.
2. Back up the database if it holds data, then update its schema: `uv run alembic upgrade head`.
3. Start the backend:

   ```bash
   uv run uvicorn --factory app.main:create_app --timeout-graceful-shutdown 10
   ```

`GET /api/health` answers 200 when the backend can use the database, and 503 when it cannot.

To run more than one worker, see
[Workers and connections](development-guide.md#workers-and-connections).

## Stop and restart

Send the backend `SIGTERM`, or press Ctrl+C once. It then:

1. Accepts no new connections.
2. Waits up to 10 seconds for open answers. A chat stream could otherwise hold it up for a long time.
   This limit exists only with `--timeout-graceful-shutdown`.
3. Stops its background work. AI replies are marked as interrupted, for which they have 5 seconds.
4. Closes its database connections.

Whatever manages the process should wait at least 20 seconds before it kills it. PostgreSQL gets 60
seconds from Compose.

**If the process is killed or crashes,** its AI replies still look active. The next backend process, or
another one that is running, ends them within 25 seconds. The passenger can then try again.

## Back up

```bash
uv run python -m scripts.backup
```

This saves `backups/<database>-<time in UTC>.dump` and checks that the file can be read. The backend can
keep running. If anything fails, no file is left behind.

- **Make one every day, and before every migration in production.** Nothing does this automatically yet.
- **Keep it encrypted, and on another machine.** The file is compressed but not encrypted, and holds
  every chat and password hash. Only the user who made it can read it.
- **A Docker volume is not a backup.** `docker compose down -v` deletes it.

The team still has to decide how much data may be lost, how long backups are kept, and who can read
them. Daily backups can lose up to a day of work.

## Recover

1. Stop the backend.
2. Restore the backup into a **new** database:

   ```bash
   uv run python -m scripts.restore backups/<file>.dump lost_items_restored
   ```

   This also runs the integrity check, and says whether the schema needs an update.
3. Set `DB_NAME=lost_items_restored` in `.env`, and start the backend.
4. Keep the old database until you are sure that the new one is complete.

The command never changes an existing database. If the restore fails, it removes the new one again.
Restore only files that you made yourself.

Practise this once a month. A backup that was never restored may not work.

> **Do not restore by hand with `pg_restore`** after running `default-rights.sql`. The web role could
> then read password hashes in the copy, because restoring adds rights but removes none.

These commands work with the PostgreSQL container on the same machine. They refuse to run if `DB_HOST`
is another server.

## Check the stored data

```bash
uv run python -m scripts.check_integrity
```

It changes nothing, prints only IDs, and exits with 1 if it finds something. PostgreSQL already prevents
most mistakes. This looks for the ones it cannot prevent:

| Finding | Likely cause |
|---|---|
| Event that the passenger was never told about | A service saved an event without `record_event` |
| Closed case that still holds an item | A service closed a case without ending its reservation |
| Case closed as delivered, although nothing was delivered | A service skipped the reservation |
| AI run without a worker that nothing has ended | No backend process is running |
| Reply or summary that waits for an AI run that has ended | Somebody ended the run without `end_run` |
| Complete reply whose AI run did not succeed | A worker wrote without `owned_run` |
| Case assigned to someone who is not an operator | A missing role check, or a changed role |
| Trip of someone who is not a passenger | Wrong imported data |

After a restore, an AI run without a worker is normal if a reply was being written during the backup. The
backend ends it when it starts.

For anything else, find the bug first. Then correct the data with a migration, so that the change is reviewed and recorded.
