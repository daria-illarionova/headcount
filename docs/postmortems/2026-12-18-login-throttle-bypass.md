# Postmortem: login rate limit could be bypassed with a forged header

- **Date of incident:** 2026-12-18
- **Status:** Resolved
- **Severity:** Critical (security control bypassed); no production impact
- **Author:** Daria Illarionova

## Summary

Headcount limits login attempts to 5 per minute per client address, to slow down
password guessing (ADR 0010). That limit could be bypassed completely by sending a
different `X-Forwarded-For` header with each request, because DRF's throttles
trusted that header by default. The problem was found during a deliberate attack
on the API before Headcount was deployed, and was fixed the same day.

## Impact

- **Production:** none. Headcount has not been deployed.
- **Potential:** unlimited password guesses against any account, with nothing in the
  logs distinguishing them from normal failed logins. The `bookings` and `anon` rate
  limits were affected in the same way.
- **Duration of exposure:** 2 days, 2 hours and 12 minutes, on a development machine
  only: from `d2c279c` (2026-12-16 17:50 UTC) to `6d93e74` (2026-12-18 20:02 UTC).

## Timeline (UTC)

Times taken from commits are exact. Other events are dated from the work session.

| Time | Event |
|---|---|
| 2026-12-16 17:50 | Rate limits added in `d2c279c`, including `login` at 5/min. The bypass exists from here on. |
| 2026-12-18, before 20:02 | During the Phase 5 security check, a loop of 8 logins with a different `X-Forwarded-For` value each time returns 401 eight times, and no 429. |
| 2026-12-18, before 20:02 | Cause identified: DRF's `get_ident()` uses `X-Forwarded-For` when `NUM_PROXIES` is unset. |
| 2026-12-18, before 20:02 | Regression test written and seen failing (`[401]*6` instead of `[401]*5 + [429]`). |
| 2026-12-18 20:02 | Fix committed in `6d93e74`: `NUM_PROXIES` set from the environment (default 0), and a per-username login limit added. Regression tests pass. |
| 2026-12-18 20:02 | Threat model completed and ADR 0010 amended in `24d64f2`. |

## Root cause

DRF identifies anonymous clients for throttling with `BaseThrottle.get_ident()`.
When `REST_FRAMEWORK["NUM_PROXIES"]` is not set, it returns the contents of the
`X-Forwarded-For` header if one is present, and only otherwise uses `REMOTE_ADDR`.
Any client can send that header, so every request with a new value got a new,
empty rate-limit counter.

## Contributing factors

1. **The setting was documented with an incorrect assumption about the default.**
   ADR 0010 (`d2c279c`) noted that `NUM_PROXIES` "must be configured" behind a load
   balancer, "or every client shares the balancer's IP address". In fact, with the
   setting unset, DRF trusts the client's own `X-Forwarded-For` header. The setting was
   treated as a deployment detail that would make limits too strict, not as an unsafe
   default that applied everywhere, so it was left unset locally. Nothing checked the
   written assumption against DRF's code (`BaseThrottle.get_ident`).
2. **The rate-limit test only covered well-behaved clients.** It sent every request
   from the same address, with no forwarded header, so it could not fail on this.
3. **The threat model marked brute force as mitigated by the login limit** without
   listing the inputs an attacker controls (headers) for that control.
4. **The per-account gap was known, but deferred.** ADR 0010 already stated that
   per-IP login limits do not stop guessing spread across many addresses. The risk was
   recorded, but no action item or issue tracked it, so it stayed open until this check.

## Detection

Found by a deliberate attack during the Phase 5 mastery check, before deployment.
Normal tests and manual use would not have found it, because neither sends a forged
header. It would have been found sooner by a test written from the attacker's side:
"what can a client change about this request to get around the control?"

## Resolution

All in `6d93e74`:

- `NUM_PROXIES` set explicitly, from the environment (0 locally; 1 behind one load
  balancer), so only addresses added by our own proxies are trusted.
- `LoginUsernameThrottle`: 10 attempts per hour per username, whatever the address.
- Regression tests: `test_spoofed_forwarded_for_does_not_reset_the_login_limit`,
  `test_many_addresses_cannot_keep_guessing_one_username`,
  `test_the_username_limit_does_not_block_other_users`.

Documentation in `24d64f2`: ADR 0010 amended, and threat model rows added.

## What went well

- The threat model listed brute force, so the login limit was attacked on purpose.
- The failing test was written before the fix, so the fix is proven, not assumed.
- The `request_id` in every log line made the attack's requests easy to follow.
- The fix and its tests were committed together, so the history shows them as one change.

## Where we got lucky

- Headcount was not deployed. In production, the bypass would have been invisible
  in the logs.

## Action items

| Action | Type | Owner | Due | Status |
|---|---|---|---|---|
| Set `NUM_PROXIES` explicitly, with a regression test | Prevent | Daria | 2026-12-18 | Done (`6d93e74`) |
| Per-username login limit, with tests | Prevent | Daria | 2026-12-18 | Done (`6d93e74`) |
| Set `NUM_PROXIES=1` in the deployment configuration | Prevent | Daria | Phase 8 | Open (#7) |
| Move throttle counts to a shared cache (Redis), so limits hold across processes | Prevent | Daria | Phase 8 | Done locally (Compose, <commit hash>); production in Part 8 |
| For each security control in the threat model, list the inputs an attacker controls, and test at least one of them | Detect | Daria | End of Phase 6 | Open (#7) |
| Check every other place that reads client headers (`grep -rn "HTTP_X_\|headers\[" --include=*.py .`) | Detect | Daria | End of Phase 6 | Open (#7) |
| When a decision document names a setting, add a test that checks the setting's real value | Prevent | Daria | End of Phase 6 | Open (#7) |
| When an ADR records a known risk without fixing it, open an issue for it, and link the issue from the ADR | Prevent | Daria | End of Phase 6 | Open (#7) |
