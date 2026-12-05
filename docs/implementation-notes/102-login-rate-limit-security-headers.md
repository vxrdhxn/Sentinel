# #102 Login rate limiting and security headers

## Acceptance criteria

- [x] Repeated failed logins are throttled with `429` and `Retry-After` (per account and per
  client IP; checked through the containerized frontend too, see Verification)
- [x] Security headers are present on API responses, including errors and 429s
- [x] Limits can be configured (`LOGIN_*` settings), and tests can disable them
  (`LOGIN_RATE_LIMIT_ENABLED=false`); the test suite resets the limiter before each test
- [x] Tests pass

## Login throttling (`backend/app/auth/rate_limit.py`)

- Sliding window of failure timestamps per key: `ip:<address>` and `account:<email>` (email
  as normalized by `LoginRequest`: trimmed, lowercased). Defaults: 5 per account, 20 per IP,
  15 minutes.
- **Checked before the password.** A throttled attempt is refused even with the right
  password, and refused attempts cost no Argon2 hashing.
- `Retry-After` is the number of seconds until enough failures leave the window; the detail
  says "Try again in N minutes".
- Success clears the account's failures, not the IP's: one known password cannot reset an
  attacker's IP budget.
- Unknown accounts count like known ones, so throttling does not reveal which emails exist.
- Memory is bounded: checks never create entries; at 10,000 keys, expired keys are dropped,
  then the oldest.
- Limits are read from settings at each call, so they can be changed or disabled at runtime
  and in tests.
- **Trade-off:** the per-account limit lets someone who knows an email delay that user's
  sign-in for the window. The window is short and the IP limit stops one source from doing
  it at scale.
- **Single process:** counts live in memory, matching the single uvicorn worker (#75). Several
  workers or replicas would each count separately.

## Client address behind the frontend proxy

The #100 nginx container forwards `/api`, so the backend saw every UI user as nginx's address
and the per-IP limit would have been shared by everyone. Uvicorn takes the client address from
`X-Forwarded-For` only for proxies in `FORWARDED_ALLOW_IPS`. Compose now sets it to Docker's
private ranges (`172.16.0.0/12,192.168.0.0/16`, override with `SENTINEL_TRUSTED_PROXIES`).
Anyone who can reach the API port from those ranges can set the header; the README says to
publish only the frontend in production, or narrow the setting. The app itself never reads
`X-Forwarded-For` (tested).

## Security headers (`backend/app/security_headers.py`)

A pure ASGI middleware (no response buffering, background tasks unaffected):

| Header | Value | When |
|---|---|---|
| `X-Content-Type-Options` | `nosniff` | always |
| `X-Frame-Options` | `DENY` | always |
| `Content-Security-Policy` | `frame-ancestors 'none'` | always (only this directive, so `/docs` still loads) |
| `Referrer-Policy` | `no-referrer` | always |
| `Cache-Control` | `no-store` | `/api/` responses and requests with `Authorization`, unless the endpoint set its own |
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains` | HTTPS only; `HSTS_MAX_AGE_SECONDS=0` turns it off |

`no-store` applies to all `/api/` responses rather than only authenticated ones: the login
response carries a token without an `Authorization` request header.

## CORS

There was no CORS configuration, so browsers could only call the API same-origin. That stays
the default. `CORS_ALLOWED_ORIGINS` (comma-separated) enables `CORSMiddleware` for exactly those
origins, with no credentials mode (bearer tokens, not cookies), methods `GET`/`POST`/`PATCH`, and
headers `Authorization`/`Content-Type`. `*`, wildcards and values with paths fail settings
validation at startup.

## Frontend

`429` maps to a new `rate_limited` error kind that shows the backend's message, so the login
page says "Too many failed sign-in attempts. Try again in 15 minutes." instead of a generic
error. The login operation documents the 429 response in OpenAPI; `schema.d.ts` is
regenerated.

## Verification

- `uv run python -m pytest` (Postgres up): all pass. New: `tests/backend/test_login_rate_limit.py`
  (limiter with a fake clock, endpoint behaviour, email variants, unknown accounts, reset on
  success, `X-Forwarded-For` ignored by the app, disabling) and
  `tests/backend/test_security_headers.py` (headers on 401/404/422/429/200, `no-store`, HSTS over
  HTTPS only, endpoint `Cache-Control` kept, CORS off by default, configured origins only,
  invalid origin settings refused).
- Frontend: lint, format check, typecheck, tests; `check:api` up to date.
- Compose stack (separate project, fresh volume), through the frontend's nginx: five wrong
  passwords returned 401, the sixth 429 with `Retry-After: 900` and all security headers. The
  backend logged the client as the Docker gateway address (172.21.0.1), not nginx's
  (172.21.0.4): the forwarded address is used.
