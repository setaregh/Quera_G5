# 8. Two connection pools and a worker limit

**Problem.** AI replies renew their lease every few seconds. If they had to queue behind web requests, a
busy moment would end healthy replies. PostgreSQL also refuses connections above a fixed limit, and a
restart briefly runs old and new workers together.

**Decision.** Each worker has 8 connections for requests and 2 for background work. Two workers need 20,
or 40 during a restart. The role allows 45. The backend checks this when it starts, and refuses if it
does not fit. A request that waits 5 seconds for a connection gets 503.

**Not chosen**

- **One larger pool.** A rush of requests would still take every connection.
- **PgBouncer.** Useful for many processes, but one more system to run for two.

**Cost.** At most two workers until someone raises the limit of the role.

**Proof.** `test_background_work_continues_while_requests_use_every_connection` and
`test_overloaded_workers_open_no_more_connections_than_planned`.
