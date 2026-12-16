# 0010. Rate limits on login and booking endpoints

- Status: Accepted
- Date: 2026-12-14

## Context
Login accepted unlimited password guesses, and booking endpoints accepted
unlimited requests, so a script could guess passwords or grab every spot the
moment booking opened (OWASP API2, API4, API6).

## Decision
- DRF throttles on every request: anonymous 60/min per IP, authenticated
  600/min per user.
- Scoped limits: `login` 5/min per IP on `POST /v1/auth/token`; `bookings`
  30/min per user, shared by booking create, cancel and confirm.
- Throttled requests receive 429 Problem Details with `Retry-After`.

## Consequences
- Counters live in Django's cache. The local-memory cache counts per process,
  so deployment must use a shared cache (Redis) for the limits to hold.
- Behind a load balancer, `NUM_PROXIES` must be configured, or every client
  shares the balancer's IP address.
- Per-IP login limits do not stop guessing spread across many IPs; per-account
  limits are a possible later addition, weighed against lockout abuse.