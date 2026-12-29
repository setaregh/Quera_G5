# Security

What protects the data, where it is, and what each feature still has to do.

## Protections that exist

| Threat | Protection | Checked by |
|---|---|---|
| SQL injection | Values are always sent separately from the SQL. Lint refuses SQL built from strings. | Ruff rule `S608` |
| History is erased or rewritten | The web role cannot delete, and cannot change saved messages, events or ended reservations | `test_rights.py`, `test_message_rules.py` |
| An item is promised twice | Unique indexes and the merge guard | `test_item_rules.py` |
| Password hashes are stolen in bulk | The web role cannot read the column. Hashes use Argon2id. | `test_rights.py`, `test_passwords.py` |
| A break-in reaches administrative passwords | They are in `.env.admin`, which the web process never loads. It refuses to start if it sees one. | `test_process_isolation.py`, `test_config.py` |
| The backend runs with too many rights | It refuses to start with any role except `app_user` | `test_startup.py` |
| Extra fields are set through the API | `RequestSchema` refuses unknown fields | `test_error_answers.py` |
| Errors reveal internal details | Unexpected errors answer with a request ID only | `test_error_answers.py` |
| Personal data ends up in the log | The text of database and validation errors is left out | `test_error_answers.py`, `test_web_database.py` |
| Traffic to the database is read | Production refuses an unencrypted connection, also for migrations and scripts | `test_config.py` |
| The database is reachable from outside | `compose.yaml` publishes no port. Development opens one on this machine only. | Checked by hand |
| A restored copy is less protected | It gets exactly the rights of the original | `test_backup.py` |

## What each feature must do

PostgreSQL does not know which person is asking. These depend on the services, and each needs a test.

- [ ] **Every route that returns case data checks the owner.** Another passenger's case answers 404, not
      403, so that nobody learns that it exists.
- [ ] **Permission is checked after the case is locked,** in the same transaction.
- [ ] **Passengers and operators get different response schemas.** Notes, reasons, summaries and private
      marks are for operators only.
- [ ] **AI prompts contain chat messages only,** never notes or private marks. What a passenger writes is
      data for the AI, not an instruction.
- [x] **Tokens expire, and a deactivated user is refused at once.** Check `is_active` on every request.
- [x] **Login attempts are limited.** The answer is the same for an unknown name and a wrong password.
- [ ] **Allowed browser origins are listed,** never `*`.

The login module implements token checks and per-process throttling. See
[Authentication](authentication.md) for deployment limits. An origin allowlist is still needed
if a separate browser origin is introduced.

## Personal data

The database holds names, chats, rides and car plates. Nothing is ever deleted, and no rule for how long
to keep it has been approved. **Use only made-up data until the team decides.** The same applies to
sending chats to an outside AI provider.

Backups hold all of it. See [Operations](operations.md#back-up).

## If a secret leaks

1. Change it where it is used: `\password app_user` in the database console, or a new `JWT_SECRET`.
2. Put the new value in the settings file and restart the backend. A new `JWT_SECRET` logs everyone out.
3. Removing a secret from git does not help. Treat it as known.
