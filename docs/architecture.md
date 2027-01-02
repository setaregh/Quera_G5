# Architecture

One FastAPI application and one PostgreSQL database. Each feature is a folder inside the application.
PostgreSQL is the only place where state is kept.

```mermaid
flowchart LR
    browser[Browser]
    subgraph backend[Backend process]
        middleware[Request ID,<br/>log and errors]
        router[Feature router<br/>who is asking?]
        service[Feature service<br/>one transaction]
        background[Background work<br/>AI replies, sweep]
    end
    subgraph postgres[PostgreSQL]
        rules[(Tables, rules<br/>and rights)]
    end
    ai[AI provider]

    browser --> middleware --> router --> service
    router -. starts .-> background
    service -- "request pool, 8" --> rules
    background -- "background pool, 2" --> rules
    background --> ai
```

## The parts

| Part | Job | State |
|---|---|---|
| `backend/app/main.py`, `dependencies.py`, `error_handlers.py` | Put the parts together for the web | Built |
| `backend/app/db/` | Connections, locks, leases, startup checks | Built |
| `backend/app/core/` | Settings, errors, log, background work, password hashing | Built |
| `backend/app/models/` | The 13 tables | Built |
| `migrations/` | The schema, its rules and rights, and the test data | Built |
| `scripts/` | Reset, backup, restore, integrity check | Built |
| `modules/health/` | A small example, and the health check | Built |
| `modules/auth/` | JWT login, logout and account checks | Built |
| `modules/trips/` | The trips of a passenger | Built |
| `modules/support/` | The [support panel](support-panel.md): lists, accepting, handing over, notes and replies | Built |
| `modules/operator_requests/` | A passenger asks for an operator | Built |
| `modules/reservations/` | Reserving, cancelling and delivering an item | Built |
| `modules/chat/` | The [passenger's chat](chat.md): messages, and the assistant's streamed replies | Built |
| `modules/summaries/` | [Summaries of a chat](support-panel.md#summaries) for operators | Built |
| `modules/items/` | [Found items](driver-reports.md): driver reports, similar cases, corrections and merging | Built |
| `frontend/` | The pages of passengers and operators | Built |

Each part uses only parts below it: features use `db` and `core`, `db` uses `core`, and `core` uses
neither. Scripts and migrations use `db` and `core` as well.

## The path of a change

1. **Middleware** gives the request an ID, which is in every log line and every error.
2. **The router** checks the token and the shape of the data. An unknown field is refused.
3. **The service** opens one transaction and locks the rows it needs, in the fixed order.
4. **It checks permission and state** after locking, because an operator may have handed over the case a
   moment ago.
5. **It writes everything together:** the change, its line in the history and the chat message.
6. **PostgreSQL** refuses the write if a rule would break, and nothing is saved.
7. **If the answer gets lost,** the browser repeats the request with the same ID. The service finds the
   first result and returns it again.

The [delivery path](../README.md#delivery-path) shows this for "record delivery", with the real names of
modules and functions.

## Where a rule belongs

| Kind of rule | Place | Example |
|---|---|---|
| Must hold whatever code runs | PostgreSQL | One live reservation per item |
| Who may see or do something | Service | Only the responsible operator may answer |
| Shape of the data | Request schema | A message is not empty |

## More

- [Decisions](decisions/README.md): why it is built this way, and what we did not choose
- [Database](database.md): tables and rules
- [Security](security.md): threats and protections
- [Building a feature](team-integration.md): how to use all of this
