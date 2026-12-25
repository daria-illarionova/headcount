# Headcount threat model

- Last reviewed: 2026-12-11 (Phase 5, Part 1)
- Update this file whenever an endpoint, a role or a trust boundary changes, and
  when a "Gap" row is fixed (change its status and name the commit or ADR).

## What we are building

Headcount is a JSON API for club session bookings. Members book sessions (alone or
as a pair with a partner), confirm pair invitations, and cancel bookings. Clubs
publish sessions with a capacity. The API is a Django + DRF monolith backed by
PostgreSQL.

### Actors

| Actor | Trust | Description |
|---|---|---|
| Anonymous internet user | Untrusted | Anyone who can reach the API, with no credentials |
| Member | Authenticated | Books, confirms and cancels their own bookings |
| Organizer | Authenticated, elevated (Part 6) | Creates and edits sessions for their club |
| Club owner | Authenticated, elevated (Part 6) | Manages a club and its organizers |
| Staff / superuser | Fully trusted | Uses the Django admin |
| Attacker with a member account | Authenticated, hostile | Tries to go beyond a member's rights |

### Entry points

| Entry point | Who should use it |
|---|---|
| `GET /v1/clubs/{club_id}/sessions` | Members |
| `POST /v1/clubs/{club_id}/sessions` | Organizers of that club (Part 6) |
| `GET /v1/sessions/{session_id}` | Members |
| `POST /v1/sessions/{session_id}/bookings` | Members |
| `GET /v1/bookings/{booking_id}` | The booking's member |
| `POST /v1/bookings/{booking_id}/cancel` | The booking's member |
| `POST /v1/bookings/{booking_id}/confirm` | The booking's partner |
| `/admin/` | Staff only |
| PostgreSQL port 5432 | The API only |

## Assets

| Asset | Why it matters |
|---|---|
| Member accounts and passwords | A stolen account lets an attacker book, cancel and read as that member |
| Booking and attendance data | Personal data (who attends what, with whom); confidentiality and privacy |
| Session schedules and capacity | Clubs and members rely on them being correct (integrity) |
| Service availability at booking time | Popular sessions fill in minutes; downtime means lost bookings |
| `DJANGO_SECRET_KEY` and database credentials | Anyone holding them can forge sessions or read the whole database |

## Trust boundaries

1. **Internet -> API.** Everything arriving here is untrusted: it is authenticated,
   authorized and validated at this boundary.
2. **API -> PostgreSQL.** Only the API talks to the database; constraints enforce
   the core rules even if the API has a bug.
3. **API -> notification adapter.** Notifications are sent only after commit
   (`transaction.on_commit`), through the `Notifier` port.

## Threats

Status: **Protected** (a control exists and is tested), **Partial** (some
protection, more planned), **Gap** (no protection yet; the planned fix is named).
 

| # | Entry point | STRIDE | Threat | Current control | Status |
|---|---|---|---|---|---|
| 1 | Any endpoint (HTTP Basic login) | Spoofing | An attacker guesses a member's password by trying many passwords | Passwords hashed with Argon2id + login limited to 5/min per IP (ADR 0010) | Partial: shared cache and proxy configuration (Phase 7)|
| 2 | `POST /v1/sessions/{id}/bookings` | Tampering | A member books for someone else by sending another member's id | The member always comes from `request.user`, never from the request body | Protected |
| 3 | `POST /v1/sessions/{id}/bookings` | Denial of service | A script creates and cancels thousands of bookings a minute | bookings scope, 30/min per user | Protected locally; shared cache in Phase 7 |
| 4 | `POST /v1/sessions/{id}/bookings` | Tampering | Two simultaneous requests overbook a session | Session-row lock (ADR 0007), covered by `test_concurrency.py` | Protected |
| 5 | `POST /v1/clubs/{id}/sessions` | Tampering | An anonymous user creates sessions | `IsAuthenticated` is the default permission for every endpoint | Protected (Part 1) |
| 6 | `POST /v1/clubs/{id}/sessions` | Elevation of privilege | Any logged-in member creates or floods sessions in any club | Authentication only; no role check | Protected (Part 6, ADR 0009)". For their controls, use "ClubSessionsAccess: managers only |
| 7 | `GET /v1/bookings/{id}` | Information disclosure | A member reads another member's booking by changing the id in the URL | The queryset is filtered to `member=request.user`; other bookings return 404 (ADR 0001) | Protected |
| 8 | `POST /v1/bookings/{id}/cancel` | Elevation of privilege | A member cancels someone else's booking | `cancel_booking` looks the booking up with `member=request.user`; others get 404 | Protected |
| 9 | `POST /v1/bookings/{id}/cancel` | Repudiation | A member denies cancelling, and nothing shows who did it | `cancelled_at` is stored and requests are logged with a request ID, but the user who cancelled is not stored | Partial: store the actor in an audit log (Part 7) |
| 10 | `POST /v1/bookings/{id}/confirm` | Elevation of privilege | Someone other than the invited partner confirms a pair booking | The booking is looked up with `partner=request.user`; everyone else gets 404 | Protected |
| 11 | `GET /v1/clubs/{id}/sessions` | Information disclosure | A member of one club reads another club's private schedule | Authentication only; any member can read any club | Membership-scoped querysets; non-members get 404 |
| 12 | `/admin/` | Spoofing | An attacker brute-forces a staff password | Not covered by DRF throttles: the admin is a Django view | Gap: strong staff passwords, admin behind VPN or IP allow-list in deployment |
| 13 | All endpoints | Information disclosure | Passwords sent with HTTP Basic are read on the network | HTTP Basic removed; the password is sent only to /v1/auth/token; JWTs on every other request | Partial: HTTPS in deployment (Phase 7) |
| 14 | All endpoints | Information disclosure | An unexpected error leaks a stack trace or SQL to the client | The exception handler returns a generic 500 Problem Details body and logs the details server-side | Protected |
| 15 | List endpoints | Denial of service | A client requests a huge page to overload the database | Cursor pagination with `limit` capped at 100; unknown query parameters are rejected | Protected |
| 16 | PostgreSQL port 5432 | Information disclosure | Someone on the local network connects to the database | Docker publishes the port on `127.0.0.1` only | Protected locally; revisit for deployment (Phase 7) |
| 17 | Configuration | Spoofing | A leaked `DJANGO_SECRET_KEY` lets an attacker forge signed data | The key lives in `.env`, which Git ignores; `.env.example` holds only safe values; JWTs signed with a separate JWT_SIGNING_KEY | Partial: secrets manager (Phase 7) |
| 18 | Configuration | Denial of service | Production emails (partner invitations, confirmations) are silently never sent, because email uses the console backend | `check --deploy` reports `mail.E001` | Gap: real email adapter and email settings (Phase 8) |
| 19 | All API endpoints | Spoofing | A stolen access or refresh token is used to act as the member | Access tokens expire after 15 minutes; refresh tokens rotate and are blacklisted after use or logout (ADR 0008) | Partial: browser token storage (Part 9) |
| 20 | `POST /v1/sessions/{id}/bookings` | Elevation of privilege | A member invites a partner from another club, pulling an outsider into a club's session | `create_booking` requires the partner to be a member of the session's club (422) | Protected (Part 6) |
| 21 | Information disclosure | An XSS bug in the web page steals a stored token | Browser never stores JWTs; session cookie is HttpOnly (ADR 0011) | Mitigated |
| 22 | Spoofing | Another site forges a write using the user's session cookie (CSRF) | SessionAuthentication CSRF check, SameSite=Lax; tested | Mitigated |
| 23 | Information disclosure | A cross-origin page reads responses with the user's cookies | CORS_ALLOW_CREDENTIALS = False, explicit origin allow-list | Mitigated |
| 24 | Tampering | An XSS bug acts as the user while the page is open | No mitigation yet beyond output escaping; Content-Security-Policy header deferred to deployment (Phase 8) | Pending: Accepted risk |
| 25 | Spoofing | Login limit bypassed by sending a fake X-Forwarded-For| NUM_PROXIES set explicitly; test_spoofed_forwarded_for_does_not_reset_the_login_limit; See docs/postmortems/2026-12-18-login-throttle-bypass.md.| Mitigated (found and fixed in the mastery check) |
| 26 | Spoofing | Password guessing for one account from many addresses | LoginUsernameThrottle, 10 per hour per username; test_many_addresses_cannot_keep_guessing_one_username | Mitigated |
| Denial of service | An attacker locks a known username out of login | None beyond the 1-hour window | Accepted risk: revisit with password-reset email (Phase 8) |
| Denial of service and spoofing | Throttle counts are per process, multiplying limits | None until deployment | Accepted risk: shared cache required (Phase 8) |
| Elevation of privilege | A deleted user's unexpired tokens | is_active=False + refresh blacklist; test_tokens_stop_working_after_account_deletion | Mitigated |

## Open decisions

- **Club visibility (row 11):** Decided in ADR 0009, Session schedules visible only to members of that club. 
- **Account deletion:** Decided in ADR 0009, ancel future bookings, then deactivate and anonymize the
  user instead of deleting the row (the schema review's PROTECT decision). Build in
  Part 6.
- **Social login:** not offered yet. If added, use OpenID Connect through a
  maintained library (authorization code flow with PKCE), link accounts by
  `iss` + `sub` in an `ExternalIdentity` table, trust `email` only when
  `email_verified` is true, and issue Headcount's own JWT pair after login
  (Phase 5, Part 5).