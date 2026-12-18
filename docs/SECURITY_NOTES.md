# Security Notes — HarvestAI

Status: **improved hackathon/development security, not production-certified.** Controls below are implemented and exercised by automated tests unless explicitly marked unverified.

## 1. Implemented controls

| Area | Implementation and evidence |
| --- | --- |
| Passwords | bcrypt 12 rounds; hashes never serialized. Reset tokens are random, SHA-256 hashed at rest, single-use, 30-minute expiry, and all outstanding user tokens are invalidated after reset. Reuse/expiry tests pass. |
| JWT | HS256 signature and expiry validation; `type=access` required; user resolved from DB on every request; inactive users receive 401. Tampered/expired/inactive-token tests pass. |
| Roles and ownership | Backend `require_roles`, party/owner checks and role-scoped queries on marketplace, storage, transport, notifications and admin. Provider/facility/vehicle/booking IDOR and wrong-role tests pass. |
| Admin safety | All admin endpoints require admin. User activation/verification/role, facility/provider and settings writes are audited. Self-demotion/deactivation and removing the last active admin are blocked. Deactivation invalidates existing tokens because user status is checked per request. |
| Rate limiting | Thread-safe in-process sliding window. `POST /auth/login`, `/register`, `/forgot-password`, `/reset-password` use `AUTH_RATE_LIMIT_PER_MINUTE`; other API calls use per-IP/method/path `RATE_LIMIT_PER_MINUTE`. Returns 429 JSON + `Retry-After`. Health and OPTIONS excluded. Tests cover auth/general limits and per-route usability. |
| Production secrets | `ENVIRONMENT=production` rejects empty, development-default, placeholder or <32-character `SECRET_KEY` at settings validation. Development defaults remain isolated. Tests cover valid/invalid production settings. |
| Reset-token response | `dev_reset_token` is returned only when `DEBUG=true` **and** environment is not production. Tests cover DEBUG disabled, production, expired and reused tokens. Generic forgot-password response remains for unknown accounts. |
| Uploads | Owner/admin only; declared MIME allow-list and actual JPEG/PNG/WebP magic-byte signature must match; size cap with 413; empty files rejected; random server-generated safe names under configured upload directory. Tests cover fake content, MIME mismatch, anonymous/wrong owner, traversal-like filename and size. |
| HTTP headers | `X-Content-Type-Options=nosniff`, `X-Frame-Options=DENY`, `Referrer-Policy`, `Permissions-Policy`, COOP, and restrictive CSP on `/api`. HSTS is added in production or when `X-Forwarded-Proto=https`. Tests verify headers and conditional HSTS. |
| Storage integrity | Positive quantities/date/compatibility checks; confirmation uses conditional booking transition + atomic capacity decrement in one transaction. Concurrent overbooking test: one success, one 409, no negative capacity/double hold. Cancellation/completion releases held capacity. |
| Transport integrity | Provider ownership, vehicle availability and capacity validation, order-party checks, active-order duplicate prevention, conditional lifecycle transitions and append-only actor/timestamp event history. |
| Notification privacy | Every query is user-scoped; cross-user read attempts return 404. Pagination, unread count and single/all read are tested. |
| CORS | Explicit configured origins; no wildcard default. Rate-limit peer key uses direct connection host, not spoofable `X-Forwarded-For`. |
| Secrets in Git | `.env`, databases, uploads, virtualenvs, caches and build/test artifacts are ignored. No real secret is committed. Local dev DB was migrated, never committed. |
| Dependencies | Pinned backend requirements and frontend lockfile. `pip_audit -r backend/requirements.txt` in an isolated environment and `npm audit` both reported no known vulnerabilities on 2026-12-19. |

## 2. Remaining risks and limitations

### Authentication/session
- JWT remains in `localStorage` (`harvestai_token`): XSS exposure, no HttpOnly cookie, refresh token, revocation list or server-side logout. Deactivation blocks a token, but ordinary logout only clears browser storage.
- Rate limiting is per-process/in-memory. Multiple uvicorn workers/replicas need Redis or edge limiting and account lockout/backoff. Direct-IP keys require a trusted-proxy policy before deploying behind proxies with many clients.
- Password policy is only minimum 8 characters; no MFA/breach check. Shared demo password and public demo-account endpoint must be disabled for real use.
- Reset has no email provider or dedicated UI. `dev_reset_token` must remain disabled outside explicit local debug use.
- Verification flags are informational/matching inputs, not a prerequisite to transact.

### Data exposure / API
- Any authenticated user can see farmer phone on listings, not only accepted counterparties. Consider relationship-based masking.
- `/docs` and `/openapi.json` are public by default; restrict them in production. Handled errors are readable and may reveal resource existence; handled responses do not include stack traces.
- Notification links navigate to real pages but do not encode sensitive resource IDs in the API; legacy DB notifications with older paths may still exist in a long-lived local database.

### Uploads / infrastructure
- Magic-byte checks do not decode/re-encode images or scan malware. Production should re-encode, apply per-user quotas, serve restrictive content types from isolated storage, and consider AV scanning. S3 is not implemented.
- No TLS is configured in native development. HSTS only helps behind correctly configured HTTPS; use a trusted reverse proxy and do not honor forwarded headers from untrusted clients.
- CORS allows credentials with configured origins and all methods/headers; tighten production methods/origins.
- SQLite is the verified DB. PostgreSQL configuration exists but was not runtime-tested. Docker Compose configuration validates, but containers were not started because the Docker daemon was unavailable.
- No centralized log tamper-evidence, error monitoring, backup/restore drill, CI pipeline or production deployment evidence.

### Business logic / data
- Payments are mock-only. Prices are synthetic; forecasts are demonstration estimates. No live market feed or real-world impact metric exists.
- Storage capacity is aggregate, not a date-slot inventory ledger. Vehicle availability is manual and no real-time GPS exists.
- Demo and non-demo rows share tables with `is_demo` flags. Use `DEMO_DATA=false` and a clean database for real deployment; never mix synthetic price rows with verified observations.

## 3. Production readiness next steps

1. Verify Compose/PostgreSQL migrations and concurrent bookings against a real instance; configure backups and HTTPS termination; restrict docs and CORS.
2. Add secure session refresh/revocation (or secure HttpOnly cookies + CSRF), shared rate limiting, reset email/UI, stronger password policy and demo-account removal.
3. Re-encode/scan uploads, add object storage/quotas, add structured monitoring and CI (tests, typecheck, dependency audits).
4. Review admin actions, audit retention and role-change side effects with a dedicated security review before handling real user data.
