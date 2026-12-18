# HarvestAI Setup & Run Guide

This file replaces the earlier OpenCode starter-pack text with application setup instructions. For the full overview, features, demo accounts and limitations see `README.md`.

## Prerequisites

- Python 3.15 virtual environment at `.venv` (already present in this workspace). If missing:
  ```powershell
  python -m venv .venv
  .\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
  ```
- Node.js + npm (for Vite frontend).
- For E2E: Playwright Chromium (`cd frontend; npx playwright install chromium`).

## Configuration

Local demo works with built-in defaults (SQLite at `backend/harvestai.db`). For anything shared, copy `.env.example` to `.env` at the repository root and change `SECRET_KEY` (and `DATABASE_URL` if using PostgreSQL):

```powershell
Copy-Item .env.example .env
```

Notes:
- No email/SMS/payment/LLM provider is configured; payments are a labelled mock gateway and password reset returns a dev-only token because no email sender exists.
- `RATE_LIMIT_PER_MINUTE` / `AUTH_RATE_LIMIT_PER_MINUTE` are **not enforced** (no middleware).
- `STORAGE_BACKEND=s3` is **not implemented**; only local `uploads/` works.

## Run (two terminals)

Terminal 1 — backend:
```powershell
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Terminal 2 — frontend:
```powershell
cd frontend
npm install
npm run dev
```

- App: `http://127.0.0.1:5173/`
- API docs: `http://127.0.0.1:8000/docs`
- Health: `http://127.0.0.1:8000/api/health`

Vite proxies `/api` and `/uploads` to `127.0.0.1:8000`. First backend start creates tables and idempotently seeds reference + demo data.

## Demo accounts

Password for all 11 seeded accounts: `Demo@1234`. Emails: `admin@`, `farmer1@`, `farmer2@`, `farmer3@`, `fpo@`, `wholesaler@`, `retailer@`, `processor@`, `buyer@`, `storage@`, `transport@` — all `@harvestai.demo`. Login and home pages show one-click sign-in buttons via `GET /api/auth/demo-accounts`.

## Reset demo data

Stop backend, delete `backend/harvestai.db`, restart backend. This clears E2E-created demo runs and reseeds seed data.

## Tests & checks

```powershell
# Backend tests (35 passing) — uses isolated test DB
cd backend
..\.venv\Scripts\python.exe -m pytest tests -q -p no:warnings

# Frontend type check + production build
cd frontend
npx tsc --noEmit
npm run build

# Playwright E2E (2 passing) — requires backend:8000 and frontend:5173 running
cd frontend
npx playwright test
```

No lint/format scripts are configured. `docker-compose.yml` is an empty placeholder; Docker is not used. The workspace is not a Git repository.

## Documentation index

- `README.md` — overview, features, commands, limitations
- `docs/ARCHITECTURE.md`, `docs/API_CONTRACT.md`, `docs/DECISIONS.md`, `docs/DATA_SOURCES.md`, `docs/SECURITY_NOTES.md`, `docs/DEMO_SCRIPT.md`, `docs/PROJECT_STATUS.md`, `docs/INITIAL_AUDIT.md`, `docs/REPOSITORY_AUDIT.md`
- `docs/HARVESTAI_OPENCODE_MASTER_PROMPT.md` — master specification
- `AGENTS.md` — project rules
