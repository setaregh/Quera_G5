# 4. Lock rows in one fixed order

**Problem.** One action touches several rows. Two actions that lock the same rows in a different order
block each other until PostgreSQL ends one of them.

**Decision.** Every service locks before it checks, in this order: case, items by ID, reservation, AI
run. The helpers in `backend/app/db/locks.py` refuse to go back in the order. Transactions use the normal
isolation level, READ COMMITTED. The helpers return the newest version of a row, even if it was loaded
before.

**Not chosen**

- **Version numbers only.** They find a conflict at the end, so the second person has to start again.
  We use them as well, for pages that were opened long ago.
- **Locks outside the database.** They would be one more system to run, and could disagree with it.

**Cost.** Two people who work on one case wait for each other for a moment. A wait ends after 5 seconds
with the answer `busy`.

**Proof.** `test_items_are_locked_in_one_fixed_order` and
`test_agreed_order_works_and_going_back_is_refused`.
