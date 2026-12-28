# Decisions

One short record for each major decision: the problem, what we chose, what we did not choose, and what
it costs. All were approved on 2026-12-28.

| # | Decision |
|---|---|
| 1 | [One application with a folder per feature](0001-one-application.md) |
| 2 | [PostgreSQL enforces the rules that must never break](0002-rules-in-postgresql.md) |
| 3 | [Reports and items are separate, and merging keeps both](0003-merging-items.md) |
| 4 | [Lock rows in one fixed order](0004-lock-order.md) |
| 5 | [Leases for AI runs](0005-leases-for-ai-runs.md) |
| 6 | [Save text first, then send it](0006-save-before-sending.md) |
| 7 | [Four database roles and unreadable columns](0007-database-roles.md) |
| 8 | [Two connection pools and a worker limit](0008-connection-pools.md) |
| 9 | [No message queue, cache or outbox](0009-no-queue-or-cache.md) |
| 10 | [IDs from PostgreSQL](0010-ids-from-postgresql.md) |

To change a decision, add a new record that replaces the old one. Do not rewrite history. Questions that
the project brief leaves open are not decisions, and none of them is a rule in the database.
