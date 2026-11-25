"""Assets (Equipment Registry) API router."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.database import db_session
from app.schemas import AssetCreate, AssetMeterUpdate, AssetUpdate

router = APIRouter(prefix="/api/assets", tags=["Assets"])


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


@router.get("")
def list_assets(
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    criticality: Optional[str] = Query(default=None),
) -> list[dict]:
    """List assets with aggregated work order and PM summary metrics."""
    conditions: list[str] = []
    params: list[object] = []

    if search:
        like = f"%{search.strip()}%"
        conditions.append(
            "(a.asset_code LIKE ? OR a.name LIKE ? OR a.name_th LIKE ? "
            "OR a.location LIKE ? OR a.manufacturer LIKE ? OR a.serial_number LIKE ?)"
        )
        params.extend([like, like, like, like, like, like])
    if category:
        conditions.append("a.category = ?")
        params.append(category)
    if status:
        conditions.append("a.status = ?")
        params.append(status)
    if criticality:
        conditions.append("a.criticality = ?")
        params.append(criticality)

    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    query = f"""
        SELECT
            a.*,
            COALESCE((
                SELECT COUNT(*) FROM work_orders w
                WHERE w.asset_id = a.id AND w.status IN ('Open', 'In Progress', 'Waiting Parts')
            ), 0) AS open_wo_count,
            COALESCE((
                SELECT COUNT(*) FROM work_orders w WHERE w.asset_id = a.id
            ), 0) AS total_wo_count,
            COALESCE((
                SELECT ROUND(SUM(w.labor_cost + w.parts_cost), 2)
                FROM work_orders w WHERE w.asset_id = a.id
            ), 0.0) AS total_maintenance_cost,
            (
                SELECT MIN(p.next_due_date) FROM pm_plans p
                WHERE p.asset_id = a.id AND p.is_active = 1
            ) AS next_pm_due
        FROM assets a
        {where_sql}
        ORDER BY
            CASE a.status
                WHEN 'Breakdown' THEN 1
                WHEN 'Warning' THEN 2
                WHEN 'Under Maintenance' THEN 3
                WHEN 'Running' THEN 4
                ELSE 5
            END,
            a.asset_code ASC
    """
    with db_session() as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


@router.post("", status_code=201)
def create_asset(payload: AssetCreate) -> dict:
    """Register a new industrial asset."""
    now = _now()
    with db_session() as conn:
        try:
            cur = conn.execute(
                """
                INSERT INTO assets (
                    asset_code, name, name_th, category, location, department,
                    manufacturer, model, serial_number, install_date, warranty_expiry,
                    criticality, status, runtime_hours, purchase_cost, notes,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.asset_code.strip().upper(),
                    payload.name.strip(),
                    payload.name_th.strip(),
                    payload.category,
                    payload.location.strip(),
                    payload.department.strip(),
                    payload.manufacturer.strip(),
                    payload.model.strip(),
                    payload.serial_number.strip(),
                    payload.install_date.strip(),
                    payload.warranty_expiry.strip(),
                    payload.criticality,
                    payload.status,
                    payload.runtime_hours,
                    payload.purchase_cost,
                    payload.notes.strip(),
                    now,
                    now,
                ),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(
                status_code=409,
                detail=f"Asset code '{payload.asset_code}' already exists.",
            )
        row = conn.execute("SELECT * FROM assets WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


@router.get("/{asset_id}")
def get_asset(asset_id: int) -> dict:
    """Fetch a single asset with maintenance history, PM plans, and cost summary."""
    with db_session() as conn:
        row = conn.execute("SELECT * FROM assets WHERE id = ?", (asset_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Asset not found.")

        asset = dict(row)
        wos = conn.execute(
            """
            SELECT id, wo_number, title, wo_type, priority, status,
                   assigned_to, due_date, downtime_hours,
                   ROUND(labor_cost + parts_cost, 2) AS total_cost,
                   created_at, completed_at
            FROM work_orders
            WHERE asset_id = ?
            ORDER BY created_at DESC
            LIMIT 25
            """,
            (asset_id,),
        ).fetchall()

        pms = conn.execute(
            """
            SELECT id, pm_code, title, title_th, frequency, interval_days,
                   assigned_to, priority, last_completed_date, next_due_date, is_active
            FROM pm_plans
            WHERE asset_id = ?
            ORDER BY next_due_date ASC
            """,
            (asset_id,),
        ).fetchall()

        summary = conn.execute(
            """
            SELECT
                COUNT(*) AS total_wos,
                COALESCE(ROUND(SUM(labor_cost), 2), 0.0) AS total_labor_cost,
                COALESCE(ROUND(SUM(parts_cost), 2), 0.0) AS total_parts_cost,
                COALESCE(ROUND(SUM(downtime_hours), 2), 0.0) AS total_downtime_hours
            FROM work_orders
            WHERE asset_id = ?
            """,
            (asset_id,),
        ).fetchone()

        asset["work_orders"] = [dict(w) for w in wos]
        asset["pm_plans"] = [dict(p) for p in pms]
        asset["summary"] = dict(summary)
        return asset


@router.put("/{asset_id}")
def update_asset(asset_id: int, payload: AssetUpdate) -> dict:
    """Update an existing asset."""
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No fields provided to update.")

    if "asset_code" in updates and updates["asset_code"] is not None:
        updates["asset_code"] = updates["asset_code"].strip().upper()

    for key in (
        "name", "name_th", "location", "department", "manufacturer",
        "model", "serial_number", "install_date", "warranty_expiry", "notes",
    ):
        if key in updates and isinstance(updates[key], str):
            updates[key] = updates[key].strip()

    updates["updated_at"] = _now()

    set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
    values = list(updates.values()) + [asset_id]

    with db_session() as conn:
        existing = conn.execute("SELECT id FROM assets WHERE id = ?", (asset_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Asset not found.")
        try:
            conn.execute(f"UPDATE assets SET {set_clause} WHERE id = ?", values)
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="Asset code already exists.")

        row = conn.execute("SELECT * FROM assets WHERE id = ?", (asset_id,)).fetchone()
        return dict(row)


@router.patch("/{asset_id}/meter")
def update_asset_meter(asset_id: int, payload: AssetMeterUpdate) -> dict:
    """Quickly update runtime operating hours for an asset."""
    with db_session() as conn:
        existing = conn.execute("SELECT id FROM assets WHERE id = ?", (asset_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Asset not found.")
        conn.execute(
            "UPDATE assets SET runtime_hours = ?, updated_at = ? WHERE id = ?",
            (payload.runtime_hours, _now(), asset_id),
        )
        row = conn.execute("SELECT * FROM assets WHERE id = ?", (asset_id,)).fetchone()
        return dict(row)


@router.delete("/{asset_id}")
def delete_asset(asset_id: int) -> dict:
    """Delete an asset and its cascaded maintenance records."""
    with db_session() as conn:
        existing = conn.execute(
            "SELECT asset_code FROM assets WHERE id = ?", (asset_id,)
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Asset not found.")
        conn.execute("DELETE FROM assets WHERE id = ?", (asset_id,))
        return {"deleted": True, "id": asset_id, "asset_code": existing["asset_code"]}
