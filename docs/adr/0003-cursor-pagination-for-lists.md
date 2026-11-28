# ADR 0003: Use cursor pagination for all list endpoints

- Status: Accepted
- Date: 2026-11-28

## Context
Session and booking lists grow over time, and at booking release time they
change constantly as members book, cancel and organizers edit sessions.
Clients display them as scrolling lists. Returning whole lists is not an
option: responses would grow without limit.

## Decision
Every list endpoint uses cursor pagination:

- `limit`: default 20, maximum 100.
- Response envelope: `{ "data": [...], "has_more": bool, "next_cursor": string | null }`.
- The cursor is opaque to clients (encoded by the server) and records the last
  item's sort value plus its `id`.
- Ordering is always tie-broken by `id`, so equal sort values never cause
  skipped or repeated items.
- The server fetches `limit + 1` rows to set `has_more` without a count query.
- A cursor is only valid with the filters and sort it was issued for; changing
  either starts again without a cursor.

## Alternatives considered
- **Offset pagination (`limit` + `offset`)** — supports page numbers and
  totals, but items are skipped or shown twice when the list changes between
  requests (exactly what happens at release time), and deep pages get slower
  because the database still reads every skipped row.
- **Page numbers with a `Link` header (GitHub style)** — same problems as
  offset, since it is offset underneath.

## Consequences
- Results stay correct and fast however far a client scrolls, even while the
  list changes.
- The cursor format can change later without breaking clients.
- Clients cannot jump to page N or show "page 3 of 12"; a separate count
  endpoint would be needed if that is ever required.
- Every sortable field needs a database index that includes `id` (Phase 4).
