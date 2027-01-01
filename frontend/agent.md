# Frontend handoff

Owner — Mojtaba Poshtvan · FPFA-28, FPFA-29, FPFA-30

Objective — Let passengers report a loss and operators compare, reserve and return items.
Status — React screens implemented. Login, identity, logout and trips use the existing HTTP contracts.
The support panel uses src/features/operator/support/support-api.ts. The passenger's chat, found
items and summaries need server adapters. UI tests inject data directly. The application never
switches to sample data when an API fails.

## Integration dependencies

| Jira | Owner | Needed |
| --- | --- | --- |
| FPFA-13–15 | Mehrnoosh Mashouf | Initial report and trip-to-case mapping. Auth and trip list are wired. |
| FPFA-16–18 | Sepehr Yekta | Chat, authenticated SSE, stop/retry, acknowledgement IDs |
| FPFA-19–21 | Negar Parvaresh | Case queues, versioned owner changes, history, notes and replies |
| FPFA-22–24 | Alex.zareee | Driver reports, vehicle lookup, comparison reasons and merge |
| FPFA-25–27 | setare gholamzade | Reservation IDs, cancellation, delivery and closure |
| FPFA-10–12 | Kamyar Nakhaei | Shared PostgreSQL schema, migrations and seed |

Confirm ownership and endpoints for summary generation, editing and approval. No dedicated issue
was visible among the numbered tasks.

## Adapter checklist

Implement Workflow from src/shared/workflow.ts when the routes exist: extend support-api.ts for
operators, remove the finished section from its `missing` list, and add a passenger workflow to
`workflows` in src/app/App.tsx. Its types describe the UI only.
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
- Run the outstanding server and two-browser checks in RESULTS.md before closing FPFA-30.
