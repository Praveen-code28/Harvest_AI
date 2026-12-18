# Repository Audit: HarvestAI

> **Status: external repository research is UNVERIFIED.** No third-party repository was fetched, verified or reused during this session. The previous version of this file listed licenses and "Reused/Adapted" integrations for eight projects without verified URLs, license files or code evidence; those entries have been retracted. See `docs/REPOSITORY_AUDIT.md` for the full corrected audit and verification plan.

## What was actually verified this session

- Git was initialized locally for this sprint. Baseline commit `623e113` was created before changes; current development branch is `feat/storage-transport-security`. No remote is configured and nothing was pushed.
- No external code, schemas or datasets were copied into HarvestAI.
- The implemented application is original code already present in the workspace plus the admin-overview slice and fixes documented in `docs/INITIAL_AUDIT.md` / `docs/PROJECT_STATUS.md`.
- External candidate names previously listed (Open Food Network, CropConnect, Farm2Market, KrishiMitra, Agri360, AgroGuard, ApnaAnaaj, Crop Price Predictor) remain **unverified**; no license claims about them are relied upon.
- Stack claims from the prior audit (shadcn/ui, Lucide, Recharts, XGBoost, PostgreSQL as active DB, Agmarknet/eNAM pipeline) were inaccurate. Actual stack: React 19 + Vite + TypeScript + Tailwind v4 (custom components, hand-written SVG chart); FastAPI + SQLAlchemy + SQLite default (PostgreSQL configurable, unverified); scikit-learn Ridge baseline on synthetic price data.

## Next verification steps (not yet performed)

1. Verify any candidate repository's exact URL, owner, license file and commit before reuse.
2. Record findings in `docs/REPOSITORY_AUDIT.md` with verification date.
3. Confirm data-source terms/licensing before implementing any real mandi price ingestion.
