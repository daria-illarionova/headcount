# 0008. JWT access and refresh tokens for the API; sessions for the admin

- Status: Accepted
- Date: 2026-12-12

## Context
The API's clients will include a separate demo web page, scripts and possibly a
mobile app. HTTP Basic sent the password on every request, and DRF answered 403
instead of 401 because session authentication was first and offers no
`WWW-Authenticate` challenge. The Django admin is a same-site browser application.

## Decision
- The API authenticates with JWTs (Simple JWT, HS256 signed with the Django
  secret key): a 15-minute access token sent as `Authorization: Bearer`, and a
  7-day refresh token used only at `/v1/auth/token/refresh`.
- Refresh tokens rotate on every use and the old token is blacklisted;
  `/v1/auth/token/revoke` blacklists a refresh token (logout).
- `JWTAuthentication` is the first authentication class, so unauthenticated API
  requests receive 401 with `WWW-Authenticate: Bearer realm="api"`.
- `SessionAuthentication` stays second, for the Django admin and the browsable
  API, with CSRF protection. HTTP Basic authentication is removed.

## Consequences
- Access tokens are verified without a database lookup; logout cannot revoke an
  access token, which stays valid for at most 15 minutes.
- A leaked `DJANGO_SECRET_KEY` would let an attacker mint tokens for any user;
  key management becomes part of secrets management (Part 7, Phase 7).
- Clients must store and refresh tokens; how the browser demo stores them is
  decided in Part 9.
- Login attempts are not yet rate-limited (Part 7).