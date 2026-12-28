# 10. IDs from PostgreSQL

**Problem.** Numbers that count up reveal how many cases exist, and invite people to try the next one.

**Decision.** Every primary key is a UUID version 7, created by PostgreSQL 18 itself. New ones are roughly
in order, which keeps the indexes compact. People see tracking codes such as C-14 and F-71 instead.
Browsers create the IDs that identify a repeated request.

**Not chosen**

- **Creating IDs in Python.** Scripts and hand-written SQL would need their own way.
- **Random UUIDs (version 4).** They spread new rows over the whole index.

**Cost.** The ID is known only after the row is sent to the database, with `await session.flush()`. It
also reveals when the row was created, so it is never a secret. Order in a chat comes from `messages.seq`.

**Proof.** `tests/db/test_models.py`.
