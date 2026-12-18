# Architecture — HarvestAI

## 1. Overview

HarvestAI is a single-page React application backed by a FastAPI REST API and a relational database accessed through SQLAlchemy. In local development Vite serves the frontend on `127.0.0.1:5173` and proxies `/api` and `/uploads` to FastAPI on `127.0.0.1:8000`.

```text
Browser (React 19 + Vite + TS + Tailwind v4)
   │  fetch("/api/...") with Bearer JWT (localStorage)
   ▼
Vite dev proxy ──► FastAPI (backend/app/main.py)
                    ├─ /api/auth        JWT auth, registration, profiles, password reset
                    ├─ /api/catalog     categories, crops
                    ├─ /api/listings    search + farmer listing CRUD/stock/images/matches
                    ├─ /api/purchase-requests, /api/orders   marketplace transactions
                    ├─ /api/surplus     alerts, claim/cancel, analytics
                    ├─ /api/ai          prices, forecasts, recommendations, matches, assistant
                    ├─ /api/admin       admin-only read-only overview
                    ├─ /api/health
                    └─ /uploads         static local files
                              │
                              ▼
                    Services (business logic)
                    ├─ matching.py     deterministic explainable buyer ranking
                    ├─ price_ml.py     synthetic price analytics + Ridge baseline forecasts
                    └─ assistant.py    deterministic multilingual grounded assistant (+optional HF)
                              │
                              ▼
                    SQLAlchemy ORM ──► SQLite (default: backend/harvestai.db)
                                       or PostgreSQL via DATABASE_URL
```

## 2. Backend boundaries

| Path | Responsibility |
| --- | --- |
| `backend/app/main.py` | App factory/lifespan: `create_all`, optional seeding, upload dir, CORS, router mounting under `API_PREFIX` (`/api`), health endpoint, static `/uploads` |
| `backend/app/api/routes/*.py` | Thin HTTP handlers: dependency auth/roles, payload validation, ownership checks, delegation to services/ORM, serialization, audit/notify calls. No complex scoring logic in routes |
| `backend/app/core/config.py` | `pydantic-settings` configuration from environment / `.env` (searches cwd, parent, grandparent) |
| `backend/app/core/security.py` | bcrypt hashing/verification, JWT creation/decode, password reset token generation/hashing |
| `backend/app/core/deps.py` | FastAPI dependencies: DB session, `get_current_user`, `get_optional_user`, `require_roles`, client IP extraction |
| `backend/app/core/roles.py` | Role enum, labels, `BUYER_ROLES`, `SELLER_ROLES`, `PROVIDER_ROLES` |
| `backend/app/core/services.py` | Shared helpers: `utcnow`, serializers (`serialize_user`, `serialize_listing`, order/PR helpers), `audit(...)`, `notify(...)`, `get_or_404` |
| `backend/app/db/session.py` | SQLAlchemy engine/SessionLocal/get_db; SQLite connect args |
| `backend/app/db/seed.py` | Idempotent seed of roles, crops, markets, synthetic prices and clearly labelled demo records |
| `backend/app/models/` | ORM models grouped as `user`, `catalog`, `marketplace`, `intelligence`, `logistics`, `system` |
| `backend/app/schemas/__init__.py` | Pydantic request models/validators (listings, marketplace, auth, AI, surplus, storage, transport, admin) |
| `backend/app/services/matching.py` | Explainable buyer matching engine |
| `backend/app/services/price_ml.py` | Price history/comparison/forecast/demand/selling recommendation |
| `backend/app/services/assistant.py` | Grounded rule-based assistant with optional Hugging Face polishing |

## 3. Data model summary

- **Identity & profiles:** `User` (role FK, `password_hash`, `preferred_language`, `is_active`, `is_verified`), `Role`, `FarmerProfile`, `BuyerProfile`, `Organization` (FPO/cooperative/company), `FPOMember`.
- **Catalog:** `CropCategory`, `Crop` (unit, perishability, shelf life, default storage type, local names EN/TA/HI).
- **Marketplace:** `ProduceListing` (quantity available/reserved, price, min order, grade, harvest date, location, `is_surplus`, `is_demo`), `ProductImage`, `PurchaseRequest`, `Order`, `OrderItem`, `Payment`, `Transaction`, `Review`, `Dispute`.
- **Intelligence:** `PriceRecord` (crop, market, date, min/modal/max price, arrivals, `source`, `data_kind`, `is_demo`), `ForecastResult`, `BuyerRecommendation` (persisted ranking snapshots including explanations), `SurplusAlert`.
- **Logistics (models/seed only; no booking routes yet):** `StorageFacility`, `StorageInventory`, `StorageBooking`, `TransportProvider`, `Vehicle`, `TransportBooking`.
- **System:** `AuditLog`, `Notification`, `PasswordResetToken`, `SupportTicket`, `SystemSetting`.

All timestamps use UTC (`utcnow()`). Tables are created by `Base.metadata.create_all` at startup (no Alembic migration scripts yet).

## 4. Frontend boundaries

| Path | Responsibility |
| --- | --- |
| `frontend/src/App.tsx` | Route table: public (`/`, `/login`, `/register`, `/marketplace`, `/marketplace/:id`, `/surplus`, `/intelligence`), role-protected (`/farmer`, `/farmer/listings/new`, `/farmer/listings/:id/matches`, `/buyer`, `/admin`), 404 |
| `frontend/src/context/AuthContext.tsx` | Token persistence (`localStorage` key `harvestai_token`), session restore via `/auth/me`, login/register/logout, `homeForRole` landing mapping |
| `frontend/src/components/Protected.tsx` | Client-side route guard: waits for auth loading, redirects anonymous users to `/login` with return location, renders a role-denied state when the role is not allowed |
| `frontend/src/components/Layout.tsx` | Header/nav/footer shell, role-specific dashboard link label, sign-out (navigates home before clearing auth to avoid redirect races) |
| `frontend/src/lib/api.ts` | Typed fetch wrapper, `ApiError`, error-detail extraction, query-string helper, auth header injection |
| `frontend/src/pages/*.tsx` | Page composition and feature UI (loading/empty/error/success states) |
| `frontend/src/components/ui.tsx`, `ListingCard.tsx` | Reusable presentational components |
| `frontend/src/types.ts` | Shared TypeScript API types mirroring backend responses |

Role visibility in the UI is convenience only; every protected operation is re-checked on the backend with `require_roles` and ownership checks.

## 5. Core workflow: purchase request → order

1. Farmer creates a listing (`POST /api/listings`, `SELLER_ROLES`: farmer/fpo_admin). Listing starts `available` with `quantity_available` and `quantity_reserved = 0`.
2. Buyer (`BUYER_ROLES`: buyer/wholesaler/retailer/processor) submits `POST /api/purchase-requests` with quantity/price/message/delivery. Validation rejects own listing, unavailable listing, quantity below `min_order_quantity`, or quantity above the listing's currently remaining unreserved stock.
3. Farmer accepts or rejects (`PATCH /api/purchase-requests/{id}`, owner-only). Buyer can withdraw a pending request.
4. Buyer converts an accepted request to an order (`POST /api/orders` with `purchase_request_id` + items). Inside a DB transaction, stock is reserved (`quantity_reserved += qty`) and order is created `pending` with a generated `HA-YYYYMMDD-XXXX` number. Orders cannot mix farmers; overselling is rejected using remaining stock (`quantity_available - quantity_reserved`).
5. Order lifecycle (`POST /api/orders/{id}/status`, actor-checked):
   - `pending → accepted` (farmer)
   - `accepted → confirmed` (buyer)
   - `confirmed → dispatched` (farmer)
   - `dispatched → delivered` (farmer or buyer)
   - `delivered → completed` (buyer or farmer) — requires `payment_status == "paid"`; decrements `quantity_available` by ordered quantity, releases the reservation, sets listing `sold_out` when remaining reaches 0, writes transaction records.
   - `cancel` (`POST /api/orders/{id}/cancel` with reason): allowed from `pending`/`accepted`/`confirmed` for permitted roles; releases reserved stock.
6. Payment (`POST /api/orders/{id}/pay`, buyer, mock gateway): amount must equal order total; records a `Payment` row with `MOCK-…` reference and `is_mock=True`; sets order `payment_status="paid"`.
7. Dispute (`POST /api/orders/{id}/dispute`): parties on non-cancelled/non-completed orders; notifies admins; one open dispute per order.
8. Review (`POST /api/orders/{id}/review`): parties after `delivered`/`completed`, max one review per reviewer per order.

## 6. Explainable buyer matching

`backend/app/services/matching.py`:

- **Eligibility (hard filters):** a buyer must be an active buyer-role account, have the crop in recorded preferences (or prior completed purchases), and have a recorded monthly purchase volume that can cover the lot's minimum order requirement. Ineligible buyers are reported under `excluded` with reasons and never scored.
- **Weighted score (`weights` sum to 100):**

  | Factor | Weight | Meaning |
  | --- | --- | --- |
  | `crop_match` | 20 | recorded crop preference match / prior purchases |
  | `quantity_fit` | 15 | monthly purchase capacity vs. remaining lot quantity |
  | `proximity` | 15 | haversine distance, or district/state fallback |
  | `price_fit` | 15 | asking price vs. buyer's recorded price ceiling |
  | `quality_fit` | 10 | listing grade vs. buyer's observed grade history |
  | `delivery_fit` | 5 | pickup/delivery preference feasibility |
  | `urgency_fit` | 10 | buyer's completion track record and speed |
  | `buyer_trust` | 10 | verification, GST, business identity, ratings |

- Each factor normalizes into `0..weight` and the total is the sum of factor scores (max 100), so `score` reads as a percentage of maximum fit. Missing data scores neutrally and is explained in `reasons`.
- **Deterministic ordering:** score descending → distance ascending → buyer id ascending.
- **Persistence:** `GET /api/listings/{id}/buyer-matches?persist=true` (owner only) stores snapshot rows in `buyer_recommendations` with explanations and writes an audit entry.
- Responses include `weights`, `scale`, `eligible_count`, `ineligible_count`, `excluded`, and `recommendations`.

## 7. Surplus rescue flow

- Seller (`SELLER_ROLES`) creates a `SurplusAlert` (`POST /api/surplus`), optionally linked to an own available listing (alert quantity must not exceed listing remaining stock). Original/discounted price validated (`discounted ≤ original`), urgency date cannot be in the past.
- Public board (`GET /api/surplus`) expires overdue alerts, filters active alerts, supports keyword/pagination and optional near/radius (`radius_km`) filters; `GET /api/surplus/{id}` returns one alert.
- Buyer claims (`POST /api/surplus/{id}/claim`): marks alert `claimed`, notifies farmer with claimant details. Owner cancels. Owner can update quantity/price/date/note/status (subject to validations).
- `GET /api/surplus/analytics` computes from DB rows: active/claimed counts, quantities and values, urgency buckets, crop/district breakdown, six-month trend, spoilage-risk listings based on harvest age vs crop shelf life, plus an explanatory `note`. No external analytics service.

## 8. Price intelligence & ML

- Seeded `PriceRecord` rows are **synthetic** (`source="synthetic_demo"`, `data_kind="historical"`, `is_demo=1`): 12 crops × 4 markets × 105 weekly observations ≈ 5,040 rows. No live importer exists.
- `price_ml.price_forecast`: selects crop/market series, builds calendar features (linear time trend + two Fourier seasonal harmonics), fits `StandardScaler → Ridge(alpha=1.0)` with a time-ordered train/test split for evaluation metrics (MAE, RMSE, MAPE where actuals are non-zero), then refits on all data to project the horizon with an 80% interval from residual spread. Model identifier `ridge_seasonal_v1`; response includes data source, model name, metrics and a disclaimer that estimates are not guaranteed prices.
- `demand_forecast`: applies the same approach to `arrivals_tonnes` as a supply/demand proxy; explicitly notes arrivals are a proxy, not confirmed demand. Persisted in `forecast_results`.
- `price_comparison`: latest observations across markets with source/date labels. `selling_recommendation`: price band anchored on forecast/history with reasons and disclaimers.
- `assistant.py`: deterministic intent + crop detection (price, sell, storage, buyer, order, greeting, etc.) in English/Tamil/Hindi; answers are composed from live DB queries and include disclaimers. Optional Hugging Face request is attempted only when `HF_API_TOKEN` and `HF_MODEL_ID` are set; any failure falls back to the deterministic answer.

## 9. Configuration & runtime

- Settings via env (`backend/app/core/config.py`), documented in `.env.example`: environment/debug, `SECRET_KEY`, JWT expiry, `DATABASE_URL`, CORS origins, upload dir/limit, storage backend (local only implemented), rate-limit values (not enforced), seed toggles, optional HF adapter.
- Startup: `create_all` → if `SEED_ON_STARTUP` then `seed_database` (idempotent — only inserts missing reference/demo blocks) → ensure upload directory.
- Health: `GET /api/health` executes `SELECT 1` and returns status/database/environment/demo_data.
- No containerization, CI pipeline, reverse proxy, or object storage is configured in this repo.
