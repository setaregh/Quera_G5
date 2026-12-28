# 2. PostgreSQL enforces the rules that must never break

**Problem.** Two operators can reserve one item at the same moment. A check in Python passes for both,
because neither sees the other's unsaved change.

**Decision.** Constraints, unique indexes and a few triggers enforce rules such as "one live reservation
per item". They hold for every request, script and future feature. Services still check first, so that
people get a clear answer. `backend/app/db/rules.py` turns a refused write into the right error.

A business rule becomes a constraint only if the project brief states it.

**Not chosen**

- **Checks only in services.** One forgotten lock would be enough to reserve an item twice.
- **Serializable transactions.** Every service would need to repeat failed transactions, and a mistake in
  that is hard to find.

**Cost.** Changing a rule needs a migration. Alembic does not notice changes to triggers and check
constraints, so they are written by hand.

**Proof.** Every rule has a test that breaks it, and `test_every_rule_has_a_test` fails if one is
missing. `test_two_reservations_at_once_leave_one` makes two transactions overlap for certain.
