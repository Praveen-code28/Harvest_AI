# Data Sources & Provenance — HarvestAI

This document records every dataset the application currently uses, how it is produced, its provenance/licensing status, update cadence, and limitations. **No live external agricultural market data, no live user data, and no licensed third-party datasets are included.**

## 1. Reference data (seeded in `backend/app/db/seed.py`)

| Dataset | Content | Origin | License/usage status | Update cadence |
| --- | --- | --- | --- | --- |
| Roles | 9 platform roles with labels | Project-defined application constants (`core/roles.py`) | Original project data | Static (seeded if missing) |
| Crop categories | 6 categories (Cereals, Vegetables, Fruits, Spices, Oilseeds, Pulses) | Project-defined demo catalogue | Original project data; indicative, not an official taxonomy | Static seed |
| Crops | 12 crops (Paddy, Wheat, Maize, Tomato, Onion, Potato, Banana, Mango, Chilli, Turmeric, Groundnut, Black Gram) with unit, perishability, shelf-life days, storage type, EN/TA/HI names, indicative base price | Project-defined demo catalogue | Original project data; shelf-life/base prices are **illustrative demo values**, not verified agronomic or market references | Static seed |
| Markets | 4 Tamil Nadu markets (Koyambedu/Chennai, Madurai, Coimbatore, Erode) with coordinates | Public geographic knowledge (city/market names and approximate coordinates) | Names/coordinates are factual public information; no market data feed attached | Static seed |

Seeding is idempotent: blocks are only inserted when the relevant table is empty (e.g., roles, categories, crops, users, listings, price records). `SEED_ON_STARTUP=true` and `DEMO_DATA=true` control seeding; disabling/removing demo rows is manual (delete `backend/harvestai.db` for a full local reset).

## 2. Demo (synthetic) operational data

All seeded operational rows carry `is_demo = True` where the model supports it, and the UI shows "Demo" labels/tags alongside seam-carried demo markers. This includes:

- 11 demo accounts with the shared password `Demo@1234` (3 farmers, 1 FPO admin/organization, 4 buyer-side accounts, 1 storage provider, 1 transport provider, 1 admin).
- 12 produce listings (some flagged surplus, some with external Unsplash image URLs), 3 active surplus alerts.
- Sample purchase requests, orders (completed/cancelled/active states), mock payments (`MOCK-PAY-…`), reviews, 1 open dispute, 3 support tickets, notifications, system settings, storage facilities/inventory/bookings, transport provider/vehicles/bookings.

Provenance notes:
- These records are entirely fabricated for demonstration. Names, phone numbers (`90000000xx`), GST numbers (if any), order numbers (`HA-DEMO-…`), ticket content and reviews are synthetic.
- Listing images reference Unsplash URLs (`images.unsplash.com/photo-…`) embedded in seed data for demo cards. Their licensing was not independently re-verified in this session; Unsplash images are subject to the Unsplash License. For production, replace with owned/licensed imagery. (Product image uploads are stored locally in `backend/uploads/`.)
- Mock payments explicitly state `is_mock=True` and "No real money moved"; no payment provider is integrated.

## 3. Price history dataset (synthetic)

| Property | Value |
| --- | --- |
| Table | `price_records` |
| Rows | 5,040 |
| Structure | 12 crops × 4 markets × ~105 weekly observations covering the last ~730 days (weekly step) |
| Fields | `crop_id`, `market_name`, `market_state`, `market_district`, `price_date`, `min_price`, `modal_price`, `max_price`, `arrivals_tonnes`, `unit`, `source`, `data_kind`, `is_demo`, timestamps |
| Source label | `source = "synthetic_demo"` for all seeded rows; `data_kind = "historical"`; `is_demo = 1` |
| Generation | Deterministic-style synthetic series in `seed.py` (base price per crop, seasonal component, noise, arrivals) — **not real market prices** |
| Update cadence | None. No scheduler, scraper, or importer exists. Data changes only by reseeding or manual DB edits |
| License | Original generated demo data; no third-party dataset ingested |

### What is NOT implemented
- No Agmarknet, eNAM, UPAg, state mandi board, or other live price ingestion (API, CSV or scraper). The `/api/ai/price-sources` endpoint and `price_ml.py` docstring explicitly state this. (The earlier project documentation referenced `scripts/import_agmarknet.py`; no such importer exists in the repository and the reference was removed.)
- No verified real dataset, no train/test dataset artifact, and no benchmark claim against real data.
- No live demand/order-book or arrival data beyond synthetic arrivals.

## 4. Predictions and derived analytics

| Output | Method | Provenance / label | Limitations |
| --- | --- | --- | --- |
| Price forecast | `ridge_seasonal_v1`: `StandardScaler` + `Ridge(alpha=1.0)` on linear time + Fourier seasonal features; time-ordered train/test split (~20% test); metrics MAE/RMSE/MAPE; 80% interval from residual std; refit on full series for projection | Response includes `model`, `metrics`, `data_source`, `source_note`, `confidence_note`, `is_demo`; UI labels "Synthetic demo data" and "estimate, not guaranteed price" | Fitted on synthetic weekly series only. Metrics measure fit to synthetic patterns, **not real-world accuracy**. Not financial advice; MAPE reported only where actuals are non-zero |
| Demand forecast | Same Ridge approach applied to `arrivals_tonnes` as a supply/demand proxy | `confidence_note` states arrivals are a proxy, not confirmed demand; API only | Not validated against actual demand/orders; no UI |
| Price comparison | Latest observations per market from `price_records` within window | Carries source and date | Reflects synthetic data only |
| Selling recommendation | Price band anchored on forecast/history + active peer listings, with reasons and disclaimer | `reasons[]`, `disclaimer`, `data_source` | Decision support only; not a guaranteed sale price |
| Surplus analytics | SQL aggregations over `surplus_alerts` and `produce_listings` (quantities, values at discounted/original prices, urgency buckets, spoilage-risk heuristic `age_days / shelf_life_days ≥ 0.6`, monthly trend) | `note` field + section disclaimer; computed live from DB | Spoilage-risk is a simple heuristic using demo shelf-life values, not measured spoilage. "Value at risk" is computed from recorded prices, not realized losses. Does not claim "waste saved" |
| Buyer matching | Deterministic weighted rules over buyer profiles, listing data, prior completed orders and reviews | `weights`, per-factor scores, `reasons[]`, `excluded[]`, `scale`, `method` | Rule-based; quality depends on completeness of buyer/farmer profile data. Missing data scored neutrally and explained |

## 5. External services / adapters

| Integration | Status |
| --- | --- |
| Payment gateway | Not integrated. Mock gateway only (`MOCK-…` refs, `is_mock=true`) |
| Email / SMS / WhatsApp | Not integrated. Password reset in development returns `dev_reset_token` in the API response; no messages are sent |
| Hugging Face Inference (assistant polishing) | Optional adapter code path exists in `assistant.py`; **not configured/verified** in this session (`HF_API_TOKEN`/`HF_MODEL_ID` empty). Deterministic grounded assistant is used |
| S3 / object storage | Config fields exist (`STORAGE_BACKEND`, S3 vars) but only local disk uploads are implemented |
| Live mandi / Agmarknet / eNAM | Not implemented |
| Maps/geocoding | Not integrated; coordinates are seeded or optional user-entered values; distance uses haversine on stored coordinates with district/state fallback |

## 6. Data handling rules applied
- Demo and synthetic data are labelled in API responses (`is_demo`, `source`, notices) and UI badges.
- No seeded metric is presented as verified real-world impact. Quantities such as "kg at risk" or "completed order value" are derived from stored rows and labeled demo-backed where seeded.
- If real data is added later: require documented source, license/usage permission, observation date/unit/market/crop/source fields per record, separation from demo rows, and re-evaluation of forecasts on a time-ordered split before reporting accuracy.
