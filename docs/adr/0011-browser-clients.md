# 0011: Browser clients use same-origin session cookies

## Status
Accepted

## Context
A web page needs to call the API. Credentials kept in localStorage can be stolen by any
cross-site scripting bug and reused from another machine until they expire. Cookies cannot
be read by JavaScript when HttpOnly, but they are sent automatically, so they need CSRF protection.

## Decision
- The browser client is served from the same origin as the API and authenticates with
  Django's session cookie (HttpOnly, Secure outside debug, SameSite=Lax).
- Every unsafe request from the browser sends the csrftoken cookie's value in X-CSRFToken;
  SessionAuthentication rejects writes without it (403).
- JWTs are for scripts, mobile apps and other servers. The browser never stores a JWT,
  and no token is ever written to localStorage or sessionStorage.
- CORS_ALLOW_CREDENTIALS stays False: no cross-origin page may make cookie-authenticated calls.
- GET endpoints never change data, because safe methods are not CSRF-checked.

## Consequences
- No token-refresh code is needed in the browser; the session lasts SESSION_COOKIE_AGE.
- If the page ever moves to a different origin, this ADR must be replaced: either access token
  in memory plus refresh token in an HttpOnly, path-scoped cookie, or a backend-for-frontend.
- Tests in scheduling/tests/test_api.py pin the CSRF behaviour for both authentication paths.