import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select, text

from app.api import auth, copilot, funds, ingest, recon, reports, risk
from app.core.config import get_settings
from app.core.db import SessionLocal, engine, init_db

settings = get_settings()
_bootstrap_lock = threading.Lock()
_bootstrapped = False


def _ensure_bootstrapped() -> None:
    """Ensure schema, immutability triggers, and demo seed exist (serverless-safe)."""
    global _bootstrapped
    if _bootstrapped:
        return
    with _bootstrap_lock:
        if _bootstrapped:
            return
        init_db()
        if settings.demo_mode:
            from app.models.ledger import User
            from app.services.seed import seed_database

            db = SessionLocal()
            try:
                user_count = db.scalar(select(func.count(User.id))) or 0
            finally:
                db.close()
            if user_count == 0:
                seed_database(load_demo_trades=True, trades_per_fund=600)
        _bootstrapped = True


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if not _app.dependency_overrides:
        _ensure_bootstrapped()
    yield


app = FastAPI(
    title="Pacioli API",
    description="Portfolio Risk, Trade Reconciliation & Compliance Engine",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def bootstrap_middleware(request: Request, call_next):
    # Guarantees DB init & one-time demo seed even on serverless runtimes without lifespan hooks
    if not _bootstrapped and not app.dependency_overrides and request.url.path != "/api/v1/health":
        _ensure_bootstrapped()
    return await call_next(request)


@app.get("/", tags=["health"])
def root():
    return {
        "service": settings.app_name,
        "status": "ok",
        "health": "/api/v1/health",
        "docs": "/docs",
    }


@app.get("/api/v1/health", tags=["health"])
def health_check():
    db_status = "ok"
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:
        db_status = f"error: {exc}"
    return {
        "status": "ok" if db_status == "ok" else "degraded",
        "service": settings.app_name,
        "database": db_status,
        "broker": settings.broker_backend,
        "dialect": engine.dialect.name,
    }


app.include_router(auth.router, prefix="/api/v1")
app.include_router(funds.router, prefix="/api/v1")
app.include_router(ingest.router, prefix="/api/v1")
app.include_router(recon.router, prefix="/api/v1")
app.include_router(risk.router, prefix="/api/v1")
app.include_router(reports.router, prefix="/api/v1")
app.include_router(copilot.router, prefix="/api/v1")
