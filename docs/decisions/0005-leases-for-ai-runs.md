# 5. Leases for AI runs

**Problem.** A backend process that hangs while the AI answers cannot know that others have given up on
it. If it wakes up later, it could write into a reply that was already ended and replaced.

**Decision.** Each AI run has one owner for its whole life. The owner holds a lease of 15 seconds and
renews it with every write. Each write first locks the run and then checks the lease with the clock of
the database, in two statements. In one statement, PostgreSQL could check the lease, wait for the lock,
and write after the lease has expired. Every process ends expired runs at startup and every 10 seconds.
Trying again creates a new run with a higher number. A run and its reply always end together.

**Not chosen**

- **Checking only that the run is still running.** A worker could revive a lease that had expired but was
  not cleaned up yet. We reproduced this.
- **Handing a run to another worker.** The AI provider cannot continue a half-finished answer.
- **A task queue.** See [decision 9](0009-no-queue-or-cache.md).

**Cost.** After a crash, a reply can look active for up to 25 seconds.

**Proof.** `test_worker_that_wakes_up_after_a_retry_writes_nothing`,
`test_worker_and_sweep_never_both_win` and `test_next_server_ends_the_replies_of_a_killed_one`.
