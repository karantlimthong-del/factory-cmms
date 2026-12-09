"""FactoryCore CMMS v2.0 — 7-Module Enterprise Industrial CMMS FastAPI Entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.database import init_db
from app.routers import (
    admin,
    assets,
    dashboard,
    pm_plans,
    spare_parts,
    work_orders,
    workforce,
)
from app.seed import seed_if_empty
from app.services.wideiot_service import mqtt_worker

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize 7-Module SQLite schema, bootstrap initial Admin, and start WideIOT MQTT subscriber if enabled."""
    init_db()
    seed_if_empty()
    mqtt_worker.reload_from_db()
    yield
    mqtt_worker.stop()


app = FastAPI(
    title="FactoryCore CMMS v2.0 — 7-Module Architecture",
    description=(
        "Enterprise Industrial CMMS implementing 7 Core Modules: "
        "(1) Asset & Location ISO 14224, (2) Work Order Hub & QR Requests, "
        "(3) PM & PdM Auto-Trigger Engine, (4) Multi-Warehouse Spare Parts & Tool Crib, "
        "(5) Workforce, Vendors & PTW/LOTO, (6) KPI Analytics, Andon TV Board & Excel Export, "
        "(7) RBAC Security, LINE Messaging, IIoT/MQTT & ERP Integration."
    ),
    version="2.0.0",
    lifespan=lifespan,
)

# Register all 7 module routers
app.include_router(assets.router)
app.include_router(work_orders.router)
app.include_router(pm_plans.router)
app.include_router(spare_parts.router)
app.include_router(workforce.router)
app.include_router(dashboard.router)
app.include_router(admin.router)

STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/health", tags=["Health"])
def health_check() -> dict:
    """Service liveness & architecture summary endpoint."""
    return {
        "status": "ok",
        "service": "FactoryCore CMMS",
        "version": "2.0.0",
        "modules": 7,
    }


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    """Serve the 7-Module bilingual TH/EN SPA (supports /?qr=ASSET_CODE and /?view=andon)."""
    return FileResponse(str(STATIC_DIR / "index.html"))
