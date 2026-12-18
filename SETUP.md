# HarvestAI Setup & Run Guide

For feature scope and limitations see `README.md`; for API details see `docs/API_CONTRACT.md`.

## 1. Native local development

### Prerequisites

- Python 3.15 with a project virtual environment at `.venv`.
- Node.js + npm.
- Playwright Chromium for browser tests.

```powershell
# Recreate the Python environment only if missing
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

cd frontend
npm install
npx playwright install chromium
```

### Configuration

Local development works with SQLite defaults. For a shared environment, copy `.env.example` to `.env` and change at least `SECRET_KEY`, `DATABASE_URL` and `CORS_ORIGINS`.

```powershell
Copy-Item .env.example .env
```

Important variables:

| Variable | Default / purpose |
| --- | --- |
| `ENVIRONMENT` | `development`; production secret validation activates at `production` |
| `DEBUG` | `true`; must be explicitly true *and* non-production for `dev_reset_token` |
| `SECRET_KEY` | Insecure development fallback is rejected when `ENVIRONMENT=production`; use ≥32 random characters |
| `DATABASE_URL` | `sqlite:///./harvestai.db`; PostgreSQL example: `postgresql+psycopg2://harvestai:change-me@localhost:5432/harvestai` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT lifetime (1440 locally) |
| `RATE_LIMIT_ENABLED` | Enables middleware (default true) |
| `RATE_LIMIT_PER_MINUTE` | Per-IP/method/route sliding-window limit (120) |
| `AUTH_RATE_LIMIT_PER_MINUTE` | Per-IP/auth-endpoint limit for login/register/forgot/reset (20) |
| `SEED_ON_STARTUP`, `DEMO_DATA` | Seed/reference and labelled demo records (true locally) |
| `UPLOAD_DIR`, `MAX_UPLOAD_MB` | Local image directory and 5 MB limit |
| `CORS_ORIGINS` | Comma-separated frontend origins |

No real email, payment, GPS, market-data or LLM provider is included. `STORAGE_BACKEND=s3` remains unimplemented.

### Run

```powershell
# Terminal 1
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

- App: `http://127.0.0.1:5173/`
- API/OpenAPI: `http://127.0.0.1:8000/docs`
- Health: `http://127.0.0.1:8000/api/health`

All 11 seeded accounts use `Demo@1234`; see `README.md` for emails. Disable demo seeding/accounts outside evaluation.

## 2. Database migrations

Startup calls `app.db.migrations.migrate_database()`:

- Empty DB → `alembic upgrade head` creates the full schema.
- Existing pre-Alembic MVP DB → stamps baseline revision `769fd4c1c4dd`, then upgrades incrementally without deleting application data.
- DB already versioned → upgrades to head.

Useful commands from `backend/`:

```powershell
# Current revision / history
..\.venv\Scripts\python.exe -m alembic current
..\.venv\Scripts\python.exe -m alembic history

# Upgrade existing configured DATABASE_URL
..\.venv\Scripts\python.exe -m alembic upgrade head

# Only for a known pre-Alembic baseline DB with no alembic_version table
..\.venv\Scripts\python.exe -m alembic stamp 769fd4c1c4dd
..\.venv\Scripts\python.exe -m alembic upgrade head

# Generate a future revision after changing models (review the output carefully)
..\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "describe change"
```

`tests/test_migrations.py` verifies fresh initialization and a simulated legacy SQLite upgrade preserving a user/provider/vehicle. The actual local `backend/harvestai.db` was also upgraded in place with identical before/after application-row counts.

**PostgreSQL is configurable but was not run in this sprint.** Do not call it production-verified until migrations and booking transactions are exercised against a real instance.

To reset only the local demo DB, stop the backend, move `backend/harvestai.db` to a backup location, then restart; never use deletion as a migration strategy for data you need.

## 3. Tests

```powershell
# Backend: 63 tests, isolated SQLite DB
cd backend
..\.venv\Scripts\python.exe -m pytest tests -q

# Frontend type check and production build
cd frontend
npx tsc --noEmit
npm run build

# Six browser journeys; requires native servers on 8000/5173
npx playwright test
```

E2E covers storage capacity confirmation, transport registration-to-delivery, admin denial, notification read, and the original rescue/order/stock regression. No lint/format scripts or frontend unit-test runner are configured.

Dependency checks performed this sprint:

```powershell
# In an isolated temporary environment, not the application venv
python -m venv .audit-venv
.\.audit-venv\Scripts\python.exe -m pip install pip-audit
.\.audit-venv\Scripts\python.exe -m pip_audit -r backend\requirements.txt

cd frontend
npm audit
```

Both reported no known vulnerabilities. Remove `.audit-venv` after use; it is gitignored.

## 4. Docker / PostgreSQL

Files: `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`, `docker-compose.yml`.

```powershell
# Uses development defaults; change these for any shared environment
$env:SECRET_KEY = "replace-with-a-long-random-secret-key-1234567890"
$env:POSTGRES_PASSWORD = "replace-with-a-strong-database-password"
docker compose up --build -d
docker compose ps
```

Services and host mappings:

| Service | URL / port | Notes |
| --- | --- | --- |
| Frontend/nginx | `http://127.0.0.1:8080` | SPA fallback + `/api` and `/uploads` proxy |
| Backend | `http://127.0.0.1:8001/api/health` | Runs `alembic upgrade head` before uvicorn |
| PostgreSQL 16 | `127.0.0.1:5433` | Persistent `harvestai-postgres` volume |

Uploads persist in `harvestai-uploads`; PostgreSQL has a `pg_isready` healthcheck; backend/frontend have HTTP healthchecks and ordered dependencies. The native Windows Ollama installation is not containerized or required.

Verification status: `docker compose config --quiet` passed. The attempted `docker compose up --build -d` failed because the Docker Desktop Linux-engine pipe was unavailable. **Containers and PostgreSQL were not started/tested; treat deployment as unverified.** After starting Docker Desktop, run the commands above and smoke-test `/api/health`, login, facility booking and vehicle booking.

Stop without deleting data: `docker compose down`. The `-v` flag deletes persistent volumes and should only be used for intentionally disposable demo data.

## 5. Production considerations

- Use HTTPS at a trusted reverse proxy/load balancer; set `ENVIRONMENT=production`, `DEBUG=false`, a strong `SECRET_KEY`, production CORS origins and `DEMO_DATA=false`.
- The API adds `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, COOP and API CSP; HSTS is added in production or when `X-Forwarded-Proto=https` is supplied by a trusted proxy.
- Replace the per-process limiter with Redis/edge limiting for multiple workers. Add token refresh/revocation or secure cookie auth before handling sensitive production data.
- Verify PostgreSQL migrations and concurrent storage confirmations, schedule backups, restrict `/docs`, and use real email/payment/GPS providers only after separate integrations and tests.
