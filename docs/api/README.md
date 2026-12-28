# Headcount API design

## Purpose
Headcount books capped group sessions (tennis doubles, run clubs, mat Pilates)
for clubs of friends. It guarantees a session is never overbooked, supports
booking with a confirmed partner, and replaces last-minute cancellations from a
waitlist automatically.

## Resources
| Resource | What it is |
| --- | --- |
| Club | A group that runs sessions; has organizers and members |
| Session | A scheduled activity with a capped capacity and a booking release time |
| Booking | A member's hold on 1 spot, or 2 when booking with a partner |
| Waitlist entry | A member's place in line for a full session |
| Waitlist offer | A time-limited chance to claim a freed spot, given to the next member in line |

## Running locally

Requires Docker. Copy the example settings, then start everything:

```bash
cp .env.example .env    # then set DJANGO_SECRET_KEY and JWT_SIGNING_KEY
docker compose up -d --build
curl localhost:8000/healthz
```

This starts PostgreSQL, Redis, runs migrations, and serves the API on port 8000.

## Endpoints
| Endpoint | Purpose |
| --- | --- |
| `GET /v1/clubs/{club_id}/sessions` | List a club's sessions (filters, cursor pagination) |
| `POST /v1/clubs/{club_id}/sessions` | Create a session (organizers) |
| `GET /v1/sessions/{session_id}` | Get one session |
| `POST /v1/sessions/{session_id}/bookings` | Book, optionally with a partner (`Idempotency-Key`) |
| `POST /v1/bookings/{booking_id}/confirm` | Partner confirms a +1 booking |
| `GET /v1/bookings/{booking_id}` | Get one of my bookings |
| `POST /v1/bookings/{booking_id}/cancel` | Cancel a booking |
| `POST /v1/sessions/{session_id}/waitlist-entries` | Join a full session's waitlist |
| `DELETE /v1/waitlist-entries/{entry_id}` | Leave the waitlist |
| `POST /v1/waitlist-offers/{offer_id}/claim` | Claim an offered spot (`Idempotency-Key`) |
| `GET /v1/me/bookings` | List my bookings |

## Booking lifecycle
- A solo booking starts as `confirmed` and holds 1 spot.
- A partner booking starts as `pending_partner` and holds 2 spots until the
  partner confirms (`confirmed`) or `partner_confirm_by` passes (`expired`,
  both spots released).
- `pending_partner` and `confirmed` bookings can be cancelled (`cancelled`),
  which offers the freed spots to the waitlist.
- Transitions happen only through named actions (ADR 0002).

## Conventions
- **Versioning:** URL path (`/v1`). Only additive changes within a version;
  breaking changes get `/v2` with `Deprecation` and `Sunset` headers.
- **Authentication:** Bearer token on every endpoint; missing or invalid →
  `401`. The caller's identity always comes from the token, never the body.
- **Errors:** Problem Details with a stable `code` (ADR 0004).
- **Pagination:** cursor, default 20, maximum 100 (ADR 0003). Invalid or
  unknown query parameters → `400`.
- **Idempotency:** `Idempotency-Key` required on actions that create a booking;
  `cancel` and `confirm` are naturally idempotent.
- **Timestamps and money:** ISO 8601 in UTC (`2026-12-05T14:00:00Z`); money in
  integer cents with a currency.
- **Privacy:** another member's booking, entry or offer returns `404`, never
  `403` (ADR 0001).
- **Naming:** plural nouns, lowercase hyphenated paths, `snake_case` JSON,
  specific path placeholders (`{session_id}`).

## Error catalog
| `code` | Status | When |
| --- | --- | --- |
| `unauthenticated` | 401 | Missing or invalid token |
| `not_found` | 404 | No such resource, or one the caller can't access |
| `validation_failed` | 422 | Request fields break the rules |
| `session_full` | 409 | No spots left |
| `already_booked` | 409 | Caller already has a booking for this session |
| `booking_not_open` | 409 | Before `booking_opens_at` |
| `session_started` | 409 | Cancelling after the session started |
| `not_pending` | 409 | Confirming a booking that isn't awaiting confirmation |
| `already_on_waitlist` | 409 | Joining a waitlist twice |
| `session_not_full` | 409 | Joining the waitlist of a session with free spots |
| `offer_already_claimed` | 409 | Claiming an offer twice |
| `confirmation_expired` | 410 | Confirming after `partner_confirm_by` |
| `offer_expired` | 410 | Claiming after the offer's deadline |

## Decisions
See `docs/adr/` (ADR 0001–0004).

## Open questions
- Club and membership management endpoints (who joins a club, who is an organizer).
- How members see their waitlist offers (for example `GET /v1/me/waitlist-offers`).
- Authentication flows (Phase 5).

## Spec
`openapi.yaml`. Preview with:
`npx @redocly/cli build-docs docs/api/openapi.yaml -o docs/api/index.html`
