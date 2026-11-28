# ADR 0002: Use named action endpoints for state changes

- Status: Accepted
- Date: 2026-11-28

## Context
Bookings and waitlist offers move through a lifecycle (see the booking
lifecycle in `docs/api/README.md`). Each transition has its own rules:
who may perform it (the booking's owner, the named partner, the offered
member), time limits (session start, `partner_confirm_by`, offer expiry), and
side effects (releasing spots, offering them to the waitlist, creating a
booking). A generic update such as `PATCH /bookings/{id}` with
`{"status": "cancelled"}` would put all of these rules behind one field.

## Decision
State transitions are `POST` requests to a named action on the resource:

- `POST /bookings/{booking_id}/cancel`
- `POST /bookings/{booking_id}/confirm`
- `POST /waitlist-offers/{offer_id}/claim`

`status` is `readOnly` in every schema; clients can never set it directly.
`PATCH` is reserved for plain edits of data the client owns. Repeating `cancel`
or `confirm` returns `200` with the same resource, so they are safe to retry.
`claim` creates a booking, so it requires an `Idempotency-Key`.

## Alternatives considered
- **`PATCH` with a `status` field** — fewer endpoints, but a client could
  request any transition (for example confirming its own pending booking), and
  one handler would have to branch on the target status, each branch with
  different permissions and side effects.
- **`DELETE /bookings/{id}` to cancel** — loses the history needed for
  no-show tracking and waitlist promotion, and makes "cancelled" look the same
  as "never existed".

## Consequences
- Each action has exactly one permission check, one set of errors and its own
  documentation, which makes it easy to test.
- The API has more endpoints, and adding a new transition means adding a new
  endpoint to the spec.
- The style is less "pure" REST; the reason for it is recorded here.
