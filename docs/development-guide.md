# Development guide

Follow the [README](../README.md) first to install the project and start the backend.

## Where things are

| Path | Contents |
|---|---|
| `backend/app/main.py` | Builds the web application |
| `backend/app/dependencies.py` | What a route can ask for: session, database, background work, settings |
| `backend/app/error_handlers.py` | Turns every error into an answer |
| `backend/app/core/` | Settings, errors, logging, background work and password hashing. Knows nothing about the database. |
| `backend/app/modules/` | One folder per feature. See [Building a feature](team-integration.md). |
| `compose.yaml` | The PostgreSQL container, safe for production |
| `compose.override.yaml` | Opens a local port, in development only |
| `docker/postgres/` | Creates the database roles and databases on first start |
| `backend/app/models/` | The database models |
| `backend/app/db/` | Connections, locks, history, AI run leases, rule answers, schema version and the lists of allowed values |
| `migrations/` | Every change to the database schema, in order, and the test data in `seed.py` |
| `scripts/` | Commands for reset, backup, restore and checking the data |
| `tests/` | Automated tests. Those in `tests/db/` need the database container. |
| `pyproject.toml` | Packages, and the rules for lint, types and tests |
| `uv.lock` | Exact package versions. Always commit it. |

## Branches and commits

- `main` always works. Changes reach it only through a pull request.
- Use one branch per piece of work, named `<type>/<short-description>`, for example
  `feat/reservation-service` or `fix/duplicate-messages`.
- Write commit messages as [Conventional Commits](https://www.conventionalcommits.org/):
  `<type>: <what the change does>`, for example `feat: reserve an item for a case`.
- Common types are `feat`, `fix`, `docs`, `test`, `refactor`, `build` and `chore`.
- Keep each commit to one purpose, and run the four checks before pushing.

## Settings

There are two settings files. Neither is in git.

| File | Read by | Contains |
|---|---|---|
| `.env` | The web process, migrations and scripts | Database location, web password, token secret |
| `.env.admin` | The database container, migrations, scripts and administrator commands | Administrative database passwords |

The web process refuses to start if it can see an administrative password. This way, a break-in
through the web application cannot reach those passwords.

### Web settings

| Name | Required | Default | Rule |
|---|---|---|---|
| `APP_ENV` | Yes | | `development`, `test` or `production` |
| `DB_HOST` | No | `127.0.0.1` | |
| `DB_PORT` | No | `5432` | 1 to 65535 |
| `DB_NAME` | No | `lost_items` | |
| `DB_PASSWORD` | Yes | | At least 16 characters |
| `JWT_SECRET` | Yes | | At least 32 characters |
| `DB_SSL` | No | `disable` | `disable`, `require` or `verify-full`. Production refuses `disable`. Migrations and scripts use it too. |
| `MAX_WEB_WORKERS` | No | `2` | See below |
| `WEB_CONCURRENCY` | No | `1` | How many workers to start. Set it in the environment, not in `.env`. |
| `AI_MODE` | No | `mock` | `mock` needs no internet or key. `live` needs the next three. |
| `AI_BASE_URL` | No | OpenRouter | The address of any provider with the OpenAI chat API |
| `AI_API_KEY` | If live | | |
| `AI_MODEL` | If live | | The name of the model at that provider |
| `AI_DISABLE_THINKING` | No | `false` | `true` for models that think before they answer, such as DeepSeek V4.1 |

### Workers and connections

A worker uses at most 10 database connections: 8 for requests and 2 for background work. During a
restart, old and new workers run together, so two workers can need 40. The `app_user` role is limited
to 45.

The backend refuses to start if `MAX_WEB_WORKERS` does not fit. To allow more, first raise the limit in
`docker/postgres/initdb/01-roles-and-databases.sql`. That file runs only on an empty volume, so run
`ALTER ROLE app_user CONNECTION LIMIT 60` in the console of an existing database too.

Start workers with `WEB_CONCURRENCY`, not with `--workers`, because the backend cannot see that one.

### Add a web setting

1. Add a field to `WebSettings` in `backend/app/core/config.py`. Use `SecretStr` for a secret.
2. Add the same name to `.env.example`, without a real value.
3. Add it to the table above.

An unknown name in `.env` is an error, so a typing mistake cannot go unnoticed.

Ask for `SettingsDep` in a route. Do not read `os.environ` in feature code.

### Admin settings

The database container, migrations and scripts all need this file. Only code under `migrations/`,
`scripts/` and `commands.py` files may import `app.core.admin_settings`. Lint rejects it anywhere
else.

## Database

PostgreSQL 18 runs in Docker. The backend runs on your machine.

| Task | Command |
|---|---|
| Start, and wait until ready | `docker compose up -d --wait` |
| Stop, and keep the data | `docker compose stop` |
| Load the test data | `uv run python -m migrations.seed` |
| Delete everything and start again | `uv run python -m scripts.reset_dev_db` |
| Save a copy, or restore one | See [Operations](operations.md#back-up) |
| Look for problems in the stored data | `uv run python -m scripts.check_integrity` |
| View the log | `docker compose logs -f db` |
| Open a console | `docker compose exec db psql -U postgres -d lost_items` |

Data is in a Docker volume. It survives stopping, restarting and even deleting the container.

> **`docker compose down -v` deletes all data.** Use it only on your own machine, to start again from
> an empty database. A volume is not a backup.

### Databases and roles

The first start creates two databases: `lost_items` for the application, and `lost_items_test` for
the automated tests. Tests never connect to the first one.

| Role | Used by | Can do | Connections |
|---|---|---|---|
| `app_migrator` | Migrations, test data, reset, restore | Owns the tables | 5 |
| `app_user` | The web process | Reads and adds rows. Changes need a grant in a migration. Never deletes. | 45 |
| `app_provisioner` | Administrator commands | Nothing yet. It cannot log in until the team approves those commands. | 2 |
| `app_readonly` | Backups and inspection | Reads only | 5 |

The built-in `postgres` superuser is for the first start, recovery and this container's console.

A new table automatically lets `app_user` read and add rows, and nothing else. This applies only to
objects that `app_migrator` creates, so always run migrations as that role.

See [Database](database.md) for the tables and rules.

### Test data

Loading is safe to repeat. If the accounts already exist, it changes nothing. To add something to the
test data, change `migrations/seed.py` and its tests in `tests/db/test_test_data.py`, then reset your
database.

The codes C-1 to C-100 and F-1 to F-100 are kept for test data. The application starts at 101.

### Migrations

| Task | Command |
|---|---|
| Update your database to the latest schema | `uv run alembic upgrade head` |
| Create a migration from changed models | `uv run alembic revision --autogenerate -m "add phone to users"` |
| Show the SQL without running it | `uv run alembic upgrade head --sql` |
| Undo the last migration, on your own machine | `uv run alembic downgrade -1` |

Run the first one after every pull that brings a new migration. Nothing runs it for you.

To change the schema:

1. Agree on the change with the owner of the database.
2. Change the model, then create the migration. Use `references` for a link to another table and
   `related` for a relationship, both from `app.db.base`. They contain our rules for every link.
3. Read the generated file and correct it. Alembic does **not** notice changes to check constraints,
   computed columns, defaults, sequences, triggers, functions or rights.
4. Add the rights. `app_user` can read and add rows in a new table, but changing a column needs
   `GRANT UPDATE (column) ON table TO app_user`. Include `updated_at`, and `version` if the model has it,
   because SQLAlchemy writes them on every change. A new column on `users` or `driver_reports` also needs
   `GRANT SELECT (column)`, or every load of that table fails.
   If you limit inserts to some columns, include every nullable one. SQLAlchemy names them all.
5. Write one SQL statement per `op.execute`. The driver refuses several at once.
6. Update the tests. A new rule needs a test that breaks it and names it, in a file called
   `tests/db/test_*_rules.py`. A new table or column needs its rights listed in
   `tests/db/test_rights.py`. Both are checked for you.
7. Run the tests. They also compare the models with the migrated database and list any difference.

Never edit a migration that is already in `main`. Add a new one. If the tests report two latest
migrations, run `uv run alembic merge heads -m "merge migrations"`.

In production, [make a backup](operations.md#back-up) first, and never downgrade. That would delete data.

### When something goes wrong

- **"Can't locate revision".** Your database has a migration from another branch. Reset it.
- **A migration stops with a lock timeout.** Another migration is running, or a session is using the
  table. Nothing was changed, so wait and try again.
- **The container is unhealthy or keeps restarting.** Read `docker compose logs db`. A password that
  is missing or shorter than 16 characters is named there.
- **The first start failed halfway.** PostgreSQL runs its setup only on an empty volume, so fixing the
  cause is not enough. On your own machine, run `docker compose down -v` and start again.
- **Port 5432 is taken.** Set another `DB_PORT` in `.env`, then start again.
- **You changed a password in a settings file.** The database keeps the old one. In the console, run
  `\password app_user`, or the role you changed.

### In production

See [Operations](operations.md#start).

### Personal data in logs

The database log leaves out row contents when a write breaks a rule. The Python error for the same
event still quotes them. Our own log keeps only the text of our own errors, so log errors with
`logger.exception(...)` and never with `str(error)`.

## Tests

| Command | Runs |
|---|---|
| `uv run pytest` | Everything. Needs the database container. |
| `uv run pytest -m "not db"` | Only tests that need no database |
| `uv run pytest -k reservation` | Tests with "reservation" in their name |

The tests rebuild `lost_items_test` from the migrations on every run. Do not keep anything in it.

| File in `tests/db/` | Checks |
|---|---|
| `test_item_rules.py` | Reservations and merging, also at the same time |
| `test_message_rules.py` | Saved messages, replies, notes and summaries |
| `test_case_rules.py` | Cases, accepting them, and the history |
| `test_ai_run_rules.py`, `test_leases.py` | Leases and results of AI calls |
| `test_shutdown.py` | Stopping and killing a real server in the middle of a reply |
| `test_backup.py`, `test_integrity.py` | Backup, restore, and the search for problems in the data |
| `test_rights.py` | Every right of every role, exactly |
| `test_web_database.py`, `test_locks.py`, `test_startup.py` | Requests, sessions, pools, locks and startup checks |
| `test_migrations.py`, `test_models.py`, `test_roles.py` | The schema, the models and the database roles |

To test a database rule, ask for the `records` fixture. It adds valid rows as the web role, so a test
states only what it changes:

```python
async def test_reserved_item_cannot_be_reserved_again(records: Records) -> None:
    item = await records.item()
    await records.reservation(item)

    with refused_by("uq_reservations_one_live_per_item"):
        await records.reservation(item)
```

`refused_by` checks which rule refused the write, so a test cannot pass for the wrong reason. To test
two requests at the same time, use `race`. It fails unless the two really overlapped.

## Passwords

Use `await hash_password(...)` and `await verify_password(...)` from `app.core.passwords`. Read the
stored hash only with the `get_login_credentials` database function.

## Packages

```bash
uv add <package>         # needed by the application
uv add --dev <package>   # needed only for development
```

Commit `pyproject.toml` and `uv.lock` together.

## Rules the checks enforce

- Every function has type hints, and mypy runs in strict mode.
- SQL is never built from strings (`S608`).
- Imports are absolute, without wildcards.
- `print` is allowed only in scripts and commands.
- A test warning counts as a failure.

Code, comments and documentation are in English.
