# Test results

What was tested, how to repeat it, and what it really printed. A test that did not run is listed as not
tested.

| | |
|---|---|
| Commit | Branch `feat/found-items`, on top of `cb5eccc` |
| Date | 2027-01-02. The foundation and the checks by hand ran on 2026-12-28 at `95726c6`. |
| Versions | Python 3.13.16, PostgreSQL 18.7 (Docker), FastAPI 0.169.1, SQLAlchemy 2.0.59, asyncpg 0.32.0 |
| Machine | macOS on Apple silicon, from a new clone with an empty database, following only the README |

**Summary:** all 604 backend tests and all 142 frontend tests pass. The six main scenarios of the brief, merging
and a full path from a new report to its delivery are tested through the API. The real AI provider is not
tested yet.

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
173 files already formatted
Success: no issues found in 148 source files
604 passed
```

## The six main scenarios

The brief asks for these through the API (p. 13). The middle column is what the database guarantees by itself.

| Scenario | Already tested in the database | Through the API |
|---|---|---|
| 1. Access | Rights of every database role. PostgreSQL does not know which passenger is asking. | Support panel: `test_passenger_can_neither_read_nor_change_anything`. Chat: `test_nobody_else_can_use_the_chat` |
| 2. Repeated message | The same ID is saved once, also when sent twice at the same moment | `test_repeated_message_is_saved_once_and_reaches_the_model_once` |
| 3. Two operators | The second operator waits, and then sees who was first | `test_two_operators_accept_at_once_and_only_one_may_answer` |
| 4. Slow model | A late answer cannot replace an interrupted reply | `test_reply_goes_on_until_an_operator_accepts` |
| 5. Reservations at the same time | One of two transactions is refused | `test_two_operators_reserve_one_item_at_once` |
| 6. Repeated cancellation | The second reservation stays active | `test_repeated_cancel_keeps_the_next_reservation` |
| Merging reports (p. 10) | All three codes, the old page, and two reserved items | `test_merged_codes_lead_to_one_item_and_one_reservation` and `test_two_reserved_items_merge_only_after_one_is_cancelled` |
| Error during a delivery (p. 12) | An error undoes a whole transaction, shown with another change | `test_error_in_the_middle_of_a_delivery_changes_nothing` |
| Lost answer after a delivery (p. 12) | A repeated click adds one event | `test_repeated_delivery_is_saved_once` |
| Late answer in the panel (p. 11) | Nothing | `test_only_the_new_operator_may_answer_after_a_hand_off`, and [in the browser](#support-panel-against-the-real-backend) |
| Correction during a summary (p. 8) | Nothing | `test_message_during_the_summary_makes_it_outdated` and `test_long_chat_keeps_the_strap_and_the_corrected_colour` |
| Four chats at once | Overloaded workers stay within the planned connections, without a model | `test_panel_works_while_four_chats_are_answered` |

### Steps, expected and real result

Every test signs in over HTTP, sends real requests and then reads the saved rows on a second connection. Only
the model is replaced.

| Scenario | Steps | Expected | Result |
|---|---|---|---|
| 1. Access | A passenger opens another passenger's chat and every route of the panel, and tries to accept a case | 403 or 404, nothing changes | As expected |
| 2. Repeated message | Send a message, send it again with the same ID | One message, one call of the model | As expected |
| 3. Two operators | Both accept one case at the same moment, then both answer | One 200 and one 409. Only the owner's answer is saved. | As expected |
| 4. Slow model | The passenger asks for an operator during a reply, and the operator accepts | The reply goes on until the operator accepts, then it is `interrupted` and gets no more text | As expected |
| 5. Reservations at once | Two operators reserve one item for two cases at the same moment | One 201 and one 409. The other case stays open. | As expected |
| 6. Repeated cancellation | Reserve, cancel, reserve for the next case, send the old cancellation again | The second reservation stays active, one cancellation in the history | As expected |
| One item reserved, then merged | Reserve F-71 for C-14, merge it with F-82, reserve from the old page of F-82 | F-71 and F-82 open one item, reserved for C-14. The old page gets 409. F-93 is separate and free. | As expected |
| Both items reserved | Reserve both, merge, cancel one, merge again | 409 `both_items_reserved` and two separate items, then one item with the reservation that is left | As expected |
| Error during a delivery | The database fails after the first write | Reservation active, case open, no event and no message | As expected |
| Lost answer | Deliver, then send the same click again | One delivery, one event, one message | As expected |
| New message before a reservation | The passenger writes after the operator opened the page | 409 `new_passenger_message`, then 201 once the page was loaded again | As expected |
| New data, from report to delivery | Report a lost wallet, ask for an operator, accept, register the driver's call, open the match, reserve, deliver | The case is closed, the item is delivered, the passenger is told and never sees the private mark | As expected |

Output of `uv run pytest -v` for these tests:

```text
tests/db/test_items_api.py::test_merged_codes_lead_to_one_item_and_one_reservation PASSED
tests/db/test_items_api.py::test_two_reserved_items_merge_only_after_one_is_cancelled PASSED
tests/db/test_items_api.py::test_item_is_reserved_only_after_the_newest_message_was_seen PASSED
tests/db/test_items_api.py::test_delivery_frees_the_other_item_of_the_case PASSED
tests/db/test_items_api.py::test_new_report_goes_all_the_way_to_delivery PASSED
tests/db/test_reservation_requests.py::test_two_operators_reserve_one_item_at_once PASSED
tests/db/test_reservation_requests.py::test_repeated_cancel_keeps_the_next_reservation PASSED
tests/db/test_reservation_requests.py::test_repeated_delivery_is_saved_once PASSED
tests/db/test_reservation_requests.py::test_error_in_the_middle_of_a_delivery_changes_nothing PASSED
tests/db/test_support.py::test_passenger_can_neither_read_nor_change_anything PASSED
tests/db/test_support.py::test_two_operators_accept_at_once_and_only_one_may_answer PASSED
tests/db/test_support.py::test_only_the_new_operator_may_answer_after_a_hand_off PASSED
tests/db/test_chat.py::test_repeated_message_is_saved_once_and_reaches_the_model_once PASSED
tests/db/test_chat.py::test_nobody_else_can_use_the_chat PASSED
tests/db/test_chat.py::test_reply_goes_on_until_an_operator_accepts PASSED
tests/db/test_chat.py::test_panel_works_while_four_chats_are_answered PASSED
tests/db/test_summaries.py::test_message_during_the_summary_makes_it_outdated PASSED
17 passed, 105 deselected in 8.31s
```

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
- **The real AI provider.** Everything so far ran with `AI_MODE=mock`.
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
development database. In `src/features/support/tests/`, `support-queries.test.tsx` tests the requests
and queries, and `Support.test.tsx` tests the case list and page.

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

### Found items, reservation and delivery in the browser

Run on 2 January 2027 on macOS with `AI_MODE=mock` and the development database. The passenger's steps were sent
to the API. `Items.test.tsx` covers the same page with 15 tests, and the whole frontend suite passes 142.

| Step | Observed |
| --- | --- |
| A passenger reports a brown bag and asks for an operator. Sara accepts C-259. | In progress, owner Sara |
| Sara registers the driver's call with car, type, place, day and a private mark | F-103, and C-259 is the first similar case: same car, same type, close to the ride, shared words |
| The passenger writes "there was a key ring inside" while the reservation window is open | The window shows the message and blocks the button until Sara confirms having read it |
| Sara reserves. Amir registers the same bag as F-104. Sara merges the two. | Both codes open one reserved item |
| Amir reserves from the old page of F-104 | 409 `item_merged` |
| Sara records the delivery | Item delivered, C-259 closed, the passenger is told, no private mark in the chat |
| Amir keeps F-106 open while Sara reserves and delivers it | Shown in Amir's panel after 0.35 s and 0.27 s, without buttons to cancel or deliver |
| The page at 375 px | One column, nothing wider than the screen, no error in the console |

### Addresses and pages of the lists

Run on 2 January 2027 on macOS with the development database. 49 waiting, 36 own and 33 closed cases were read in
pages of 20, and 76 cases of a passenger in pages of 10. No case was missing or came twice. The server refuses
a page of more than 100 with 422.

| Step | Observed |
| --- | --- |
| Open the seventh case on page 2 of "my cases", then go back with the button and with the browser | Page 2, same scroll position, and the same row has the focus |
| Open an item, then its similar case, then go back | The same item |
| Open a case from a trip, then go back | The list of trips, with the same trip open |
| Start a report or a correction, then cancel | The page it was started from |
| Open the link of a trip list without a login | The same list, after the login |
| Open the link of an unknown case | "This case was not found", with a button to the list |

### From the delivered ZIP

Run on 2 January 2027 on macOS. The ZIP held the files of the repository, without `.env`, `.venv` and
`node_modules`. Following the README, it was set up in a new folder with an empty database and
`AI_MODE=mock`, and the frontend was built with Node.js 22.14.0 and pnpm 12.29.0.

| Step | Observed |
| --- | --- |
| Migrations, test data, reset | All four accounts sign in, two trips for each passenger |
| Reserve F-71 for C-14, merge with F-82, reserve F-82 for C-15 | 201, 200, 409 `item_merged`. F-93 stays free. |
| Deliver twice with one ID | 200 twice, C-14 closed, C-15 still open |
| Four chats at once, and a note on C-20 after 1.3 s | Note saved in 0.04 s, all four replies complete after 4.3 s |

### Integration checks

What each check must show, and the test that covers it.

| Exercise | Required observation | Covered by |
| --- | --- | --- |
| Read another passenger's case, request notes and try accepting | No disclosure or mutation | `test_nobody_else_can_use_the_chat`, `test_passenger_can_neither_read_nor_change_anything` |
| Send same message ID twice, then new ID | Two messages and two model calls | `test_repeated_message_is_saved_once_and_reaches_the_model_once` |
| Two operators accept, then both send | One owner and only that owner's reply | `test_two_operators_accept_at_once_and_only_one_may_answer` |
| Escalate during stream and accept | Ordered messages, incomplete response marked, no later chunks | `test_reply_goes_on_until_an_operator_accepts` |
| Reserve one item from two cases concurrently | One active reservation, other case still open | `test_two_operators_reserve_one_item_at_once` |
| Cancel, reserve for next case, replay old cancellation | Second reservation active, one cancellation event | `test_repeated_cancel_keeps_the_next_reservation` |
| Merge F-71 and F-82 with one reservation, retry old view | Same item and history, stale write rejected, F-93 independent | `test_merged_codes_lead_to_one_item_and_one_reservation` |
| Merge with two active reservations | Blocked until one is cancelled | `test_two_reserved_items_merge_only_after_one_is_cancelled` |
| Fail before delivery commit | Reservation active, case open, no delivery event or message | `test_error_in_the_middle_of_a_delivery_changes_nothing` |
| Drop delivery acknowledgement and retry | One delivery, closed case, one event and one message | `test_repeated_delivery_is_saved_once` |
| Hold first browser response for 3 s, hand off in another browser | Record actual response order and both panels. Within 2 s show new owner, preserve old draft, reject old owner via API | [Support panel against the real backend](#support-panel-against-the-real-backend) |
| Cut model and backend separately after chunk two | Report survives, partial reply visible, retry and escalation available | `test_report_survives_a_failed_model_and_can_be_answered_again`, `test_next_server_ends_the_replies_of_a_killed_one` |
| Correct color while generating summary | Flag old result, retain strap and corrected color in 180-token budget, exclude internal data | `test_message_during_the_summary_makes_it_outdated`, `test_long_chat_keeps_the_strap_and_the_corrected_colour` |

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
