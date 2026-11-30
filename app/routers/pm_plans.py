"""Module 3: PM Templates, Multi-Trigger Scheduling (Time/Meter/Condition), Calendar & Load Leveling."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.database import db_session
from app.schemas import PMScheduleCreate, PMScheduleUpdate, PMTemplateCreate
from app.security import require_roles
from app.services.pm_engine import create_wo_from_schedule, evaluate_all_triggers

router = APIRouter(prefix="/api/pm", tags=["Module 3: PM & Scheduling"])


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _next_pm_code(conn: sqlite3.Connection) -> str:
    n = conn.execute("SELECT COUNT(*) FROM pm_templates").fetchone()[0] + 1
    while True:
        code = f"PM-TPL-{n:02d}"
        if not conn.execute("SELECT 1 FROM pm_templates WHERE pm_code = ?", (code,)).fetchone():
            return code
        n += 1


# ── PM Checklist Templates ────────────────────────────────────────────────────
@router.get("/templates")
def list_pm_templates() -> list[dict]:
    """List all PM Checklist Templates with their standard tasks."""
    with db_session() as conn:
        tpls = [dict(r) for r in conn.execute("SELECT * FROM pm_templates ORDER BY pm_id ASC").fetchall()]
        tasks = conn.execute("SELECT * FROM pm_template_tasks ORDER BY pm_id ASC, step_no ASC").fetchall()
        by_pm: dict[int, list[dict]] = {}
        for t in tasks:
            by_pm.setdefault(t["pm_id"], []).append(dict(t))
        for tpl in tpls:
            tpl["tasks"] = by_pm.get(tpl["pm_id"], [])
        return tpls


@router.post("/templates", status_code=201)
def create_pm_template(
    payload: PMTemplateCreate,
    _user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Create a reusable PM Template with Checkbox/Number/Text/Photo standard steps."""
    now = _now()
    with db_session() as conn:
        pm_code = payload.pm_code.strip().upper() if payload.pm_code else _next_pm_code(conn)
        try:
            cur = conn.execute(
                """
                INSERT INTO pm_templates (pm_code, title, title_th, estimated_hours, safety_loto_note, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (pm_code, payload.title.strip(), payload.title_th.strip(), payload.estimated_hours, payload.safety_loto_note.strip(), now),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail=f"PM template code '{pm_code}' already exists.")
        pm_id = cur.lastrowid
        for idx, tsk in enumerate(payload.tasks, start=1):
            conn.execute(
                """
                INSERT INTO pm_template_tasks (pm_id, step_no, instruction, input_type, min_standard, max_standard)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (pm_id, tsk.step_no or idx, tsk.instruction.strip(), tsk.input_type, tsk.min_standard, tsk.max_standard),
            )
        tpl = dict(conn.execute("SELECT * FROM pm_templates WHERE pm_id = ?", (pm_id,)).fetchone())
        tpl["tasks"] = [
            dict(r) for r in conn.execute("SELECT * FROM pm_template_tasks WHERE pm_id = ? ORDER BY step_no ASC", (pm_id,)).fetchall()
        ]
        return tpl


@router.delete("/templates/{pm_id}")
def delete_pm_template(
    pm_id: int,
    _user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Delete a PM checklist template."""
    with db_session() as conn:
        cur = conn.execute("DELETE FROM pm_templates WHERE pm_id = ?", (pm_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="PM template not found.")
        return {"deleted": True, "pm_id": pm_id}


# ── PM Schedules (Time / Meter / Condition) ───────────────────────────────────
@router.get("/schedules")
def list_pm_schedules(
    trigger_type: Optional[str] = Query(default=None),
    asset_id: Optional[int] = Query(default=None),
    active_only: bool = Query(default=False),
) -> list[dict]:
    """List all PM schedules with live due/meter/condition readiness status."""
    conditions: list[str] = []
    params: list[object] = []
    if trigger_type:
        conditions.append("s.trigger_type = ?")
        params.append(trigger_type)
    if asset_id:
        conditions.append("s.asset_id = ?")
        params.append(asset_id)
    if active_only:
        conditions.append("s.is_active = 1")
    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    today = date.today()
    with db_session() as conn:
        rows = conn.execute(
            f"""
            SELECT s.*,
                   t.pm_code, t.title, t.title_th, t.estimated_hours, t.safety_loto_note,
                   a.asset_code, a.name AS asset_name, a.name_th AS asset_name_th, a.criticality,
                   tech.full_name AS tech_name,
                   m.meter_type, m.current_reading, m.unit AS meter_unit,
                   (SELECT COUNT(*) FROM pm_template_tasks pt WHERE pt.pm_id = s.pm_id) AS task_count
            FROM pm_schedules s
            JOIN pm_templates t ON t.pm_id = s.pm_id
            JOIN assets a ON a.asset_id = s.asset_id
            LEFT JOIN technicians tech ON tech.tech_id = s.assigned_tech_id
            LEFT JOIN asset_meters m ON m.meter_id = s.meter_id
            {where_sql}
            ORDER BY s.is_active DESC, s.schedule_id ASC
            """,
            params,
        ).fetchall()

    out = []
    for r in rows:
        item = dict(r)
        item["is_active"] = bool(item["is_active"])
        if not item["is_active"]:
            item["due_status"] = "inactive"
            item["days_until_due"] = None
        elif item["trigger_type"] == "Time" and item["next_due_date"]:
            try:
                delta = (date.fromisoformat(item["next_due_date"]) - today).days
            except ValueError:
                delta = 0
            item["days_until_due"] = delta
            item["due_status"] = "overdue" if delta < 0 else ("due_soon" if delta <= 7 else "scheduled")
        elif item["trigger_type"] == "Meter" and item["next_due_meter"] is not None:
            rem = round(float(item["next_due_meter"]) - float(item["current_reading"] or 0), 1)
            item["days_until_due"] = None
            item["meter_remaining"] = rem
            item["due_status"] = "overdue" if rem <= 0 else ("due_soon" if rem <= float(item["interval_value"]) * 0.1 else "scheduled")
        elif item["trigger_type"] == "Condition" and item["condition_threshold"] is not None:
            val = float(item["current_reading"] or 0)
            th = float(item["condition_threshold"])
            item["days_until_due"] = None
            item["due_status"] = "overdue" if val >= th else ("due_soon" if val >= th * 0.85 else "scheduled")
        else:
            item["days_until_due"] = None
            item["due_status"] = "scheduled"
        out.append(item)
    return out


@router.post("/schedules", status_code=201)
def create_pm_schedule(
    payload: PMScheduleCreate,
    _user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Create a Time-based, Meter-based, or Condition-based (PdM) schedule."""
    now = _now()
    with db_session() as conn:
        if not conn.execute("SELECT 1 FROM pm_templates WHERE pm_id = ?", (payload.pm_id,)).fetchone():
            raise HTTPException(status_code=404, detail="PM template not found.")
        if not conn.execute("SELECT 1 FROM assets WHERE asset_id = ?", (payload.asset_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Asset not found.")
        cur = conn.execute(
            """
            INSERT INTO pm_schedules (
                pm_id, asset_id, assigned_tech_id, trigger_type, schedule_mode,
                interval_value, interval_unit, lead_time_days, next_due_date,
                meter_id, next_due_meter, condition_threshold, is_active, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.pm_id, payload.asset_id, payload.assigned_tech_id,
                payload.trigger_type, payload.schedule_mode,
                payload.interval_value, payload.interval_unit, payload.lead_time_days,
                payload.next_due_date.strip(), payload.meter_id,
                payload.next_due_meter, payload.condition_threshold,
                1 if payload.is_active else 0, now,
            ),
        )
        return dict(conn.execute("SELECT * FROM pm_schedules WHERE schedule_id = ?", (cur.lastrowid,)).fetchone())


@router.put("/schedules/{schedule_id}")
def update_pm_schedule(
    schedule_id: int,
    payload: PMScheduleUpdate,
    _user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Update a PM schedule."""
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No fields provided.")
    if "is_active" in updates and updates["is_active"] is not None:
        updates["is_active"] = 1 if updates["is_active"] else 0
    set_sql = ", ".join(f"{k} = ?" for k in updates.keys())
    with db_session() as conn:
        if not conn.execute("SELECT 1 FROM pm_schedules WHERE schedule_id = ?", (schedule_id,)).fetchone():
            raise HTTPException(status_code=404, detail="PM schedule not found.")
        conn.execute(f"UPDATE pm_schedules SET {set_sql} WHERE schedule_id = ?", [*updates.values(), schedule_id])
        return dict(conn.execute("SELECT * FROM pm_schedules WHERE schedule_id = ?", (schedule_id,)).fetchone())


@router.delete("/schedules/{schedule_id}")
def delete_pm_schedule(
    schedule_id: int,
    _user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Delete a PM schedule."""
    with db_session() as conn:
        cur = conn.execute("DELETE FROM pm_schedules WHERE schedule_id = ?", (schedule_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="PM schedule not found.")
        return {"deleted": True, "schedule_id": schedule_id}


@router.post("/schedules/{schedule_id}/trigger", status_code=201)
def trigger_single_pm(
    schedule_id: int,
    _user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Manually trigger a PM/PdM Work Order immediately from a schedule."""
    with db_session() as conn:
        sched = conn.execute("SELECT * FROM pm_schedules WHERE schedule_id = ?", (schedule_id,)).fetchone()
        if not sched:
            raise HTTPException(status_code=404, detail="PM schedule not found.")
        return create_wo_from_schedule(conn, sched, advance_schedule=True)


@router.post("/run-triggers", status_code=201)
def run_pm_auto_triggers(
    _user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Run the PM Auto-Trigger engine across all Time, Meter, and Condition-based schedules."""
    with db_session() as conn:
        created = evaluate_all_triggers(conn)
    return {"generated_count": len(created), "work_orders": created}


@router.get("/calendar")
def get_pm_calendar_and_load() -> dict:
    """Return upcoming PM calendar events plus Technician Load Leveling workload summary."""
    today = date.today()
    horizon = (today + timedelta(days=45)).isoformat()
    with db_session() as conn:
        events = [
            dict(r)
            for r in conn.execute(
                """
                SELECT s.schedule_id, s.next_due_date, s.trigger_type,
                       t.pm_code, t.title, t.title_th, t.estimated_hours,
                       a.asset_code, a.name AS asset_name,
                       tech.tech_id, tech.full_name AS tech_name
                FROM pm_schedules s
                JOIN pm_templates t ON t.pm_id = s.pm_id
                JOIN assets a ON a.asset_id = s.asset_id
                LEFT JOIN technicians tech ON tech.tech_id = s.assigned_tech_id
                WHERE s.is_active = 1 AND s.trigger_type = 'Time' AND s.next_due_date <= ?
                ORDER BY s.next_due_date ASC
                """,
                (horizon,),
            ).fetchall()
        ]
        workload = [
            dict(r)
            for r in conn.execute(
                """
                SELECT tech.tech_id, tech.employee_code, tech.full_name, tech.shift_schedule, tech.status,
                       COALESCE((
                           SELECT COUNT(*) FROM work_orders w
                           WHERE w.assigned_tech_id = tech.tech_id AND w.status NOT IN ('Completed', 'Closed')
                       ), 0) AS active_wo_count,
                       COALESCE((
                           SELECT ROUND(SUM(pt.estimated_hours), 1)
                           FROM pm_schedules ps
                           JOIN pm_templates pt ON pt.pm_id = ps.pm_id
                           WHERE ps.assigned_tech_id = tech.tech_id AND ps.is_active = 1
                       ), 0.0) AS planned_pm_hours
                FROM technicians tech
                ORDER BY active_wo_count DESC, tech.full_name ASC
                """
            ).fetchall()
        ]
    return {"events": events, "technician_load": workload}
