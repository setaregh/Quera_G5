# Found items and driver reports

Owner: Alex.zareee. All routes require an active operator's bearer token. Use
[authentication](authentication.md) and send JSON. No passenger case or trip is required.
To reserve an item, see [Reservations](reservations.md).

| Route under `/api/v1` | Does |
|---|---|
| `GET /vehicles` | Finds a vehicle by its plate |
| `POST /driver-reports` | Registers a call |
| `POST /driver-reports/{report id}/edit` | Corrects a report |
| `GET /items` | Lists the found items |
| `GET /items/{id}` | One item with its reports, reservations and similar cases |
| `POST /items/{id}/merge` | Makes one item of two |

## Select an existing vehicle

`GET /api/v1/vehicles?query=12ب` returns 200. URL-encode the search string.

```json
{
  "vehicles": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "plate": "۱۲ب۳۴۵ ایران ۱۱",
      "model": "پژو ۴۰۵",
      "color": "نقره‌ای"
    }
  ]
}
```

Search by part of the plate. Send at least three letters or digits. The raw query is
limited to 128 characters to bound autocomplete input. Both sides map Persian and Arabic
digits to ASCII, ك to ک and ي/ى to ی. They remove common whitespace, directional marks,
zero-width non-joiners, dashes, slashes, periods, pipes, Arabic commas and colons.
The word ایران remains part of the stored plate when present. PostgreSQL uses literal
substring search, so % and _ have no wildcard meaning. Exact normalized matches come
first, then normalized plate and vehicle UUID. At most ten rows are returned.
No match gives `{"vehicles":[]}`. The database may scan plates for this search.

Display the original plate, model and color. Keep the selected ID separately. Clear it
when the operator changes the text. Ignore stale autocomplete responses.

## Register a call

`POST /api/v1/driver-reports`. Replace the example vehicle UUID with a lookup result.

```json
{
  "client_report_id": "8b62961e-1111-4222-8333-123456789012",
  "vehicle_id": "550e8400-e29b-41d4-a716-446655440000",
  "item_type": "earbuds",
  "description": "White wireless earbuds",
  "found_place": "Rear passenger seat",
  "found_at": "2026-12-30T16:35:00Z",
  "private_mark": null
}
```

All fields except private_mark are required. Unknown keys (including code, item,
version and operator identity) are rejected. Both IDs must be UUIDs. Use the shared
ItemType values: earbuds, phone, bag, wallet, keys, glasses, clothing, documents, other.
Description and location must have text after trimming. Text cannot contain NUL.
Use an ISO 8601 timestamp with T and Z or an explicit offset. The server converts to UTC.
A time in the future answers 422, with five minutes of tolerance for clocks that differ. There is no
length limit for the texts.

Omitting private_mark, null and whitespace-only text all store NULL. Other marks are
trimmed. The form marks the field as optional too. Never send a mark to chat, a model,
analytics or logs. Only `GET /items/{id}` and the answers to an edit or a merge contain it.

### Receipt (201 for both the first call and an identical retry)

```json
{
  "id": "af964bb2-d432-49fa-9184-93bce638ab7d",
  "tracking_code": "F-101",
  "original_item_id": "71672d26-00b8-4adc-b2cf-c0a01555abbd",
  "client_report_id": "8b62961e-1111-4222-8333-123456789012",
  "created_at": "2026-12-30T16:35:30Z"
}
```

The report ID identifies the call. original_item_id stays fixed through merges.
Show the tracking code and refresh the operator workspace after acknowledgement.
Use it with `GET /items/{id}`: after a merge, that route answers with the item that is left.

## Frontend adapter and retries

Map Workflow.execute's id to client_report_id. Map kind, place, found, description and
mark to item_type, found_place, found_at, description and private_mark. Send the selected
vehicle UUID as vehicle_id. Use the already converted timestamp. Do not submit the
display label, an empty code or an edit action to this route. A retry also returns the receipt
after the report was corrected. It does not compare the details then.

Keep the same request ID, account and payload through timeouts and uncertain failures.
After a conflict, reconcile the previous submission before starting a genuinely new call.
An intentional new call gets a new UUID even for identical details. An ID reused by
another operator is independent.

## List and open items

`GET /items` shows the newest first. Add `tracking_code` (`F-71`, `71` or `۷۱`), `vehicle` (any part of
plate, model and color), `item_type`, `status` (`free`, `reserved` or `delivered`), `limit` and `offset` as
needed. The `X-Total-Count` header counts the items on all pages. Merged items are left out, and each of
their codes finds the item that is left. The list never contains a private mark.

`GET /items/{id}` adds the private marks, the current reservation, the cancelled ones and `matches`: open
cases whose ride used the same car and began before the item was found. Cases of the same type come first,
then those that share more words with the report, then those whose ride ended closest to the time. Each one
says why in `reasons`:

| Reason | Meaning |
|---|---|
| `same_vehicle` | The ride used the car of a report. Always true. |
| `same_type` | Passenger and driver chose the same type |
| `same_day` | Found within 24 hours after the ride |
| `shared_words` | The words in `shared_words` are in both descriptions |

At most 20 cases are returned. They are suggestions: the operator decides and writes the reason. An item
without a match stays in the list, and a later case appears on its page.

## Correct a report

Send all fields of the report again with `item_version`, the `version` of the item on the screen. If
somebody changed the item meanwhile, the answer is 409 `item_changed` and nothing is saved. Sending the
same correction twice is safe. The answer is the item with its new matches.

## Merge two reports of one object

`POST /items/{id}/merge` with `other_item_id` and `client_action_id`. Afterwards, both codes lead to one
item with one status and the history of both. A merge cannot be undone.

- **If one item is reserved or delivered, that one is left.** Otherwise it is the one in the path.
- **If both are,** the answer is 409 `both_items_reserved`. Cancel one reservation first.
- **An old page cannot reserve a merged item.** The reservation answers 409 `item_merged`.

## Transaction and privacy

### Authorization boundary

CurrentOperator still rejects passengers (403). FastAPI shares verified JWT claims
between that dependency and registration. No identity comes from the JSON body.
Inside the write transaction, before looking for a receipt or inserting anything,
require_session joins the exact token session to its active operator, checks the
role, expiry against clock_timestamp() and absence of revocation. Invalidated
credentials return 401 invalid_session even if another login remains active.

The query takes FOR SHARE OF login_sessions before the insert savepoint. PostgreSQL
allows this because app_user can update revoked_at. A revocation that wins first
invalidates the request. A later logout waits for transaction end. Two registrations
can hold shared locks together. Registration takes no case, item or reservation locks.
Vehicle lookup keeps the standard CurrentOperator read policy, with no write or lock.

For successful writes and replays, the **authorization decision point** is the last
require_session statement before commit. It checks the account at that statement's
READ COMMITTED snapshot and expiry at the predicate evaluation. Failure rolls back
both records or suppresses the replay. This also covers time spent waiting on inserts.
There is no commit-time guarantee for expiry or account changes. Deactivation or a
role change committed after that snapshot may precede our commit. The web role has
no UPDATE privilege on users and a direct FOR SHARE there was refused in testing.
If account updates must serialize with writes, the database owner should provide a
narrowly scoped, audited function to lock and validate the active operator row
through commit, define a common order with session locks and test concurrent admin
updates. Keep direct user updates unavailable to the web role.

### Creation and replay

One service transaction checks for a prior receipt by operator and client_report_id.
For new calls it checks the vehicle, flushes a new FoundItem for its PostgreSQL UUID,
then flushes a DriverReport using that UUID as both item_id and original_item_id.
The database generates the tracking code. Neither flush commits. A savepoint covers
both inserts so a concurrent loser can undo its item and read the winning report in
the same transaction. Only uq_driver_reports_client_id triggers this recovery.
Other failures roll back the write. Sequence gaps are possible.

Retry comparison includes vehicle, type, trimmed description and place, UTC instant
and the optional mark. The database compares the mark through get_private_marks on the
current item, scoped to the report and active operator. Only the comparison result is
loaded. A merge changes the current item link and leaves the receipt intact.

**After a correction,** the original text is no longer stored, so a retry cannot be compared with it. The
same operator and `client_report_id` then return the receipt (`updated_at` is later than `created_at`).
A merge keeps `updated_at`, so an uncorrected report is still compared.

### Proposal: keep evidence of the original text

The composite unique constraint and original_item_id preserve request identity and
item lineage. Neither records original content. There is no approved immutable
payload store. The following is a proposal only and is not built.

1. Add nullable registration_digest (32 bytes), registration_format and key_id to
   driver_reports in a new migration. Require all three together or all NULL for
   legacy rows. Grant app_user INSERT and SELECT on these fields only as needed,
   never UPDATE. Keep private_mark restricted. Add rights and constraint tests.
2. Define format 1 as a fixed-order JSON array of domain string "driver-report/v1",
   operator ID, client_report_id, vehicle_id, item_type value, description,
   found_place, found_at and private_mark. Encode UTF-8 with no BOM, compact
   separators, no ASCII escaping of Unicode and standard JSON string escaping.
   Use lowercase hyphenated UUIDs and UTC timestamps with six fractional digits
   and Z. Apply the registration validators first. Trim surrounding whitespace,
   preserve internal whitespace and case, and map omitted, blank or null marks
   to JSON null. Pin these rules with cross-version test vectors.
3. Compute HMAC-SHA-256 over those bytes in the application. Provision a dedicated
   random key through managed secrets, separate from JWT signing. Store only the
   digest and its format and key IDs with the report. Never log bytes, keys, marks
   or digests. Do not expose a digest in an API. Use constant-time comparison.
   Restrict access to keys independently of database backups.
4. Write evidence with the initial report insert in the existing savepoint. Keep
   uq_driver_reports_client_id. After a concurrent loss read the winner's evidence
   and use its format and key, just as on ordinary replay. Return the same 201
   receipt on equality and 409 on mismatch, independently of edits or merges.
5. Deploy readers for both formats before enabling new writes. Rotate the active
   key ID for new rows and retain old verification keys for the replay lifetime.
   Missing keys or unsupported versions must fail closed with an operational 503.
   Rotation cannot re-sign edited data. Plan key backup, recovery and compromise
   handling with operations before rollout.
6. Backfill only provably unedited records in a controlled
   owner-approved job using authorized mark access. Never guess original data.
   Keep unverifiable legacy rows ineligible for editing until the team agrees on
   a replay policy. Enforce evidence for new rows after all writers are upgraded.
   Test original and edited retries, mark-only changes, merges, rotation, missing
   keys and concurrent inserts before releasing edits.

## Plate search measurements

PostgreSQL 18.7 in a disposable local container had B-tree indexes on id and plate
and no pg_trgm extension. EXPLAIN (ANALYZE, BUFFERS) used the web role and the
same translate and strpos expressions, sort and limit as lookup. Synthetic plates
used a shared Persian prefix, a zero-padded six-digit counter and a region suffix.
After ANALYZE, representative single warm-cache runs gave:

| Rows | Query | Plan | Scan buffer hits | Execution |
|---:|---|---|---:|---:|
| 1,000 | 999 | sequential | 14 | 4.25 ms |
| 100,000 | 999 | parallel sequential | 1,334 | 199 ms |
| 100,000 | 12ب | parallel sequential | 1,334 | 665 ms |

LIMIT bounds the returned data, but all rows are examined. A subquery with OFFSET 0
to reuse normalization lost parallelism and measured 399 ms and 492 ms respectively
at 100,000 rows. The second run used more buffers, so these are indicative, not
controlled latency targets. Keep the current literal search pending production-scale
measurements.

If latency warrants a schema change, ask the owner to evaluate pg_trgm availability,
permissions, index size and write cost. Benchmark a GIN gin_trgm_ops index on a
stored normalized plate or an immutable expression with exactly the same mapping.
A fixed generated column avoids planner mismatch with bound translate arguments.
Use a parameterized LIKE pattern with explicit ESCAPE, escaping the escape character
first, then percent and underscore, before surrounding the literal with percent signs.
An index does not accelerate strpos automatically. Preserve exact-first, normalized
plate and UUID ordering and remeasure rare, common and punctuation-heavy inputs.
Short or frequent trigrams may still lead to scans. No extension or index was added.

## Errors

See the [standard error envelope](team-integration.md#what-the-browser-receives).
Branch on error.code. Validation errors list fields and omit submitted values.

| HTTP | Code | Action |
|---|---|---|
| 401 | invalid_session | Sign in again |
| 403 | operator_required | Use an operator account |
| 404 | vehicle_not_found | Refresh the vehicle selection |
| 409 | client_report_id_conflict | The same operator used the ID for different data |
| 422 | invalid_request | Correct the query or request fields |
| 503 | busy, database_unavailable, shutting_down | Retry the same operation later |

## Verification

Use the [project test setup](development-guide.md#tests). The fixtures rebuild
lost_items_test. Run these commands from the repository root, sequentially.

```sh
uv run pytest tests/db/test_driver_reports_api.py
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
```

For a manual check in /docs, log in as an operator, authorize with the token, look
up a plate, then post the example with real IDs. Repeat it and compare receipts.
Change only the description with the same key and expect 409. Use synthetic data.
Check the receipt with these read-only queries, replacing the sample IDs.

```sql
SELECT r.id, r.tracking_code, r.created_by_id, r.vehicle_id,
       r.item_id, r.original_item_id, r.found_at, r.created_at
FROM driver_reports AS r
JOIN found_items AS i ON i.id = r.original_item_id
WHERE r.client_report_id = '8b62961e-1111-4222-8333-123456789012';

SELECT created_by_id, count(*) AS reports, count(DISTINCT original_item_id) AS items
FROM driver_reports
WHERE client_report_id = '8b62961e-1111-4222-8333-123456789012'
GROUP BY created_by_id;

SELECT i.id
FROM found_items AS i
WHERE NOT EXISTS (
    SELECT 1 FROM driver_reports AS r WHERE r.original_item_id = i.id
);
```

Expect one report and one original item per operator for that key. Compare the last
query before and after testing to detect newly orphaned items.
