# Project Status — HarvestAI

Last updated: 2026-12-18

## 1. Current phase

**Hackathon MVP vertical slice complete and verified; documentation finalized; long-term platform (55-route target) intentionally partial.**

The core rescue workflow is proven end to end against the real backend, database and frontend:
farmer publishes a lot → explainable buyer matches → buyer finds it and sends a purchase request → farmer accepts → buyer converts to an order (stock reserved) → validated order lifecycle → mock payment → completion (stock decremented) → review → admin sees DB-backed activity.

## 2. Phase status

| Phase (master prompt §16) | Status | Evidence / notes |
| --- | --- | --- |
| 0 — Baseline and OpenCode setup | Done | `docs/INITIAL_AUDIT.md`; existing `.opencode/`, `AGENTS.md` preserved |
| 1 — Open-source and product research | Blocked (verification) | No external repository identity/license was verified this session; see `docs/REPOSITORY_AUDIT.md`; no code copied |
| 2 — Foundation and API contract | Done (MVP scope) | FastAPI + React + SQLite default; `docs/API_CONTRACT.md`, `docs/ARCHITECTURE.md`; `.env.example`; health check; seed data. Alembic migrations not authored (`create_all` only) |
| 3 — Authentication and roles | Done (MVP scope) | JWT + bcrypt; backend `require_roles`/ownership; register/login/me/patch/change-password/forgot/reset/verify-profile/demo-accounts; `/login`, `/register`, `Protected` route guards; 9 auth/role tests |
| 4 — Farmer/buyer marketplace workflow | Done (MVP scope) | Listings CRUD/stock/images, search/filter, purchase requests, order state machine with stock reservation/oversell prevention, farmer/buyer dashboards; 10 marketplace tests |
| 5 — HarvestAI Rescue Engine | Done (MVP scope) | Deterministic weighted matching + exclusion reasons + snapshot persistence; surplus board create/claim/cancel/analytics; 7 matching tests + surplus tests; `/matches`, `/surplus` |
| 6 — Price intelligence and data integration | Partial (demo-only data) | Synthetic price history, Ridge seasonal baseline with time split/metrics, comparison, demand forecast API, selling recommendation, grounded assistant EN/TA/HI; `/intelligence`. **No real data ingestion, no demand-forecast UI** |
| 7 — Storage, transport, notifications | Not started (models/seed only) | Storage/transport schema, seed rows, and role registration exist; no booking routes, provider dashboards or UI; notifications are written to DB on events but have no API/UI |
| 8 — Analytics, administration, route expansion | Partial | Admin read-only overview (`/api/admin/overview`, `/admin`) with DB counts, demo separation, recent listings/orders/audit; 3 admin tests. No user management, settings editor, reports/exports, or remaining analytics pages |
| 9 — Release readiness and demo | Partial | Tests + E2E pass, docs complete; no production deployment, HTTPS, rate limiting, migrations, or CI configured |

## 3. Completed work (with evidence)

- Existing vertical slice preserved and verified; admin overview slice added in this session:
  - Backend: `backend/app/api/routes/admin.py`, mounted in `backend/app/main.py`.
  - Frontend: `frontend/src/pages/AdminDashboard.tsx`, `/admin` route in `App.tsx`, `homeForRole` → `/admin`, nav label in `Layout.tsx`, types in `types.ts`.
  - Tests: `backend/tests/test_admin.py` (3 tests), extended `frontend/e2e/rescue-flow.spec.ts`.
- Security/privacy fixes: listing `phone` gated on authenticated viewer; verified live via API.
- Stability fixes: logout ordering race; StrictMode stale-fetch race in listing detail purchase form.
- Runtime/hygiene: `.env.example`, `.gitignore`, rewritten `backend/requirements.txt` with pinned tested dependencies.
- Honest disclosure fixes: `price_ml.py` docstring and `GET /api/ai/price-sources` notice state no live Agmarknet/eNAM ingestion exists.
- Documentation: all master-prompt §17 files plus rewritten root `PROJECT_STATUS.md`, `REPOSITORY_AUDIT.md`, `SETUP.md`, `README.md`.

### Verification results (latest)

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `cd backend; ..\.venv\Scripts\python.exe -m pytest tests -q -p no:warnings` | PASS — 35 passed |
| TypeScript | `cd frontend; npx tsc --noEmit` | PASS |
| Production build | `cd frontend; npm run build` | PASS |
| E2E browser suite | `cd frontend; npx playwright test` | PASS — 2 tests (rescue journey; guards/intelligence/assistant/404/admin) |
| Live health | `GET http://127.0.0.1:8000/api/health` | PASS — `{"status":"ok","database":"ok","environment":"development","demo_data":true}` |
| Frontend dev server | `GET http://127.0.0.1:5173/` | PASS — HTTP 200 |
| Alembic migration on clean DB | — | SKIPPED — no migrations exist |
| PostgreSQL run | — | NOT RUN — SQLite used in this environment |
| Lint / format | — | NOT CONFIGURED — no lint/format scripts in backend or frontend |
| Dependency vulnerability scan | — | NOT RUN |
| Docker / compose | — | NOT RUN — no Docker setup provided |

## 4. Known gaps and blocked items

- **Blocked:** external repository verification/licensing audit (no network research performed; all candidate identities remain unverified).
- **Not built (post-MVP):** storage provider dashboard & booking, transport provider dashboard & booking, FPO management, user management, order/transaction administration actions, settings editor, reports/exports, notifications UI, support/contact, pricing, about/how-it-works/features pages, farmer earnings page, profile pages, organization registration UI, forgot/reset password UI, buyer bulk-order UI beyond accepted-request conversion, demand-forecast UI.
- **Partial:** demand forecast (API only), order tracking (API + lifecycle UI, no map/separate page), profile verification (API only), FPO/organization creation (during `fpo_admin` registration only), earnings/transactions (records exist, no page), admin (read-only overview only).
- **Security/reliability debt:** no rate limiting enforcement, insecure default `SECRET_KEY` if `.env` not configured, JWT stored in `localStorage`, no token refresh/revocation, dev password-reset token returned in API response, shared demo password, mock payments only, upload validates MIME/extension and size but not file magic bytes, no S3 backend, no HTTPS/security headers, no Alembic migrations, SQLite default for local demo.
- **Data:** all price records are synthetic demo data (`source="synthetic_demo"`, `is_demo=1`); no live market feed; forecasts are demonstration baselines, not guaranteed prices.
- **Tooling:** no frontend unit/component test runner (Playwright only); no backend lint config; `docker-compose.yml` is an empty placeholder; no Git repository initialized.

## 5. 55-route roadmap matrix (master prompt §15)

Legend: **Built** = real UI + backend + persistence; **Partial** = API or subset only, or embedded in another page; **Not built** = models/seed/docs only or absent.

### A. Public website (1–7)
| # | Route | Status | Notes |
| --- | --- | --- | --- |
| 1 | Home | Built | `/` — live DB stats, demo role sign-in, honest scope disclosure |
| 2 | About HarvestAI | Not built | Brief product framing on home only |
| 3 | How It Works | Not built | Described on home; no separate route |
| 4 | Features Overview | Not built | — |
| 5 | Marketplace Preview | Built | `/marketplace` is public (search/filter/pagination) |
| 6 | Pricing and Subscription Plans | Not built | No billing/subscriptions |
| 7 | Contact and Support | Not built | Support ticket schema + seeded rows only; no routes/UI |

### B. Authentication (8–13)
| # | Route | Status | Notes |
| --- | --- | --- | --- |
| 8 | Login | Built | `/login` with demo one-click sign-in; forgot-password link/flow not in UI |
| 9 | Farmer Registration | Built | `/register` role select → `POST /api/auth/register` (farmer + farmer_profile) |
| 10 | Buyer Registration | Built | `/register` role select (buyer/wholesaler/retailer/processor + buyer_profile) |
| 11 | Organization Registration | Partial | FPO organization created inline for `fpo_admin` registration; no standalone org route/UI |
| 12 | Forgot Password | Partial | API only (`POST /api/auth/forgot-password`, `/reset-password`); dev returns `dev_reset_token`; no UI page |
| 13 | Profile Verification | Partial | API only (`POST /api/auth/verify-profile`, `PATCH /api/auth/me`); no dedicated UI |

### C. Farmer module (14–21)
| # | Route | Status | Notes |
| --- | --- | --- | --- |
| 14 | Farmer Dashboard | Built | `/farmer` — DB-backed summary + tabs: My listings, Purchase requests, Orders |
| 15 | Farmer Profile | Not built | Data + `PATCH /api/auth/me` exist; no page |
| 16 | Add Produce Listing | Built | `/farmer/listings/new` → `POST /api/listings` |
| 17 | My Produce Listings | Built | Tab in `/farmer` with match link, stock update, archive |
| 18 | Manage Available Stock | Built | Inline stock editor in `/farmer` → `PATCH /api/listings/{id}/stock` |
| 19 | My Buyer Requests | Built | "Purchase requests" tab in `/farmer` — accept/reject with note |
| 20 | My Orders | Built | "Orders" tab in `/farmer` — accept, dispatch, deliver, complete, cancel pending |
| 21 | Farmer Earnings and Transactions | Partial | Order/payment/transaction records exist; no earnings page (notification link targets unbuilt `/farmer/earnings`) |

### D. Buyer module (22–28)
| # | Route | Status | Notes |
| --- | --- | --- | --- |
| 22 | Buyer Dashboard | Built | `/buyer` — requests and orders tabs with lifecycle actions |
| 23 | Browse Agricultural Products | Built | `/marketplace` public card grid |
| 24 | Product Details | Built | `/marketplace/:id` — details, contact (signed-in only), request form / owner panel |
| 25 | Search and Filter Products | Built | Keyword, crop, max price, district, sort, pagination (`GET /api/listings`) |
| 26 | Buyer Requests | Built | "My purchase requests" tab — withdraw, convert accepted request to order |
| 27 | Bulk Purchase Management | Partial | API supports multi-item single-farmer orders (`POST /api/orders`); UI converts one accepted request (single item) per order |
| 28 | Order Tracking | Partial | Lifecycle controls in buyer dashboard + `GET /api/orders/{id}/tracking`; no separate tracking page/map |

### E. AI and intelligence (29–35)
| # | Route | Status | Notes |
| --- | --- | --- | --- |
| 29 | Agricultural Assistant | Built | Panel on `/intelligence`; `POST /api/ai/assistant`; deterministic DB-grounded EN/TA/HI; optional HF adapter unconfigured |
| 30 | Market Price Intelligence | Built | `/intelligence` price-history chart from `GET /api/ai/price-history` (synthetic data labelled) |
| 31 | Price Comparison | Built | Latest price across markets section (`GET /api/ai/price-comparison`) |
| 32 | Crop Price Forecasting | Built | Seasonal Ridge baseline with time-ordered split, MAE/RMSE/MAPE (`GET /api/ai/price-forecast`); demo data only |
| 33 | Buyer Matching | Built | `/farmer/listings/:id/matches`; `GET /api/listings/{id}/buyer-matches` (+ `/api/ai/buyer-matches`); deterministic weighted scoring, exclusions, snapshot persistence |
| 34 | Demand Forecasting | Partial | API only (`GET /api/ai/demand-forecast`, arrivals-based baseline with metrics); no UI section |
| 35 | Smart Selling Recommendations | Built | Selling band section on `/intelligence` (`GET /api/ai/selling-recommendations`) |

### F. Surplus management (36–40)
| # | Route | Status | Notes |
| --- | --- | --- | --- |
| 36 | Surplus Dashboard | Built | `/surplus` active board + analytics summary |
| 37 | Create Surplus Alert | Built | Seller form on `/surplus` → `POST /api/surplus` (linked to own listing or standalone) |
| 38 | Nearby Surplus Listings | Built | Active alerts list with pickup/district and optional lat/lng/radius query support; no map view |
| 39 | Urgent Produce Marketplace | Built | Surplus board with discounted prices + `is_surplus` flag/filter on listings |
| 40 | Food Loss and Waste Analytics | Partial | Summary metrics, crop/district breakdown, spoilage-risk listings, 6-month trend in `GET /api/surplus/analytics` rendered on `/surplus` with disclosure note; no standalone analytics page |

### G. Storage and logistics (41–45)
| # | Route | Status | Notes |
| --- | --- | --- | --- |
| 41 | Storage Provider Dashboard | Not built | Models, schemas, seed facilities/bookings exist; no provider routes/UI |
| 42 | Find Nearby Cold Storage | Not built | No API route or UI |
| 43 | Storage Booking | Not built | No API route or UI |
| 44 | Transport Provider Dashboard | Not built | Models, schemas, seeded provider/vehicles exist; no routes/UI |
| 45 | Transport Booking and Tracking | Not built | No booking API/UI; order tracking endpoint can read seeded transport bookings |

### H. Analytics and administration (46–55)
| # | Route | Status | Notes |
| --- | --- | --- | --- |
| 46 | Agricultural Analytics Dashboard | Partial | Admin overview + surplus analytics only; no dedicated analytics page |
| 47 | Market Demand Analytics | Not built | Demand-forecast API only; no analytics page |
| 48 | Regional Crop Price Analytics | Partial | Four-market comparison on `/intelligence`; no regional analytics page |
| 49 | Supply and Demand Heatmap | Not built | — |
| 50 | FPO Management | Not built | Organization/FPO models + seed; FPO created at registration; no management API/UI |
| 51 | User Management | Not built | Admin overview is read-only; `AdminUserUpdate` schema exists but unused |
| 52 | Order and Transaction Administration | Partial | Recent orders table + completed order value in `/api/admin/overview`; no admin actions |
| 53 | Storage and Transport Administration | Not built | Counts surfaced in admin overview only |
| 54 | Reports and Exports | Not built | — |
| 55 | System Settings and Audit Logs | Partial | Recent audit trail shown in `/admin`; audit writes on sensitive mutations; no settings API/UI |

**Count:** Built 26 routes · Partial 12 routes · Not built 17 routes (sums to 55). The 55-route platform is **not** complete.

## 6. MVP vs post-MVP classification

- **MVP (delivered):** items 1, 5, 8, 9, 10, 14, 16–20, 22–26, 29–33, 35–39, plus admin overview (part of 46/52/55) and 55-route baseline docs.
- **Post-MVP / next slices:** storage & transport bookings and dashboards (#41–45), admin write management & settings (#51, #53–55), notifications API/UI, demand forecast UI (#34), earnings/profile pages (#15, #21), buyer bulk-order UI (#27), organization/profile verification UI (#11, #13), public site pages (#2–4, 6–7).
- **Blocked:** external repository verification & any real market-data ingestion pending verified sources/licensing and network research.
- **Explicitly out of scope for hackathon MVP:** real payments, email/SMS/WhatsApp delivery, subscriptions/billing, production deployment hardening.

## 7. Next steps (prioritized)

1. **Storage & transport booking slice:** add provider/facility/vehicle booking routes with capacity/availability transaction integrity, provider dashboards, and tests (reuse existing models and schemas).
2. **Production hardening:** enforce rate limiting on auth endpoints, require non-default `SECRET_KEY`, add Alembic migration baseline + PostgreSQL verification, remove dev reset-token exposure outside DEBUG, add security headers.
3. **Admin & notifications completion:** admin user activation/verification actions, settings editor, notifications API + bell UI, and dedicated demand-forecast/surplus analytics views.
