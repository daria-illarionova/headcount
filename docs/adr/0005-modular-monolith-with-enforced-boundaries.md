# 0005. Modular monolith with enforced module boundaries

- Status: Accepted
- Date: 2026-11-30

## Context
Headcount has four feature areas (accounts, clubs, scheduling, bookings) and one developer.
Microservices would add network failures, distributed transactions and multiple deployments with no benefit at this size. 
Without boundaries, a single Django project drifts into a
tangle: scheduling code had already started querying booking tables directly.

## Decision
- One deployable Django project; each app is a module.
- Dependency direction: accounts, clubs <- scheduling <- bookings. `common` imports no feature app.
- Each module exposes `services` (writes) and `selectors` (reads). Other modules use those,
  never another module's models directly (foreign keys excepted).
- External side effects go through ports (`typing.Protocol`) with adapters chosen in views.
  The Django ORM is used directly, not wrapped.
- Rules are enforced by import-linter in pre-commit.

## Consequences
- Boundary violations fail the commit instead of surfacing months later.
- A module with a different scaling or ownership need can later be extracted along an
  existing seam.
- Services take adapters as required arguments, so tests pass fakes and call sites are explicit.
- Notifications sent with on_commit can be lost if the process dies after commit; the
  transactional outbox (Phase 8) closes that gap.