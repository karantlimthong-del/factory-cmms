"""Module 3 PM Auto-Trigger Engine (Time-based Fixed/Floating, Meter-based, Condition-based PdM)."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta

from app.services.integrations import dispatch_line_notification


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def generate_wo_number(conn: sqlite3.Connection) -> str:
    """Generate sequential WO-YYYY-XXXX number."""
    year = date.today().year
    prefix = f"WO-{year}-"
    row = conn.execute(
        "SELECT wo_number FROM work_orders WHERE wo_number LIKE ? ORDER BY wo_id DESC LIMIT 1",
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
        if not conn.execute("SELECT 1 FROM work_orders WHERE wo_number = ?", (candidate,)).fetchone():
            return candidate
        next_seq += 1


def _interval_to_days(value: float, unit: str) -> int:
    u = (unit or "Days").lower()
    if u.startswith("week"):
        return max(1, int(round(value * 7)))
    if u.startswith("month"):
        return max(1, int(round(value * 30)))
    if u.startswith("year"):
        return max(1, int(round(value * 365)))
    return max(1, int(round(value)))


def create_wo_from_schedule(
    conn: sqlite3.Connection,
    schedule: sqlite3.Row,
    advance_schedule: bool = True,
    trigger_reason: str = "",
) -> dict:
    """Instantiate a PM or PdM Work Order + wo_tasks from a pm_schedules record."""
    now = _now()
    today = date.today()
    tpl = conn.execute(
        "SELECT * FROM pm_templates WHERE pm_id = ?", (schedule["pm_id"],)
    ).fetchone()
    asset = conn.execute(
        "SELECT asset_code, name, criticality FROM assets WHERE asset_id = ?",
        (schedule["asset_id"],),
    ).fetchone()
    tasks = conn.execute(
        "SELECT * FROM pm_template_tasks WHERE pm_id = ? ORDER BY step_no ASC",
        (schedule["pm_id"],),
    ).fetchall()

    wo_number = generate_wo_number(conn)
    wo_type = "PdM" if schedule["trigger_type"] == "Condition" else "PM"
    crit_to_prio = {"A": "High", "B": "Medium", "C": "Low"}
    priority = "Critical" if wo_type == "PdM" else crit_to_prio.get(asset["criticality"], "Medium")
    status = "Assigned" if schedule["assigned_tech_id"] else "Approved"
    due_date = (
        schedule["next_due_date"]
        if schedule["next_due_date"] and schedule["next_due_date"] >= today.isoformat()
        else (today + timedelta(days=2 if wo_type == "PdM" else 3)).isoformat()
    )
    desc = trigger_reason or (
        f"Auto-triggered {schedule['trigger_type']}-based {wo_type} from {tpl['pm_code']}. "
        f"{tpl['safety_loto_note'] or ''}"
    ).strip()

    cur = conn.execute(
        """
        INSERT INTO work_orders (
            wo_number, title, description, pm_schedule_id, asset_id,
            assigned_tech_id, wo_type, priority, status, due_date,
            created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            wo_number,
            f"[{tpl['pm_code']}] {tpl['title']}",
            desc,
            schedule["schedule_id"],
            schedule["asset_id"],
            schedule["assigned_tech_id"],
            wo_type,
            priority,
            status,
            due_date,
            now,
            now,
        ),
    )
    wo_id = cur.lastrowid

    for tsk in tasks:
        conn.execute(
            """
            INSERT INTO wo_tasks (
                wo_id, step_no, description, input_type, min_standard, max_standard
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                wo_id,
                tsk["step_no"],
                tsk["instruction"],
                tsk["input_type"],
                tsk["min_standard"],
                tsk["max_standard"],
            ),
        )

    if advance_schedule:
        if schedule["trigger_type"] == "Time":
            days = _interval_to_days(float(schedule["interval_value"]), schedule["interval_unit"])
            if schedule["schedule_mode"] == "Fixed" and schedule["next_due_date"]:
                try:
                    base = date.fromisoformat(schedule["next_due_date"])
                    while base <= today:
                        base += timedelta(days=days)
                    new_due = base.isoformat()
                except ValueError:
                    new_due = (today + timedelta(days=days)).isoformat()
            else:
                new_due = (today + timedelta(days=days)).isoformat()
            conn.execute(
                "UPDATE pm_schedules SET next_due_date = ?, last_triggered_at = ? WHERE schedule_id = ?",
                (new_due, now, schedule["schedule_id"]),
            )
        elif schedule["trigger_type"] == "Meter" and schedule["meter_id"]:
            meter = conn.execute(
                "SELECT current_reading FROM asset_meters WHERE meter_id = ?",
                (schedule["meter_id"],),
            ).fetchone()
            base_val = float(meter["current_reading"]) if meter else float(schedule["next_due_meter"] or 0)
            new_meter_due = round(base_val + float(schedule["interval_value"]), 2)
            conn.execute(
                "UPDATE pm_schedules SET next_due_meter = ?, last_triggered_at = ? WHERE schedule_id = ?",
                (new_meter_due, now, schedule["schedule_id"]),
            )
        else:
            conn.execute(
                "UPDATE pm_schedules SET last_triggered_at = ? WHERE schedule_id = ?",
                (now, schedule["schedule_id"]),
            )

    if wo_type == "PdM":
        dispatch_line_notification(
            conn,
            "pdm.triggered",
            f"[PdM ALERT] {wo_number} on {asset['asset_code']} ({asset['name']}): {desc}",
            {"wo_id": wo_id, "asset_code": asset["asset_code"]},
        )

    return {
        "wo_id": wo_id,
        "wo_number": wo_number,
        "wo_type": wo_type,
        "schedule_id": schedule["schedule_id"],
        "asset_code": asset["asset_code"],
        "due_date": due_date,
    }


def evaluate_all_triggers(conn: sqlite3.Connection, asset_id: int | None = None) -> list[dict]:
    """Scan Time-based (within lead_time_days), Meter-based, and Condition-based (PdM) schedules."""
    today = date.today()
    params: list[object] = []
    asset_clause = ""
    if asset_id is not None:
        asset_clause = "AND s.asset_id = ?"
        params.append(asset_id)

    schedules = conn.execute(
        f"""
        SELECT s.*, m.current_reading, m.meter_type, m.unit AS meter_unit
        FROM pm_schedules s
        LEFT JOIN asset_meters m ON m.meter_id = s.meter_id
        WHERE s.is_active = 1 {asset_clause}
          AND NOT EXISTS (
              SELECT 1 FROM work_orders w
              WHERE w.pm_schedule_id = s.schedule_id
                AND w.status NOT IN ('Completed', 'Closed')
          )
        ORDER BY s.schedule_id ASC
        """,
        params,
    ).fetchall()

    created: list[dict] = []
    for s in schedules:
        ttype = s["trigger_type"]
        if ttype == "Time" and s["next_due_date"]:
            cutoff = (today + timedelta(days=int(s["lead_time_days"] or 0))).isoformat()
            if s["next_due_date"] <= cutoff:
                created.append(
                    create_wo_from_schedule(
                        conn,
                        s,
                        advance_schedule=True,
                        trigger_reason=f"Time-based PM due on {s['next_due_date']} (lead time {s['lead_time_days']}d)",
                    )
                )
        elif ttype == "Meter" and s["meter_id"] and s["next_due_meter"] is not None:
            reading = float(s["current_reading"] or 0.0)
            if reading >= float(s["next_due_meter"]):
                created.append(
                    create_wo_from_schedule(
                        conn,
                        s,
                        advance_schedule=True,
                        trigger_reason=f"Meter trigger reached: {s['meter_type']} = {reading} {s['meter_unit']} (threshold {s['next_due_meter']})",
                    )
                )
        elif ttype == "Condition" and s["meter_id"] and s["condition_threshold"] is not None:
            reading = float(s["current_reading"] or 0.0)
            if reading >= float(s["condition_threshold"]):
                created.append(
                    create_wo_from_schedule(
                        conn,
                        s,
                        advance_schedule=True,
                        trigger_reason=f"Condition/PdM sensor alert: {s['meter_type']} = {reading} {s['meter_unit']} exceeded threshold {s['condition_threshold']}",
                    )
                )
    return created
