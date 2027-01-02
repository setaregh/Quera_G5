# Frontend handoff

Owner — Mojtaba Poshtvan · FPFA-28, FPFA-29, FPFA-30

Objective — Let passengers report a loss and operators compare, reserve and return items.
Status — Every screen uses the HTTP API. The support panel uses
src/features/operator/support/support-api.ts for cases, reservations and delivery.
The page of found items is in src/features/operator/inventory/. inventory-api.ts reads and changes items,
and useInventory.ts reads the list and the open item every second. An older answer never replaces a
newer one. A merged item's ID leads to the item that is left. The private mark is optional and
labelled as visible to operators only. ReserveDialog.tsx sends the passenger message that the operator has
read, and the server refuses the reservation if there is a newer one.

The passenger adapter in src/features/trips/passenger-api.ts reads one page of cases and the open
chat every second. useTripCases.ts loads the cases of a trip in parts and keeps them cached. An older
answer never replaces a newer chat (isOlder.ts). src/features/cases/reply-stream.ts resumes SSE by
Unicode code point offset. Use AI_MODE=mock on the server for local tests.

## Integration dependencies

| Jira | Owner | Needed |
| --- | --- | --- |
| FPFA-13–15 | Mehrnoosh Mashouf | Auth, trips and creation connected. |
| FPFA-16–18 | Sepehr Yekta | Chat and summaries connected. |
| FPFA-19–21 | Negar Parvaresh | Case queues, versioned owner changes, history, notes and replies |
| FPFA-22–24 | Alex.zareee | Found items, corrections, similar cases and merging connected. |
| FPFA-25–27 | setare gholamzade | Reservation, cancellation and delivery connected. |
| FPFA-10–12 | Kamyar Nakhaei | Shared PostgreSQL schema, migrations and seed |

Coordinate support layout changes with Negar.

## Adapter checklist

The shared workflow types describe the UI only.
Keep the operator projection separate from passenger responses on the server. Authorize every
write inside its transaction. Map stable conflict codes to HttpError and never include the
driver's private mark or internal notes in chat, model requests or passenger errors.

- read supplies a consistent snapshot with a monotonically increasing revision, including
  streamed text changes. Workspace polls every second. If APIs version individual resources,
  reconcile those versions inside the adapter before publishing a snapshot.
- execute maps the supplied ID to the relevant client action, message or note ID. Resolve on
  acknowledgement. Return the new ticket ID when opening a report. Propagate uncertain failures.
- stream must use bearer headers and AbortSignal, resume from saved content and ignore stale
  chunks. Closing the reader leaves generation running. The explicit stop action ends generation.
- Refresh matches after editing a report. Return all aliases of merged items and preserve historical
  reservation IDs. Never cancel by item ID alone.
- The server and two-browser checks are in RESULTS.md.
