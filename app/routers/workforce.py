"""Module 5: Workforce & Vendors API (Skill Matrix, Shifts, Vendors/AMC/SLA, Work Permits / LOTO)."""

from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException

from app.database import db_session
from app.schemas import (
    TechnicianCreate,
    TechnicianUpdate,
    VendorCreate,
    WorkPermitCreate,
    WorkPermitStatusUpdate,
)
from app.security import get_current_user, require_roles

router = APIRouter(prefix="/api/workforce", tags=["Module 5: Workforce & Vendors"])


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ── Technicians & Skill Matrix ────────────────────────────────────────────────
@router.get("/technicians")
def list_technicians() -> list[dict]:
    """List technicians with skill matrix, hourly rate, active WOs, and total logged hours."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT t.*,
                   COALESCE((
                       SELECT COUNT(*) FROM work_orders w
                       WHERE w.assigned_tech_id = t.tech_id AND w.status NOT IN ('Completed', 'Closed')
                   ), 0) AS active_wo_count,
                   COALESCE((
                       SELECT ROUND(SUM(ll.hours_worked), 1) FROM wo_labor_logs ll WHERE ll.tech_id = t.tech_id
                   ), 0.0) AS total_hours_logged
            FROM technicians t
            ORDER BY t.employee_code ASC
            """
        ).fetchall()
    out = []
    for r in rows:
        item = dict(r)
        try:
            item["skills"] = json.loads(item.get("skills") or "[]")
        except json.JSONDecodeError:
            item["skills"] = []
        out.append(item)
    return out


@router.post("/technicians", status_code=201)
def create_technician(
    payload: TechnicianCreate,
    _user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Create a technician profile with skills, shift, and hourly labor rate."""
    with db_session() as conn:
        try:
            cur = conn.execute(
                """
                INSERT INTO technicians (user_id, employee_code, full_name, skills, shift_schedule, hourly_rate, phone, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.user_id,
                    payload.employee_code.strip().upper(),
                    payload.full_name.strip(),
                    json.dumps([s.strip() for s in payload.skills if s.strip()]),
                    payload.shift_schedule.strip(),
                    payload.hourly_rate,
                    payload.phone.strip(),
                    payload.status,
                ),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="Employee code already exists.")
        row = dict(conn.execute("SELECT * FROM technicians WHERE tech_id = ?", (cur.lastrowid,)).fetchone())
        row["skills"] = json.loads(row["skills"])
        return row


@router.put("/technicians/{tech_id}")
def update_technician(
    tech_id: int,
    payload: TechnicianUpdate,
    _user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Update technician skills, shift schedule, hourly rate, or availability status."""
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No fields provided.")
    if "skills" in updates and updates["skills"] is not None:
        updates["skills"] = json.dumps([s.strip() for s in updates["skills"] if s.strip()])
    set_sql = ", ".join(f"{k} = ?" for k in updates.keys())
    with db_session() as conn:
        if not conn.execute("SELECT 1 FROM technicians WHERE tech_id = ?", (tech_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Technician not found.")
        conn.execute(f"UPDATE technicians SET {set_sql} WHERE tech_id = ?", [*updates.values(), tech_id])
        row = dict(conn.execute("SELECT * FROM technicians WHERE tech_id = ?", (tech_id,)).fetchone())
        row["skills"] = json.loads(row["skills"])
        return row


@router.delete("/technicians/{tech_id}")
def delete_technician(
    tech_id: int,
    _user: dict = Depends(require_roles("Admin")),
) -> dict:
    """Delete a technician (blocked if referenced in labor logs)."""
    with db_session() as conn:
        try:
            cur = conn.execute("DELETE FROM technicians WHERE tech_id = ?", (tech_id,))
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="Cannot delete technician with recorded labor logs.")
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Technician not found.")
        return {"deleted": True, "tech_id": tech_id}


# ── External Vendors & SLA / AMC ──────────────────────────────────────────────
@router.get("/vendors")
def list_vendors() -> list[dict]:
    """List external contractors / OEM vendors with SLA hours and AMC expiry."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT v.*,
                   (SELECT COUNT(*) FROM work_orders w WHERE w.vendor_id = v.vendor_id) AS wo_count
            FROM vendors v
            ORDER BY v.company_name ASC
            """
        ).fetchall()
        return [dict(r) for r in rows]


@router.post("/vendors", status_code=201)
def create_vendor(
    payload: VendorCreate,
    _user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Register an external service vendor / AMC contractor."""
    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO vendors (company_name, specialty, contact_name, phone, email, sla_hours, amc_expiry, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.company_name.strip(), payload.specialty.strip(), payload.contact_name.strip(),
                payload.phone.strip(), payload.email.strip(), payload.sla_hours,
                payload.amc_expiry.strip(), payload.notes.strip(),
            ),
        )
        return dict(conn.execute("SELECT * FROM vendors WHERE vendor_id = ?", (cur.lastrowid,)).fetchone())


@router.delete("/vendors/{vendor_id}")
def delete_vendor(
    vendor_id: int,
    _user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Delete a vendor."""
    with db_session() as conn:
        cur = conn.execute("DELETE FROM vendors WHERE vendor_id = ?", (vendor_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Vendor not found.")
        return {"deleted": True, "vendor_id": vendor_id}


# ── Permit to Work (PTW / LOTO) ───────────────────────────────────────────────
@router.get("/permits")
def list_work_permits() -> list[dict]:
    """List safety work permits (LOTO, Hot Work, Electrical, Confined Space) linked to WOs."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT p.*, w.wo_number, w.title AS wo_title, a.asset_code, a.name AS asset_name
            FROM work_permits p
            JOIN work_orders w ON w.wo_id = p.wo_id
            JOIN assets a ON a.asset_id = w.asset_id
            ORDER BY p.permit_id DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]


@router.post("/permits", status_code=201)
def create_work_permit(
    payload: WorkPermitCreate,
    _user: dict = Depends(get_current_user),
) -> dict:
    """Create a Permit to Work / LOTO request linked to a Work Order."""
    now = _now()
    year = date.today().year
    with db_session() as conn:
        if not conn.execute("SELECT 1 FROM work_orders WHERE wo_id = ?", (payload.wo_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Work order not found.")
        cnt = conn.execute("SELECT COUNT(*) FROM work_permits").fetchone()[0] + 1
        pnum = f"PTW-{year}-{cnt:03d}"
        while conn.execute("SELECT 1 FROM work_permits WHERE permit_number = ?", (pnum,)).fetchone():
            cnt += 1
            pnum = f"PTW-{year}-{cnt:03d}"
        cur = conn.execute(
            """
            INSERT INTO work_permits (
                permit_number, wo_id, permit_type, hazards, precautions,
                approved_by, status, valid_from, valid_to, created_at
            ) VALUES (?, ?, ?, ?, ?, '', 'Pending', ?, ?, ?)
            """,
            (pnum, payload.wo_id, payload.permit_type, payload.hazards.strip(), payload.precautions.strip(),
             payload.valid_from.strip() or now, payload.valid_to.strip(), now),
        )
        return dict(conn.execute("SELECT * FROM work_permits WHERE permit_id = ?", (cur.lastrowid,)).fetchone())


@router.patch("/permits/{permit_id}")
def update_work_permit_status(
    permit_id: int,
    payload: WorkPermitStatusUpdate,
    user: dict = Depends(require_roles("Admin", "Supervisor")),
) -> dict:
    """Approve, Activate, or Close a Permit to Work / LOTO."""
    approver = payload.approved_by or user["full_name"]
    with db_session() as conn:
        if not conn.execute("SELECT 1 FROM work_permits WHERE permit_id = ?", (permit_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Permit not found.")
        conn.execute(
            "UPDATE work_permits SET status = ?, approved_by = ? WHERE permit_id = ?",
            (payload.status, approver, permit_id),
        )
        return dict(conn.execute("SELECT * FROM work_permits WHERE permit_id = ?", (permit_id,)).fetchone())
