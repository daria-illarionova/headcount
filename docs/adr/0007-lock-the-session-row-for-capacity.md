# 0007. Enforce capacity by locking the session row

- Status: Accepted
- Date: 2026-12-05

## Context
A booking checks the spots left in a session, then inserts a booking. Under
PostgreSQL's default isolation (read committed), two concurrent requests can both
see the last spot as free and both insert, overbooking the session (write skew).
Database constraints cannot express "sum of spots held <= capacity" because it spans
many rows. `bookings/tests/test_concurrency.py` reproduces the race when the lock
is removed.

## Decision
`create_booking` runs in `transaction.atomic` and locks the session row with
`select_for_update()` before reading spots taken and inserting. Concurrent bookings
for the same session therefore run one at a time; bookings for different sessions
are unaffected.

## Alternatives considered
- **Atomic conditional update on a `spots_taken` counter**
  (`UPDATE … WHERE spots_taken + n <= capacity`): one fast statement and a CHECK
  constraint, but every booking change (create, confirm, cancel, expire, admin
  edits) must keep the counter in sync, and a missed path corrupts it silently.
- **SERIALIZABLE isolation with retry on 40001**: no explicit locks, but every
  caller needs retry logic and aborts increase under contention.

## Consequences
- Simple and provably correct; covered by a concurrency test.
- Bookings for one popular session serialize. At Headcount's scale (tens of members
  per session) the wait is milliseconds. If a single session ever sees thousands of
  simultaneous requests, revisit with the counter approach.
- Any other code path that changes spots held (confirm, cancel, waitlist claims)
  must lock the session row the same way.