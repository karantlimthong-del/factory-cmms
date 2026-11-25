"""FactoryCore CMMS FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.database import init_db
from app.routers import assets, dashboard, pm_plans, spare_parts, work_orders
from app.seed import seed_if_empty

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite schema and populate realistic industrial demo data if empty."""
    init_db()
    seed_if_empty()
    yield


app = FastAPI(
    title="FactoryCore CMMS API",
    description="Industrial Computerized Maintenance Management System (REST API)",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(dashboard.router)
app.include_router(assets.router)
app.include_router(work_orders.router)
app.include_router(pm_plans.router)
app.include_router(spare_parts.router)

STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/health", tags=["Health"])
def health_check() -> dict:
    """Service liveness endpoint."""
    return {"status": "ok", "service": "FactoryCore CMMS", "version": "1.0.0"}


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    """Serve the bilingual TH/EN Single Page Application."""
    return FileResponse(str(STATIC_DIR / "index.html"))
