"""SQLite database connection management and schema definition."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "cmms.db"


def get_db_path() -> Path:
    """Return the configured SQLite database file path."""
    env_path = os.environ.get("CMMS_DB_PATH")
    if env_path:
        return Path(env_path)
    return DEFAULT_DB_PATH


def get_connection() -> sqlite3.Connection:
    """Open a SQLite connection configured with row_factory and foreign keys."""
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def db_session() -> Iterator[sqlite3.Connection]:
    """Context manager yielding a transactional SQLite connection."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS assets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    name_th TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT 'Machinery',
    location TEXT NOT NULL,
    department TEXT NOT NULL DEFAULT '',
    manufacturer TEXT NOT NULL DEFAULT '',
    model TEXT NOT NULL DEFAULT '',
    serial_number TEXT NOT NULL DEFAULT '',
    install_date TEXT NOT NULL DEFAULT '',
    warranty_expiry TEXT NOT NULL DEFAULT '',
    criticality TEXT NOT NULL DEFAULT 'Medium',
    status TEXT NOT NULL DEFAULT 'Running',
    runtime_hours REAL NOT NULL DEFAULT 0.0,
    purchase_cost REAL NOT NULL DEFAULT 0.0,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pm_plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pm_code TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    title_th TEXT NOT NULL DEFAULT '',
    asset_id INTEGER NOT NULL,
    frequency TEXT NOT NULL DEFAULT 'Monthly',
    interval_days INTEGER NOT NULL DEFAULT 30,
    checklist TEXT NOT NULL DEFAULT '[]',
    assigned_to TEXT NOT NULL DEFAULT '',
    priority TEXT NOT NULL DEFAULT 'Medium',
    estimated_hours REAL NOT NULL DEFAULT 1.0,
    last_completed_date TEXT NOT NULL DEFAULT '',
    next_due_date TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (asset_id) REFERENCES assets(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS work_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    wo_number TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    asset_id INTEGER NOT NULL,
    pm_plan_id INTEGER,
    wo_type TEXT NOT NULL DEFAULT 'Corrective',
    priority TEXT NOT NULL DEFAULT 'Medium',
    status TEXT NOT NULL DEFAULT 'Open',
    requester TEXT NOT NULL DEFAULT '',
    assigned_to TEXT NOT NULL DEFAULT '',
    due_date TEXT NOT NULL DEFAULT '',
    started_at TEXT NOT NULL DEFAULT '',
    completed_at TEXT NOT NULL DEFAULT '',
    downtime_hours REAL NOT NULL DEFAULT 0.0,
    labor_hours REAL NOT NULL DEFAULT 0.0,
    labor_rate REAL NOT NULL DEFAULT 350.0,
    labor_cost REAL NOT NULL DEFAULT 0.0,
    parts_cost REAL NOT NULL DEFAULT 0.0,
    failure_code TEXT NOT NULL DEFAULT '',
    root_cause TEXT NOT NULL DEFAULT '',
    resolution TEXT NOT NULL DEFAULT '',
    checklist TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (asset_id) REFERENCES assets(id) ON DELETE CASCADE,
    FOREIGN KEY (pm_plan_id) REFERENCES pm_plans(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS spare_parts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    part_number TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    name_th TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT 'Other',
    warehouse_location TEXT NOT NULL DEFAULT '',
    quantity REAL NOT NULL DEFAULT 0.0,
    min_stock REAL NOT NULL DEFAULT 5.0,
    unit TEXT NOT NULL DEFAULT 'pcs',
    unit_cost REAL NOT NULL DEFAULT 0.0,
    supplier TEXT NOT NULL DEFAULT '',
    compatible_assets TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS work_order_parts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    work_order_id INTEGER NOT NULL,
    spare_part_id INTEGER NOT NULL,
    quantity REAL NOT NULL,
    unit_cost REAL NOT NULL,
    total_cost REAL NOT NULL,
    used_at TEXT NOT NULL,
    FOREIGN KEY (work_order_id) REFERENCES work_orders(id) ON DELETE CASCADE,
    FOREIGN KEY (spare_part_id) REFERENCES spare_parts(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS stock_transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    spare_part_id INTEGER NOT NULL,
    tx_type TEXT NOT NULL,
    quantity_change REAL NOT NULL,
    balance_after REAL NOT NULL,
    reference TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    performed_by TEXT NOT NULL DEFAULT 'System',
    created_at TEXT NOT NULL,
    FOREIGN KEY (spare_part_id) REFERENCES spare_parts(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_assets_status ON assets(status);
CREATE INDEX IF NOT EXISTS idx_assets_category ON assets(category);
CREATE INDEX IF NOT EXISTS idx_wo_asset ON work_orders(asset_id);
CREATE INDEX IF NOT EXISTS idx_wo_status ON work_orders(status);
CREATE INDEX IF NOT EXISTS idx_wo_type ON work_orders(wo_type);
CREATE INDEX IF NOT EXISTS idx_pm_asset ON pm_plans(asset_id);
CREATE INDEX IF NOT EXISTS idx_pm_next_due ON pm_plans(next_due_date);
CREATE INDEX IF NOT EXISTS idx_wop_wo ON work_order_parts(work_order_id);
CREATE INDEX IF NOT EXISTS idx_tx_part ON stock_transactions(spare_part_id);
"""


def init_db() -> None:
    """Create tables and indexes if they do not exist."""
    with db_session() as conn:
        conn.executescript(SCHEMA_SQL)
