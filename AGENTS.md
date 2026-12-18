# HARVESTAI — Project Instructions

## Product goal
Build one integrated post-harvest loss reduction platform. The first demonstrable outcome is to help a farmer list a perishable produce lot, help buyers discover and request it, and help the farmer choose a viable next step before quality deteriorates.

## Hackathon priority
The 55-route master specification is the long-term product target, not the first implementation milestone. Do not generate 55 shallow pages before a working end-to-end flow. First deliver a reliable vertical slice:
1. Farmer creates a produce lot (crop, quantity/unit, quality, harvest date, urgency/best-before estimate, asking price and pickup location).
2. Buyer searches and filters available produce and sends a purchase request.
3. Farmer accepts/rejects; order status moves through a validated lifecycle.
4. Matching ranks candidate buyers using explainable rules (crop, quantity, distance, price, quality and urgency).
5. A surplus/rescue view highlights at-risk lots and suggests a buyer, storage or processing route only when supporting data exists.
6. Admin can see database-backed activity and a clear demo-data label.

After this flow works, expand into storage, transport, analytics and the remaining routes. Preserve the 55-route target in the backlog/status file; never claim it is complete prematurely.

## Source and truth rules
- Never invent GitHub repository URLs, repository owners, licenses, API availability, market prices, forecasts, business metrics or successful integrations.
- For each external repository, verify the exact URL, owner, license, dependencies and relevant code before recommending reuse. If identity or license is unclear, mark it unverified and implement independently.
- Preserve required notices. Do not copy source code until license compatibility is reviewed.
- Label seed/demo data visibly. Keep demo data separate from live or verified data.
- Every price observation must carry source, market, crop, date, unit and status (historical/current/predicted).
- Predictions are estimates, not guaranteed prices. Do not train or report model quality without a documented dataset and valid evaluation split.
- Do not generate fake AI chat answers. Use grounded rule-based responses or clearly labelled demo adapters until a real provider is configured.

## Architecture boundaries
- Frontend: React + Vite + TypeScript. Keep reusable UI and typed API client separate from page composition.
- Backend: FastAPI + Pydantic + SQLAlchemy. Keep route handlers thin; put business rules in services.
- Data: PostgreSQL as primary database; SQLite only for explicitly supported local/test mode. Use migrations for schema changes.
- ML: keep matching/forecasting logic in a separate service/module with deterministic tests and explicit data provenance.
- Shared API contract: document request/response schemas before frontend and backend work proceeds in parallel. Do not change shared contracts unilaterally; propose changes to the lead agent first.
- Configuration and secrets belong in environment variables. Never commit real .env files, tokens or credentials.

## Collaboration rules
- The lead agent owns architecture, shared contracts, integration, merges and status reporting.
- Each coding subagent must state its exact owned paths before editing and must not edit outside them.
- Do not have two agents edit the same files or shared API schema concurrently.
- Research, product review and QA review should be read-only unless the lead explicitly assigns a test-only implementation task.
- Before parallel coding, create separate worktrees or assign disjoint directories. If isolation is unavailable, work serially.
- Subagents return: files inspected/changed, decisions, commands run, test results, blockers and assumptions.

## Quality gates
- Implement real loading, empty, error and success states; no dead buttons or placeholder routes presented as complete.
- Enforce role authorization on the backend, not only by hiding frontend controls.
- Validate quantity, units, timestamps, location, price and order transitions.
- Add tests for every critical business rule and API workflow.
- Run formatter/linter, type checks, backend tests, frontend tests and production builds relevant to the changed areas.
- Update README.md, REPOSITORY_AUDIT.md and PROJECT_STATUS.md when applicable.
- Never report a test as passing unless it was actually executed; include command and result.

## Delivery rule
Work in small, reviewable vertical slices. At the end of each slice, show what works, what does not, exact files changed, tests run and the next highest-value task. Do not silently drop requirements from the master prompt; classify each as MVP, post-MVP or blocked and track it in PROJECT_STATUS.md.

## Current implemented slice (updated 2026-12-19)
- In addition to the rescue workflow, the app now includes storage provider/facility management and capacity-safe storage bookings (`/api/storage`, `/storage`, `/storage/provider`), transport provider/vehicle management and delivery event history (`/api/transport`, `/transport`, `/transport/provider`), private notifications (`/api/notifications`, bell + `/notifications`), and audited admin management/analytics (`/api/admin`, `/admin`).
- Storage confirmation uses conditional booking/facility updates in one transaction; capacity is held on confirm and released on cancellation/completion. Transport tracking is manual event history, not GPS.
- Alembic owns schema changes. `backend/app/db/migrations.py` upgrades fresh DBs and stamps/upgrades legacy pre-Alembic SQLite DBs without deleting application data. Do not reintroduce `create_all` as the production migration strategy.
- Current verified checks: 63 backend tests, TypeScript, production build and 6 Playwright tests. Docker Compose configuration exists but Docker/PostgreSQL runtime is unverified. See `docs/PROJECT_STATUS.md` for the current 36 Built / 10 Partial / 9 Not built matrix.
