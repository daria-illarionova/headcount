# 0009. Per-club roles and tenant isolation

- Status: Accepted
- Date: 2026-12-13

## Context
Headcount hosts many clubs in one database. Any logged-in user could create
sessions in any club and read any club's schedule (threat model rows 6 and 11).
Roles differ per club: the same person can organize one club and be a member of
another.

## Decision
- A `Membership(club, user, role)` row grants a role (owner, organizer, member)
  in one club; one membership per user per club. Owners and organizers are
  "managers".
- Club data is visible only to that club's members. Non-members receive 404 for
  the club, its sessions and booking attempts, so they cannot learn what exists.
  Members who lack a role-based right receive 403.
- Managers may create sessions; any member may read sessions and book them.
  A partner must also be a member of the session's club (422 otherwise).
- Checks live in three layers: DRF permission classes for role rules per URL,
  queryset scoping for object lookups, and services for rules on request data.
- Deleting an account cancels the user's future bookings, removes memberships,
  blacklists refresh tokens, anonymizes the user row and deactivates it; past
  bookings stay as history pointing at the anonymized row.

## Consequences
- Every new endpoint must scope its queryset by membership and have a
  cross-club negative test.
- Clubs and memberships are created in the admin until a club-management API
  exists.
- An inactive user's access tokens are refused immediately, so account deletion
  takes effect at once despite stateless JWTs.