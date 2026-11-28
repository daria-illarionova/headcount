# ADR 0001: Return 404, not 403, for another member's booking

- Status: Accepted
- Date: 2026-11-28

## Context
Endpoints that act on a single booking (cancel, confirm, and any future read)
receive a booking ID in the URL. A member can send the ID of a booking that
belongs to someone else. Answering 403 Forbidden would confirm that the booking
exists, which reveals information about other members' activity. Booking IDs are
sequential integers, so they are easy to guess.

## Decision
Any request for a single booking the caller is not allowed to access returns
404 Not Found, exactly as if the booking did not exist. The response body and
`code` (`not_found`) are identical in both cases.

This applies to every endpoint that addresses one booking by ID, and the same
rule applies to waitlist entries and waitlist offers.

## Alternatives considered
- **403 Forbidden** — more precise for debugging, but confirms existence and
  allows probing which booking IDs are in use.
- **Unguessable IDs (UUIDs) with 403** — reduces probing, but still reveals
  existence when an ID is leaked; can be added later without changing this rule.

## Consequences
- Members cannot discover other members' bookings by trying IDs.
- Debugging is slightly harder: support staff must check the logs (via
  `request_id`) to tell "missing" from "not yours".
- Every single-resource endpoint must apply the same rule. A single endpoint
  returning 403 would reveal what the others hide, so tests must cover it.
