# Authentication

## API

- `POST /api/v1/auth/login` accepts JSON with `username` and `password`. It returns an
  `access_token`, `token_type` of `bearer`, and `expires_in` in seconds.
- `GET /api/v1/auth/me` returns the current account's ID, username, full name and role.
- `GET /api/v1/trips` uses the bearer token to return the signed-in passenger's trips,
  newest first, each with its number of cases in `case_count`. It returns an empty list when the
  passenger has no trips and 403 for support operators.
- `POST /api/v1/auth/logout` revokes the presented session and returns 204. Repeating logout
  with the same unexpired token is safe. Other sessions remain valid.

Send the access token in the `Authorization: Bearer <token>` header for protected requests.
Tokens expire after 30 minutes. The browser client keeps them in `sessionStorage`, so a reload does not
sign the user out, and clears them on logout and expiry. Closing the tab clears them too. A script that
runs on the page could read them, so never render HTML from messages. Use HTTPS in deployment and keep tokens out of URLs and logs.

## Implementation

`app.modules.auth.dependencies.CurrentUser` verifies the JWT signature and expiry and checks
that its user ID and role match the active account associated with the live session.
Use `CurrentOperator` for routes requiring an operator.
Tokens issued before the role claim was added require a fresh login. Session records contain
no JWT or password.

The server signs HS256 tokens with `JWT_SECRET`, which must be at least 32 characters.
Changing it invalidates existing tokens. Logout revocation is stored in PostgreSQL.

Login attempts are limited to 10 per client address per minute in each web process.
The limiter is bounded and resets on process restart. Deploy a shared rate limiter at the
trusted ingress for a global limit across workers and servers. Configure trusted proxy
addresses carefully so client addresses cannot be spoofed.

Invalid credentials and inactive accounts receive the same 401 response. Rate limits
return 429 with `Retry-After`. The current API uses bearer headers and does not configure
cross-origin browser access. Add an explicit origin allowlist if a separate frontend origin
is introduced.

See [Security](security.md) and [Building a feature](team-integration.md) for authorization
and transaction conventions.
