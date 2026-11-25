"""Preventive Maintenance (PM) Schedules API router."""

from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.database import db_session
from app.routers.work_orders import _generate_wo_number
from app.schemas import PMPlanCreate, PMPlanUpdate

router = APIRouter(prefix="/api/pm-plans", tags=["PM Plans"])

FREQUENCY_DAYS = {
    "Daily": 1,
    "Weekly": 7,
    "Bi-Weekly": 14,
    "Monthly": 30,
    "Quarterly": 90,
    "Semi-Annual": 180,
    "Annual": 365,
    "Custom": 30,
}


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _generate_pm_code(conn: sqlite3.Connection) -> str:
    row = conn.execute(
        "SELECT pm_code FROM pm_plans WHERE pm_code LIKE 'PM-%' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    next_seq = 1
    if row:
        try:
            next_seq = int(row["pm_code"].split("-")[-1]) + 1
        except (ValueError, IndexError):
            next_seq = conn.execute("SELECT COUNT(*) FROM pm_plans").fetchone()[0] + 1
    while True:
        candidate = f"PM-{next_seq:03d}"
        if not conn.execute(
            "SELECT 1 FROM pm_plans WHERE pm_code = ?", (candidate,)
        ).fetchone():
            return candidate
        next_seq += 1


def _hydrate_pm(row: sqlite3.Row) -> dict:
    item = dict(row)
    item["is_active"] = bool(item.get("is_active", 1))
    try:
        item["checklist"] = json.loads(item.get("checklist") or "[]")
    except json.JSONDecodeError:
        item["checklist"] = []

    today = date.today()
    try:
        due = date.fromisoformat(item["next_due_date"])
        delta = (due - today).days
    except (ValueError, TypeError):
        delta = 0

    item["days_until_due"] = delta
    if not item["is_active"]:
        item["due_status"] = "inactive"
    elif delta < 0:
        item["due_status"] = "overdue"
    elif delta <= 7:
        item["due_status"] = "due_soon"
    else:
        item["due_status"] = "scheduled"
    return item


@router.get("")
def list_pm_plans(
    search: Optional[str] = Query(default=None),
    asset_id: Optional[int] = Query(default=None),
    frequency: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None),
) -> list[dict]:
    """List PM schedules with computed due status and linked asset info."""
    conditions: list[str] = []
    params: list[object] = []

    if search:
        like = f"%{search.strip()}%"
        conditions.append(
            "(p.pm_code LIKE ? OR p.title LIKE ? OR p.title_th LIKE ? "
            "OR p.assigned_to LIKE ? OR a.asset_code LIKE ? OR a.name LIKE ?)"
        )
        params.extend([like, like, like, like, like, like])
    if asset_id:
        conditions.append("p.asset_id = ?")
        params.append(asset_id)
    if frequency:
        conditions.append("p.frequency = ?")
        params.append(frequency)

    today_str = date.today().isoformat()
    soon_str = (date.today() + timedelta(days=7)).isoformat()
    if status_filter == "overdue":
        conditions.append("p.is_active = 1 AND p.next_due_date < ?")
        params.append(today_str)
    elif status_filter == "due_soon":
        conditions.append("p.is_active = 1 AND p.next_due_date >= ? AND p.next_due_date <= ?")
        params.extend([today_str, soon_str])
    elif status_filter == "active":
        conditions.append("p.is_active = 1")
    elif status_filter == "inactive":
        conditions.append("p.is_active = 0")

    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    query = f"""
        SELECT
            p.*,
            a.asset_code,
            a.name AS asset_name,
            a.name_th AS asset_name_th,
            a.location AS asset_location,
            COALESCE((
                SELECT COUNT(*) FROM work_orders w
                WHERE w.pm_plan_id = p.id AND w.status IN ('Open', 'In Progress', 'Waiting Parts')
            ), 0) AS active_wo_count
        FROM pm_plans p
        JOIN assets a ON a.id = p.asset_id
        {where_sql}
        ORDER BY p.is_active DESC, p.next_due_date ASC
    """
    with db_session() as conn:
        rows = conn.execute(query, params).fetchall()
        return [_hydrate_pm(r) for r in rows]


@router.post("", status_code=201)
def create_pm_plan(payload: PMPlanCreate) -> dict:
    """Create a recurring preventive maintenance schedule."""
    now = _now()
    with db_session() as conn:
        asset = conn.execute(
            "SELECT id FROM assets WHERE id = ?", (payload.asset_id,)
        ).fetchone()
        if not asset:
            raise HTTPException(status_code=404, detail="Selected asset does not exist.")

        pm_code = (
            payload.pm_code.strip().upper()
            if payload.pm_code and payload.pm_code.strip()
            else _generate_pm_code(conn)
        )
        interval_days = payload.interval_days or FREQUENCY_DAYS.get(payload.frequency, 30)
        checklist_json = json.dumps([t.strip() for t in payload.checklist if t.strip()])

        try:
            cur = conn.execute(
                """
                INSERT INTO pm_plans (
                    pm_code, title, title_th, asset_id, frequency, interval_days,
                    checklist, assigned_to, priority, estimated_hours,
                    last_completed_date, next_due_date, is_active, notes,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pm_code, payload.title.strip(), payload.title_th.strip(),
                    payload.asset_id, payload.frequency, interval_days,
                    checklist_json, payload.assigned_to.strip(), payload.priority,
                    payload.estimated_hours, payload.last_completed_date.strip(),
                    payload.next_due_date.strip(), 1 if payload.is_active else 0,
                    payload.notes.strip(), now, now,
                ),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(
                status_code=409, detail=f"PM code '{pm_code}' already exists."
            )

        row = conn.execute(
            """
            SELECT p.*, a.asset_code, a.name AS asset_name, a.name_th AS asset_name_th,
                   a.location AS asset_location, 0 AS active_wo_count
            FROM pm_plans p
            JOIN assets a ON a.id = p.asset_id
            WHERE p.id = ?
            """,
            (cur.lastrowid,),
        ).fetchone()
        return _hydrate_pm(row)


@router.get("/{pm_id}")
def get_pm_plan(pm_id: int) -> dict:
    """Get a single PM schedule with its generated work order history."""
    with db_session() as conn:
        row = conn.execute(
            """
            SELECT p.*, a.asset_code, a.name AS asset_name, a.name_th AS asset_name_th,
                   a.location AS asset_location,
                   COALESCE((
                       SELECT COUNT(*) FROM work_orders w
                       WHERE w.pm_plan_id = p.id AND w.status IN ('Open', 'In Progress', 'Waiting Parts')
                   ), 0) AS active_wo_count
            FROM pm_plans p
            JOIN assets a ON a.id = p.asset_id
            WHERE p.id = ?
            """,
            (pm_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="PM plan not found.")

        pm = _hydrate_pm(row)
        wos = conn.execute(
            """
            SELECT id, wo_number, title, status, priority, due_date, completed_at, assigned_to
            FROM work_orders
            WHERE pm_plan_id = ?
            ORDER BY created_at DESC
            LIMIT 15
            """,
            (pm_id,),
        ).fetchall()
        pm["work_orders"] = [dict(w) for w in wos]
        return pm


@router.put("/{pm_id}")
def update_pm_plan(pm_id: int, payload: PMPlanUpdate) -> dict:
    """Update a PM schedule."""
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No fields provided to update.")

    if "pm_code" in updates and updates["pm_code"] is not None:
        updates["pm_code"] = updates["pm_code"].strip().upper()
    if "checklist" in updates and updates["checklist"] is not None:
        updates["checklist"] = json.dumps([t.strip() for t in updates["checklist"] if t.strip()])
    if "is_active" in updates and updates["is_active"] is not None:
        updates["is_active"] = 1 if updates["is_active"] else 0
    if "frequency" in updates and "interval_days" not in updates:
        updates["interval_days"] = FREQUENCY_DAYS.get(updates["frequency"], 30)

    for k in ("title", "title_th", "assigned_to", "last_completed_date", "next_due_date", "notes"):
        if k in updates and isinstance(updates[k], str):
            updates[k] = updates[k].strip()

    updates["updated_at"] = _now()
    set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
    values = list(updates.values()) + [pm_id]

    with db_session() as conn:
        existing = conn.execute("SELECT id FROM pm_plans WHERE id = ?", (pm_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="PM plan not found.")
        try:
            conn.execute(f"UPDATE pm_plans SET {set_clause} WHERE id = ?", values)
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="PM code already exists.")

        row = conn.execute(
            """
            SELECT p.*, a.asset_code, a.name AS asset_name, a.name_th AS asset_name_th,
                   a.location AS asset_location,
                   COALESCE((
                       SELECT COUNT(*) FROM work_orders w
                       WHERE w.pm_plan_id = p.id AND w.status IN ('Open', 'In Progress', 'Waiting Parts')
                   ), 0) AS active_wo_count
            FROM pm_plans p
            JOIN assets a ON a.id = p.asset_id
            WHERE p.id = ?
            """,
            (pm_id,),
        ).fetchone()
        return _hydrate_pm(row)


@router.delete("/{pm_id}")
def delete_pm_plan(pm_id: int) -> dict:
    """Delete a PM schedule (existing work orders keep their records with pm_plan_id=NULL)."""
    with db_session() as conn:
        existing = conn.execute(
            "SELECT pm_code FROM pm_plans WHERE id = ?", (pm_id,)
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="PM plan not found.")
        conn.execute("DELETE FROM pm_plans WHERE id = ?", (pm_id,))
        return {"deleted": True, "id": pm_id, "pm_code": existing["pm_code"]}


def _create_wo_for_pm(conn: sqlite3.Connection, pm: sqlite3.Row, advance_schedule: bool) -> dict:
    now = _now()
    wo_number = _generate_wo_number(conn)
    try:
        tasks = json.loads(pm["checklist"] or "[]")
    except json.JSONDecodeError:
        tasks = []
    wo_checklist = json.dumps([{"task": t, "done": False} for t in tasks])

    today = date.today()
    due_date = pm["next_due_date"] if pm["next_due_date"] >= today.isoformat() else today.isoformat()

    cur = conn.execute(
        """
        INSERT INTO work_orders (
            wo_number, title, description, asset_id, pm_plan_id,
            wo_type, priority, status, requester, assigned_to,
            due_date, started_at, completed_at, downtime_hours,
            labor_hours, labor_rate, labor_cost, parts_cost,
            failure_code, root_cause, resolution, checklist,
            created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, 'Preventive', ?, 'Open', 'PM Scheduler', ?, ?, '', '', 0.0, 0.0, 350.0, 0.0, 0.0, '', '', '', ?, ?, ?)
        """,
        (
            wo_number,
            f"[{pm['pm_code']}] {pm['title']}",
            pm["notes"] or f"Scheduled {pm['frequency']} preventive maintenance generated from {pm['pm_code']}.",
            pm["asset_id"],
            pm["id"],
            pm["priority"],
            pm["assigned_to"],
            due_date,
            wo_checklist,
            now,
            now,
        ),
    )

    if advance_schedule:
        try:
            base_due = max(today, date.fromisoformat(pm["next_due_date"]))
        except ValueError:
            base_due = today
        new_next_due = (base_due + timedelta(days=int(pm["interval_days"]))).isoformat()
        conn.execute(
            "UPDATE pm_plans SET next_due_date = ?, updated_at = ? WHERE id = ?",
            (new_next_due, now, pm["id"]),
        )

    return {
        "work_order_id": cur.lastrowid,
        "wo_number": wo_number,
        "pm_code": pm["pm_code"],
        "due_date": due_date,
    }


@router.post("/{pm_id}/generate-wo", status_code=201)
def generate_wo_from_pm(
    pm_id: int,
    advance_schedule: bool = Query(default=True),
) -> dict:
    """Generate a Preventive Maintenance Work Order from this PM schedule."""
    with db_session() as conn:
        pm = conn.execute("SELECT * FROM pm_plans WHERE id = ?", (pm_id,)).fetchone()
        if not pm:
            raise HTTPException(status_code=404, detail="PM plan not found.")
        return _create_wo_for_pm(conn, pm, advance_schedule=advance_schedule)


@router.post("/generate-due", status_code=201)
def generate_all_due_pms(days_ahead: int = Query(default=7, ge=0, le=90)) -> dict:
    """Bulk generate work orders for all active PM plans due within `days_ahead` days."""
    cutoff = (date.today() + timedelta(days=days_ahead)).isoformat()
    created: list[dict] = []
    with db_session() as conn:
        due_plans = conn.execute(
            """
            SELECT p.*
            FROM pm_plans p
            WHERE p.is_active = 1
              AND p.next_due_date <= ?
              AND NOT EXISTS (
                  SELECT 1 FROM work_orders w
                  WHERE w.pm_plan_id = p.id
                    AND w.status IN ('Open', 'In Progress', 'Waiting Parts')
              )
            ORDER BY p.next_due_date ASC
            """,
            (cutoff,),
        ).fetchall()
        for pm in due_plans:
            created.append(_create_wo_for_pm(conn, pm, advance_schedule=True))
    return {"generated_count": len(created), "work_orders": created}
