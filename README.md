# HarvestAI

**From farm surplus to profitable sales.** HarvestAI is a post-harvest surplus-rescue platform that connects farmers with buyers before perishable produce loses value. It is built as a hackathon MVP around one proven, end-to-end rescue workflow rather than a broad set of placeholder pages.

> **Demo data disclosure:** the repository ships with seeded demo accounts, listings, orders, alerts and **synthetic** price history. No live mandi/Agmarknet/eNAM data feed, payment gateway, email/SMS provider or LLM provider is configured. Every seeded/synthetic record is labelled as demo in the API and UI.

---

## What works today (hackathon MVP)

1. **Accounts & roles** – register/login with backend-enforced roles (`farmer`, `buyer`, `wholesaler`, `retailer`, `processor`, `fpo_admin`, `storage_provider`, `transport_provider`, `admin`; `admin` cannot be self-registered). JWT bearer auth, bcrypt password hashing, ownership checks, password change and API-only password reset flow.
2. **Farmer listings** – create and publish a produce lot (crop, title, quantity/unit, quality grade, harvest date, price, minimum order, surplus flag, village/district/state); view own listings; update stock; archive; add image links or upload JPEG/PNG/WebP images.
3. **Buyer discovery** – public marketplace with keyword search, crop, max price, district, sort and pagination; listing detail page with farmer contact visible only to signed-in users.
4. **Purchase requests** – buyers (buyer/wholesaler/retailer/processor) send a purchase request; farmers accept/reject; buyers can withdraw pending requests; accepted requests can be converted into an order.
5. **Order lifecycle** – validated state machine with stock reservation and oversell prevention:
   `pending → accepted → confirmed → dispatched → delivered → completed` (cancel allowed from `pending`/`accepted`/`confirmed` with stock release; disputes after acceptance; mock payment required before completion; one review per party after delivery/completion; stock decremented on completion).
6. **Explainable buyer matching** – deterministic weighted scoring (`crop_match 20`, `quantity_fit 15`, `proximity 15`, `price_fit 15`, `quality_fit 10`, `delivery_fit 5`, `urgency_fit 10`, `buyer_trust 10`), hard eligibility filters with explicit exclusion reasons, neutral handling for missing data, deterministic tie-breaking, and optional persisted ranking snapshots.
7. **Surplus rescue board** – public board of time-critical surplus alerts with urgency dates and discounted prices; sellers post alerts from the UI; buyers claim; owners cancel; database-backed analytics summary (active/claimed quantities, value at risk, crop/district breakdown, spoilage-risk listings) with a disclosure note.
8. **Price intelligence & assistant** – synthetic historical price dataset (5,040 rows, 12 crops, 4 markets, 105 days × 56 series), price history chart, seasonal Ridge baseline forecast with a time-ordered train/test split and MAE/RMSE/MAPE metrics, multi-market price comparison, selling-price band recommendations, and a deterministic database-grounded assistant (English/Tamil/Hindi). **All prices are synthetic demo data, forecasts are estimates, not quotes.**
9. **Role dashboards backed by PostgreSQL/SQLite** – farmer dashboard (listings, requests, orders), buyer dashboard (purchase requests, orders), and an admin activity overview (DB counts, demo counts separated, recent listings/orders/audit trail).
10. **Automated tests** – 35 backend pytest tests and a 2-test Playwright browser suite covering the complete farmer→buyer→order→review→admin journey.

---

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | React 19, Vite 8, TypeScript, Tailwind CSS v4, React Router 7 (no component library; custom components) |
| Backend | Python 3.15, FastAPI, Pydantic v2, SQLAlchemy 2, PyJWT, bcrypt |
| Database | SQLite by default (`backend/harvestai.db`); PostgreSQL supported via `DATABASE_URL` (driver included; not exercised in this session) |
| ML / data | pandas, NumPy, scikit-learn (`Ridge`), joblib |
| Tests | pytest + httpx, Playwright (`@playwright/test`, Chromium) |
| Migrations | Alembic is pinned but no migration scripts exist yet; tables are created with `SQLAlchemy Base.metadata.create_all` at startup |

---

## Repository layout

```text
backend/
  app/
    main.py                 FastAPI app, routers, CORS, /uploads static, /api/health
    api/routes/             admin, ai, auth, catalog, listings, marketplace, surplus
    core/                   config, deps (auth/roles), security (JWT/bcrypt), roles, services
    db/                     session, base, seed.py (reference + demo data)
    models/                 user, catalog, marketplace, intelligence, logistics, system
    schemas/__init__.py     Pydantic request schemas
    services/               matching.py, price_ml.py, assistant.py
  tests/                    pytest suite (35 tests)
  requirements.txt
frontend/
  src/
    pages/                  Home, Login, Register, Marketplace, ListingDetail, FarmerDashboard,
                            BuyerDashboard, NewListing, Matches, Surplus, Intelligence,
                            AdminDashboard, NotFound
    components/             Layout, Protected, ListingCard, ui
    context/AuthContext.tsx lib/api.ts, lib/format.ts, types.ts
  e2e/rescue-flow.spec.ts   Playwright journey + role-guard/admin test
docs/                       Architecture, API contract, decisions, data sources, security,
                            demo script, project status, audits
```

---

## Setup & run

### Prerequisites
- Python 3.15.x virtual environment at `.venv` (already created in this workspace). Recreate with `python -m venv .venv` if missing, then install `backend/requirements.txt`.
- Node.js + npm for the frontend.
- Playwright Chromium for E2E: `cd frontend; npx playwright install chromium`.

### 1. Environment (optional for local demo)
The backend has development defaults that work out of the box with SQLite. For any shared or production-like setup, copy `.env.example` to `.env` at the repository root and edit values — **especially `SECRET_KEY`** and `DATABASE_URL`.

```powershell
Copy-Item .env.example .env
```

The backend loads `.env` from the backend working directory or up to two parent directories (so a root `.env` is picked up). Never commit `.env`.

### 2. Start the backend (terminal 1)
```powershell
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
On first start the backend creates tables, seeds demo data (if empty) and serves:
- API root: `http://127.0.0.1:8000/`
- Health check: `http://127.0.0.1:8000/api/health` → `{"status":"ok","database":"ok",...}`
- OpenAPI docs: `http://127.0.0.1:8000/docs`

### 3. Start the frontend (terminal 2)
```powershell
cd frontend
npm install
npm run dev
```
Open `http://127.0.0.1:5173/`. Vite proxies `/api` and `/uploads` to `http://127.0.0.1:8000`.

### Reset the demo database
Stop the backend, delete `backend/harvestai.db`, and restart the backend. Tables are recreated and seeded fresh. (Earlier E2E runs add `E2E …` listings/orders to the local database; deleting the file removes them.)

---

## Demo accounts

All seeded accounts use the password **`Demo@1234`**. The login page and home page list them via `GET /api/auth/demo-accounts` for one-click sign-in.

| Email | Role | Notes |
| --- | --- | --- |
| `farmer1@harvestai.demo` | farmer | Murugan Selvam, Thanjavur (preferred language Tamil) |
| `farmer2@harvestai.demo` | farmer | Lakshmi Devi |
| `farmer3@harvestai.demo` | farmer | Karthik Raj |
| `fpo@harvestai.demo` | fpo_admin | Cauvery Delta Farmer Producer Company |
| `wholesaler@harvestai.demo` | wholesaler | Ravi Wholesale Traders (buyer-side test account) |
| `retailer@harvestai.demo` | retailer | Green Basket Retail |
| `processor@harvestai.demo` | processor | Sri Agro Foods Processing |
| `buyer@harvestai.demo` | buyer | Anitha Buyers |
| `storage@harvestai.demo` | storage_provider | Thanjavur Cold Chain (dashboard not implemented) |
| `transport@harvestai.demo` | transport_provider | Cauvery Logistics (dashboard not implemented) |
| `admin@harvestai.demo` | admin | Platform Administrator (read-only activity overview) |

Demo seed baseline: 11 users, 9 roles, 12 crops in 6 categories, 4 markets, 12 listings, 3 surplus alerts, 4 storage facilities, 1 transport provider with 3 vehicles, 5,040 synthetic price records, plus sample orders/payments/reviews/tickets/notifications.

---

## Commands

### Backend tests (35 tests)
```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest tests -q -p no:warnings
```
Tests use a separate throwaway SQLite database (see `backend/tests/conftest.py`) and do not modify `backend/harvestai.db`.

### Frontend type check & production build
```powershell
cd frontend
npx tsc --noEmit
npm run build
```
There is no ESLint/formatter script or unit-test runner (Vitest/Jest) configured in this repo; the Playwright E2E suite is the frontend test suite.

### End-to-end browser tests (2 tests)
Requires the backend on port `8000` and the frontend dev server on port `5173` running (see above). First run needs Chromium installed (`npx playwright install chromium`).

```powershell
cd frontend
npx playwright test
```
`E2E_BASE_URL` can override `http://127.0.0.1:5173`. The journey test creates a new `E2E Tomato lot …` listing and completes a real order, review and stock decrement against the local database.

---

## Documentation

| Document | Contents |
| --- | --- |
| `docs/INITIAL_AUDIT.md` | State of the repository at the start of the session |
| `docs/PROJECT_STATUS.md` | Phase, task and 55-route status matrix, gaps, blockers, next steps |
| `docs/ARCHITECTURE.md` | Component boundaries, data flow, matching and ML internals |
| `docs/API_CONTRACT.md` | Endpoints, payloads, auth and error conventions |
| `docs/DECISIONS.md` | Key engineering decisions and alternatives |
| `docs/DATA_SOURCES.md` | Provenance, licensing, update cadence and limits of seeded/synthetic data |
| `docs/SECURITY_NOTES.md` | Implemented controls and remaining risks |
| `docs/DEMO_SCRIPT.md` | Repeatable judging/demo journey and fallback plan |
| `docs/REPOSITORY_AUDIT.md` | External open-source repository research status (unverified candidates) |
| `docs/HARVESTAI_OPENCODE_MASTER_PROMPT.md` | Full product specification (source of truth) |
| `REPOSITORY_AUDIT.md`, `PROJECT_STATUS.md` | Root-level summaries kept aligned with `docs/` |
| `SETUP.md` | Run/setup guide (mirrors the setup section above) |
| `AGENTS.md` | Persistent project rules and architecture boundaries |

---

## Known limitations (honest scope)

- **Not implemented:** storage provider dashboard/facility booking, transport booking/tracking UI, FPO management, admin user management/write actions, reports/exports, settings editor, support/contact pages, notifications UI, profile pages, farmer earnings page, organization registration UI, and the remaining public site pages. See `docs/PROJECT_STATUS.md` for the route-by-route matrix.
- **Storage/transport models and seed data exist**, and those roles can register, but there are no storage/transport booking API routes yet. Order tracking reads transport bookings only if present.
- **Price data is synthetic demo data.** No Agmarknet/eNAM/other live importer exists (the earlier `scripts/import_agmarknet.py` reference was removed from docstrings; no such importer is present). Forecasts come from a simple seasonal Ridge baseline for demonstration only, not a validated production model.
- **Assistant** is deterministic and database-grounded; the optional Hugging Face polishing adapter only activates when `HF_API_TOKEN` and `HF_MODEL_ID` are configured, and falls back on failure. No LLM provider is configured here.
- **Payments are a labelled mock gateway** (`POST /api/orders/{id}/pay`); no real money moves.
- **Rate limiting is configured in settings only** (`RATE_LIMIT_PER_MINUTE`, `AUTH_RATE_LIMIT_PER_MINUTE`) and is **not enforced** by any middleware.
- **No Alembic migrations yet** — schema is created with `create_all`; PostgreSQL is configurable but was only verified against SQLite in this session.
- **Password reset** has API endpoints only; in development the reset token is returned in the response because no email provider is configured. There is no reset-password UI page.
- **S3 storage** is configured in settings but only local disk storage is implemented.
- **Security hardening for production is incomplete** (default dev `SECRET_KEY`, JWT in `localStorage`, no refresh/revocation, no HTTPS, no security headers). See `docs/SECURITY_NOTES.md`.
- **Docker:** `docker-compose.yml` is an empty placeholder left from the initial repository; no Docker setup is provided or tested.
- **No Git repository:** this directory is not initialized as Git (`git init` was intentionally not run).
