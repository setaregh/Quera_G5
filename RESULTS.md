# Test results

What was tested, how to repeat it, and what it really printed. A test that did not run is listed as not
tested.

| | |
|---|---|
| Commit | `95726c6` |
| Date | 2026-12-28 |
| Versions | Python 3.13.16, PostgreSQL 18.7 (Docker), FastAPI 0.169.1, SQLAlchemy 2.0.59, asyncpg 0.32.0 |
| Machine | macOS on Apple silicon, from a new clone with an empty database, following only the README |

**Summary:** the backend foundation passes all 400 tests. No feature exists yet, so none of the six main
scenarios from the brief has been tested through the API.

## Run the tests

```bash
docker compose up -d --wait
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
```

Expected: no finding from the first three checks, and no failed test. Actual output:

```text
All checks passed!
96 files already formatted
Success: no issues found in 77 source files
400 passed in 29.25s
```

## The six main scenarios

The brief asks for these through the API (p. 13). The foundation covers only the part that the database
must guarantee. The owner of each module adds the API test and its output here.

| Scenario | Already tested in the database | Through the API |
|---|---|---|
| 1. Access | Rights of every database role. PostgreSQL does not know which passenger is asking. | Support panel: `test_passenger_can_neither_read_nor_change_anything`. Chat: `test_nobody_else_can_use_the_chat` |
| 2. Repeated message | The same ID is saved once, also when sent twice at the same moment | `test_repeated_message_is_saved_once_and_reaches_the_model_once` |
| 3. Two operators | The second operator waits, and then sees who was first | `test_two_operators_accept_at_once_and_only_one_may_answer` |
| 4. Slow model | A late answer cannot replace an interrupted reply | `test_reply_goes_on_until_an_operator_accepts` |
| 5. Reservations at the same time | One of two transactions is refused | Not tested |
| 6. Repeated cancellation | The second reservation stays active | Not tested |
| Merging reports (p. 10) | All three codes, the old page, and two reserved items | Not tested |
| Error during a delivery (p. 12) | An error undoes a whole transaction, shown with another change | Not tested |
| Lost answer after a delivery (p. 12) | A repeated click adds one event | Not tested |
| Late answer in the panel (p. 11) | Nothing | Backend only: `test_only_the_new_operator_may_answer_after_a_hand_off`. The browser test needs the frontend. |
| Correction during a summary (p. 8) | Nothing | `test_message_during_the_summary_makes_it_outdated` and `test_long_chat_keeps_the_strap_and_the_corrected_colour` |
| Four chats at once | Overloaded workers stay within the planned connections, without a model | `test_panel_works_while_four_chats_are_answered` |

## What the foundation tests cover

| Subject | Tests | Files in `tests/` |
|---|---|---|
| Rules for items, cases, messages and AI runs | 119 | `db/test_*_rules.py` |
| Roles and rights, compared with a written list | 52 | `db/test_roles.py`, `db/test_rights.py` |
| Migration up, down and up, and the models | 53 | `db/test_migrations.py`, `db/test_models.py` |
| Test data and reset | 27 | `db/test_test_data.py`, `test_reset_guards.py` |
| An event and its message to the passenger | 2 | `db/test_history.py` |
| Requests, errors, log, sessions, pools, locks | 51 | `test_error_answers.py`, `db/test_web_database.py`, `db/test_locks.py` |
| Settings, startup checks, passwords | 34 | `test_config.py`, `test_process_isolation.py`, `test_passwords.py`, `db/test_startup.py` |
| Ownership of AI runs, background work, shutdown | 34 | `db/test_leases.py`, `test_background.py`, `db/test_shutdown.py` |
| Backup, restore, integrity check | 28 | `db/test_backup.py`, `db/test_integrity.py` |

Output of the most important ones, from `uv run pytest -v`:

```text
tests/db/test_item_rules.py::test_two_reservations_at_once_leave_one PASSED
tests/db/test_item_rules.py::test_repeated_cancel_does_not_touch_the_next_reservation PASSED
tests/db/test_item_rules.py::test_merged_codes_lead_to_one_item PASSED
tests/db/test_item_rules.py::test_stale_page_cannot_reserve_a_merged_item PASSED
tests/db/test_item_rules.py::test_two_reserved_items_can_be_merged_after_one_is_cancelled PASSED
tests/db/test_item_rules.py::test_opposite_merges_never_form_a_cycle PASSED
tests/db/test_locks.py::test_second_operator_waits_and_then_sees_who_was_first PASSED
tests/db/test_message_rules.py::test_repeated_message_is_saved_once PASSED
tests/db/test_message_rules.py::test_same_message_sent_twice_at_once_is_saved_once PASSED
tests/db/test_message_rules.py::test_late_answer_cannot_replace_an_interrupted_one PASSED
tests/db/test_web_database.py::test_error_undoes_the_whole_transaction PASSED
tests/db/test_leases.py::test_worker_that_wakes_up_after_a_retry_writes_nothing PASSED
tests/db/test_leases.py::test_worker_and_sweep_never_both_win PASSED
tests/db/test_shutdown.py::test_stopped_server_closes_its_replies PASSED
tests/db/test_shutdown.py::test_next_server_ends_the_replies_of_a_killed_one PASSED
tests/db/test_web_database.py::test_overloaded_workers_open_no_more_connections_than_planned PASSED
tests/db/test_backup.py::test_restored_copy_is_the_same_and_the_backend_runs_on_it PASSED
```

The tests were also tested. We broke 53 lines of code on purpose, one at a time. The tests missed five of
them at first. Three showed a gap, which now has a test. One line turned out to be unnecessary and was
removed, and one break only changed a number that the startup check allows. Each of the 61 database rules
was removed once as well, and a test failed each time.

The full suite also passed four times in a row with the processor overloaded, which took up to two minutes
instead of 30 seconds.

## Checked by hand

The fourth and the last one ran before the code was restructured. The others were repeated after it.

| Check | Result |
|---|---|
| Kill a backend in the middle of a reply, with the real time limits, while a second one runs | The reply was marked as interrupted after 20 seconds, in three of three runs. The limit is 25. |
| Stop PostgreSQL while the backend runs, then start it | 503 while it was off, 200 again without a restart of the backend |
| Back up, restore into a new database, set `DB_NAME`, restart container and backend | Container healthy, `/api/health` answered 200, no problems found |
| Break the first start of the container halfway | Reported as unhealthy, instead of running without its rights |
| Load the test data twice | The second time: "The test data is already there. Nothing was changed." |
| Run the tests on Linux, in a container on the same machine | Passed, see below |

On Linux, 376 tests ran, without the 13 backup tests, which need Docker. In the first run, 375 passed. The
test with a wrong password failed, because the container shared the address of the database, from which
PostgreSQL asks for no password. The second run used a normal network. There the reset test failed,
because it refuses a database on another host, and the tests after it failed with it. Without that test,
the other 375 passed three times in a row.

## Not tested

- **A second computer.** So far, everything ran on one.
- **End-to-end workflows and the real AI provider.** See [browser checks](#browser-checks). In the tests for AI runs, a
  small stand-in takes the place of the real worker.
- **A real rolling restart** with old and new processes together. The number of connections was tested
  with simulated workers.
- **Production.** Encryption to the database, backups on a schedule and backups on another machine are
  not set up.
- **Windows.** The two shutdown tests cannot run there.

## JWT authentication verification

On Windows with Python 3.13.18 and an isolated PostgreSQL 18.7 container, the regression run
passed 400 tests in 306.58 seconds. The backup and shutdown test files were excluded because
the backup tests require the project Compose container and the shutdown tests do not support
Windows. Temporary test settings were removed after the run.

```powershell
.\.venv\windows\Scripts\ruff.exe check .
.\.venv\windows\Scripts\ruff.exe format --check .
.\.venv\windows\Scripts\mypy.exe --cache-dir .venv/mypy-cache
.\.venv\windows\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp $tempDir --ignore=tests/db/test_backup.py --ignore=tests/db/test_shutdown.py -q
```

The lint, formatting and type checks passed. The focused authentication, token, migration and
database-rights run also passed 46 tests. The full suite remains to be run in the documented
Compose environment on a supported operating system.

## Browser checks

Run from frontend/ after installing the locked dependencies in the README.
Windows, Node.js 24.24.0, pnpm 11.25.0.

| Command | Expected | Observed |
| --- | --- | --- |
| `pnpm build` | TypeScript and production bundle succeed | Passed, Vite 7.3.8 transformed 1,866 modules |
| `pnpm test` | All UI assertions pass | 1 file passed, 10 tests passed in 12.74 s |
| `node check-api.mjs` | Four seeded accounts sign in, verify role and trips, sign out and lose access | Blocked at first login, ECONNREFUSED 127.0.0.1:8000 |

The smoke script needs a running seeded development API. Docker and uv were unavailable here.
The UI suite uses jsdom with controlled fetch and workflow responses.

| UI exercise | Expected and observed in Vitest |
| --- | --- |
| Passenger login and logout | Bearer header on trips and logout, no web storage entries after logout |
| Reload | Still signed in, until the token expires |
| Invalid credentials | Login error displayed |
| Handoff | Revision 2 (Amir) then 1 (Sara) leaves Amir responsible, Sara's draft retained and send disabled |
| Passenger message | Markdown rendered, HTML image and private note absent |
| Composer | Separate drafts, blank and Shift+Enter ignored, Enter sends once |
| Lost acknowledgement | Retry keeps ID, next intentional message gets a new ID |
| Merged aliases | Both codes find one item, cancellation requires reason and carries original reservation ID |
| Session expiry | A 401 on read returns to login |
| Interrupted reply | Stop, retry and escalation are distinct from sending a message |
| Stale summary | New result leaves edited text intact and disables stale approval |

### Support panel against the real backend

Run on 31 December 2026 on macOS, Node.js 22.14.0, with two signed-in browser tabs and the seeded
development database. In `src/features/operator/support/`, `support-api.test.ts` adds 11 tests of the adapter and
`Support.test.tsx` adds 9 of the case list and page.

| Exercise | Observed |
| --- | --- |
| A passenger asks for an operator | The case appears in both waiting lists without a reload |
| Accept, reply, add a note and hand off | Saved, and shown in the other tab |
| Close without delivery | Case in the closed list, reason in the history and not in the chat |
| Hold an old case answer for 3 s and hand off meanwhile | New owner on the screen after 1.0 s, unchanged by the late answer. Draft kept, sending disabled, old owner refused with 403 `not_responsible` |

### Passenger workflow on Windows after PR #26

With the seeded PostgreSQL database and AI_MODE=mock, sign in as passenger1 and operator1.
Register a case, follow the first reply, send the same message ID twice, stop and retry,
then send another message, escalate, accept, add a private note and reply as the operator.
The Vite-loaded frontend adapters ran against FastAPI through the development proxy.
C-105 reopened in a fresh passenger session. Both streams completed, the repeated message
appeared once, and the passenger received the operator reply without the private note.

- From frontend/, TypeScript and the production build passed. Vitest with a 20-second
  per-test timeout passed 53 tests across five files, including SSE reconnection.
- From the repository root, pytest -q tests/db/test_chat.py tests/test_chat_model.py
  passed 42 tests against the isolated test database.

### Pending integration checks

Use the results above and the API coverage table to track the remaining browser checks. For the six core
pytest cases use HTTP requests, mock only the model, and verify committed rows from another
connection. For races start the second request before the first returns.

| Exercise | Required observation |
| --- | --- |
| Read another passenger's case, request notes and try accepting | No disclosure or mutation |
| Send same message ID twice, then new ID | Two messages and two model calls |
| Two operators accept, then both send | One owner and only that owner's reply |
| Escalate during stream and accept | Ordered messages, incomplete response marked, no later chunks |
| Reserve one item from two cases concurrently | One active reservation, other case still open |
| Cancel, reserve for next case, replay old cancellation | Second reservation active, one cancellation event |
| Merge F-71 and F-82 with one reservation, retry old view | Same item and history, stale write rejected, F-93 independent |
| Merge with two active reservations | Blocked until one is cancelled |
| Fail before delivery commit | Reservation active, case open, no delivery event or message |
| Drop delivery acknowledgement and retry | One delivery, closed case, one event and one message |
| Hold first browser response for 3 s, hand off in another browser | Record actual response order and both panels. Within 2 s show new owner, preserve old draft, reject old owner via API |
| Cut model and backend separately after chunk two | Report survives, partial reply visible, retry and escalation available |
| Correct color while generating summary | Flag old result, retain strap and corrected color in 180-token budget, exclude internal data |

Start C-16 through C-19 together. After the first chunk, open C-20 and save one note
before the streams finish. Reopen and verify one note and no messages crossing cases.
Measured on 1 January 2027 on Linux, against a running server with `AI_MODE=mock`. All four chats sent a
message at the same time. C-20 was opened and took a note after 1.67 s, while all four replies were still
being written. The first of the two requests in each chat comes from the test data.

| Chat | First chunk | Total | Requests | Input tokens | Output tokens |
| --- | --- | --- | --- | --- | --- |
| C-16 | 1001 ms | 4013 ms | 2 | 171 | 16 |
| C-17 | 1001 ms | 4009 ms | 2 | 170 | 16 |
| C-18 | 1004 ms | 4022 ms | 2 | 172 | 16 |
| C-19 | 1002 ms | 4021 ms | 2 | 173 | 16 |
