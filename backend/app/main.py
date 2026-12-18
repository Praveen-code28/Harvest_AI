"""HarvestAI FastAPI application entrypoint.

Run from the ``backend`` directory:

    uvicorn app.main:app --reload --port 8000
"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

import app.models  # noqa: F401  (registers every SQLAlchemy model on Base.metadata)
from app.api.routes import admin, ai, auth, catalog, listings, marketplace, surplus
from app.core.config import settings
from app.db.base import Base
from app.db.seed import seed_database
from app.db.session import SessionLocal, engine


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Create tables, optionally seed reference + demo data, then serve."""
    Base.metadata.create_all(bind=engine)
    if settings.SEED_ON_STARTUP:
        db = SessionLocal()
        try:
            seed_database(db)
        finally:
            db.close()
    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title="HarvestAI API",
    description="Post-harvest surplus rescue platform: farmers, buyers, matching and orders.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API = settings.API_PREFIX
app.include_router(admin.router, prefix=API)
app.include_router(auth.router, prefix=API)
app.include_router(catalog.router, prefix=API)
app.include_router(listings.router, prefix=API)
app.include_router(marketplace.router, prefix=API)
app.include_router(surplus.router, prefix=API)
app.include_router(ai.router, prefix=API)

_upload_dir = Path(settings.UPLOAD_DIR)
_upload_dir.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(_upload_dir)), name="uploads")


@app.get("/")
def read_root():
    return {"message": "Welcome to HarvestAI API", "docs": "/docs", "health": f"{API}/health"}


@app.get(f"{API}/health")
def health():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        database = "ok"
    except Exception as exc:  # pragma: no cover - surfaced as degraded status
        database = f"error: {exc.__class__.__name__}"
    return {
        "status": "ok" if database == "ok" else "degraded",
        "database": database,
        "environment": settings.ENVIRONMENT,
        "demo_data": settings.DEMO_DATA,
    }
