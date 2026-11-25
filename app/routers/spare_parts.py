"""Spare Parts Inventory & Stock Transaction Ledger API router."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.database import db_session
from app.schemas import SparePartCreate, SparePartUpdate, StockAdjustRequest

router = APIRouter(prefix="/api/spare-parts", tags=["Spare Parts"])


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _hydrate_part(row: sqlite3.Row) -> dict:
    item = dict(row)
    qty = float(item.get("quantity", 0.0))
    min_stock = float(item.get("min_stock", 0.0))
    if qty <= 0:
        item["stock_status"] = "out"
    elif qty <= min_stock:
        item["stock_status"] = "low"
    else:
        item["stock_status"] = "ok"
    item["inventory_value"] = round(qty * float(item.get("unit_cost", 0.0)), 2)
    return item


@router.get("")
def list_spare_parts(
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    stock_status: Optional[str] = Query(default=None),
) -> list[dict]:
    """List spare parts with stock health status and valuation."""
    conditions: list[str] = []
    params: list[object] = []

    if search:
        like = f"%{search.strip()}%"
        conditions.append(
            "(part_number LIKE ? OR name LIKE ? OR name_th LIKE ? "
            "OR warehouse_location LIKE ? OR supplier LIKE ? OR compatible_assets LIKE ?)"
        )
        params.extend([like, like, like, like, like, like])
    if category:
        conditions.append("category = ?")
        params.append(category)
    if stock_status == "out":
        conditions.append("quantity <= 0")
    elif stock_status == "low":
        conditions.append("quantity > 0 AND quantity <= min_stock")
    elif stock_status == "low_or_out":
        conditions.append("quantity <= min_stock")
    elif stock_status == "ok":
        conditions.append("quantity > min_stock")

    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    query = f"""
        SELECT *
        FROM spare_parts
        {where_sql}
        ORDER BY
            CASE
                WHEN quantity <= 0 THEN 1
                WHEN quantity <= min_stock THEN 2
                ELSE 3
            END,
            part_number ASC
    """
    with db_session() as conn:
        rows = conn.execute(query, params).fetchall()
        return [_hydrate_part(r) for r in rows]


@router.post("", status_code=201)
def create_spare_part(payload: SparePartCreate) -> dict:
    """Create a new spare part SKU and log initial opening stock if > 0."""
    now = _now()
    with db_session() as conn:
        try:
            cur = conn.execute(
                """
                INSERT INTO spare_parts (
                    part_number, name, name_th, category, warehouse_location,
                    quantity, min_stock, unit, unit_cost, supplier,
                    compatible_assets, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.part_number.strip().upper(),
                    payload.name.strip(),
                    payload.name_th.strip(),
                    payload.category,
                    payload.warehouse_location.strip(),
                    payload.quantity,
                    payload.min_stock,
                    payload.unit.strip() or "pcs",
                    payload.unit_cost,
                    payload.supplier.strip(),
                    payload.compatible_assets.strip(),
                    payload.notes.strip(),
                    now,
                    now,
                ),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(
                status_code=409,
                detail=f"Part number '{payload.part_number}' already exists.",
            )

        if payload.quantity > 0:
            conn.execute(
                """
                INSERT INTO stock_transactions (
                    spare_part_id, tx_type, quantity_change, balance_after,
                    reference, notes, performed_by, created_at
                ) VALUES (?, 'IN', ?, ?, 'OPENING', 'Initial stock creation', 'System', ?)
                """,
                (cur.lastrowid, payload.quantity, payload.quantity, now),
            )

        row = conn.execute(
            "SELECT * FROM spare_parts WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return _hydrate_part(row)


@router.get("/{part_id}")
def get_spare_part(part_id: int) -> dict:
    """Get spare part details along with recent stock transaction history."""
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM spare_parts WHERE id = ?", (part_id,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Spare part not found.")

        part = _hydrate_part(row)
        txs = conn.execute(
            """
            SELECT * FROM stock_transactions
            WHERE spare_part_id = ?
            ORDER BY id DESC
            LIMIT 50
            """,
            (part_id,),
        ).fetchall()
        part["transactions"] = [dict(t) for t in txs]
        return part


@router.put("/{part_id}")
def update_spare_part(part_id: int, payload: SparePartUpdate) -> dict:
    """Update spare part catalog attributes."""
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No fields provided to update.")

    if "part_number" in updates and updates["part_number"] is not None:
        updates["part_number"] = updates["part_number"].strip().upper()
    for k in (
        "name", "name_th", "warehouse_location", "unit",
        "supplier", "compatible_assets", "notes",
    ):
        if k in updates and isinstance(updates[k], str):
            updates[k] = updates[k].strip()

    updates["updated_at"] = _now()
    set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
    values = list(updates.values()) + [part_id]

    with db_session() as conn:
        existing = conn.execute(
            "SELECT id FROM spare_parts WHERE id = ?", (part_id,)
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Spare part not found.")
        try:
            conn.execute(f"UPDATE spare_parts SET {set_clause} WHERE id = ?", values)
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="Part number already exists.")

        row = conn.execute(
            "SELECT * FROM spare_parts WHERE id = ?", (part_id,)
        ).fetchone()
        return _hydrate_part(row)


@router.post("/{part_id}/stock")
def adjust_stock(part_id: int, payload: StockAdjustRequest) -> dict:
    """Record Stock IN, Stock OUT, or physical count ADJUSTMENT."""
    now = _now()
    with db_session() as conn:
        part = conn.execute(
            "SELECT * FROM spare_parts WHERE id = ?", (part_id,)
        ).fetchone()
        if not part:
            raise HTTPException(status_code=404, detail="Spare part not found.")

        current_qty = float(part["quantity"])
        if payload.tx_type == "IN":
            if payload.quantity <= 0:
                raise HTTPException(status_code=400, detail="Quantity must be greater than 0.")
            delta = payload.quantity
            new_qty = round(current_qty + delta, 4)
        elif payload.tx_type == "OUT":
            if payload.quantity <= 0:
                raise HTTPException(status_code=400, detail="Quantity must be greater than 0.")
            if current_qty < payload.quantity:
                raise HTTPException(
                    status_code=400,
                    detail=f"Insufficient stock. Available: {current_qty} {part['unit']}.",
                )
            delta = -payload.quantity
            new_qty = round(current_qty + delta, 4)
        else:  # ADJUST sets exact balance
            new_qty = round(payload.quantity, 4)
            delta = round(new_qty - current_qty, 4)

        conn.execute(
            "UPDATE spare_parts SET quantity = ?, updated_at = ? WHERE id = ?",
            (new_qty, now, part_id),
        )
        conn.execute(
            """
            INSERT INTO stock_transactions (
                spare_part_id, tx_type, quantity_change, balance_after,
                reference, notes, performed_by, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                part_id,
                payload.tx_type,
                delta,
                new_qty,
                payload.reference.strip(),
                payload.notes.strip(),
                payload.performed_by.strip() or "Storekeeper",
                now,
            ),
        )
        row = conn.execute(
            "SELECT * FROM spare_parts WHERE id = ?", (part_id,)
        ).fetchone()
        return _hydrate_part(row)


@router.delete("/{part_id}")
def delete_spare_part(part_id: int) -> dict:
    """Delete a spare part if it has no work order usage history."""
    with db_session() as conn:
        existing = conn.execute(
            "SELECT part_number FROM spare_parts WHERE id = ?", (part_id,)
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Spare part not found.")
        try:
            conn.execute("DELETE FROM spare_parts WHERE id = ?", (part_id,))
        except sqlite3.IntegrityError:
            raise HTTPException(
                status_code=409,
                detail="Cannot delete spare part that has been consumed in work orders.",
            )
        return {"deleted": True, "id": part_id, "part_number": existing["part_number"]}
