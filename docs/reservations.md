# Reservation and delivery API

These endpoints reserve a found item for a case, cancel an active reservation, or deliver the item and close the case. They use the existing bearer-token authentication. The caller must be an operator assigned to the case.

All paths are under `/api/v1`. Requests use JSON. Responses use the application’s standard error envelope.

## Reserve an item

`POST /api/v1/cases/{case_id}/reservations`

The case must be in progress. The item must exist, must not be merged, and must not have an active or delivered reservation.

Request:

```json
{
  "item_id": "<uuid>",
  "reserve_reason": "The passenger confirmed the identifying mark.",
  "last_seen_message_id": "<uuid>",
  "client_action_id": "<uuid>"
}
```

`reserve_reason` must contain non-whitespace text and may be up to 2000 characters. `client_action_id` identifies the operator action in case history.

`last_seen_message_id` is optional. It is the newest passenger message on the operator's screen. If the passenger has written since, the answer is `409 new_passenger_message` and nothing is reserved.

A successful request returns `201 Created` and a reservation response. It creates an active reservation, records a `reserved` case event with the reason, and adds a generic system message for the passenger. The reason is not included in that message.

## Cancel a reservation

`POST /api/v1/cases/{case_id}/reservations/{reservation_id}/cancel`

The reservation must belong to the case and be active. The item must still be linked to that reservation and must not be merged.

Request:

```json
{
  "reason": "The passenger could not collect it.",
  "client_action_id": "<uuid>"
}
```

`reason` is required, must contain non-whitespace text, and may be up to 2000 characters. `client_action_id` identifies the cancellation event.

A successful request returns `200 OK`. It changes the reservation to cancelled, records the reason, operator, and end time, records a `reservation_cancelled` event, and adds a generic system message. Cancelled reservations remain in history and no longer hold the item.

## Deliver and close the case

`POST /api/v1/cases/{case_id}/reservations/{reservation_id}/deliver`

The case must be in progress. The reservation must belong to the case, be active, and refer to an unmerged item.

Request:

```json
{"client_action_id":"<uuid>"}
```

A successful request returns `200 OK`. In one transaction it marks the reservation delivered, stores the operator and end time, closes the case with outcome `delivered`, records `delivered` and `closed` case events, and adds a generic delivery message. If other items are still reserved for the case, the same transaction cancels those reservations, so the items are free again. It does not accept recipient verification fields or a delivery note.

## Repeated requests

Send the same `client_action_id` and body again when no answer arrived. The server finds the earlier event, changes nothing and returns that reservation with the same status code as the first time. This also works after the case was closed or handed off, and a repeated cancellation never touches the next reservation of the item. The same ID with a different body, case or reservation receives `409 duplicate_request`. A new click needs a new ID.

The reservation is returned in its current state. If it was cancelled after it was made, a repeated reserve request shows it as cancelled.

## Reservation response

The reserve, cancel, and deliver endpoints return this shape:

```json
{
  "id": "<uuid>",
  "case_id": "<uuid>",
  "item_id": "<uuid>",
  "status": "active",
  "reserve_reason": "The passenger confirmed the identifying mark.",
  "reserved_by_id": "<operator-uuid>",
  "reserved_at": "2026-12-30T12:00:00Z",
  "cancel_reason": null,
  "ended_by_id": null,
  "ended_at": null
}
```

After cancellation, `status` is `cancelled`, `cancel_reason` contains the submitted reason, and `ended_by_id` and `ended_at` are set. After delivery, `status` is `delivered`, `cancel_reason` remains null, and the end fields are set.

## State and availability

Reservation status is the source of item availability because `FoundItem` has no separate status column:

- `active`: held for the case.
- `cancelled`: historical; the item is available again if it has no other live reservation.
- `delivered`: historical and still live for item uniqueness; the item cannot be reserved again.

Allowed transitions are `active → cancelled` and `active → delivered`. Ended reservations cannot be changed. The schema permits more than one reservation for a case, so this API does not impose a one-reservation-per-case limit.

## Concurrency and transaction behavior

Each operation locks the case first. Reserving then locks the item. Cancelling and delivering lock the item and then the reservation. State is checked again after the locks are held.

PostgreSQL’s existing unique partial index, `uq_reservations_one_live_per_item`, permits only one active or delivered reservation per item. The row lock serializes normal competing requests; the index remains the final protection against a concurrent insert. A losing reservation request receives `409 Conflict`.

Cancellation and delivery update the reservation and append their case history in the same transaction. Delivery also closes the case in that transaction. An error writing any part rolls the whole operation back.

## Errors

- `401 Unauthorized`: missing or invalid bearer token.
- `403 Forbidden`: the operator is not assigned to the case.
- `404 Not Found`: case, item, or case reservation does not exist.
- `409 Conflict`: the action ID was used for another request, case is not open for reserve or deliver, item is merged or already held, reservation has ended, or a concurrent request won.
- `422 Unprocessable Entity`: missing IDs, blank reasons, or invalid request fields.
