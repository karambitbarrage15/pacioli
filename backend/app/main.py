from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api import auth, copilot, funds, ingest, recon, reports, risk
from app.core.config import get_settings
from app.core.db import engine, init_db

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Clearline API",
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
