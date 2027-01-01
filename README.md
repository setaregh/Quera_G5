# Lost items

A web application for tracking items left behind after a ride. Passengers report a lost item in a
chat, an assistant asks follow-up questions, and support operators match the report with what
drivers have found.

**Status:** authentication and trips are implemented. See [Browser application](#browser-application) for UI coverage and pending APIs.

## Requirements

- [uv](https://docs.astral.sh/uv/getting-started/installation/). It installs Python 3.13 for you.
- [Docker](https://docs.docker.com/get-started/get-docker/) with Compose, for the database.

## Set up

Run these from the repository root.

1. Install the packages at their locked versions:

   ```bash
   uv sync
   ```

2. Create your two settings files:

   ```bash
   cp .env.example .env
   cp .env.admin.example .env.admin
   ```

3. Fill in the empty values: two in `.env` and three in `.env.admin`. Use a different one for each.
   This prints five you can use:

   ```bash
   uv run python -c "import secrets; [print(secrets.token_urlsafe(32)) for _ in range(5)]"
   ```

4. Start the database and wait until it is ready:

   ```bash
   docker compose up -d --wait
   ```

5. Create the tables:

   ```bash
   uv run alembic upgrade head
   ```

6. Load the test data:

   ```bash
   uv run python -m migrations.seed
   ```

7. Start the backend:

   ```bash
   uv run uvicorn --factory app.main:create_app --reload --timeout-graceful-shutdown 10
   ```

Open <http://127.0.0.1:8000/api/health> to see that it works. The API documentation is at
<http://127.0.0.1:8000/docs>. If something in the setup is wrong, the backend does not start and says
what to do.

## Test accounts

The test data creates four accounts. They all use the password `lost-items-demo`.

| Username | Role | Useful for |
|---|---|---|
| `passenger1` | Passenger | Case C-14, from the ride that ended at 19:24 |
| `passenger2` | Passenger | Case C-15, from the ride that ended at 19:51 in the same car |
| `operator1` | Operator | Responsible for C-14 and C-20 |
| `operator2` | Operator | Responsible for C-15 |

C-16 to C-19 are four chats with the assistant. The driver reports F-71 and F-82 describe the same
object but are not merged yet, and F-93 is a different one from another car.

Use the login endpoint described in [Authentication](docs/authentication.md) to sign in.

## Start again with fresh data

```bash
uv run python -m scripts.reset_dev_db
```

This deletes everything in your development database, creates the tables and loads the test data. It
asks first, and it refuses to run outside development or on a database on another machine. Stop the
backend before you run it.

The automated tests use their own database and rebuild it on every run, so it never needs a reset.

## Check your work

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
```

All four must pass before a pull request is merged. The tests need the database container. Without it,
run `uv run pytest -m "not db"` for the rest.

## Documentation

- [Building a feature](docs/team-integration.md): **start here** to write a feature.
- [Test results](RESULTS.md): what was tested, the real output, and what is not tested yet.
- [Authentication](docs/authentication.md): login, logout and protected requests.
- [Support panel](docs/support-panel.md): the API for operators, and live updates.
- [Chat](docs/chat.md): the passenger's chat, the streamed replies and the AI model.
- [Architecture](docs/architecture.md): the parts, and the path of a change.
- [Decisions](docs/decisions/README.md): why it is built this way.
- [Database](docs/database.md): tables, rules and how to use the models.
- [Security](docs/security.md): protections, and what each feature must do.
- [Operations](docs/operations.md): starting, stopping, backup and recovery.
- [Development guide](docs/development-guide.md): branches, commits, settings, migrations
  and packages.

## Browser application

Run the backend above, then start a second terminal at the repository root.
Use Node.js 24 and pnpm 11 (tested with 24.24.0 and 11.25.0).

```bash
cd frontend
pnpm install --frozen-lockfile --ignore-scripts
pnpm dev
```

Open the local URL printed by Vite and use a test account above. The development proxy
forwards /api to http://127.0.0.1:8000. Serve the production build from frontend/dist
with /api on the same HTTPS origin. The JWT stays in sessionStorage until logout,
expiry or closing the tab. Account-specific drafts stay in memory, and reloading clears them. Times are displayed in Tehran time.

Login, logout, identity, passenger trips and the operator's support panel use the FastAPI routes.
Passengers can reopen a case from its trip, follow the assistant's reply, stop or retry it
and ask for an operator. Operators can look up vehicles and register driver reports.
Operators can summarize a chat, and edit, approve or reject the summary. Inventory reads and matching
are [pending](frontend/agent.md). Use the server's
default `AI_MODE=mock` for local testing. Keep provider credentials on the server.
See [browser checks](RESULTS.md#browser-checks) for tests and outstanding integration work.

### Delivery path

The first two steps exist in the UI. Dashed arrows describe pending backend integration.

```mermaid
flowchart TD
  A["Items.tsx · RecordCard"] --> B["App.tsx · Workspace.run"]
  B -.-> C["Workflow.execute · reservation ID and client action ID"]
  C -.-> D["CurrentOperator · lock_case · verify owner and active reservation"]
  D -.-> E["One PostgreSQL transaction · deliver reservation, close case, record_event, append passenger message"]
  E -.-> F["Workflow.read · latest"]
  F --> G["Items and Support · Chat"]
```

The service must roll back every delivery change on failure. After an uncertain response,
the client refreshes and reuses the original action ID and payload on an identical retry.
A cancellation targets its original reservation. Looking up the current reservation by item
could cancel a later claimant's reservation. The browser test checks the ID sent by the form.
The database replay scenario is pending.

For handoff, applying responses in arrival order would let a delayed response restore the
previous owner. The UI test applies revision 2 followed by revision 1 and checks that the
previous operator's draft remains visible with sending disabled.

### Team

| Jira work | Contributor |
| --- | --- |
| Database and seed | Kamyar Nakhaei |
| Authentication and trips | Mehrnoosh Mashouf |
| Chat and streaming | Sepehr Yekta |
| Support cases | Negar Parvaresh |
| Found items | Alex.zareee |
| Reservations and delivery | setare gholamzade |
| Frontend, integration and QA | Mojtaba Poshtvan |
