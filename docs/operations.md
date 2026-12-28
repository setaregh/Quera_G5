# Operations

How to run the backend outside a developer's machine, and what to do when something fails.

## Start

1. Fill in `.env` and `.env.admin`, with `APP_ENV=production` and `DB_SSL=verify-full`, or `require`
   if the certificate cannot be checked.
2. Start PostgreSQL without a published port: `docker compose -f compose.yaml up -d --wait`.
3. Back up the database if it holds data, then update its schema: `uv run alembic upgrade head`.
4. Start the backend:

   ```bash
   uv run uvicorn --factory app.main:create_app --timeout-graceful-shutdown 10
   ```

`GET /api/health` answers 200 when the backend can use the database, and 503 when it cannot.

The PostgreSQL container has no TLS certificate, and a backend in production refuses an unencrypted
connection. Before the first real deployment, add a certificate or use a managed PostgreSQL service.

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
