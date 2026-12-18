# Repository & License Audit — HarvestAI

Date: 2026-12-19 (updated after logistics/security sprint)

## 1. Verification status: nothing verified in this session

**No external open-source repository was identified, fetched, reused, or license-verified during this work session.** Context7 MCP was used only for official FastAPI middleware and Alembic migration documentation; it is documentation lookup, not code/repository reuse. A frontend subagent produced three logistics UI files before a network failure; those project-local files were reviewed and integrated. Consequently:

- No external repository URL/owner/license pair has been confirmed.
- No external code, schema, prompt, dataset or asset has been copied into HarvestAI.
- All HarvestAI implementation in this repository is original work created/integrated from the pre-existing project codebase and the master specification.

## 2. Candidate projects listed in prior documentation

The previous version of this audit named eight candidate projects and listed licenses and "Reused"/"Adapted" integration status for each. Those entries are **retracted as unsubstantiated** because they lacked exact repository URLs (for seven of eight), owner verification, license text inspection, and there is no evidence of code reuse in the codebase.

| Candidate named previously | Exact repository URL / owner | License | Verification status | Code reused? |
| --- | --- | --- | --- | --- |
| Open Food Network | URL previously listed: `https://github.com/openfoodfoundation/openfoodnetwork` — not fetched/verified this session | Previously listed as AGPL-3.0; **not verified** | **Unverified** | None |
| CropConnect | Not provided | Not verified | **Unverified** (generic name, likely ambiguous) | None |
| Farm2Market | Not provided | Not verified | **Unverified** (generic name, likely ambiguous) | None |
| KrishiMitra | Not provided | Not verified | **Unverified** | None |
| Agri360 | Not provided | Not verified | **Unverified** | None |
| AgroGuard | Not provided | Not verified | **Unverified** | None |
| ApnaAnaaj | Not provided | Not verified | **Unverified** | None |
| Crop Price Predictor | Not provided | Not verified | **Unverified** (generic name) | None |

For each, the prior document claimed MIT/Apache-2.0 (or AGPL-3.0 for Open Food Network) and claimed workflows were "reused/adapted". Without repository verification or license files, those claims are withdrawn. Workflows present in HarvestAI (listings, purchase requests, orders, matching, surplus alerts, order lifecycle) were designed from the product specification and generally known agricultural marketplace patterns, not copied from the above projects.

## 3. Architecture claims corrected

The previous root audit claimed the following stack/components that are **not** present in the repository:

- **shadcn/ui, Lucide, Recharts** — not dependencies; the frontend uses custom React components, Tailwind CSS v4, and a hand-written SVG chart.
- **XGBoost** — not in requirements; forecasting uses scikit-learn `Ridge`.
- **PostgreSQL as the active database** — local default is SQLite (`backend/harvestai.db`); PostgreSQL is supported by configuration via SQLAlchemy/psycopg2 but was not run/verified this session.
- **Agmarknet/eNAM data pipeline** — no importer exists; price records are synthetic demo data (`source="synthetic_demo"`).

See `docs/DATA_SOURCES.md`, `docs/ARCHITECTURE.md`, and `docs/PROJECT_STATUS.md` for the actual implementation.

## 4. Recommendations

1. If external repositories are to be reused or cited, run a dedicated verification pass (repository-auditor or manual): confirm exact URL, owner, default branch commit, license file/text, dependencies, security posture and maintenance status; record findings here with dates.
2. Do not copy AGPL or other copyleft code into this codebase without an explicit licensing decision; preserve notices for any permissively licensed code reused in the future.
3. For real market data (e.g., Agmarknet/eNAM/UPAg), verify source terms/licensing and attribution requirements before writing any importer, and keep real observations separate from synthetic demo rows.
4. Re-run this audit whenever a new dependency, asset (e.g., external images), dataset, or external integration is added.

## 5. Current direct dependency licenses (informational, not legal advice)

Backend (`backend/requirements.txt`): FastAPI (MIT), Uvicorn (BSD-3-Clause), SQLAlchemy (MIT), psycopg2-binary (LGPL with exceptions), Pydantic / pydantic-settings (MIT), PyJWT (MIT), bcrypt (Apache-2.0), python-multipart (Apache-2.0), Alembic (MIT), pandas (BSD-3-Clause), NumPy (BSD-3-Clause), scikit-learn (BSD-3-Clause), joblib (BSD-3-Clause), httpx (BSD-3-Clause), pytest (MIT). These are widely used permissive/LGPL-exception packages; verify exact license texts in the installed distributions and packaging implications (especially dynamic linking/LGPL obligations for psycopg2) before distribution. Frontend (`frontend/package.json`): React, React DOM, React Router, Vite, TypeScript, Tailwind CSS, @playwright/test — each under its respective open-source license (MIT/Apache/BSD-style); consult `node_modules/*/LICENSE` for authoritative texts. Seed data references Unsplash-hosted image URLs; those images are subject to the Unsplash License and were not individually verified.
