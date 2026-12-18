# HarvestAI Project Status

## Overall Status: Hackathon MVP vertical slice complete and verified; 55-route long-term platform partial

Full detail, 55-route matrix, verification evidence, gaps and next steps: **`docs/PROJECT_STATUS.md`**.

| Phase | Description | Status |
| --- | --- | --- |
| 0 | Baseline audit and OpenCode setup | Completed |
| 1 | External repository & license research | Blocked — no external repos verified this session (see `docs/REPOSITORY_AUDIT.md`) |
| 2 | Foundation, API contract, seed data | Completed (MVP scope; no Alembic migrations yet) |
| 3 | Authentication & role guards | Completed (MVP scope) |
| 4 | Farmer/buyer marketplace workflow | Completed (MVP scope) |
| 5 | HarvestAI Rescue Engine (matching + surplus) | Completed (MVP scope) |
| 6 | Price intelligence & data integration | Partial — synthetic data + Ridge baseline + grounded assistant; no live ingestion, demand forecast API only |
| 7 | Storage, transport, notifications | Not started — models/seed/registration only; no booking routes or dashboards; notifications DB-only |
| 8 | Analytics, administration, route expansion | Partial — read-only admin overview `/admin` built; 26 Built / 12 Partial / 17 Not built of 55 routes |
| 9 | Testing, security, release readiness | Partial — tests/E2E/docs pass; no deployment, rate limiting, HTTPS, CI or migrations |

## Working now

- Farmer publishes a produce lot, views explainable buyer matches (weighted, deterministic, exclusions), updates stock/archives.
- Buyer searches/filters marketplace, opens listing detail, sends purchase request; farmer accepts/rejects; buyer converts to order; validated lifecycle with stock reservation, mock payment before completion, completion stock decrement, cancellation release, review/dispute.
- Surplus board: post/claim/cancel alerts + DB-backed analytics with disclosure note.
- `/intelligence`: synthetic price history chart, Ridge forecast with time-split metrics, market comparison, selling band, deterministic EN/TA/HI assistant.
- `/admin`: admin-only DB counts (demo separated), recent listings/orders, audit trail.
- 35 backend pytest tests, 2 Playwright E2E tests, TypeScript check and production build pass.

## Key limitations / risks

- Demo/synthetic data only (all price records `synthetic_demo`); mock payments; shared demo password `Demo@1234`.
- No rate limiting enforcement, default dev `SECRET_KEY` if `.env` absent, JWT in `localStorage`, no refresh/revocation, dev reset token returned by API, uploads not magic-byte sniffed.
- SQLite default; PostgreSQL not verified; `create_all` instead of Alembic migrations.
- Storage/transport booking, notifications UI, admin write management, reports/exports, live data ingestion, and many public site pages not built.
- No Git repository initialized; `docker-compose.yml` empty placeholder.

## Recent Updates

- **2026-12-18:** Added admin overview API + `/admin` UI + tests; fixed anonymous phone exposure on listings and two frontend race bugs; refreshed dependencies; added `.env.example`, `.gitignore`, and complete documentation set (`README.md`, `docs/*`, rewritten root docs, `SETUP.md`).
