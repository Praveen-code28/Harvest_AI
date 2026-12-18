# Demo Script — HarvestAI

A repeatable ~10–12 minute judging walkthrough of the proven rescue, logistics and administration workflows, plus a fallback plan if the live environment misbehaves.

## 0. Pre-flight (run before judges arrive)

1. Terminal 1 — backend:
   ```powershell
   cd backend
   ..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
2. Terminal 2 — frontend:
   ```powershell
   cd frontend
   npm run dev
   ```
3. Confirm `http://127.0.0.1:8000/api/health` returns `status: "ok"`.
4. Optional clean reset: stop backend, delete `backend/harvestai.db`, restart backend (reseeds demo data). Without reset, earlier E2E `E2E Tomato lot …` records remain in the DB and are harmless.
5. Open `http://127.0.0.1:5173/` in a Chromium browser at ~1366×900 (also test a narrow window to show responsive layout).

All demo accounts use password **`Demo@1234`**. The login and home pages offer one-click role sign-in.

## 1. Opening (30–45s) — Home page

- Show **Home**: headline "From farm surplus to profitable sales", live DB-backed stats, "One-click role sign-in" demo accounts, and the honest "What this demo is — and is not" section.
- Say clearly: seeded listings, orders and price history are **labelled demo/synthetic data**; price forecasts are statistical estimates, not mandi quotes.

## 2. Farmer publishes a surplus lot (1–1.5 min)

1. Click **Sign in** / use one-click **Farmer (Murugan Selvam)** → lands on `/farmer` ("Namaste, …").
2. Show the dashboard summary (active listings, pending requests, orders — persisted values).
3. Click **+ New produce listing** → `/farmer/listings/new`.
4. Fill the form with a new, clearly named lot: crop **Tomato**, title `Demo Tomato lot — [your name]`, quantity `500`, price `24`, min order `10`, surplus checkbox checked, plus harvest date/village/district as desired. Click **Publish listing**.
5. Point out the success notice and the new card in **My listings** with a "Surplus" badge and remaining stock `500 kg`.

## 3. Explainable buyer matching (1 min)

1. On the new listing card click **Buyer matches →** (`/farmer/listings/{id}/matches`).
2. Show the ranking: per-buyer score, "Why this rank" reasons, and expandable **score breakdown** with the eight weighted factors (`Crop match 20`, `Quantity fit 15`, `Proximity 15`, `Price fit 15`, `Quality fit 10`, `Delivery fit 5`, `Urgency fit 10`, `Buyer trust 10`).
3. Scroll to **Excluded by hard filters** to show that incompatible buyers are excluded with reasons rather than scored low. Optional: **Save ranking snapshot** → persisted + audited ("saved" status).

## 4. Buyer discovers the lot and sends a purchase request (1 min)

1. **Sign out**, then sign in as **Wholesaler (`wholesaler@harvestai.demo`)** → `/buyer`.
2. Go to **Marketplace** (`/marketplace`), search the lot title in the keyword box, show filters (crop, max price, district, sort).
3. Open the lot card → product detail (`/marketplace/{id}`). Note farmer contact shows because you are signed in (it is hidden for anonymous visitors).
4. Enter quantity `100` (assert the field keeps the value), offered price `24`, delivery `Koyambedu market, Chennai`, message; click **Send purchase request** → confirmation → **Track in my dashboard** → shows **Pending**.

## 5. Farmer accepts the request (30–45s)

1. Sign out → sign in as **Farmer (`farmer1@harvestai.demo`)**.
2. Open **Purchase requests** tab → locate the request for your lot → add an optional note → click **Accept request** → status changes to **Accepted**.

## 6. Buyer converts to order; validated lifecycle (2 min)

1. Sign out → sign in as **Wholesaler** → `Accepted` card appears → click **Convert to order →**.
2. Show delivery address prefilled; click **Place order & reserve stock**. Point out the generated `HA-YYYYMMDD-XXXX` order number and notice that stock is reserved (available total still 500, reserved 100; remaining 400).
3. Walk the lifecycle with the role that owns each step:
   - Farmer → **Orders** tab → **Accept order** (`Accepted`).
   - Wholesaler → **My orders** tab → **Confirm order** (`Confirmed`).
   - Farmer → **Orders** → **Mark dispatched** (`Dispatched`).
   - Wholesaler → **Mark as delivered** (`Delivered`, Unpaid).
   - Wholesaler → **Pay ₹… (mock gateway)** → notice "Mock payment…" and **Paid** badge; explicitly say no real money moved.
   - Wholesaler → **Mark as completed** → `Completed`; stock is decremented (available 400).
   - Optional: **Leave a review** → submit rating/comment → "Review submitted".
4. Go to **Marketplace** → search the lot title → card shows **`400 kg available`** (500 − 100).

## 7. Surplus rescue board (45s)

- Open **Surplus** (`/surplus`, public).
- Show active alerts with urgency/days left, discounted prices, **Food-loss snapshot** analytics (kg at risk, value at risk, urgency buckets) and the disclosure note.
- As a signed-in farmer, show **+ Post surplus alert**; as buyer-side account, show **Claim this lot** (records interest and notifies farmer; transaction still uses request/order flow).
- Mention APIs: `GET /api/surplus/analytics` and DB-backed computations, spoilage-risk heuristic.

## 8. Price intelligence & grounded assistant (45–60s)

- Open **Intelligence** (`/intelligence`).
- Show the **"Synthetic demo data"** disclosure, crop/market/horizon selectors, price history + forecast chart (historical vs predicted), **Statistical estimate** metrics (MAE/RMSE/MAPE from a time-ordered split), **Latest price across markets**, **Suggested price band**, and disclaimers.
- Ask the assistant `What is the price of tomato?` → reply cites stored data and shows `Intent: price`; optionally switch language to Tamil/Hindi.
- Mention demand forecast endpoint exists (API only) and is arrivals-based.

## 9. Storage, transport and notifications (2–3 min)

1. Sign in as **Storage (`storage@harvestai.demo`)** → `/storage/provider`. Create a small dry facility with suitable crop **Paddy**, capacity 20 t and a tonne-month price. Show it in **Your facilities** with 20 t available.
2. Sign in as **Farmer** → `/storage`, select that facility, choose Paddy, 5 t and dates → **Check compatibility & price** → **Request storage booking**. Explain that no capacity is held yet.
3. Return to the storage provider dashboard → **Confirm & hold capacity** → facility available changes from 20 t to 15 t. Mention the concurrent-overbooking test and that completion/cancellation releases capacity.
4. Sign in as **Transport (`transport@harvestai.demo`)** → `/transport/provider`. Register a 2,000 kg vehicle. As farmer, book it on `/transport` (pickup/drop, 50 km, 500 kg), show the estimate, then as provider accept with vehicle → picked up → in transit → delivered. Open status history; explicitly say it is manual history, not GPS.
5. As the farmer/provider, open the **notification bell**, show unread badge, open the relevant booking notification, and show it marked read with navigation to a real page.

## 10. Admin overview and management (45s)

1. Sign in as **Admin (`admin@harvestai.demo`)** → `/admin`. Show the existing **Activity overview**, **"Seeded demo data"** label and **Audit trail**.
2. Open **Users** and demonstrate verify/deactivate/reactivate on a disposable account (not the admin itself). Open **Logistics & orders** to show facility/provider/booking administration; **Analytics** for demand/surplus/storage/transport figures and demo/live labels; **Settings** and **Audit log**.
3. Attempt to open `/farmer` as admin → role denial. Backend admin APIs also reject non-admin roles.

## 11. Closing (30s)

- Summarize the proven flows: farmer→buyer→order plus storage capacity hold and transport delivery, notifications and audited administration. Live market ingestion, real payments, email/SMS and GPS remain unimplemented.
- State evidence: 63 backend pytest tests, TypeScript check, production build, and 6 Playwright E2E journeys including the original rescue flow. Docker/PostgreSQL runtime is not claimed verified.

---

## Fallback plan

| Problem | Recovery |
| --- | --- |
| Backend not running / 500s | Check terminal; run `curl http://127.0.0.1:8000/api/health`; restart uvicorn from `backend/` with `.venv` Python |
| Port already in use | Restart the conflicting server or use documented alternate port + Vite proxy update; for E2E set `E2E_BASE_URL` |
| Frontend blank or API unreachable | Confirm `npm run dev` on 5173 and that `/api` proxy target is `127.0.0.1:8000`; hard-refresh browser |
| Database corrupted/stale | Stop backend, delete `backend/harvestai.db`, restart backend to reseed |
| Login fails with demo password | Ensure DB was seeded with default `seed.py` (`DEMO_DATA=true`, empty users table); query `GET /api/auth/demo-accounts` |
| Live browser flow breaks mid-demo | Run the automated journey as evidence: `cd frontend; npx playwright test` (backend+frontend running) and narrate the recorded result; or show the API docs at `/docs` (`/api/health`, `/api/listings`, `/api/surplus`, `/api/ai/price-sources`, `/api/admin/overview`) |
| Need offline evidence | Show `docs/PROJECT_STATUS.md` verification table and screenshots/traces from Playwright (`frontend/test-results/` retained on failure; add `--headed` to observe) |
| Judge asks for real prices/data | Be explicit: price records are synthetic demo data (`source="synthetic_demo"`), no live Agmarknet/eNAM integration exists; `/api/ai/price-sources` returns the notice |
| Judge asks about the 55 routes | Show the honest route matrix in `docs/PROJECT_STATUS.md`: 36 Built, 10 Partial, 9 Not built |
