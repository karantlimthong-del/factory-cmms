"""Module 2: Work Order Management (Central Hub — Work Requests, 7-State WO, RCA, Tasks, Labor, Parts)."""

from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.database import db_session
from app.routers.spare_parts import apply_inventory_tx
from app.schemas import (
    WOLaborLogCreate,
    WOPartIssueCreate,
    WOTaskCreate,
    WOTaskUpdate,
    WorkOrderCreate,
    WorkOrderUpdate,
    WorkRequestConvert,
    WorkRequestCreate,
)
from app.security import get_current_user, require_roles
from app.services.integrations import dispatch_erp_webhook, dispatch_line_notification
from app.services.pm_engine import generate_wo_number

router = APIRouter(tags=["Module 2: Work Orders & Requests"])

ACTIVE_WO_STATUSES = ("Requested", "Approved", "Assigned", "In Progress", "On Hold")


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _hours_between(start_iso: str, end_iso: str) -> float:
    if not start_iso:
        return 0.0
    try:
        s = datetime.fromisoformat(start_iso)
        e = datetime.fromisoformat(end_iso) if end_iso else datetime.now()
        return round(max(0.0, (e - s).total_seconds() / 3600.0), 2)
    except ValueError:
        return 0.0


def _generate_request_number(conn: sqlite3.Connection) -> str:
    year = date.today().year
    prefix = f"WR-{year}-"
    row = conn.execute(
        "SELECT request_number FROM work_requests WHERE request_number LIKE ? ORDER BY request_number DESC LIMIT 1",
        (f"{prefix}%",),
    ).fetchone()
    seq = 1
    if row:
        try:
            seq = int(row["request_number"].split("-")[-1]) + 1
        except (ValueError, IndexError):
            seq = conn.execute("SELECT COUNT(*) FROM work_requests").fetchone()[0] + 1
    while True:
        candidate = f"{prefix}{seq:04d}"
        if not conn.execute("SELECT 1 FROM work_requests WHERE request_number = ?", (candidate,)).fetchone():
            return candidate
        seq += 1


def _hydrate_wo(row: sqlite3.Row) -> dict:
    w = dict(row)
    w["total_cost"] = round(float(w.get("labor_cost", 0.0)) + float(w.get("parts_cost", 0.0)), 2)
    w["downtime_hours"] = _hours_between(w.get("downtime_start", ""), w.get("downtime_end", ""))
    w["wrench_hours"] = float(w.get("logged_hours") or _hours_between(w.get("actual_start", ""), w.get("actual_end", "")))
    today_str = date.today().isoformat()
    w["is_overdue"] = bool(
        w.get("due_date") and w["due_date"] < today_str and w.get("status") in ACTIVE_WO_STATUSES
    )
    return w


def _sync_asset_status(conn: sqlite3.Connection, asset_id: int, wo_type: str, priority: str, status: str, now: str) -> None:
    if status in ("Requested", "Approved", "Assigned", "In Progress", "On Hold"):
        new_st = "Breakdown" if (wo_type == "CM" and priority == "Critical") else "Under Maintenance"
    elif status in ("Completed", "Closed"):
        new_st = "Running"
    else:
        return
    conn.execute("UPDATE assets SET status = ?, updated_at = ? WHERE asset_id = ?", (new_st, now, asset_id))


# ── Work Requests (Simple Shop-Floor & QR Scan Form) ──────────────────────────
@router.get("/api/work-requests")
def list_work_requests(status: Optional[str] = Query(default=None)) -> list[dict]:
    """List operator work requests with linked asset info."""
    where_sql = "WHERE wr.status = ?" if status else ""
    params = [status] if status else []
    with db_session() as conn:
        rows = conn.execute(
            f"""
            SELECT wr.*, a.asset_code, a.name AS asset_name, a.name_th AS asset_name_th,
                   a.criticality AS asset_criticality, l.name AS location_name,
                   wo.wo_number AS converted_wo_number
            FROM work_requests wr
            JOIN assets a ON a.asset_id = wr.asset_id
            JOIN locations l ON l.location_id = a.location_id
            LEFT JOIN work_orders wo ON wo.wo_id = wr.converted_wo_id
            {where_sql}
            ORDER BY CASE wr.status WHEN 'Pending' THEN 1 ELSE 2 END, wr.request_id DESC
            """,
            params,
        ).fetchall()
        out = []
        for r in rows:
            item = dict(r)
            try:
                item["images"] = json.loads(item.get("images") or "[]")
            except json.JSONDecodeError:
                item["images"] = []
            out.append(item)
        return out


@router.post("/api/work-requests", status_code=201)
def create_work_request(payload: WorkRequestCreate) -> dict:
    """Public/frictionless QR Scan Work Request endpoint for shop-floor operators."""
    now = _now()
    with db_session() as conn:
        if payload.asset_id:
            asset = conn.execute("SELECT * FROM assets WHERE asset_id = ?", (payload.asset_id,)).fetchone()
        elif payload.asset_code:
            asset = conn.execute("SELECT * FROM assets WHERE UPPER(asset_code) = UPPER(?)", (payload.asset_code.strip(),)).fetchone()
        else:
            raise HTTPException(status_code=400, detail="Provide asset_id or asset_code.")
        if not asset:
            raise HTTPException(status_code=404, detail="Asset not found.")

        req_num = _generate_request_number(conn)
        # Auto-bump priority for Criticality A machines if Medium
        prio = payload.priority
        if asset["criticality"] == "A" and prio == "Medium":
            prio = "High"

        cur = conn.execute(
            """
            INSERT INTO work_requests (request_number, requester_name, asset_id, symptom, priority, images, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'Pending', ?)
            """,
            (
                req_num,
                payload.requester_name.strip() or "Operator",
                asset["asset_id"],
                payload.symptom.strip(),
                prio,
                json.dumps(payload.images[:4]),
                now,
            ),
        )
        dispatch_line_notification(
            conn,
            "work_request.created",
            f"[NEW REQUEST {req_num}] {asset['asset_code']} ({asset['name']}) | Priority: {prio} | {payload.symptom.strip()}",
            {"request_number": req_num, "asset_code": asset["asset_code"]},
        )
        row = conn.execute("SELECT * FROM work_requests WHERE request_id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


@router.post("/api/work-requests/{request_id}/convert", status_code=201)
def approve_and_convert_request(
    request_id: int,
    payload: WorkRequestConvert,
    _user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Approve a pending Work Request and convert it into an official Work Order."""
    now = _now()
    with db_session() as conn:
        req = conn.execute("SELECT * FROM work_requests WHERE request_id = ?", (request_id,)).fetchone()
        if not req:
            raise HTTPException(status_code=404, detail="Work request not found.")
        if req["status"] == "Converted":
            raise HTTPException(status_code=400, detail="Request already converted to a Work Order.")

        wo_number = generate_wo_number(conn)
        status = "Assigned" if payload.assigned_tech_id else "Approved"
        prio = payload.priority or req["priority"]
        due_date = payload.due_date.strip() or date.today().isoformat()
        cur = conn.execute(
            """
            INSERT INTO work_orders (
                wo_number, title, description, request_id, asset_id, assigned_tech_id,
                wo_type, priority, status, downtime_start, due_date, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                wo_number,
                req["symptom"][:120],
                f"Converted from {req['request_number']} (Requester: {req['requester_name']}): {req['symptom']}",
                request_id,
                req["asset_id"],
                payload.assigned_tech_id,
                payload.wo_type,
                prio,
                status,
                now if prio == "Critical" else "",
                due_date,
                now,
                now,
            ),
        )
        wo_id = cur.lastrowid
        conn.execute(
            "UPDATE work_requests SET status = 'Converted', converted_wo_id = ? WHERE request_id = ?",
            (wo_id, request_id),
        )
        _sync_asset_status(conn, req["asset_id"], payload.wo_type, prio, status, now)
        return {"request_id": request_id, "wo_id": wo_id, "wo_number": wo_number, "status": status}


@router.post("/api/work-requests/{request_id}/reject")
def reject_work_request(
    request_id: int,
    _user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Reject a pending Work Request."""
    with db_session() as conn:
        cur = conn.execute(
            "UPDATE work_requests SET status = 'Rejected' WHERE request_id = ? AND status = 'Pending'",
            (request_id,),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Pending work request not found.")
        return {"request_id": request_id, "status": "Rejected"}


# ── Work Orders (Central 7-State Machine) ─────────────────────────────────────
@router.get("/api/work-orders")
def list_work_orders(
    search: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    wo_type: Optional[str] = Query(default=None),
    priority: Optional[str] = Query(default=None),
    asset_id: Optional[int] = Query(default=None),
    assigned_tech_id: Optional[int] = Query(default=None),
    overdue_only: bool = Query(default=False),
) -> list[dict]:
    """List work orders enriched with asset, location, technician, vendor, downtime & wrench hours."""
    conditions: list[str] = []
    params: list[object] = []

    if search:
        like = f"%{search.strip()}%"
        conditions.append(
            "(w.wo_number LIKE ? OR w.title LIKE ? OR a.asset_code LIKE ? OR a.name LIKE ? OR COALESCE(t.full_name,'') LIKE ?)"
        )
        params.extend([like, like, like, like, like])
    if status:
        if status == "active":
            conditions.append("w.status IN ('Requested','Approved','Assigned','In Progress','On Hold')")
        else:
            conditions.append("w.status = ?")
            params.append(status)
    if wo_type:
        conditions.append("w.wo_type = ?")
        params.append(wo_type)
    if priority:
        conditions.append("w.priority = ?")
        params.append(priority)
    if asset_id:
        conditions.append("w.asset_id = ?")
        params.append(asset_id)
    if assigned_tech_id:
        conditions.append("w.assigned_tech_id = ?")
        params.append(assigned_tech_id)
    if overdue_only:
        conditions.append("w.due_date != '' AND w.due_date < ? AND w.status NOT IN ('Completed','Closed')")
        params.append(date.today().isoformat())

    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    query = f"""
        SELECT w.*,
               a.asset_code, a.name AS asset_name, a.name_th AS asset_name_th,
               a.criticality AS asset_criticality,
               l.name AS location_name, l.cost_center,
               t.full_name AS tech_name, t.employee_code AS tech_code,
               v.company_name AS vendor_name,
               COALESCE((SELECT ROUND(SUM(ll.hours_worked), 2) FROM wo_labor_logs ll WHERE ll.wo_id = w.wo_id), 0.0) AS logged_hours,
               (SELECT COUNT(*) FROM wo_tasks wt WHERE wt.wo_id = w.wo_id) AS task_total,
               (SELECT COUNT(*) FROM wo_tasks wt WHERE wt.wo_id = w.wo_id AND wt.is_completed = 1) AS task_done
        FROM work_orders w
        JOIN assets a ON a.asset_id = w.asset_id
        JOIN locations l ON l.location_id = a.location_id
        LEFT JOIN technicians t ON t.tech_id = w.assigned_tech_id
        LEFT JOIN vendors v ON v.vendor_id = w.vendor_id
        {where_sql}
        ORDER BY
            CASE w.status
                WHEN 'In Progress' THEN 1 WHEN 'Assigned' THEN 2 WHEN 'Approved' THEN 3
                WHEN 'Requested' THEN 4 WHEN 'On Hold' THEN 5 WHEN 'Completed' THEN 6 ELSE 7
            END,
            CASE w.priority WHEN 'Critical' THEN 1 WHEN 'High' THEN 2 WHEN 'Medium' THEN 3 ELSE 4 END,
            w.wo_id DESC
    """
    with db_session() as conn:
        return [_hydrate_wo(r) for r in conn.execute(query, params).fetchall()]


@router.post("/api/work-orders", status_code=201)
def create_work_order(
    payload: WorkOrderCreate,
    _user: dict = Depends(get_current_user),
) -> dict:
    """Create a new CM, PM, or PdM Work Order."""
    now = _now()
    with db_session() as conn:
        asset = conn.execute("SELECT * FROM assets WHERE asset_id = ?", (payload.asset_id,)).fetchone()
        if not asset:
            raise HTTPException(status_code=404, detail="Asset not found.")

        wo_number = generate_wo_number(conn)
        status = payload.status
        if status == "Requested" and payload.assigned_tech_id:
            status = "Assigned"
        dt_start = payload.downtime_start.strip() or (now if payload.priority == "Critical" else "")
        act_start = now if status == "In Progress" else ""

        cur = conn.execute(
            """
            INSERT INTO work_orders (
                wo_number, title, description, asset_id, assigned_tech_id, vendor_id,
                wo_type, priority, status, problem_code, cause_code, action_code,
                downtime_start, downtime_end, actual_start, due_date, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                wo_number, payload.title.strip(), payload.description.strip(),
                payload.asset_id, payload.assigned_tech_id, payload.vendor_id,
                payload.wo_type, payload.priority, status,
                payload.problem_code.strip(), payload.cause_code.strip(), payload.action_code.strip(),
                dt_start, payload.downtime_end.strip(), act_start,
                payload.due_date.strip() or date.today().isoformat(), now, now,
            ),
        )
        wo_id = cur.lastrowid
        if payload.sync_asset_status:
            _sync_asset_status(conn, payload.asset_id, payload.wo_type, payload.priority, status, now)
        if payload.priority == "Critical":
            dispatch_line_notification(
                conn,
                "wo.critical",
                f"[CRITICAL WO {wo_number}] {asset['asset_code']} ({asset['name']}): {payload.title.strip()}",
                {"wo_id": wo_id, "wo_number": wo_number},
            )
        return get_work_order(wo_id)


@router.get("/api/work-orders/{wo_id}")
def get_work_order(wo_id: int) -> dict:
    """Get full Work Order detail including tasks, labor logs, part transactions, and PTW permits."""
    with db_session() as conn:
        row = conn.execute(
            """
            SELECT w.*,
                   a.asset_code, a.name AS asset_name, a.name_th AS asset_name_th,
                   a.criticality AS asset_criticality, a.status AS asset_status,
                   l.name AS location_name, l.cost_center,
                   t.full_name AS tech_name, t.employee_code AS tech_code, t.hourly_rate AS tech_rate,
                   v.company_name AS vendor_name,
                   COALESCE((SELECT ROUND(SUM(ll.hours_worked), 2) FROM wo_labor_logs ll WHERE ll.wo_id = w.wo_id), 0.0) AS logged_hours
            FROM work_orders w
            JOIN assets a ON a.asset_id = w.asset_id
            JOIN locations l ON l.location_id = a.location_id
            LEFT JOIN technicians t ON t.tech_id = w.assigned_tech_id
            LEFT JOIN vendors v ON v.vendor_id = w.vendor_id
            WHERE w.wo_id = ?
            """,
            (wo_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Work order not found.")

        wo = _hydrate_wo(row)
        wo["tasks"] = [
            dict(r)
            for r in conn.execute(
                """
                SELECT wt.*, cm.wo_number AS auto_cm_wo_number
                FROM wo_tasks wt
                LEFT JOIN work_orders cm ON cm.wo_id = wt.auto_cm_wo_id
                WHERE wt.wo_id = ?
                ORDER BY wt.step_no ASC, wt.task_id ASC
                """,
                (wo_id,),
            ).fetchall()
        ]
        wo["labor_logs"] = [
            dict(r)
            for r in conn.execute(
                """
                SELECT ll.*, t.full_name AS tech_name, t.employee_code,
                       ROUND(ll.hours_worked * ll.hourly_rate_snapshot, 2) AS cost
                FROM wo_labor_logs ll
                JOIN technicians t ON t.tech_id = ll.tech_id
                WHERE ll.wo_id = ?
                ORDER BY ll.log_id DESC
                """,
                (wo_id,),
            ).fetchall()
        ]
        wo["part_transactions"] = [
            dict(r)
            for r in conn.execute(
                """
                SELECT tx.*, p.part_number, p.name AS part_name, p.name_th AS part_name_th, p.uom,
                       wh.name AS warehouse_name, wh.bin_location,
                       ROUND(tx.qty * tx.unit_cost_snapshot, 2) AS total_cost
                FROM inventory_transactions tx
                JOIN parts p ON p.part_id = tx.part_id
                JOIN warehouses wh ON wh.warehouse_id = tx.warehouse_id
                WHERE tx.wo_id = ?
                ORDER BY tx.tx_id DESC
                """,
                (wo_id,),
            ).fetchall()
        ]
        wo["permits"] = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM work_permits WHERE wo_id = ? ORDER BY permit_id DESC",
                (wo_id,),
            ).fetchall()
        ]
        return wo


@router.put("/api/work-orders/{wo_id}")
def update_work_order(
    wo_id: int,
    payload: WorkOrderUpdate,
    user: dict = Depends(require_roles("Admin", "Supervisor", "Technician")),
) -> dict:
    """Update Work Order state machine, RCA coding, Downtime/Wrench timestamps, and lock cost on Close."""
    updates = payload.model_dump(exclude_unset=True)
    sync_asset = updates.pop("sync_asset_status", False)
    if not updates:
        raise HTTPException(status_code=400, detail="No fields provided.")

    now = _now()
    with db_session() as conn:
        curr = conn.execute("SELECT * FROM work_orders WHERE wo_id = ?", (wo_id,)).fetchone()
        if not curr:
            raise HTTPException(status_code=404, detail="Work order not found.")
        if curr["status"] == "Closed" and user["role"] != "Admin":
            raise HTTPException(status_code=400, detail="Closed Work Order is cost-locked. Only Admin can reopen.")

        new_status = updates.get("status", curr["status"])
        if new_status in ("Approved", "Closed") and user["role"] not in ("Admin", "Supervisor"):
            raise HTTPException(status_code=403, detail=f"Only Supervisor or Admin can move a Work Order to '{new_status}'.")

        if new_status == "In Progress" and not curr["actual_start"] and "actual_start" not in updates:
            updates["actual_start"] = now
        if new_status in ("Completed", "Closed"):
            if not curr["actual_end"] and "actual_end" not in updates:
                updates["actual_end"] = now
            if curr["downtime_start"] and not curr["downtime_end"] and "downtime_end" not in updates:
                updates["downtime_end"] = now

        updates["updated_at"] = now
        set_sql = ", ".join(f"{k} = ?" for k in updates.keys())
        conn.execute(f"UPDATE work_orders SET {set_sql} WHERE wo_id = ?", [*updates.values(), wo_id])

        if sync_asset:
            _sync_asset_status(
                conn,
                updates.get("asset_id", curr["asset_id"]),
                updates.get("wo_type", curr["wo_type"]),
                updates.get("priority", curr["priority"]),
                new_status,
                now,
            )

        if new_status == "Closed" and curr["status"] != "Closed":
            wo_final = conn.execute(
                """
                SELECT w.wo_number, w.wo_type, w.labor_cost, w.parts_cost, a.asset_code, l.cost_center
                FROM work_orders w
                JOIN assets a ON a.asset_id = w.asset_id
                JOIN locations l ON l.location_id = a.location_id
                WHERE w.wo_id = ?
                """,
                (wo_id,),
            ).fetchone()
            dispatch_erp_webhook(
                conn,
                "wo.closed",
                {
                    "wo_number": wo_final["wo_number"],
                    "wo_type": wo_final["wo_type"],
                    "asset_code": wo_final["asset_code"],
                    "cost_center": wo_final["cost_center"],
                    "labor_cost": wo_final["labor_cost"],
                    "parts_cost": wo_final["parts_cost"],
                    "total_cost": round(wo_final["labor_cost"] + wo_final["parts_cost"], 2),
                },
            )
    return get_work_order(wo_id)


@router.delete("/api/work-orders/{wo_id}")
def delete_work_order(
    wo_id: int,
    _user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Delete a Work Order."""
    with db_session() as conn:
        row = conn.execute("SELECT wo_number FROM work_orders WHERE wo_id = ?", (wo_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Work order not found.")
        conn.execute("DELETE FROM work_orders WHERE wo_id = ?", (wo_id,))
        return {"deleted": True, "wo_id": wo_id, "wo_number": row["wo_number"]}


# ── WO Tasks & Fail -> Auto CM Work Order ─────────────────────────────────────
@router.post("/api/work-orders/{wo_id}/tasks", status_code=201)
def add_wo_task(
    wo_id: int,
    payload: WOTaskCreate,
    _user: dict = Depends(require_roles("Admin", "Supervisor", "Technician")),
) -> dict:
    """Add an inspection/checklist task step to a Work Order."""
    with db_session() as conn:
        if not conn.execute("SELECT 1 FROM work_orders WHERE wo_id = ?", (wo_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Work order not found.")
        cur = conn.execute(
            """
            INSERT INTO wo_tasks (wo_id, step_no, description, input_type, min_standard, max_standard)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (wo_id, payload.step_no, payload.description.strip(), payload.input_type, payload.min_standard, payload.max_standard),
        )
        return dict(conn.execute("SELECT * FROM wo_tasks WHERE task_id = ?", (cur.lastrowid,)).fetchone())


@router.patch("/api/work-orders/{wo_id}/tasks/{task_id}")
def update_wo_task(
    wo_id: int,
    task_id: int,
    payload: WOTaskUpdate,
    _user: dict = Depends(require_roles("Admin", "Supervisor", "Technician")),
) -> dict:
    """Update a WO task value/completion. Automatically detects out-of-spec Numbers and triggers Fail -> Auto CM WO."""
    now = _now()
    with db_session() as conn:
        task = conn.execute(
            "SELECT * FROM wo_tasks WHERE task_id = ? AND wo_id = ?", (task_id, wo_id)
        ).fetchone()
        if not task:
            raise HTTPException(status_code=404, detail="Task not found.")
        wo = conn.execute("SELECT * FROM work_orders WHERE wo_id = ?", (wo_id,)).fetchone()

        val = payload.input_value if payload.input_value is not None else task["input_value"]
        is_completed = int(payload.is_completed) if payload.is_completed is not None else task["is_completed"]
        is_abnormal = int(payload.is_abnormal) if payload.is_abnormal is not None else task["is_abnormal"]

        # Auto-evaluate numeric range against min_standard / max_standard
        if task["input_type"] == "Number" and val not in ("", None):
            try:
                num = float(val)
                out_low = task["min_standard"] is not None and num < float(task["min_standard"])
                out_high = task["max_standard"] is not None and num > float(task["max_standard"])
                if out_low or out_high:
                    is_abnormal = 1
                elif payload.is_abnormal is None:
                    is_abnormal = 0
            except ValueError:
                pass

        auto_cm_wo_id = task["auto_cm_wo_id"]
        auto_created_cm = None

        # Fail -> Auto CM Work Order (Module 3 & Module 2 closed loop)
        if is_abnormal == 1 and payload.auto_create_cm_on_fail and not auto_cm_wo_id and wo["wo_type"] in ("PM", "PdM"):
            cm_num = generate_wo_number(conn)
            cur = conn.execute(
                """
                INSERT INTO work_orders (
                    wo_number, title, description, asset_id, assigned_tech_id,
                    wo_type, priority, status, problem_code, due_date, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, 'CM', 'High', 'Requested', 'PM-INSPECT-FAIL', ?, ?, ?)
                """,
                (
                    cm_num,
                    f"[Auto-CM from {wo['wo_number']}] Abnormal: {task['description'][:90]}",
                    f"Automatically created from failed {wo['wo_type']} task #{task['step_no']} ('{task['description']}'). Measured value: '{val}' (Std: {task['min_standard']} - {task['max_standard']}).",
                    wo["asset_id"],
                    wo["assigned_tech_id"],
                    date.today().isoformat(),
                    now,
                    now,
                ),
            )
            auto_cm_wo_id = cur.lastrowid
            auto_created_cm = {"wo_id": auto_cm_wo_id, "wo_number": cm_num}
            dispatch_line_notification(
                conn,
                "pm.fail_auto_cm",
                f"[FAIL -> AUTO CM {cm_num}] Abnormal step in {wo['wo_number']}: {task['description']} (Value: {val})",
                {"source_wo": wo["wo_number"], "cm_wo_number": cm_num},
            )

        conn.execute(
            """
            UPDATE wo_tasks
            SET input_value = ?, is_abnormal = ?, is_completed = ?, auto_cm_wo_id = ?
            WHERE task_id = ?
            """,
            (val, is_abnormal, is_completed, auto_cm_wo_id, task_id),
        )
        updated = dict(conn.execute("SELECT * FROM wo_tasks WHERE task_id = ?", (task_id,)).fetchone())
        updated["auto_created_cm"] = auto_created_cm
        return updated


# ── WO Labor Logs (Wrench Time + Rate Snapshot) ───────────────────────────────
@router.post("/api/work-orders/{wo_id}/labor", status_code=201)
def add_wo_labor_log(
    wo_id: int,
    payload: WOLaborLogCreate,
    _user: dict = Depends(require_roles("Admin", "Supervisor", "Technician")),
) -> dict:
    """Log technician wrench time on a Work Order using a snapshot of their current hourly_rate."""
    now = _now()
    with db_session() as conn:
        wo = conn.execute("SELECT status FROM work_orders WHERE wo_id = ?", (wo_id,)).fetchone()
        if not wo:
            raise HTTPException(status_code=404, detail="Work order not found.")
        if wo["status"] == "Closed":
            raise HTTPException(status_code=400, detail="Cannot add labor logs to a Closed Work Order.")

        tech = conn.execute("SELECT * FROM technicians WHERE tech_id = ?", (payload.tech_id,)).fetchone()
        if not tech:
            raise HTTPException(status_code=404, detail="Technician not found.")

        rate = float(tech["hourly_rate"])
        cur = conn.execute(
            """
            INSERT INTO wo_labor_logs (wo_id, tech_id, start_time, end_time, hours_worked, hourly_rate_snapshot, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (wo_id, payload.tech_id, payload.start_time or now, payload.end_time or now, payload.hours_worked, rate, payload.notes.strip(), now),
        )
        conn.execute(
            """
            UPDATE work_orders
            SET labor_cost = COALESCE((
                SELECT ROUND(SUM(hours_worked * hourly_rate_snapshot), 2) FROM wo_labor_logs WHERE wo_id = ?
            ), 0.0),
                updated_at = ?
            WHERE wo_id = ?
            """,
            (wo_id, now, wo_id),
        )
        return dict(conn.execute("SELECT * FROM wo_labor_logs WHERE log_id = ?", (cur.lastrowid,)).fetchone())


@router.delete("/api/work-orders/{wo_id}/labor/{log_id}")
def delete_wo_labor_log(
    wo_id: int,
    log_id: int,
    _user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Remove a labor log and recalculate labor_cost."""
    now = _now()
    with db_session() as conn:
        wo = conn.execute("SELECT status FROM work_orders WHERE wo_id = ?", (wo_id,)).fetchone()
        if not wo:
            raise HTTPException(status_code=404, detail="Work order not found.")
        if wo["status"] == "Closed":
            raise HTTPException(status_code=400, detail="Cannot modify a Closed Work Order.")
        cur = conn.execute("DELETE FROM wo_labor_logs WHERE log_id = ? AND wo_id = ?", (log_id, wo_id))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Labor log not found.")
        conn.execute(
            """
            UPDATE work_orders
            SET labor_cost = COALESCE((
                SELECT ROUND(SUM(hours_worked * hourly_rate_snapshot), 2) FROM wo_labor_logs WHERE wo_id = ?
            ), 0.0),
                updated_at = ?
            WHERE wo_id = ?
            """,
            (wo_id, now, wo_id),
        )
        return {"deleted": True, "log_id": log_id}


# ── WO Parts Issue / Return / Reserve / Release ───────────────────────────────
@router.post("/api/work-orders/{wo_id}/parts", status_code=201)
def transact_wo_part(
    wo_id: int,
    payload: WOPartIssueCreate,
    user: dict = Depends(require_roles("Admin", "Supervisor", "Technician", "Storekeeper")),
) -> dict:
    """Issue, Return, Reserve, or Release spare parts directly linked to a Work Order."""
    with db_session() as conn:
        wo = conn.execute("SELECT wo_number, status FROM work_orders WHERE wo_id = ?", (wo_id,)).fetchone()
        if not wo:
            raise HTTPException(status_code=404, detail="Work order not found.")
        if wo["status"] == "Closed":
            raise HTTPException(status_code=400, detail="Cannot issue/return parts on a Closed Work Order.")
        return apply_inventory_tx(
            conn=conn,
            part_id=payload.part_id,
            warehouse_id=payload.warehouse_id,
            tx_type=payload.tx_type,
            qty=payload.qty,
            wo_id=wo_id,
            reference=wo["wo_number"],
            performed_by=user["full_name"],
            notes=payload.notes or f"{payload.tx_type} for {wo['wo_number']}",
        )
