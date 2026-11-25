"""Work Orders (CM / PM / Emergency / Inspection) API router."""

from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.database import db_session
from app.schemas import WorkOrderCreate, WorkOrderPartAdd, WorkOrderUpdate

router = APIRouter(prefix="/api/work-orders", tags=["Work Orders"])

ACTIVE_STATUSES = ("Open", "In Progress", "Waiting Parts")


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _generate_wo_number(conn: sqlite3.Connection) -> str:
    year = date.today().year
    prefix = f"WO-{year}-"
    row = conn.execute(
        "SELECT wo_number FROM work_orders WHERE wo_number LIKE ? ORDER BY id DESC LIMIT 1",
        (f"{prefix}%",),
    ).fetchone()
    next_seq = 1
    if row:
        try:
            next_seq = int(row["wo_number"].split("-")[-1]) + 1
        except (ValueError, IndexError):
            next_seq = conn.execute("SELECT COUNT(*) FROM work_orders").fetchone()[0] + 1
    while True:
        candidate = f"{prefix}{next_seq:04d}"
        exists = conn.execute(
            "SELECT 1 FROM work_orders WHERE wo_number = ?", (candidate,)
        ).fetchone()
        if not exists:
            return candidate
        next_seq += 1


def _hydrate_wo(row: sqlite3.Row) -> dict:
    item = dict(row)
    try:
        item["checklist"] = json.loads(item.get("checklist") or "[]")
    except json.JSONDecodeError:
        item["checklist"] = []
    item["total_cost"] = round(
        float(item.get("labor_cost", 0.0)) + float(item.get("parts_cost", 0.0)), 2
    )
    today_str = date.today().isoformat()
    due = item.get("due_date") or ""
    item["is_overdue"] = bool(
        due and due < today_str and item.get("status") in ACTIVE_STATUSES
    )
    return item


def _sync_asset_from_wo(
    conn: sqlite3.Connection, asset_id: int, wo_type: str, status: str, now: str
) -> None:
    if status in ("Open", "In Progress", "Waiting Parts"):
        new_status = "Breakdown" if wo_type == "Emergency" else "Under Maintenance"
    elif status in ("Completed", "Closed"):
        new_status = "Running"
    else:
        return
    conn.execute(
        "UPDATE assets SET status = ?, updated_at = ? WHERE id = ?",
        (new_status, now, asset_id),
    )


@router.get("")
def list_work_orders(
    search: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    wo_type: Optional[str] = Query(default=None),
    priority: Optional[str] = Query(default=None),
    asset_id: Optional[int] = Query(default=None),
    overdue_only: bool = Query(default=False),
) -> list[dict]:
    """List work orders with asset metadata and overdue indicator."""
    conditions: list[str] = []
    params: list[object] = []

    if search:
        like = f"%{search.strip()}%"
        conditions.append(
            "(w.wo_number LIKE ? OR w.title LIKE ? OR w.description LIKE ? "
            "OR w.assigned_to LIKE ? OR a.asset_code LIKE ? OR a.name LIKE ? OR a.name_th LIKE ?)"
        )
        params.extend([like, like, like, like, like, like, like])
    if status:
        if status == "active":
            conditions.append("w.status IN ('Open', 'In Progress', 'Waiting Parts')")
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
    if overdue_only:
        conditions.append(
            "w.due_date != '' AND w.due_date < ? AND w.status IN ('Open', 'In Progress', 'Waiting Parts')"
        )
        params.append(date.today().isoformat())

    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    query = f"""
        SELECT
            w.*,
            a.asset_code,
            a.name AS asset_name,
            a.name_th AS asset_name_th,
            a.location AS asset_location,
            a.status AS asset_status
        FROM work_orders w
        JOIN assets a ON a.id = w.asset_id
        {where_sql}
        ORDER BY
            CASE w.status
                WHEN 'Open' THEN 1
                WHEN 'In Progress' THEN 2
                WHEN 'Waiting Parts' THEN 3
                WHEN 'Completed' THEN 4
                WHEN 'Closed' THEN 5
                ELSE 6
            END,
            CASE w.priority
                WHEN 'Critical' THEN 1
                WHEN 'High' THEN 2
                WHEN 'Medium' THEN 3
                ELSE 4
            END,
            w.created_at DESC
    """
    with db_session() as conn:
        rows = conn.execute(query, params).fetchall()
        return [_hydrate_wo(r) for r in rows]


@router.post("", status_code=201)
def create_work_order(payload: WorkOrderCreate) -> dict:
    """Create a new maintenance work order."""
    now = _now()
    with db_session() as conn:
        asset = conn.execute(
            "SELECT id FROM assets WHERE id = ?", (payload.asset_id,)
        ).fetchone()
        if not asset:
            raise HTTPException(status_code=404, detail="Selected asset does not exist.")

        wo_number = (
            payload.wo_number.strip().upper()
            if payload.wo_number and payload.wo_number.strip()
            else _generate_wo_number(conn)
        )
        labor_cost = round(payload.labor_hours * payload.labor_rate, 2)
        started_at = now if payload.status in ("In Progress", "Completed", "Closed") else ""
        completed_at = now if payload.status in ("Completed", "Closed") else ""
        checklist_json = json.dumps([c.model_dump() for c in payload.checklist])

        try:
            cur = conn.execute(
                """
                INSERT INTO work_orders (
                    wo_number, title, description, asset_id, pm_plan_id,
                    wo_type, priority, status, requester, assigned_to,
                    due_date, started_at, completed_at, downtime_hours,
                    labor_hours, labor_rate, labor_cost, parts_cost,
                    failure_code, root_cause, resolution, checklist,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0.0, ?, ?, ?, ?, ?, ?)
                """,
                (
                    wo_number, payload.title.strip(), payload.description.strip(),
                    payload.asset_id, payload.pm_plan_id, payload.wo_type,
                    payload.priority, payload.status, payload.requester.strip(),
                    payload.assigned_to.strip(), payload.due_date.strip(),
                    started_at, completed_at, payload.downtime_hours,
                    payload.labor_hours, payload.labor_rate, labor_cost,
                    payload.failure_code.strip(), payload.root_cause.strip(),
                    payload.resolution.strip(), checklist_json, now, now,
                ),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(
                status_code=409, detail=f"Work order number '{wo_number}' already exists."
            )

        if payload.sync_asset_status:
            _sync_asset_from_wo(conn, payload.asset_id, payload.wo_type, payload.status, now)

        row = conn.execute(
            """
            SELECT w.*, a.asset_code, a.name AS asset_name, a.name_th AS asset_name_th,
                   a.location AS asset_location, a.status AS asset_status
            FROM work_orders w
            JOIN assets a ON a.id = w.asset_id
            WHERE w.id = ?
            """,
            (cur.lastrowid,),
        ).fetchone()
        return _hydrate_wo(row)


@router.get("/{wo_id}")
def get_work_order(wo_id: int) -> dict:
    """Get complete work order details including spare parts consumed."""
    with db_session() as conn:
        row = conn.execute(
            """
            SELECT w.*, a.asset_code, a.name AS asset_name, a.name_th AS asset_name_th,
                   a.location AS asset_location, a.status AS asset_status,
                   a.manufacturer AS asset_manufacturer, a.model AS asset_model
            FROM work_orders w
            JOIN assets a ON a.id = w.asset_id
            WHERE w.id = ?
            """,
            (wo_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Work order not found.")

        wo = _hydrate_wo(row)
        parts = conn.execute(
            """
            SELECT wp.id, wp.spare_part_id, wp.quantity, wp.unit_cost, wp.total_cost, wp.used_at,
                   sp.part_number, sp.name AS part_name, sp.name_th AS part_name_th, sp.unit
            FROM work_order_parts wp
            JOIN spare_parts sp ON sp.id = wp.spare_part_id
            WHERE wp.work_order_id = ?
            ORDER BY wp.used_at DESC
            """,
            (wo_id,),
        ).fetchall()
        wo["parts_used"] = [dict(p) for p in parts]
        return wo


@router.put("/{wo_id}")
def update_work_order(wo_id: int, payload: WorkOrderUpdate) -> dict:
    """Update work order fields, transition status, and sync PM schedule if completed."""
    updates = payload.model_dump(exclude_unset=True)
    sync_asset = updates.pop("sync_asset_status", False)
    if not updates:
        raise HTTPException(status_code=400, detail="No fields provided to update.")

    now = _now()
    with db_session() as conn:
        current = conn.execute(
            "SELECT * FROM work_orders WHERE id = ?", (wo_id,)
        ).fetchone()
        if not current:
            raise HTTPException(status_code=404, detail="Work order not found.")

        if "asset_id" in updates:
            asset = conn.execute(
                "SELECT id FROM assets WHERE id = ?", (updates["asset_id"],)
            ).fetchone()
            if not asset:
                raise HTTPException(status_code=404, detail="Selected asset does not exist.")

        if "checklist" in updates and updates["checklist"] is not None:
            updates["checklist"] = json.dumps(updates["checklist"])

        for k in (
            "title", "description", "requester", "assigned_to",
            "due_date", "failure_code", "root_cause", "resolution",
        ):
            if k in updates and isinstance(updates[k], str):
                updates[k] = updates[k].strip()

        labor_hours = (
            updates["labor_hours"] if "labor_hours" in updates else current["labor_hours"]
        )
        labor_rate = (
            updates["labor_rate"] if "labor_rate" in updates else current["labor_rate"]
        )
        if "labor_hours" in updates or "labor_rate" in updates:
            updates["labor_cost"] = round(float(labor_hours) * float(labor_rate), 2)

        new_status = updates.get("status", current["status"])
        if new_status == "In Progress" and not current["started_at"]:
            updates["started_at"] = now
        if new_status in ("Completed", "Closed") and not current["completed_at"]:
            updates["completed_at"] = now
            if not current["started_at"]:
                updates["started_at"] = now

        updates["updated_at"] = now
        set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
        values = list(updates.values()) + [wo_id]
        conn.execute(f"UPDATE work_orders SET {set_clause} WHERE id = ?", values)

        # If completing a PM-linked work order for the first time, update PM last_completed_date
        if (
            current["pm_plan_id"]
            and new_status in ("Completed", "Closed")
            and current["status"] not in ("Completed", "Closed")
        ):
            today_str = date.today().isoformat()
            pm = conn.execute(
                "SELECT interval_days, next_due_date FROM pm_plans WHERE id = ?",
                (current["pm_plan_id"],),
            ).fetchone()
            if pm:
                next_due = (date.today() + timedelta(days=int(pm["interval_days"]))).isoformat()
                # Advance next_due_date only if it wasn't already pushed further out
                chosen_next = max(next_due, pm["next_due_date"]) if pm["next_due_date"] else next_due
                conn.execute(
                    """
                    UPDATE pm_plans
                    SET last_completed_date = ?, next_due_date = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (today_str, chosen_next, now, current["pm_plan_id"]),
                )

        if sync_asset:
            target_asset_id = updates.get("asset_id", current["asset_id"])
            target_type = updates.get("wo_type", current["wo_type"])
            _sync_asset_from_wo(conn, target_asset_id, target_type, new_status, now)

        row = conn.execute(
            """
            SELECT w.*, a.asset_code, a.name AS asset_name, a.name_th AS asset_name_th,
                   a.location AS asset_location, a.status AS asset_status
            FROM work_orders w
            JOIN assets a ON a.id = w.asset_id
            WHERE w.id = ?
            """,
            (wo_id,),
        ).fetchone()
        return _hydrate_wo(row)


@router.delete("/{wo_id}")
def delete_work_order(wo_id: int) -> dict:
    """Delete a work order."""
    with db_session() as conn:
        existing = conn.execute(
            "SELECT wo_number FROM work_orders WHERE id = ?", (wo_id,)
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Work order not found.")
        conn.execute("DELETE FROM work_orders WHERE id = ?", (wo_id,))
        return {"deleted": True, "id": wo_id, "wo_number": existing["wo_number"]}


@router.post("/{wo_id}/parts", status_code=201)
def add_part_to_work_order(wo_id: int, payload: WorkOrderPartAdd) -> dict:
    """Issue a spare part from inventory to a work order and update costs atomically."""
    now = _now()
    with db_session() as conn:
        wo = conn.execute(
            "SELECT id, wo_number FROM work_orders WHERE id = ?", (wo_id,)
        ).fetchone()
        if not wo:
            raise HTTPException(status_code=404, detail="Work order not found.")

        part = conn.execute(
            "SELECT * FROM spare_parts WHERE id = ?", (payload.spare_part_id,)
        ).fetchone()
        if not part:
            raise HTTPException(status_code=404, detail="Spare part not found.")

        if float(part["quantity"]) < payload.quantity:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Insufficient stock for {part['part_number']}: "
                    f"available {part['quantity']} {part['unit']}, requested {payload.quantity}."
                ),
            )

        new_qty = round(float(part["quantity"]) - payload.quantity, 4)
        total_cost = round(payload.quantity * float(part["unit_cost"]), 2)

        conn.execute(
            "UPDATE spare_parts SET quantity = ?, updated_at = ? WHERE id = ?",
            (new_qty, now, part["id"]),
        )
        cur = conn.execute(
            """
            INSERT INTO work_order_parts (
                work_order_id, spare_part_id, quantity, unit_cost, total_cost, used_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (wo_id, part["id"], payload.quantity, part["unit_cost"], total_cost, now),
        )
        conn.execute(
            """
            INSERT INTO stock_transactions (
                spare_part_id, tx_type, quantity_change, balance_after,
                reference, notes, performed_by, created_at
            ) VALUES (?, 'OUT', ?, ?, ?, ?, ?, ?)
            """,
            (
                part["id"], -payload.quantity, new_qty, wo["wo_number"],
                f"Issued to work order {wo['wo_number']}",
                payload.performed_by.strip() or "Technician", now,
            ),
        )
        conn.execute(
            """
            UPDATE work_orders
            SET parts_cost = COALESCE((
                SELECT ROUND(SUM(total_cost), 2) FROM work_order_parts WHERE work_order_id = ?
            ), 0.0),
                updated_at = ?
            WHERE id = ?
            """,
            (wo_id, now, wo_id),
        )

        item = conn.execute(
            """
            SELECT wp.id, wp.spare_part_id, wp.quantity, wp.unit_cost, wp.total_cost, wp.used_at,
                   sp.part_number, sp.name AS part_name, sp.name_th AS part_name_th, sp.unit
            FROM work_order_parts wp
            JOIN spare_parts sp ON sp.id = wp.spare_part_id
            WHERE wp.id = ?
            """,
            (cur.lastrowid,),
        ).fetchone()
        return dict(item)


@router.delete("/{wo_id}/parts/{item_id}")
def remove_part_from_work_order(wo_id: int, item_id: int) -> dict:
    """Remove a spare part entry from a work order and restore stock back to inventory."""
    now = _now()
    with db_session() as conn:
        wo = conn.execute(
            "SELECT id, wo_number FROM work_orders WHERE id = ?", (wo_id,)
        ).fetchone()
        if not wo:
            raise HTTPException(status_code=404, detail="Work order not found.")

        item = conn.execute(
            "SELECT * FROM work_order_parts WHERE id = ? AND work_order_id = ?",
            (item_id, wo_id),
        ).fetchone()
        if not item:
            raise HTTPException(status_code=404, detail="Work order part entry not found.")

        part = conn.execute(
            "SELECT id, quantity FROM spare_parts WHERE id = ?", (item["spare_part_id"],)
        ).fetchone()
        if part:
            new_qty = round(float(part["quantity"]) + float(item["quantity"]), 4)
            conn.execute(
                "UPDATE spare_parts SET quantity = ?, updated_at = ? WHERE id = ?",
                (new_qty, now, part["id"]),
            )
            conn.execute(
                """
                INSERT INTO stock_transactions (
                    spare_part_id, tx_type, quantity_change, balance_after,
                    reference, notes, performed_by, created_at
                ) VALUES (?, 'IN', ?, ?, ?, ?, ?, ?)
                """,
                (
                    part["id"], item["quantity"], new_qty, wo["wo_number"],
                    f"Returned from work order {wo['wo_number']}", "System", now,
                ),
            )

        conn.execute("DELETE FROM work_order_parts WHERE id = ?", (item_id,))
        conn.execute(
            """
            UPDATE work_orders
            SET parts_cost = COALESCE((
                SELECT ROUND(SUM(total_cost), 2) FROM work_order_parts WHERE work_order_id = ?
            ), 0.0),
                updated_at = ?
            WHERE id = ?
            """,
            (wo_id, now, wo_id),
        )
        return {"deleted": True, "id": item_id}
