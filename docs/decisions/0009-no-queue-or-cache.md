# 9. No message queue, cache or outbox

**Problem.** Reserving, cancelling and delivering must also tell the passenger. If the backend stops
between the two, the panel and the chat would disagree.

**Decision.** The message to the passenger is a row in the same database, so it is saved in the same
transaction. Either both exist or neither does. AI replies run inside the web process, with a lease that
covers a crash. Every read goes to PostgreSQL.

**Not chosen**

- **An outbox table with a worker.** It protects messages that leave the database, such as SMS. There are
  none yet. Add it with the first one.
- **Redis or another cache.** A cached case could show the previous operator, which the brief forbids.
- **A task queue.** It would add a system to run, and leases would still be needed.

**Cost.** The browser asks for new messages every few seconds. Adding an outbox later takes one migration.

**Proof.** `test_error_undoes_the_whole_transaction`. The delivery tests from page 12 of the brief belong
to the reservations module and do not exist yet.
