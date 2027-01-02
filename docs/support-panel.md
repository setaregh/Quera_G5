# Support panel

The API for operators, in `backend/app/modules/support/`. Every route needs an operator's token and
answers 403 to a passenger. The fields are listed at `/docs` when the backend runs.

| Route under `/api/v1` | Does | Who |
|---|---|---|
| `GET /support/cases` | One list, see below | Every operator |
| `GET /support/cases/{id}` | The trip, chat, notes, history and reserved items of a case | Every operator |
| `GET /support/operators` | The colleagues a case can be handed to | Every operator |
| `POST /support/cases/{id}/accept` | Makes the operator responsible for a waiting case | Every operator |
| `POST /support/cases/{id}/hand-off` | Makes a colleague responsible | The responsible operator |
| `POST /support/cases/{id}/close` | Closes the case without delivery, with a `reason` | The responsible operator |
| `POST /support/cases/{id}/notes` | Adds an internal note | Every operator |
| `POST /support/cases/{id}/replies` | Answers the passenger | The responsible operator |
| `GET /support/cases/{id}/summary` | The newest summary of the chat, or null | Every operator |
| `POST /support/cases/{id}/summaries` | Starts a new summary | Every operator |
| `POST /support/cases/{id}/summaries/{summary id}/approve` | Saves the text as the operator edited it | Every operator |
| `POST /support/cases/{id}/summaries/{summary id}/reject` | Rejects a draft | Every operator |
| `POST /cases/{id}/operator-request` | Puts the case on the waiting list | The passenger of the case |

## Lists

`GET /support/cases?list=waiting`, `mine` or `closed`. Without `list`, it searches every case. The
`X-Total-Count` header says how many cases match on all pages together. Add
`tracking_code` (`C-14`, `14` or `۱۴`), `item_type`, `limit` (at most 100) and `offset` as needed.

## Repeated requests

The browser creates one ID per click or message: `client_action_id`, `client_note_id` or
`client_message_id`. If no answer arrives, send the same request with the same ID. It is carried out
once. Using an ID again for something else answers 409 `duplicate_request`.

## Refusals

| Status and code | Meaning for the panel |
|---|---|
| 409 `case_already_accepted` | A colleague was faster. Load the case again. |
| 409 `case_not_waiting` | The passenger has not asked for an operator |
| 409 `case_closed` | The case is closed |
| 403 `not_responsible` | The case belongs to a colleague now. Keep the draft and disable sending. |
| 409 `summary_outdated` | The passenger has written since. Ask for a new summary. |
| 409 `summary_not_a_draft` | It was reviewed already, or it failed |
| 409 `nothing_to_summarize` | The passenger has not written anything |
| 429 `too_many_summaries` | This case had five summaries in the last minute |
| 409 `already_responsible`, 404 `operator_not_found` | The chosen colleague cannot take the case |

## Live updates and late answers

The panel asks for the open list and the open case about once a second, so a change is visible within
two seconds. See [decision 9](decisions/0009-no-queue-or-cache.md) for why there is no push.

An answer can arrive after a newer one. Every case has a `version` that rises with each change of
its status or operator and with each new message or note. **Ignore an answer whose `version` is lower than
the one on the screen**, in the list and on the page. Text that the assistant is still streaming does not
raise it. The version is only for display: the backend checks the responsible operator again on every
action, after locking the case.

## Summaries

In `backend/app/modules/summaries/`. A summary has three parts: `item_details`, `open_points` and
`next_question`. The model writes it in the background, and nothing is shown before it is complete. Its
status goes from `generating` to `draft`, and from there to `approved` or `rejected`. If the model fails, the
status is `failed` and the operator continues from the chat.

- **Every request makes a new summary.** A late answer can therefore never replace text that an operator
  edited. A second click while one is being written returns the same one.
- **`last_approved`** is the newest approved summary behind a newer one, or null. A failed or rejected
  summary therefore never hides what an operator approved.
- **One case gets at most five summaries per minute** (`limits.py`), because a real model costs money.
- **`is_outdated`** is true once the passenger has written after the last message of the summary. Such a
  summary cannot be approved. The check and the approval hold the lock of the case.
- **The input has at most 180 tokens,** with the instructions. If the chat is longer, the passenger's first
  and last messages stay, because the last one may correct the first. The newest messages between them fill
  the rest. Notes, driver reports and private marks are never part of it.

With `AI_MODE=mock`, a summary takes four seconds and repeats what the passenger said.

## What closing without delivery does

One transaction cancels every active reservation of the case, so its items are free again, and closes the
case with the outcome `not_delivered`. The history keeps the reason, the operator and the time. The
passenger is told about each cancellation and about the closing, but never the reason. Delivery closes a
case by itself, see [Reservations](reservations.md).

## What accepting does

One transaction changes the case, adds a line to the history, tells the passenger and ends every reply the
assistant is still writing in that case. Such a reply becomes `interrupted`, and its worker gets
`OwnershipLostError` on its next write. Asking for an operator or opening a case does not stop a reply.

The chat module must lock the case and check its status before it starts a new reply. Otherwise a reply
could start just after an operator accepted.
