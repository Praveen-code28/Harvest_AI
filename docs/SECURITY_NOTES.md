# Security Notes — HarvestAI

Status: hackathon MVP. **Not production-hardened.** This document lists controls that are actually implemented (with verification status) and remaining risks.

## 1. Implemented controls

| Area | Implementation | Evidence / notes |
| --- | --- | --- |
| Password hashing | bcrypt (`bcrypt==5.1.0`, 12 rounds) in `backend/app/core/security.py`; `password_hash` never serialized | Auth and admin tests assert no `password_hash` exposure |
| Authentication | JWT HS256 bearer tokens (`PyJWT`), default expiry 1440 minutes via `ACCESS_TOKEN_EXPIRE_MINUTES`; `get_current_user` resolves user from DB and rejects inactive accounts | Covered by auth tests (login, invalid login, missing token) |
| Registration controls | Self-registration restricted to `farmer`, `buyer`, `wholesaler`, `retailer`, `processor`, `fpo_admin`, `storage_provider`, `transport_provider`; `admin` self-registration rejected (`400`) | `test_self_register_admin_is_rejected` |
| Backend role authorization | FastAPI `require_roles(...)` dependencies on admin, farmer/FPO, buyer-side, catalog creation, matching, surplus, orders/requests; role scoping in list queries | Auth/marketplace/matching/surplus/admin tests |
| Ownership / party checks | Listing edit/stock/archive/images/matches owner-or-admin; purchase request accept/reject farmer-only, withdraw buyer-only; orders only visible/actionable to buyer, farmer, or admin; reviews one per reviewer; disputes party-only | Covered in marketplace/admin tests |
| Input validation | Pydantic schemas constrain lengths, enums, positive prices/quantities, dates (future harvest date rejected, urgency date not in past, end date after start), discounted price ≤ original, min order ≤ available, non-empty update payloads; SQLAlchemy parameterized queries | `test_listing_validation`, `test_purchase_request_validation_and_acceptance`, etc. |
| Stock integrity | Reservation/decrement/cancel-release logic inside transactional route handlers; oversell and reserved-stock constraints | `test_cannot_oversell_reserved_stock`, `test_cancel_order_releases_stock`, `test_full_order_lifecycle_and_stock` |
| Contact privacy | `serialize_listing` returns farmer `phone` only when an authenticated viewer is present; anonymous API responses return `""` | Verified live via HTTP: anonymous listing list `farmer.phone == ""`; signed-in buyer sees `"9000000011"` for `farmer1` |
| Uploads | `POST /listings/{id}/images`: owner/admin only; JPEG/PNG/WebP MIME/extension allow-list; `MAX_UPLOAD_MB` size cap (default 5 MB) with `413`; empty file rejected; stored under `UPLOAD_DIR` served at `/uploads` | Code-verified; no automated upload test |
| CORS | `CORSMiddleware` with explicit origins from `CORS_ORIGINS` env (default local Vite origins), credentials allowed | Code-verified |
| Password reset | Random reset token stored hashed (`hash_reset_token`), single-use, 30-minute expiry; requesting reset invalidates nothing until used; reset invalidates other outstanding tokens; audit logged | `test_password_reset_flow` |
| Audit logging | Sensitive mutations write `audit_logs` rows (login, registration, password change/reset, listing create/update/stock/archive, request actions, order status/pay/cancel/dispute/review, surplus actions, match snapshots, forecast persistence) | Admin test asserts audit increment; admin UI shows recent audit |
| In-app notifications | `Notification` rows created for request/order/surplus/payment events | Rows exist in DB; no notifications API/UI yet |
| Secrets hygiene | `.env.example` contains placeholders only; `.gitignore` ignores `.env`, `.env.*` (except example), databases, uploads, caches, build output; no `.env` or secrets committed | Verified file contents |
| Health check | `/api/health` runs `SELECT 1`; does not expose internals | Live verified |
| Dependencies | Direct dependencies pinned in `backend/requirements.txt` and `frontend/package-lock.json`; unused/potentially stale packages (`python-jose`, `passlib`, `xgboost`) removed from requirements | Build/tests run against pinned env |

## 2. Known risks and gaps (not production-ready)

### Authentication / session
- **Default development secret:** if no `.env` is configured, `SECRET_KEY` falls back to `"dev-only-insecure-secret-change-in-production"`. Anyone knowing it can forge tokens. Must be overridden in any shared environment; ideally the app should refuse to start with the default outside development.
- **Tokens in `localStorage`:** exposed to XSS; no `HttpOnly` cookie option. No refresh tokens, token revocation/blacklist, or server-side logout (`logout` only clears client storage).
- **No rate limiting enforced:** `RATE_LIMIT_PER_MINUTE` and `AUTH_RATE_LIMIT_PER_MINUTE` are read into settings but **no middleware or limiter uses them**. Login/register/forgot-password are brute-forceable.
- **Shared demo password:** all 11 seeded demo accounts use `Demo@1234`; the demo-accounts endpoint is public. Demo accounts must be removed/disabled before any real deployment.
- **Password reset token exposure:** in development (`DEBUG=true` or non-production environment) `POST /api/auth/forgot-password` returns `dev_reset_token` in the JSON response because no email provider exists. This must be disabled in production; currently it is controlled by `DEBUG`/`ENVIRONMENT` only.
- **Reset/forgot-password UI absent:** API exists; not linked from the login page.
- **Weak password policy:** minimum 8 characters only; no breach check, complexity, or MFA.
- **Verification flags not enforced:** `is_verified`/profile `verification_status` are informational/for matching trust scoring; unverified users can still transact.

### Authorization / data exposure
- **Phone visibility:** any authenticated user (including any buyer-side role) can see farmer phone numbers on listings. Not restricted by relationship. Acceptable for MVP contact flow; consider masking until a request is accepted.
- **Admin is read-only:** no user deactivation/role management, dispute resolution, or audit export exists yet (reduces attack surface but is a functional gap).
- **Public `/docs` and `/openapi.json`:** FastAPI docs are exposed by default; acceptable for demo, restrict in production.
- **Error detail:** `HTTPException` messages are intentionally readable and may reveal resource existence (e.g., "Selected crop does not exist"); no stack traces are returned for handled errors, but unhandled 500s in debug mode may include details.

### Uploads
- Content type is validated by declared MIME/extension only — **file magic bytes are not inspected**, so a malicious file with an image extension could be stored. Files are served statically from `/uploads`; set a restrictive Content-Type/Content-Disposition and re-encode uploads (or serve from object storage with a separate domain) in production. No antivirus scanning. No upload test or cleanup policy.
- S3 settings exist in config but S3 is not implemented; local disk only.

### Transport / platform
- **No HTTPS/TLS**, no HSTS, no security headers (CSP, X-Content-Type-Options, Referrer-Policy, etc.). Bearer tokens travel in plaintext over HTTP in local dev.
- **CORS** uses configured origins with `allow_credentials=True` and `allow_methods=["*"]`; tighten methods/headers for production.
- **SQLite default:** not suitable for concurrent production writes; no migrations (schema via `create_all`), no documented backup/restore procedure. PostgreSQL is configurable but was not verified this session.
- **No CSRF concern currently** because auth uses Authorization header rather than cookies; revisit if cookies are introduced.
- **No centralized error monitoring/logging pipeline**; audit logs live in the same DB (no tamper-evidence).
- **No dependency vulnerability scan** (e.g., `pip-audit`, `npm audit`) was run; run in CI.

### Payments & external services
- **Mock payments only:** `POST /orders/{id}/pay` marks orders paid with a `MOCK-…` reference for any of the allowed `method` values (`mock`, `upi`, `bank`, `card`); no real payment verification occurs. Do not present as real payment capability.
- **Optional Hugging Face adapter:** if `HF_API_TOKEN`/`HF_MODEL_ID` are configured, user assistant messages (and possibly appended grounded context) are sent to an external inference endpoint. Not configured/verified in this session; review data-processing terms before enabling.
- **CORS/dev proxy:** Vite proxies `/api` and `/uploads`; production hosting must serve API and SPA with proper origin/TLS configuration.

### Seeded demo data
- Demo operational rows, synthetic price data and demo accounts coexist with real-looking records in the same tables (flagged `is_demo` where supported). Before real use, run on a clean database with `DEMO_DATA=false` or remove demo rows explicitly; do not mix demo prices with real market observations.

## 3. Production readiness checklist (not yet done)
1. Require strong `SECRET_KEY` (fail fast on default), HTTPS termination, security headers, restricted CORS.
2. Enforce rate limiting on auth/sensitive routes (edge or Redis-backed) and account lockout/backoff.
3. Move tokens to secure HttpOnly cookies or short-lived access + refresh with revocation; add real logout/revocation.
4. Disable `dev_reset_token`; integrate transactional email; add reset UI.
5. Add Alembic baseline migrations and test on PostgreSQL; define backup/restore.
6. Harden uploads (magic-byte sniffing, re-encoding, size/quota limits, signed/limited serving) or object storage.
7. Remove demo accounts/data from production database; separate synthetic data physically or via strict flags.
8. Add automated backend upload/negative tests, frontend unit tests, and CI pipeline (lint, tests, typecheck, dependency audit).
9. Restrict `/docs`/`/openapi.json`, add structured logging/monitoring, review admin write workflows when added.
