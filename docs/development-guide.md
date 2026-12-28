# Development guide

Follow the [README](../README.md) first to install the project and start the backend.

## Where things are

| Path | Contents |
|---|---|
| `backend/app/main.py` | Builds the web application |
| `backend/app/core/` | Settings, and later errors and logging |
| `tests/` | Automated tests |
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
| `.env.admin` | Migrations, scripts and administrator commands only | Administrative database passwords |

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

Copy `.env.admin.example` to `.env.admin` when you need to run migrations or scripts. Only code
under `migrations/`, `scripts/` and `commands.py` files may import `app.core.admin_settings`. Lint
rejects it anywhere else.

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
