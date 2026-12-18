---
name: FastAPI Backend Engineering
description: Use when implementing or reviewing HarvestAI FastAPI endpoints, Pydantic schemas, SQLAlchemy models, migrations, authentication or backend business rules.
---
# FastAPI Backend Engineering

1. Inspect current patterns and versions before choosing APIs or dependencies. Use Context7 for current official documentation when needed.
2. Separate routers, schemas, models, services and persistence. Keep business rules out of route handlers.
3. Enforce authentication and role authorization on every protected backend operation. Do not rely on frontend visibility.
4. Validate crop, quantity, unit, price, harvest/urgency timestamps, location and ownership. Normalize units explicitly; do not compare unlike units.
5. Model order transitions as an allow-listed state machine. Use database transactions and concurrency-safe updates for stock and order changes.
6. Add migrations for schema changes; never rely on create-all in production.
7. Use hashed passwords, environment-based secrets, safe error messages and upload constraints.
8. Add tests for happy paths, invalid input, unauthorized role, ownership/IDOR, duplicate requests, insufficient stock and invalid transitions.
9. Return exact commands and test outcomes. Do not claim endpoints work without exercising them.
