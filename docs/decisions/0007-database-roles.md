# 7. Four database roles and unreadable columns

**Problem.** With one powerful account, a single mistake in the web application could delete the history
or read every password hash.

**Decision.** `app_migrator` owns the tables, `app_user` serves the web, `app_readonly` makes backups, and
`app_provisioner` is prepared for administrator commands but cannot log in. The web role cannot delete,
and can change only listed columns. It cannot read `password_hash` and `private_mark` at all. Two
database functions return them for one user or one item. The web process refuses to start as another role
or if it can see an administrative password.

**Not chosen**

- **Row-level security.** Every request uses the same role, so PostgreSQL would have to trust an ID that
  the application sets. It would not protect against a mistake in that same application.

**Cost.** A new column often needs a grant in its migration. Who may see which case is still up to the
services, and needs tests.

**Proof.** `tests/db/test_rights.py` compares every right of every role with a written list.
