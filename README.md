# Lost items

A web application for tracking items left behind after a ride. Passengers report a lost item in a
chat, an assistant asks follow-up questions, and support operators match the report with what
drivers have found.

**Status:** project setup only. The database, API features and frontend are not built yet.

## Requirements

- [uv](https://docs.astral.sh/uv/getting-started/installation/). It installs Python 3.13 for you.

## Set up

Run these from the repository root.

1. Install the packages at their locked versions:

   ```bash
   uv sync
   ```

2. Create your settings file:

   ```bash
   cp .env.example .env
   ```

3. Fill in `DB_PASSWORD` and `JWT_SECRET` in `.env`. This prints a value you can use:

   ```bash
   uv run python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

4. Start the backend:

   ```bash
   uv run uvicorn --factory app.main:create_app --reload
   ```

The API documentation is then at <http://127.0.0.1:8000/docs>. If a setting is missing or too weak,
the backend stops and names it.

## Check your work

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
```

All four must pass before a pull request is merged.

## Documentation

- [Development guide](docs/development-guide.md): branches, commits, settings and packages.
