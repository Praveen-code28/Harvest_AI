# Initial Audit — HarvestAI

Date: 2026-12-18 (session start state, recorded before documentation and the admin-overview slice were finalized).

## 1. Environment

- Workspace: `D:\Projects\Official_projects\Harvest_Ai` on Windows (PowerShell).
- Python virtual environment: `.venv` (Python 3.15.x).
- Git: `git` executable is available, but **the workspace was not a Git repository** (no `.git` directory, no remote, no branches, no commits). Consistent with project rules, `git init` / commits / pushes were not performed without approval.
- Docker executable is available, but no Dockerfiles or tested compose setup existed; `docker-compose.yml` was a 0-byte file.
- OpenCode project configuration (`.opencode/`, `AGENTS.md`) already existed.

## 2. Files found at session start

Root:
- `AGENTS.md` — project rules (product goal, source/truth rules, architecture boundaries, collaboration rules, quality gates).
- `docs/HARVESTAI_OPENCODE_MASTER_PROMPT.md` — the complete 55-route product specification and §19 reporting format (source of truth).
- `README.md` — **0 bytes** (empty placeholder).
- `docker-compose.yml` — **0 bytes** (empty placeholder).
- `SETUP.md` — contained OpenCode starter-pack installation instructions, not HarvestAI application setup.
- `PROJECT_STATUS.md` — stale Phase 1 text claiming phases 2+ were "Not Started" and referencing completed repository-audit action items; not aligned with the code that existed.
- `REPOSITORY_AUDIT.md` — described eight open-source projects with URLs/licenses and claimed "Reused"/"Adapted" integrations, plus stack claims (shadcn/ui, Lucide, Recharts, PostgreSQL, XGBoost) that did not match the actual codebase. Most entries gave no exact repository URL and none were verified in this session.
- No `.env.example`, no `.gitignore`, no `.env` found at inspection time.

Missing `docs/` files required by the master prompt (§17): `INITIAL_AUDIT.md`, `PROJECT_STATUS.md`, `REPOSITORY_AUDIT.md`, `ARCHITECTURE.md`, `API_CONTRACT.md`, `DECISIONS.md`, `DATA_SOURCES.md`, `SECURITY_NOTES.md`, `DEMO_SCRIPT.md`.

## 3. Application state found

An existing working vertical slice was already present (preserved and extended rather than rewritten):

Backend (`backend/app`):
- FastAPI app (`main.py`) mounting routers under `/api`: `auth`, `catalog`, `listings`, `marketplace`, `surplus`, `ai`; CORS middleware; `/uploads` static mount; `/api/health`; startup lifespan calling `Base.metadata.create_all` and `seed_database`.
- SQLAlchemy models for users/roles/profiles/organizations/FPO, catalog, marketplace (listings, purchase requests, orders, order items, payments, transactions, reviews, disputes), intelligence (price records, forecasts, buyer recommendations, surplus alerts), logistics (storage facilities, inventory, bookings, transport providers, vehicles, transport bookings), and system (audit logs, notifications, password reset tokens, support tickets, settings).
- Pydantic schemas in `schemas/__init__.py` including some unused admin/storage/transport schemas.
- Services: `matching.py` (explainable weighted buyer matching), `price_ml.py` (synthetic price history + Ridge baseline forecast/comparison/demand/selling recommendation), `assistant.py` (deterministic multilingual grounded assistant with optional HF adapter).
- Seed script (`db/seed.py`) creating demo accounts, crops, markets, listings, surplus alerts, storage/transport demo rows, orders, payments, reviews, disputes, tickets, notifications, settings, and synthetic price records.
- Tests (`tests/`): auth, marketplace, matching, surplus/AI suites (admin overview tests were added during this session).

Frontend (`frontend/src`):
- React 19 + Vite + TypeScript + Tailwind CSS v4 (theme tokens and component classes in `index.css`).
- Pages: Home, Login, Register, Marketplace, ListingDetail, FarmerDashboard, BuyerDashboard, NewListing, Matches, Surplus, Intelligence, NotFound; components Layout, Protected, ListingCard, ui; `AuthContext`, typed `api.ts`.
- No admin dashboard page or route.
- Playwright E2E (`frontend/e2e/rescue-flow.spec.ts`) with `@playwright/test` and Chromium installed.

## 4. Issues identified and resolved during the session

| Issue | Resolution |
| --- | --- |
| Anonymous visitors could receive farmer phone numbers from listing serialization | `serialize_listing` now returns `phone` only when `viewer_id is not None`; all listing routes pass viewer; verified live (anonymous `phone == ""`, signed-in buyer sees `"9000000011"` for farmer1) |
| Logout race could bounce back to a protected page | `Layout.tsx` navigates home before clearing auth; `Protected.tsx` tracks prior auth state |
| React StrictMode duplicate fetch could overwrite purchase-request quantity input | Monotonic `requestSeq` guard in `ListingDetailPage.tsx`; E2E asserts `#pr-qty` stays `100` |
| No admin surface despite master prompt admin dashboard requirement | Added `GET /api/admin/overview` (admin-only) + `/admin` UI + tests + E2E assertions |
| `requirements.txt` drifted from tested direct dependencies and listed unused packages | Rewritten to pinned tested versions; removed unused `python-jose`, `passlib`, `xgboost` |
| Missing env/git hygiene files | Added `.env.example` and `.gitignore` |
| Misleading documentation about Agmarknet/eNAM import | Docstring and `/api/ai/price-sources` notice now state no live ingestion is implemented |
| Missing project documentation | All files listed in master prompt §17 written/updated |

## 5. Tooling and research constraints

- No subagents, skills, web searches, Context7 documentation lookups, or MCP tools were used in this session.
- External repository identities/licenses were **not** verified (no network research was performed). See `docs/REPOSITORY_AUDIT.md`.
- No Git operations were performed (no repository present; none created).
