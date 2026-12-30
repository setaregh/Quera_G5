# Building a feature

How to use the shared foundation. Read the [database page](database.md) as well if your feature
stores anything.

## Where your code goes

Each feature has one folder in `backend/app/modules/`, with three files. `health` is a small working
example.

| File | Does | Does not |
|---|---|---|
| `schemas.py` | Describes the data that goes in and out | |
| `router.py` | Checks who is asking, then calls one service function | Query the database |
| `service.py` | Checks, locks and changes data | Know about HTTP |

Then add your router to `FEATURE_ROUTERS` in `backend/app/main.py`. New public feature routes use
`/api/v1`, as in the auth module. The existing `/api/health` route remains available.

A route asks for what it needs in its parameters. Everything on offer is in `app.dependencies`:
`SessionDep`, `DatabaseDep`, `BackgroundDep` and `SettingsDep`.

## A complete example

This adds an internal note to a case. Repeating the request returns the first note.

```python
# schemas.py
class NewNote(RequestSchema):
    client_note_id: uuid.UUID
    content: str = Field(min_length=1, max_length=4000)


class NoteResponse(ResponseSchema):
    id: uuid.UUID
    content: str
    created_at: datetime
```

```python
# router.py
@router.post("/cases/{case_id}/notes")
async def add_note(
    case_id: uuid.UUID, note: NewNote, operator: CurrentOperator, session: SessionDep
) -> NoteResponse:
    saved = await service.add_note(session, case_id, operator.id, note)
    return NoteResponse.model_validate(saved)
```

```python
# service.py
async def add_note(
    session: AsyncSession, case_id: uuid.UUID, operator_id: uuid.UUID, note: NewNote
) -> InternalNote:
    async with session.begin():
        case = await lock_case(session, case_id)

        # First of all, so that a repeated request gets the same answer whatever happened since
        sent_before = await session.scalar(
            select(InternalNote).where(
                InternalNote.author_id == operator_id,
                InternalNote.client_note_id == note.client_note_id,
            )
        )
        if sent_before:
            return sent_before

        if case.status is CaseStatus.CLOSED:
            raise ConflictError("case_closed", "The case is already closed.")

        saved = InternalNote(
            case_id=case.id,
            author_id=operator_id,
            client_note_id=note.client_note_id,
            content=note.content,
        )
        session.add(saved)
        await session.flush()
        return saved
```

Import `CurrentOperator` or `CurrentUser` from `app.modules.auth.dependencies`. See
[Authentication](authentication.md) for the bearer-token flow.

## Transactions

- **One public service function is one transaction:** `async with session.begin():`. It saves
  everything at the end, or nothing if an error is raised.
- **Reading needs it too.** A query outside a transaction raises an error.
- **Helpers that a service calls never start or end one.** They receive the session. This is how a
  delivery can change the reservation, the case, the history and the chat together.
- **Never wait for anything slow inside one,** such as the AI provider. PostgreSQL ends a transaction
  that is idle for 10 seconds.

## History and chat messages

Save every step of a case with `record_event` from `app.db.history`. It adds the line of history and the
message to the passenger together, so neither can exist without the other. Lock the case first.

```python
event = CaseEvent(
    event_type=EventType.RESERVED,
    actor_id=operator_id,
    client_action_id=click_id,  # one per click, and the same again if the browser repeats it
    reservation_id=reservation.id,
    reason=reason,
)
await record_event(session, case, event, tell_passenger="An item was reserved for you.")
```

Reserving, cancelling, delivering and closing must be told. If one click causes several events, one
message is enough, so pass `tell_passenger=None` for the others. Never repeat the reason there, because
only staff may see it. One click can cause each type of event only once, for example one cancellation.

Any other message takes its position from the locked case:
`Message(case_id=case.id, seq=case.next_message_seq(), ...)`.

## Locks

Lock a row before you check and change it. Otherwise another request can change it in between.

```python
from app.db.locks import lock_case, lock_items, lock_model_run, lock_reservation
```

| Order | Helper | Raises if it does not exist |
|---|---|---|
| 1 | `await lock_case(session, case_id)` | `case_not_found` |
| 2 | `await lock_items(session, item_id, other_item_id)` | `item_not_found` |
| 3 | `await lock_reservation(session, reservation_id)` | `reservation_not_found` |
| 4 | `await lock_model_run(session, run_id)` | `run_not_found` |

Skip what you do not need, but never go back in the order. The helpers raise `LockOrderError` if you
do. Lock all items in one call.

Check permission **after** locking the case, inside the same transaction. An operator may have handed
it over a moment ago.

## Errors

Raise one of these from `app.core.errors`:

| Error | Status | Use it when |
|---|---|---|
| `UnauthorizedError` | 401 | Nobody is logged in |
| `ForbiddenError` | 403 | The user may see it, but may not do this |
| `NotFoundError` | 404 | It does not exist, **or it belongs to another passenger** |
| `ConflictError` | 409 | It changed in the meantime |
| `UnavailableError` | 503 | A temporary problem |

```python
raise ConflictError("case_closed", "The case is already closed.")
```

The first value is a stable code that the frontend uses to choose its text. The second is for
developers. Put no personal data in either.

### Errors you do not need to handle

These become an answer by themselves:

| What happened | Status | Code |
|---|---|---|
| The item is reserved or delivered already | 409 | `item_already_reserved` |
| The item was reserved or merged meanwhile | 409 | `item_changed` |
| The reservation has already ended | 409 | `reservation_ended` |
| The same request was sent twice | 409 | `duplicate_request` |
| Another reply to the question exists | 409 | `reply_in_progress` |
| The row changed since it was loaded | 409 | `outdated_version` |
| A field is missing, wrong or unknown | 422 | `invalid_request`, with a list of `fields` |
| A saved message or an ended AI run cannot change | 409 | `message_is_final`, `run_ownership_lost` |
| The name or plate exists already | 409 | `username_taken`, `vehicle_exists` |
| The address or method does not exist | 404, 405 | `not_found`, `method_not_allowed` |
| The database is busy | 503 | `busy` |
| The database cannot be reached | 503 | `database_unavailable` |
| The server is about to stop | 503 | `shutting_down` |
| A bug on our side | 500 | `internal_error` |

A timeout of your own, such as for another service, is not among them. Raise `UnavailableError` for it.

The database rules that two requests at the same moment can break, and their codes, are in
`backend/app/db/rules.py`. A test asks you to decide about each new one. A check constraint looks only at
its own row, so only a bug can break it.

### What the browser receives

Every error looks like this. The same ID is in the log and in the `X-Request-ID` header, so ask for it
when someone reports a problem.

```json
{"error": {"code": "case_closed", "message": "The case is already closed.", "request_id": "3c56f7eb..."}}
```

## Streaming and background work

- A route that streams must not ask for `SessionDep`, because that session stays open until the
  answer ends. Ask for `DatabaseDep` and open a short session for each read.
- Work outside a request uses `database.background_sessions`. It has its own two connections, so many
  requests at once cannot hold it up.

### Work that continues after the answer

Ask for `BackgroundDep` and start a task. Do not use `asyncio.create_task` or FastAPI's own
`BackgroundTasks`, because nothing would stop them properly.

```python
background.start(write_reply(database, owner, reply_id), f"reply {reply_id}")
```

Start it after your transaction has ended, because the task cannot see unsaved rows. The name appears in
the log, together with the ID of the request that started the work. An error is logged too.

When the server stops, each task receives `asyncio.CancelledError`. Catch it to save the last state,
then raise it again. All tasks together have 5 seconds for this.

### AI runs

Only one worker may write the result of an AI call. It holds a lease of 15 seconds, and
`app.db.leases` checks and renews that lease on every write. See
[decision 5](decisions/0005-leases-for-ai-runs.md).

| Step | Use |
|---|---|
| Create the run, together with its reply | `owner = await start_run(session, message_id=reply.id)` |
| Save the next piece of text | `async with session, owned_run(session, owner):` and in it `(await session.get_one(Message, reply_id)).content += piece` |
| Renew the lease while the AI is silent | The same, with nothing inside, every 5 seconds |
| Write the last piece | `async with session, owned_run(session, owner) as run:` and in it `await end_run(session, run, reason)` |

- **Load the reply inside the block every time.** A change to a copy from an earlier session is not saved.
- **`OwnershipLostError` means stop.** Cancel the AI call and write nothing more. The reply was ended
  by someone else, or the lease ran out.
- **Never call the AI provider inside `owned_run`.** It is a transaction and holds a lock.
- **`end_run` also ends the reply or summary.** The reason decides how: complete, failed or interrupted.
  Do not set their status yourself.
- **To stop a run from outside,** such as when an operator takes over, call `lock_case`, then
  `lock_model_run`, then `end_run` with the reason. No owner is needed. If the run has just ended by
  itself, nothing happens.
- **Runs without a worker end by themselves.** Every web process looks for expired leases when it
  starts and every 10 seconds. It marks the reply as interrupted, or the summary as failed.

`write_reply` in `tests/db/shutdown_app.py` is a small complete worker, without the AI call.

## Private data

- Never return a model from a route. A response schema lists what its reader may see, so passengers
  and operators need different ones.
- Notes, reasons, summaries and private marks are for operators only. PostgreSQL cannot tell who is
  asking, so every route that returns case data needs a test with the wrong passenger.
- Log IDs, never names, message text or tokens: `logger.info("Case %s accepted", case.id)`. Our log
  keeps the text of our own errors only, because any other error may quote the data.

## Before you open a pull request

- [ ] The points for your feature in [Security](security.md#what-each-feature-must-do) are covered.
- [ ] The four checks in the [README](../README.md#check-your-work) pass.
- [ ] Each service function has a test, also for a user who may not do it.
- [ ] A repeated request changes nothing and gets the first answer again.
- [ ] A schema change has its migration, rights and tests. See
      [Migrations](development-guide.md#migrations).
