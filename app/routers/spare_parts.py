"""Module 4: Spare Parts, Multi-Warehouse Inventory, Reserve/Release & Tool Crib API."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.database import db_session
from app.schemas import InventoryTxCreate, PartCreate, PartUpdate, WarehouseCreate
from app.security import get_current_user, require_roles
from app.services.integrations import dispatch_erp_webhook, dispatch_line_notification

router = APIRouter(tags=["Module 4: Spare Parts & Inventory"])


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def apply_inventory_tx(
    conn: sqlite3.Connection,
    part_id: int,
    warehouse_id: int,
    tx_type: str,
    qty: float,
    wo_id: Optional[int] = None,
    reference: str = "",
    performed_by: str = "System",
    notes: str = "",
) -> dict:
    """Atomically execute Receive, Issue, Return, Reserve, Release, Adjust, ToolBorrow, or ToolReturn."""
    now = _now()
    part = conn.execute("SELECT * FROM parts WHERE part_id = ?", (part_id,)).fetchone()
    if not part:
        raise HTTPException(status_code=404, detail="Spare part not found.")
    wh = conn.execute("SELECT * FROM warehouses WHERE warehouse_id = ?", (warehouse_id,)).fetchone()
    if not wh:
        raise HTTPException(status_code=404, detail="Warehouse not found.")

    bal = conn.execute(
        "SELECT * FROM inventory_balances WHERE part_id = ? AND warehouse_id = ?",
        (part_id, warehouse_id),
    ).fetchone()
    if not bal:
        conn.execute(
            "INSERT INTO inventory_balances (part_id, warehouse_id, qty_on_hand, qty_reserved, qty_available) VALUES (?, ?, 0, 0, 0)",
            (part_id, warehouse_id),
        )
        on_hand, reserved = 0.0, 0.0
    else:
        on_hand = float(bal["qty_on_hand"])
        reserved = float(bal["qty_reserved"])

    available = round(on_hand - reserved, 4)

    if tx_type in ("Receive", "Return", "ToolReturn"):
        if qty <= 0:
            raise HTTPException(status_code=400, detail="Quantity must be > 0.")
        on_hand = round(on_hand + qty, 4)
    elif tx_type in ("Issue", "ToolBorrow"):
        if qty <= 0:
            raise HTTPException(status_code=400, detail="Quantity must be > 0.")
        if on_hand < qty:
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient stock for {part['part_number']}: on hand {on_hand} {part['uom']}, requested {qty}.",
            )
        # Consume from reserved first if available, else unreserved
        used_from_res = min(reserved, qty)
        reserved = round(reserved - used_from_res, 4)
        on_hand = round(on_hand - qty, 4)
    elif tx_type == "Reserve":
        if qty <= 0:
            raise HTTPException(status_code=400, detail="Quantity must be > 0.")
        if available < qty:
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient available stock to reserve ({available} {part['uom']} available).",
            )
        reserved = round(reserved + qty, 4)
    elif tx_type == "Release":
        if qty <= 0:
            raise HTTPException(status_code=400, detail="Quantity must be > 0.")
        reserved = round(max(0.0, reserved - qty), 4)
    elif tx_type == "Adjust":
        on_hand = round(max(0.0, qty), 4)
        if reserved > on_hand:
            reserved = on_hand
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported transaction type: {tx_type}")

    new_available = round(on_hand - reserved, 4)
    conn.execute(
        """
        UPDATE inventory_balances
        SET qty_on_hand = ?, qty_reserved = ?, qty_available = ?
        WHERE part_id = ? AND warehouse_id = ?
        """,
        (on_hand, reserved, new_available, part_id, warehouse_id),
    )

    unit_cost = float(part["unit_cost"])
    cur = conn.execute(
        """
        INSERT INTO inventory_transactions (
            part_id, warehouse_id, wo_id, tx_type, qty, unit_cost_snapshot,
            reference, performed_by, notes, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (part_id, warehouse_id, wo_id, tx_type, qty, unit_cost, reference.strip(), performed_by, notes.strip(), now),
    )

    # Recalculate WO parts_cost if linked to a Work Order
    if wo_id is not None:
        conn.execute(
            """
            UPDATE work_orders
            SET parts_cost = COALESCE((
                SELECT ROUND(SUM(
                    CASE tx_type
                        WHEN 'Issue' THEN qty * unit_cost_snapshot
                        WHEN 'Return' THEN -(qty * unit_cost_snapshot)
                        ELSE 0
                    END
                ), 2)
                FROM inventory_transactions
                WHERE wo_id = ?
            ), 0.0),
                updated_at = ?
            WHERE wo_id = ?
            """,
            (wo_id, now, wo_id),
        )

    # Trigger Stock Alert & ERP sync if below reorder point
    total_avail = float(
        conn.execute(
            "SELECT COALESCE(SUM(qty_available), 0) FROM inventory_balances WHERE part_id = ?",
            (part_id,),
        ).fetchone()[0]
    )
    if tx_type in ("Issue", "Reserve") and total_avail <= float(part["reorder_point"]):
        dispatch_line_notification(
            conn,
            "inventory.low_stock",
            f"[STOCK ALERT] {part['part_number']} ({part['name']}): Available {total_avail} {part['uom']} <= Reorder Pt {part['reorder_point']}",
            {"part_number": part["part_number"], "qty_available": total_avail},
        )
    if tx_type == "Issue":
        dispatch_erp_webhook(
            conn,
            "inventory.issued",
            {
                "part_number": part["part_number"],
                "qty": qty,
                "unit_cost": unit_cost,
                "total_cost": round(qty * unit_cost, 2),
                "wo_id": wo_id,
                "reference": reference,
            },
        )

    return {
        "tx_id": cur.lastrowid,
        "part_id": part_id,
        "warehouse_id": warehouse_id,
        "tx_type": tx_type,
        "qty": qty,
        "unit_cost_snapshot": unit_cost,
        "qty_on_hand": on_hand,
        "qty_reserved": reserved,
        "qty_available": new_available,
    }


@router.get("/api/warehouses")
def list_warehouses() -> list[dict]:
    """List warehouse locations and bin counts."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT w.*,
                   COUNT(ib.balance_id) AS sku_count,
                   COALESCE(ROUND(SUM(ib.qty_on_hand * p.unit_cost), 2), 0.0) AS total_value
            FROM warehouses w
            LEFT JOIN inventory_balances ib ON ib.warehouse_id = w.warehouse_id
            LEFT JOIN parts p ON p.part_id = ib.part_id
            GROUP BY w.warehouse_id
            ORDER BY w.warehouse_id ASC
            """
        ).fetchall()
        return [dict(r) for r in rows]


@router.post("/api/warehouses", status_code=201)
def create_warehouse(
    payload: WarehouseCreate,
    _user: dict = Depends(require_roles("Admin", "Supervisor", "Storekeeper")),
) -> dict:
    """Create a warehouse / bin location."""
    with db_session() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO warehouses (name, bin_location, description) VALUES (?, ?, ?)",
                (payload.name.strip(), payload.bin_location.strip(), payload.description.strip()),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="Warehouse & bin location already exists.")
        return dict(conn.execute("SELECT * FROM warehouses WHERE warehouse_id = ?", (cur.lastrowid,)).fetchone())


@router.get("/api/parts")
def list_parts(
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    is_tool: Optional[int] = Query(default=None),
    stock_status: Optional[str] = Query(default=None),
) -> list[dict]:
    """List spare parts & tool crib items with aggregated balances across warehouses."""
    conditions: list[str] = []
    params: list[object] = []

    if search:
        like = f"%{search.strip()}%"
        conditions.append("(p.part_number LIKE ? OR p.name LIKE ? OR p.name_th LIKE ? OR p.supplier LIKE ?)")
        params.extend([like, like, like, like])
    if category:
        conditions.append("p.category = ?")
        params.append(category)
    if is_tool is not None:
        conditions.append("p.is_tool = ?")
        params.append(is_tool)

    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    with db_session() as conn:
        rows = conn.execute(
            f"""
            SELECT p.*,
                   COALESCE(SUM(ib.qty_on_hand), 0.0) AS qty_on_hand,
                   COALESCE(SUM(ib.qty_reserved), 0.0) AS qty_reserved,
                   COALESCE(SUM(ib.qty_available), 0.0) AS qty_available
            FROM parts p
            LEFT JOIN inventory_balances ib ON ib.part_id = p.part_id
            {where_sql}
            GROUP BY p.part_id
            ORDER BY p.is_tool ASC, p.part_number ASC
            """,
            params,
        ).fetchall()

        balances = conn.execute(
            """
            SELECT ib.*, w.name AS warehouse_name, w.bin_location
            FROM inventory_balances ib
            JOIN warehouses w ON w.warehouse_id = ib.warehouse_id
            """
        ).fetchall()
        bal_by_part: dict[int, list[dict]] = {}
        for b in balances:
            bal_by_part.setdefault(b["part_id"], []).append(dict(b))

        result = []
        for r in rows:
            item = dict(r)
            item["is_tool"] = bool(item["is_tool"])
            avail = float(item["qty_available"])
            on_hand = float(item["qty_on_hand"])
            if on_hand <= 0:
                st = "out"
            elif avail <= float(item["reorder_point"]) or on_hand <= float(item["min_stock"]):
                st = "low"
            else:
                st = "ok"
            if stock_status and st != stock_status:
                continue
            item["stock_status"] = st
            item["inventory_value"] = round(on_hand * float(item["unit_cost"]), 2)
            item["balances"] = bal_by_part.get(item["part_id"], [])
            result.append(item)
        return result


@router.post("/api/parts", status_code=201)
def create_part(
    payload: PartCreate,
    user: dict = Depends(require_roles("Admin", "Supervisor", "Storekeeper")),
) -> dict:
    """Create a spare part or special Tool Crib item with optional opening balance."""
    now = _now()
    pnum = payload.part_number.strip().upper()
    with db_session() as conn:
        try:
            cur = conn.execute(
                """
                INSERT INTO parts (
                    part_number, name, name_th, category, is_tool, uom,
                    unit_cost, min_stock, reorder_point, supplier, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pnum, payload.name.strip(), payload.name_th.strip(), payload.category.strip(),
                    1 if payload.is_tool else 0, payload.uom.strip() or "pcs",
                    payload.unit_cost, payload.min_stock, payload.reorder_point,
                    payload.supplier.strip(), payload.notes.strip(), now, now,
                ),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail=f"Part number '{pnum}' already exists.")
        pid = cur.lastrowid

        wh_id = payload.warehouse_id
        if wh_id is None:
            wh = conn.execute("SELECT warehouse_id FROM warehouses ORDER BY warehouse_id ASC LIMIT 1").fetchone()
            wh_id = wh["warehouse_id"] if wh else None
        if wh_id is not None:
            conn.execute(
                "INSERT INTO inventory_balances (part_id, warehouse_id, qty_on_hand, qty_reserved, qty_available) VALUES (?, ?, 0, 0, 0)",
                (pid, wh_id),
            )
            if payload.initial_qty > 0:
                apply_inventory_tx(
                    conn, pid, wh_id, "Receive", payload.initial_qty,
                    reference="OPENING", performed_by=user["full_name"], notes="Opening stock",
                )
        return dict(conn.execute("SELECT * FROM parts WHERE part_id = ?", (pid,)).fetchone())


@router.get("/api/parts/{part_id}")
def get_part(part_id: int) -> dict:
    """Get part details, per-warehouse balances, BOM asset usage, and recent transaction ledger."""
    with db_session() as conn:
        row = conn.execute("SELECT * FROM parts WHERE part_id = ?", (part_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Part not found.")
        part = dict(row)
        part["is_tool"] = bool(part["is_tool"])
        part["balances"] = [
            dict(r)
            for r in conn.execute(
                """
                SELECT ib.*, w.name AS warehouse_name, w.bin_location
                FROM inventory_balances ib
                JOIN warehouses w ON w.warehouse_id = ib.warehouse_id
                WHERE ib.part_id = ?
                """,
                (part_id,),
            ).fetchall()
        ]
        part["transactions"] = [
            dict(r)
            for r in conn.execute(
                """
                SELECT tx.*, w.name AS warehouse_name, w.bin_location, wo.wo_number
                FROM inventory_transactions tx
                JOIN warehouses w ON w.warehouse_id = tx.warehouse_id
                LEFT JOIN work_orders wo ON wo.wo_id = tx.wo_id
                WHERE tx.part_id = ?
                ORDER BY tx.tx_id DESC LIMIT 50
                """,
                (part_id,),
            ).fetchall()
        ]
        part["used_in_assets"] = [
            dict(r)
            for r in conn.execute(
                """
                SELECT b.quantity_required, a.asset_id, a.asset_code, a.name, a.name_th
                FROM asset_bom b
                JOIN assets a ON a.asset_id = b.asset_id
                WHERE b.part_id = ?
                """,
                (part_id,),
            ).fetchall()
        ]
        return part


@router.put("/api/parts/{part_id}")
def update_part(
    part_id: int,
    payload: PartUpdate,
    _user: dict = Depends(require_roles("Admin", "Supervisor", "Storekeeper")),
) -> dict:
    """Update part catalog fields."""
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No fields provided.")
    if "is_tool" in updates and updates["is_tool"] is not None:
        updates["is_tool"] = 1 if updates["is_tool"] else 0
    updates["updated_at"] = _now()
    set_sql = ", ".join(f"{k} = ?" for k in updates.keys())
    with db_session() as conn:
        if not conn.execute("SELECT 1 FROM parts WHERE part_id = ?", (part_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Part not found.")
        conn.execute(f"UPDATE parts SET {set_sql} WHERE part_id = ?", [*updates.values(), part_id])
        return dict(conn.execute("SELECT * FROM parts WHERE part_id = ?", (part_id,)).fetchone())


@router.post("/api/parts/{part_id}/transactions", status_code=201)
def record_part_transaction(
    part_id: int,
    payload: InventoryTxCreate,
    user: dict = Depends(require_roles("Admin", "Supervisor", "Storekeeper", "Technician")),
) -> dict:
    """Execute Receive, Issue, Return, Reserve, Release, Adjust, ToolBorrow, or ToolReturn."""
    if payload.tx_type in ("Receive", "Adjust") and user["role"] not in ("Admin", "Supervisor", "Storekeeper"):
        raise HTTPException(status_code=403, detail="Only Storekeeper, Supervisor, or Admin can Receive/Adjust stock.")
    with db_session() as conn:
        return apply_inventory_tx(
            conn=conn,
            part_id=part_id,
            warehouse_id=payload.warehouse_id,
            tx_type=payload.tx_type,
            qty=payload.qty,
            wo_id=payload.wo_id,
            reference=payload.reference,
            performed_by=user["full_name"],
            notes=payload.notes,
        )


@router.get("/api/inventory/transactions")
def list_all_transactions(limit: int = Query(default=60, ge=1, le=500)) -> list[dict]:
    """Global inventory transaction ledger across all parts and warehouses."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT tx.*, p.part_number, p.name AS part_name, p.uom,
                   w.name AS warehouse_name, w.bin_location, wo.wo_number
            FROM inventory_transactions tx
            JOIN parts p ON p.part_id = tx.part_id
            JOIN warehouses w ON w.warehouse_id = tx.warehouse_id
            LEFT JOIN work_orders wo ON wo.wo_id = tx.wo_id
            ORDER BY tx.tx_id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


@router.delete("/api/parts/{part_id}")
def delete_part(
    part_id: int,
    _user: dict = Depends(require_roles("Admin", "Storekeeper")),
) -> dict:
    """Delete a part if it has no transaction history."""
    with db_session() as conn:
        row = conn.execute("SELECT part_number FROM parts WHERE part_id = ?", (part_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Part not found.")
        try:
            conn.execute("DELETE FROM parts WHERE part_id = ?", (part_id,))
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="Cannot delete part with existing transaction ledger.")
        return {"deleted": True, "part_id": part_id, "part_number": row["part_number"]}
