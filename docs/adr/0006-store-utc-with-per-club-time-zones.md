# 0006. Store instants in UTC with per-club IANA time zones

- Status: Accepted
- Date: 2026-12-02

## Context
Clubs run sessions in their own local time, and Headcount will host clubs in
different zones (e.g. Toronto and Vancouver). Local times are ambiguous without a
zone, UTC offsets change with daylight saving time, and reports grouped by
"day" differ depending on whose day it is.

## Decision
- Every instant (`starts_at`, `ends_at`, `booking_opens_at`, `created_at`,
  `cancelled_at`, `partner_confirm_by`) is a `timestamptz`, stored and returned
  by the API in UTC (ISO 8601 with `Z`).
- Each club stores an IANA zone name in `Club.time_zone`, validated against the
  system zone database and never stored as an offset.
- Conversion to local time happens at the edges: when interpreting local input
  and when presenting to people. Per-day reports group by the club's local day:
  `(ts AT TIME ZONE club.time_zone)::date`.
- Django runs with `USE_TZ = True` and `TIME_ZONE = "UTC"`.

## Consequences
- One unambiguous ordering and comparison of all instants; DST transitions need no
  special handling in storage.
- Clients must convert for display, using the club's `time_zone`.
- If a government changes DST rules after a future session is saved, its stored UTC
  instant no longer matches the intended local time. Accepted for a booking app;
  systems that cannot accept this store local time plus zone instead.
- Containers must ship time zone data (Phase 7): slim images may need the `tzdata`
  package.