"""Module 1: Asset & Location Management API (ISO 14224 Hierarchy, BOM, Meters, QR)."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response

from app.database import db_session
from app.schemas import (
    AssetBOMCreate,
    AssetCreate,
    AssetMeterCreate,
    AssetMeterReadingUpdate,
    AssetUpdate,
    LocationCreate,
)
from app.security import require_roles
from app.services.pm_engine import evaluate_all_triggers
from app.services.qr_service import generate_asset_qr_svg

router = APIRouter(tags=["Module 1: Assets & Locations"])


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _hydrate_asset_wideiot(item: dict) -> dict:
    item["wideiot_enabled"] = bool(item.get("wideiot_enabled", 0))
    try:
        item["wideiot_tag_map"] = json.loads(item.get("wideiot_tag_map") or "{}")
    except (json.JSONDecodeError, TypeError):
        item["wideiot_tag_map"] = {}
    try:
        item["wideiot_last_payload"] = json.loads(item.get("wideiot_last_payload") or "{}")
    except (json.JSONDecodeError, TypeError):
        item["wideiot_last_payload"] = {}
    return item


# ── Locations (Site -> Area -> Line) ──────────────────────────────────────────
@router.get("/api/locations")
def list_locations() -> list[dict]:
    """List all ISO 14224 locations with parent info and asset counts."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT l.*,
                   p.name AS parent_name,
                   p.location_code AS parent_code,
                   (SELECT COUNT(*) FROM assets a WHERE a.location_id = l.location_id) AS asset_count
            FROM locations l
            LEFT JOIN locations p ON p.location_id = l.parent_location_id
            ORDER BY
                CASE l.location_type WHEN 'Site' THEN 1 WHEN 'Area' THEN 2 ELSE 3 END,
                l.location_code ASC
            """
        ).fetchall()
        return [dict(r) for r in rows]


@router.post("/api/locations", status_code=201)
def create_location(
    payload: LocationCreate,
    _user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Create a Site, Area/Building, or Production Line location."""
    now = _now()
    with db_session() as conn:
        try:
            cur = conn.execute(
                """
                INSERT INTO locations (parent_location_id, location_code, location_type, name, name_th, cost_center, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.parent_location_id,
                    payload.location_code.strip().upper(),
                    payload.location_type,
                    payload.name.strip(),
                    payload.name_th.strip(),
                    payload.cost_center.strip().upper(),
                    now,
                ),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="Location code already exists.")
        row = conn.execute(
            "SELECT * FROM locations WHERE location_id = ?", (cur.lastrowid,)
        ).fetchone()
        return dict(row)


# ── Assets & ISO 14224 Tree ───────────────────────────────────────────────────
@router.get("/api/assets")
def list_assets(
    search: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    criticality: Optional[str] = Query(default=None),
    location_id: Optional[int] = Query(default=None),
    asset_level: Optional[str] = Query(default=None),
) -> list[dict]:
    """List assets enriched with location, cost center, parent asset, primary meter, and cost summary."""
    conditions: list[str] = []
    params: list[object] = []

    if search:
        like = f"%{search.strip()}%"
        conditions.append(
            "(a.asset_code LIKE ? OR a.name LIKE ? OR a.name_th LIKE ? "
            "OR l.name LIKE ? OR a.manufacturer LIKE ? OR a.serial_number LIKE ?)"
        )
        params.extend([like, like, like, like, like, like])
    if status:
        conditions.append("a.status = ?")
        params.append(status)
    if criticality:
        conditions.append("a.criticality = ?")
        params.append(criticality)
    if location_id:
        conditions.append("a.location_id = ?")
        params.append(location_id)
    if asset_level:
        conditions.append("a.asset_level = ?")
        params.append(asset_level)

    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    query = f"""
        SELECT
            a.*,
            l.location_code,
            l.name AS location_name,
            l.name_th AS location_name_th,
            l.cost_center,
            pa.asset_code AS parent_asset_code,
            (SELECT m.current_reading FROM asset_meters m WHERE m.asset_id = a.asset_id ORDER BY m.meter_id ASC LIMIT 1) AS primary_meter_val,
            (SELECT m.unit FROM asset_meters m WHERE m.asset_id = a.asset_id ORDER BY m.meter_id ASC LIMIT 1) AS primary_meter_unit,
            COALESCE((
                SELECT COUNT(*) FROM work_orders w
                WHERE w.asset_id = a.asset_id AND w.status NOT IN ('Completed', 'Closed')
            ), 0) AS open_wo_count,
            COALESCE((
                SELECT ROUND(SUM(w.labor_cost + w.parts_cost), 2)
                FROM work_orders w WHERE w.asset_id = a.asset_id
            ), 0.0) AS total_maintenance_cost,
            (SELECT COUNT(*) FROM asset_bom b WHERE b.asset_id = a.asset_id) AS bom_count
        FROM assets a
        JOIN locations l ON l.location_id = a.location_id
        LEFT JOIN assets pa ON pa.asset_id = a.parent_asset_id
        {where_sql}
        ORDER BY
            CASE a.status
                WHEN 'Breakdown' THEN 1
                WHEN 'Warning' THEN 2
                WHEN 'Under Maintenance' THEN 3
                WHEN 'Running' THEN 4
                ELSE 5
            END,
            a.criticality ASC,
            a.asset_code ASC
    """
    with db_session() as conn:
        rows = conn.execute(query, params).fetchall()
        return [_hydrate_asset_wideiot(dict(r)) for r in rows]


@router.get("/api/assets/hierarchy")
def get_asset_hierarchy() -> list[dict]:
    """Return full ISO 14224 recursive tree: Site -> Area -> Line -> Machine -> Sub-assembly -> Component."""
    with db_session() as conn:
        locs = [dict(r) for r in conn.execute("SELECT * FROM locations ORDER BY location_id ASC").fetchall()]
        assets = [dict(r) for r in conn.execute("SELECT * FROM assets ORDER BY asset_code ASC").fetchall()]

    asset_map = {a["asset_id"]: {**a, "children": []} for a in assets}
    root_assets_by_loc: dict[int, list[dict]] = {}
    for a in asset_map.values():
        pid = a.get("parent_asset_id")
        if pid and pid in asset_map:
            asset_map[pid]["children"].append(a)
        else:
            root_assets_by_loc.setdefault(a["location_id"], []).append(a)

    loc_map = {
        loc["location_id"]: {
            **loc,
            "children": [],
            "assets": root_assets_by_loc.get(loc["location_id"], []),
        }
        for loc in locs
    }
    roots: list[dict] = []
    for loc in loc_map.values():
        plid = loc.get("parent_location_id")
        if plid and plid in loc_map:
            loc_map[plid]["children"].append(loc)
        else:
            roots.append(loc)
    return roots


@router.get("/api/assets/by-code/{asset_code}")
def get_asset_by_code(asset_code: str) -> dict:
    """Public QR lookup endpoint for shop-floor scan-to-report."""
    with db_session() as conn:
        row = conn.execute(
            """
            SELECT a.*, l.name AS location_name, l.name_th AS location_name_th, l.cost_center
            FROM assets a
            JOIN locations l ON l.location_id = a.location_id
            WHERE UPPER(a.asset_code) = UPPER(?)
            """,
            (asset_code.strip(),),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Asset '{asset_code}' not found.")
        return dict(row)


@router.post("/api/assets", status_code=201)
def create_asset(
    payload: AssetCreate,
    _user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Register a new machine, sub-assembly, or component."""
    now = _now()
    code = payload.asset_code.strip().upper()
    with db_session() as conn:
        if not conn.execute("SELECT 1 FROM locations WHERE location_id = ?", (payload.location_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Location not found.")
        try:
            cur = conn.execute(
                """
                INSERT INTO assets (
                    asset_code, name, name_th, category, location_id, parent_asset_id,
                    asset_level, criticality, status, manufacturer, model, serial_number,
                    install_date, warranty_expiry, purchase_cost, qr_code, manual_url,
                    notes, wideiot_enabled, wideiot_gateway_id, wideiot_device_id,
                    wideiot_topic, wideiot_tag_map, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    code, payload.name.strip(), payload.name_th.strip(), payload.category.strip(),
                    payload.location_id, payload.parent_asset_id, payload.asset_level,
                    payload.criticality, payload.status, payload.manufacturer.strip(),
                    payload.model.strip(), payload.serial_number.strip(),
                    payload.install_date.strip(), payload.warranty_expiry.strip(),
                    payload.purchase_cost, f"/?qr={code}", payload.manual_url.strip(),
                    payload.notes.strip(),
                    1 if payload.wideiot_enabled else 0,
                    payload.wideiot_gateway_id.strip(),
                    payload.wideiot_device_id.strip(),
                    payload.wideiot_topic.strip(),
                    json.dumps(payload.wideiot_tag_map or {}, ensure_ascii=False),
                    now, now,
                ),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail=f"Asset code '{code}' already exists.")
        aid = cur.lastrowid
        # Auto-create default Run Hours meter for Machines
        if payload.asset_level == "Machine":
            conn.execute(
                "INSERT INTO asset_meters (asset_id, meter_type, current_reading, unit, updated_at) VALUES (?, 'Run Hours', 0.0, 'hrs', ?)",
                (aid, now),
            )
        row = conn.execute("SELECT * FROM assets WHERE asset_id = ?", (aid,)).fetchone()
        return _hydrate_asset_wideiot(dict(row))


@router.get("/api/assets/{asset_id}")
def get_asset(asset_id: int) -> dict:
    """Detailed asset dossier: specs, BOM, meters, sub-assemblies, PM schedules, WO history."""
    with db_session() as conn:
        row = conn.execute(
            """
            SELECT a.*, l.location_code, l.name AS location_name, l.name_th AS location_name_th,
                   l.cost_center, pa.asset_code AS parent_asset_code, pa.name AS parent_asset_name
            FROM assets a
            JOIN locations l ON l.location_id = a.location_id
            LEFT JOIN assets pa ON pa.asset_id = a.parent_asset_id
            WHERE a.asset_id = ?
            """,
            (asset_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Asset not found.")

        asset = _hydrate_asset_wideiot(dict(row))
        asset["children"] = [
            dict(r)
            for r in conn.execute(
                "SELECT asset_id, asset_code, name, name_th, asset_level, criticality, status FROM assets WHERE parent_asset_id = ?",
                (asset_id,),
            ).fetchall()
        ]
        asset["meters"] = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM asset_meters WHERE asset_id = ? ORDER BY meter_id ASC",
                (asset_id,),
            ).fetchall()
        ]
        asset["bom"] = [
            dict(r)
            for r in conn.execute(
                """
                SELECT b.bom_id, b.part_id, b.quantity_required, b.notes,
                       p.part_number, p.name AS part_name, p.name_th AS part_name_th,
                       p.uom, p.unit_cost,
                       COALESCE((SELECT SUM(ib.qty_available) FROM inventory_balances ib WHERE ib.part_id = p.part_id), 0) AS qty_available
                FROM asset_bom b
                JOIN parts p ON p.part_id = b.part_id
                WHERE b.asset_id = ?
                ORDER BY p.part_number ASC
                """,
                (asset_id,),
            ).fetchall()
        ]
        asset["work_orders"] = [
            dict(r)
            for r in conn.execute(
                """
                SELECT w.wo_id, w.wo_number, w.title, w.wo_type, w.priority, w.status,
                       w.due_date, ROUND(w.labor_cost + w.parts_cost, 2) AS total_cost,
                       t.full_name AS tech_name, w.created_at
                FROM work_orders w
                LEFT JOIN technicians t ON t.tech_id = w.assigned_tech_id
                WHERE w.asset_id = ?
                ORDER BY w.wo_id DESC LIMIT 20
                """,
                (asset_id,),
            ).fetchall()
        ]
        asset["pm_schedules"] = [
            dict(r)
            for r in conn.execute(
                """
                SELECT s.schedule_id, s.trigger_type, s.schedule_mode, s.interval_value,
                       s.interval_unit, s.next_due_date, s.next_due_meter, s.condition_threshold,
                       s.is_active, t.pm_code, t.title, t.title_th
                FROM pm_schedules s
                JOIN pm_templates t ON t.pm_id = s.pm_id
                WHERE s.asset_id = ?
                ORDER BY s.schedule_id ASC
                """,
                (asset_id,),
            ).fetchall()
        ]
        return asset


@router.get("/api/assets/{asset_id}/qr.svg")
def get_asset_qr_svg(asset_id: int, request: Request) -> Response:
    """Return a real scannable SVG QR Code pointing to the asset's quick-report URL."""
    with db_session() as conn:
        row = conn.execute(
            "SELECT asset_code FROM assets WHERE asset_id = ?", (asset_id,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Asset not found.")
    forwarded_proto = request.headers.get("x-forwarded-proto")
    base_url = str(request.base_url).rstrip("/")
    if forwarded_proto == "https" and base_url.startswith("http://"):
        base_url = "https://" + base_url[len("http://"):]
    qr_target = f"{base_url}/?qr={row['asset_code']}"
    svg = generate_asset_qr_svg(qr_target, scale=5)
    return Response(content=svg, media_type="image/svg+xml")


@router.put("/api/assets/{asset_id}")
def update_asset(
    asset_id: int,
    payload: AssetUpdate,
    _user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Update an existing asset."""
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No fields provided.")
    if "asset_code" in updates and updates["asset_code"]:
        code = updates["asset_code"].strip().upper()
        updates["asset_code"] = code
        updates["qr_code"] = f"/?qr={code}"
    if "wideiot_enabled" in updates and updates["wideiot_enabled"] is not None:
        updates["wideiot_enabled"] = 1 if updates["wideiot_enabled"] else 0
    if "wideiot_tag_map" in updates and updates["wideiot_tag_map"] is not None:
        updates["wideiot_tag_map"] = json.dumps(updates["wideiot_tag_map"], ensure_ascii=False)
    for k in ("wideiot_gateway_id", "wideiot_device_id", "wideiot_topic"):
        if k in updates and isinstance(updates[k], str):
            updates[k] = updates[k].strip()
    updates["updated_at"] = _now()

    set_sql = ", ".join(f"{k} = ?" for k in updates.keys())
    with db_session() as conn:
        if not conn.execute("SELECT 1 FROM assets WHERE asset_id = ?", (asset_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Asset not found.")
        try:
            conn.execute(f"UPDATE assets SET {set_sql} WHERE asset_id = ?", [*updates.values(), asset_id])
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="Asset code already exists.")
        return _hydrate_asset_wideiot(dict(conn.execute("SELECT * FROM assets WHERE asset_id = ?", (asset_id,)).fetchone()))


@router.delete("/api/assets/{asset_id}")
def delete_asset(
    asset_id: int,
    _user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Delete an asset."""
    with db_session() as conn:
        row = conn.execute("SELECT asset_code FROM assets WHERE asset_id = ?", (asset_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Asset not found.")
        conn.execute("DELETE FROM assets WHERE asset_id = ?", (asset_id,))
        return {"deleted": True, "asset_id": asset_id, "asset_code": row["asset_code"]}


# ── Asset BOM & Meters ────────────────────────────────────────────────────────
@router.post("/api/assets/{asset_id}/bom", status_code=201)
def add_asset_bom(
    asset_id: int,
    payload: AssetBOMCreate,
    _user: dict = Depends(require_roles("Admin", "Supervisor", "Storekeeper")),
) -> dict:
    """Add or update a spare part in an asset's Bill of Materials (BOM)."""
    with db_session() as conn:
        if not conn.execute("SELECT 1 FROM assets WHERE asset_id = ?", (asset_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Asset not found.")
        if not conn.execute("SELECT 1 FROM parts WHERE part_id = ?", (payload.part_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Part not found.")
        conn.execute(
            """
            INSERT INTO asset_bom (asset_id, part_id, quantity_required, notes)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(asset_id, part_id) DO UPDATE SET
                quantity_required = excluded.quantity_required,
                notes = excluded.notes
            """,
            (asset_id, payload.part_id, payload.quantity_required, payload.notes.strip()),
        )
        row = conn.execute(
            "SELECT * FROM asset_bom WHERE asset_id = ? AND part_id = ?",
            (asset_id, payload.part_id),
        ).fetchone()
        return dict(row)


@router.delete("/api/assets/{asset_id}/bom/{bom_id}")
def delete_asset_bom(
    asset_id: int,
    bom_id: int,
    _user: dict = Depends(require_roles("Admin", "Supervisor", "Storekeeper")),
) -> dict:
    """Remove an item from an asset BOM."""
    with db_session() as conn:
        cur = conn.execute(
            "DELETE FROM asset_bom WHERE bom_id = ? AND asset_id = ?", (bom_id, asset_id)
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="BOM item not found.")
        return {"deleted": True, "bom_id": bom_id}


@router.post("/api/assets/{asset_id}/meters", status_code=201)
def create_asset_meter(
    asset_id: int,
    payload: AssetMeterCreate,
    _user: dict = Depends(require_roles("Admin", "Supervisor", "Technician")),
) -> dict:
    """Attach a meter or sensor channel (Run Hours, Cycles, Vibration, Temp) to an asset."""
    now = _now()
    with db_session() as conn:
        if not conn.execute("SELECT 1 FROM assets WHERE asset_id = ?", (asset_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Asset not found.")
        cur = conn.execute(
            "INSERT INTO asset_meters (asset_id, meter_type, current_reading, unit, updated_at) VALUES (?, ?, ?, ?, ?)",
            (asset_id, payload.meter_type.strip(), payload.current_reading, payload.unit.strip(), now),
        )
        return dict(conn.execute("SELECT * FROM asset_meters WHERE meter_id = ?", (cur.lastrowid,)).fetchone())


@router.patch("/api/assets/meters/{meter_id}")
def update_asset_meter_reading(
    meter_id: int,
    payload: AssetMeterReadingUpdate,
    _user: dict = Depends(require_roles("Admin", "Supervisor", "Technician")),
) -> dict:
    """Update meter reading and automatically evaluate Meter-based & Condition-based PdM schedules."""
    now = _now()
    with db_session() as conn:
        m = conn.execute("SELECT * FROM asset_meters WHERE meter_id = ?", (meter_id,)).fetchone()
        if not m:
            raise HTTPException(status_code=404, detail="Meter not found.")
        conn.execute(
            "UPDATE asset_meters SET current_reading = ?, updated_at = ? WHERE meter_id = ?",
            (payload.current_reading, now, meter_id),
        )
        triggered = evaluate_all_triggers(conn, asset_id=m["asset_id"])
        updated = dict(conn.execute("SELECT * FROM asset_meters WHERE meter_id = ?", (meter_id,)).fetchone())
        updated["triggered_work_orders"] = triggered
        return updated
