# Development guide

Follow the [README](../README.md) first to install the project and start the backend.

## Where things are

| Path | Contents |
|---|---|
| `backend/app/main.py` | Builds the web application |
| `backend/app/core/` | Settings, and later errors and logging |
| `compose.yaml` | The PostgreSQL container, safe for production |
| `compose.override.yaml` | Opens a local port, in development only |
| `docker/postgres/` | Creates the database roles and databases on first start |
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
| `APP_ENV` | No | `development` | `development`, `test` or `production` |
| `DB_HOST` | No | `127.0.0.1` | |
| `DB_PORT` | No | `5432` | 1 to 65535 |
| `DB_NAME` | No | `lost_items` | |
| `DB_PASSWORD` | Yes | | At least 16 characters |
| `JWT_SECRET` | Yes | | At least 32 characters |

### Add a web setting

1. Add a field to `WebSettings` in `backend/app/core/config.py`. Use `SecretStr` for a secret.
2. Add the same name to `.env.example`, without a real value.
3. Add it to the table above.

An unknown name in `.env` is an error, so a typing mistake cannot go unnoticed.

Read settings from `request.app.state.settings`. Do not read `os.environ` in feature code.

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

### When something goes wrong

- **The container is unhealthy or keeps restarting.** Read `docker compose logs db`. A password that
  is missing or shorter than 16 characters is named there.
- **The first start failed halfway.** PostgreSQL runs its setup only on an empty volume, so fixing the
  cause is not enough. On your own machine, run `docker compose down -v` and start again.
- **Port 5432 is taken.** Set another `DB_PORT` in `.env`, then start again.
- **You changed a password in a settings file.** The database keeps the old one. In the console, run
  `\password app_user`, or the role you changed.

### In production

Use `compose.yaml` alone, so that no port is published:

```bash
docker compose -f compose.yaml up -d --wait
```

### Personal data in logs

The server log leaves out row contents when a write breaks a rule. The Python error for the same
event still contains them in `error.detail`, so never log or return that value.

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
