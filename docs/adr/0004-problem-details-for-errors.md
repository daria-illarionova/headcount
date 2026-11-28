# ADR 0004: Use Problem Details (RFC 9457) for all errors

- Status: Accepted
- Date: 2026-11-28

## Context
Headcount has many distinct failure cases (see the error catalog in
`docs/api/README.md`), and several share a status code: `session_full`,
`already_booked` and `booking_not_open` are all `409`. Clients need to react to
each one differently and show a useful message. Inconsistent error formats
would force client code to handle every endpoint separately. Errors must also
never leak internal details such as stack traces or SQL.

## Decision
Every 4xx and 5xx response uses Problem Details with content type
`application/problem+json`:

- `type`: `https://headcount.example/problems/<code-with-hyphens>`
- `title`, `status`, `detail`, `instance` as defined by RFC 9457
- `code`: a stable `snake_case` identifier. **Clients branch on `code`, never
  on the wording of `title` or `detail`.**
- `request_id`: matches the server logs
- `errors`: for `422`, a list of `{field, code, message}` covering every
  invalid field at once
- Extra machine-readable fields where a client can act on them (for example
  `booking_opens_at`)

`500` responses contain only a generic message and the `request_id`; details
go to the logs. Each endpoint's spec lists the codes it can return.

## Alternatives considered
- **An ad-hoc format such as `{"error": "..."}`** — simple, but no standard,
  no stable codes, and it tends to drift between endpoints.
- **GitHub's style (`message`, `documentation_url`)** — consistent, but not a
  standard, and has no stable code to branch on.
- **Status code only** — cannot distinguish errors that share a status.

## Consequences
- One error handler works for every endpoint, and standard libraries
  understand the format.
- Error wording can be improved freely, because clients depend only on `code`.
- The error catalog must be kept in sync with the spec and the code.
- Responses are slightly more verbose.
