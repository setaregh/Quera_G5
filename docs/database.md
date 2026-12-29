# Database

PostgreSQL 18 holds all state and enforces the rules that must never be broken. This page explains
the tables, those rules and how to work with the models. To run the database, see the
[development guide](development-guide.md#database).

## Tables

```mermaid
erDiagram
    users ||--o{ login_sessions : "signs in with"
    users ||--o{ trips : "rides as passenger"
    vehicles ||--o{ trips : "used for"
    trips ||--o{ cases : "has"
    cases ||--o{ messages : "contains"
    cases ||--o{ internal_notes : "has"
    cases ||--o{ summaries : "has"
    cases ||--o{ reservations : "holds"
    cases |o--o{ case_events : "records"
    messages |o--o| model_runs : "written by"
    summaries |o--o| model_runs : "written by"
    found_items ||--o{ driver_reports : "described by"
    found_items ||--o{ reservations : "held by"
    found_items |o--o{ found_items : "merged into"
    vehicles ||--o{ driver_reports : "searched"
    reservations |o--o{ case_events : "appears in"
    case_events |o--o| messages : "announced by"
```

Most tables also point at `users`, to record who did something. Those links are left out above.

| Table | One row is |
|---|---|
| `users` | A passenger or a support operator |
| `login_sessions` | One revocable login, with an expiry and optional revocation time |
| `vehicles` | A car |
| `trips` | One ride by a passenger in a car |
| `cases` | One lost-item request and its chat |
| `messages` | One message in a chat, from a person, the assistant or the system |
| `internal_notes` | One staff-only note on a case |
| `summaries` | One AI summary of a chat, for staff |
| `model_runs` | One call to the AI provider, with its timing and tokens |
| `found_items` | One physical object |
| `driver_reports` | What a driver said in one call, under one tracking code |
| `reservations` | One item held for one case |
| `case_events` | One permanent line of history |

### Why items and reports are separate

A driver may report the same object twice, which creates two tracking codes. Reservations therefore
belong to the item, not to the report. When an operator confirms a duplicate, both reports point at
one item and the other item is marked as merged. `original_item_id` keeps where a report started.

### What is worked out instead of stored

- **An item's status.** It is delivered or reserved if it has such a reservation, otherwise free.
- **Whether a summary is outdated.** It is, once the passenger has written after `last_message_id`.

## Rules the database enforces

A write that breaks a rule fails, whichever code sends it. The error carries the name of the rule.
Each rule has a test in `tests/db/`.

| Rule | Name |
|---|---|
| An item has at most one active or delivered reservation | `uq_reservations_one_live_per_item` |
| A merged item cannot be reserved, and a reserved item cannot be merged away | `fk_reservations_live_item_unmerged` |
| An item is merged only into an item that is not merged, so there are no chains or cycles | `fk_found_items_target_unmerged` |
| A report never points at a merged item | `fk_driver_reports_item_unmerged` |
| An ended reservation never changes | `tr_reservations_ended_is_final` |
| A case in progress has an operator, and an earlier one has none | `ck_cases_operator` |
| Closing without delivery needs a reason | `ck_cases_close_reason` |
| A repeated message, note, report or click is saved once | `uq_messages_client_id`, `uq_internal_notes_client_id`, `uq_driver_reports_client_id`, `uq_case_events_action` |
| Each reservation is reserved, cancelled and delivered at most once in the history | `uq_case_events_once_per_reservation` |
| A question has at most one streaming or complete reply | `uq_messages_one_live_reply` |
| A saved message never changes | `tr_messages_final_is_immutable` |
| Streaming text can grow but not change | `tr_messages_text_only_grows` |
| An assistant reply starts as streaming | `tr_messages_reply_starts_streaming` |
| An AI run whose lease has expired can only be abandoned or cancelled | `tr_model_runs_expired_lease_is_lost` |
| An AI run with a valid lease cannot be abandoned | `tr_model_runs_live_lease_is_kept` |
| An ended AI run never changes | `tr_model_runs_ended_is_final` |
| Replies, summaries and events stay inside their own case | `fk_messages_reply_same_case`, `fk_messages_event_same_case`, `fk_summaries_message_same_case`, `fk_case_events_reservation_same_case` |

**Not enforced here:** who may see or do something. Every web request uses the same database role, so
services must check roles and ownership themselves.

### Columns that exist only for a rule

`found_items.target_is_merged`, `driver_reports.item_is_merged` and
`reservations.live_item_is_merged` are computed by PostgreSQL. They let a foreign key require an item
that is not merged. Never set or read them.

Login sessions expire after their creation time. The web role can insert sessions and update
only their `revoked_at` field. Authentication checks the session and active account on each request.
See [Authentication](authentication.md).

## What the web role may do

`app_user` can read and add rows in most tables, and change only listed columns. It can never delete.
The full list is at the top of the first file in `migrations/versions/`.

Two columns cannot be read at all:

| Column | Use this instead |
|---|---|
| `users.password_hash` | `get_login_credentials(username)`, for login only |
| `driver_reports.private_mark` | `get_private_marks(item_id, operator_id)`, which needs an active operator |

## Working with the models

```python
from app.models import Case, Message
```

- **Load relationships explicitly.** Async code cannot load them on first use, so doing that raises an
  error. Ask for them in the query: `select(Case).options(selectinload(Case.messages))`.
- **Never set `id`, `created_at` or a tracking code.** PostgreSQL creates them, and they are on the
  object after `await session.flush()`.
- **Use the lists in `app.db.enums`** for statuses and types, not plain strings. `ItemType` is the only
  one that the database does not check, so validate it in the API schema.
- **Do not touch `version`.** SQLAlchemy raises it on every change to a case, item or summary. A save
  based on an outdated copy raises `StaleDataError`.
- **Do not read protected columns.** Reading `password_hash` or `private_mark` raises an error.
- **Lock rows with the helpers** in `app.db.locks`, in this order: case, items, reservation, AI run. A
  fixed order prevents deadlocks. See [Building a feature](team-integration.md#locks).

## Conventions

- Table names are plural and names use `snake_case`.
- Every table has a UUID `id`. New ones roughly follow the order of creation, but chat order uses
  `messages.seq`.
- Times are stored in UTC with a time zone. The frontend converts them to Tehran time.
- Statuses are text with a check constraint, not PostgreSQL enum types.
- Every foreign key has an index and blocks deletion of the row it points to.
