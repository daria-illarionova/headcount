# Phase 5 design note: Where should authentication happen in a system of many services?

## The two options
In the first design, every service checks credentials itself: each one verifies tokens, and in
the worst case each one checks passwords. In the second, a single gateway at the edge of the
system authenticates every request and passes the caller's identity on to the services behind
it, for example in an `X-User-Id` header.

## What each costs
If every service authenticates on its own, the same security-critical code is copied many times,
every copy must be kept correct and up to date, and every service needs access to keys or the
password database, so one weak service weakens them all. If only the gateway authenticates, the
services become simple, but they must trust whatever the gateway sends. Anyone who can reach a
service directly, or any compromised service inside the network, can then send `X-User-Id: 1`
and become any user. This is the same mistake as trusting `X-Forwarded-For` in the Phase 5
mastery check: a header that anyone can set proves nothing.

## The usual answer combines the two
- Passwords are checked in exactly one place: an identity service or an OpenID Connect provider.
  No other service ever sees a password. That service issues signed tokens.
- The gateway verifies each token at the edge (signature, expiry, issuer and audience), rejects
  bad requests early, and applies rate limits.
- Each service verifies the token again itself instead of trusting a plain identity header.
  With public-key signatures and a published JWKS this is cheap, and services can verify tokens
  without being able to issue them.
- Authorization stays inside each service, because only the bookings service knows who owns
  booking 12, and only the clubs service knows who organizes a club.
- Calls between services carry the service's own identity (the client credentials grant, or
  signed requests) rather than passing users' tokens along indefinitely.

## What Headcount would do
If Headcount were split into an accounts service and a bookings service:
- The accounts service would own passwords, Argon2 hashing and token issuing, and would switch
  from HS256 to RS256 so that other services hold only the public key.
- The bookings service would verify every access token itself and keep its membership checks
  and queryset scoping.
- A gateway would verify tokens and enforce the login and booking rate limits, using a shared
  cache.
- Account deletion would publish a signed "user deleted" event, so other services stop
  accepting that user immediately instead of waiting up to 15 minutes for their access tokens
  to expire.