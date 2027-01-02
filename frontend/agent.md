# Frontend handoff

Owner — Mojtaba Poshtvan · FPFA-28, FPFA-29, FPFA-30

Objective — Let passengers report a loss and operators compare, reserve and return items.
Status — Every screen uses the HTTP API.

## Structure

- src/app/ holds the page layout and the address sections of each role.
- src/features/ has one folder per feature: auth, cases (shared by both roles), support, inventory and
  trips. Each has its own api, hooks, types, constants, utils, components and tests folders, as needed.
- src/components/ui/ holds the shadcn components in our colours. src/components/ holds shared parts
  built from them. src/hooks/ and src/lib/ hold shared logic. Import with the @/ alias.

## Data

- A component never sends a request itself. Requests are in a feature's api folder, use the axios
  client in lib/http/ and run through React Query hooks. Query keys are in constants/query-keys.ts.
- lib/http/http-error.ts turns every failure into HttpError or ConnectionError, and errorText gives its
  Persian text. Each read has its own error. ListSkeleton, PendingPane and EmptyPane in src/components/
  show the loading, failed, missing and empty states.
- App.tsx loads the panel of each role separately.
- createQueryClient (lib/query-client.ts) is made once per session. Any 401 ends that session.
- Lists and the open case, chat or item are read every second while the tab is visible. keep-newest.ts
  stops an older answer from replacing a newer one.
- Every change goes through hooks/useAction.ts: one at a time, with one action ID that is reused
  until the server accepts or refuses it. Then the affected queries are read again.
- useTripCases.ts loads the cases of a trip in parts. features/cases/api/reply-stream.ts resumes SSE
  by Unicode code point offset.
- A merged item's ID leads to the item that is left. The private mark is optional and for operators only.
  ReserveDialog.tsx sends the passenger message that the operator has read, and the server refuses the
  reservation if there is a newer one.

Use AI_MODE=mock on the server for local tests.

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

## API checklist

Keep the operator projection separate from passenger responses on the server. Authorize every
write inside its transaction. Map stable conflict codes to HttpError and never include the
driver's private mark or internal notes in chat, model requests or passenger errors.

- The reply stream must use bearer headers and AbortSignal, resume from saved content and ignore
  stale chunks. Closing the reader leaves generation running. The explicit stop action ends generation.
- Return all aliases of merged items and preserve historical reservation IDs. Never cancel by item ID alone.
- The server and two-browser checks are in RESULTS.md.
