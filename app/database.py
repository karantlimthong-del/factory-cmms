"""SQLite database management and 7-Module CMMS v2 schema definition (ISO 14224)."""

from __future__ import annotations

import os
import shutil
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "cmms.db"
SCHEMA_VERSION = 3


def get_db_path() -> Path:
    """Return configured SQLite database file path."""
    env_path = os.environ.get("CMMS_DB_PATH")
    if env_path:
        return Path(env_path)
    return DEFAULT_DB_PATH


def get_connection() -> sqlite3.Connection:
    """Open a SQLite connection configured with row_factory, WAL, and foreign keys."""
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=20.0)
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
-- ═══ MODULE 7: SECURITY, ADMIN & INTEGRATION ══════════════════════════════════
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'Requester',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS integration_configs (
    config_key TEXT PRIMARY KEY,
    config_value TEXT NOT NULL DEFAULT '{}',
    is_enabled INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS integration_logs (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel TEXT NOT NULL,
    event_type TEXT NOT NULL,
    status TEXT NOT NULL,
    payload TEXT NOT NULL DEFAULT '{}',
    response_summary TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

-- ═══ MODULE 1: ASSET & LOCATION MANAGEMENT (ISO 14224) ════════════════════════
CREATE TABLE IF NOT EXISTS locations (
    location_id INTEGER PRIMARY KEY AUTOINCREMENT,
    parent_location_id INTEGER,
    location_code TEXT UNIQUE NOT NULL,
    location_type TEXT NOT NULL DEFAULT 'Line',
    name TEXT NOT NULL,
    name_th TEXT NOT NULL DEFAULT '',
    cost_center TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (parent_location_id) REFERENCES locations(location_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS assets (
    asset_id INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    name_th TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT 'Machinery',
    location_id INTEGER NOT NULL,
    parent_asset_id INTEGER,
    asset_level TEXT NOT NULL DEFAULT 'Machine',
    criticality TEXT NOT NULL DEFAULT 'B',
    status TEXT NOT NULL DEFAULT 'Running',
    manufacturer TEXT NOT NULL DEFAULT '',
    model TEXT NOT NULL DEFAULT '',
    serial_number TEXT NOT NULL DEFAULT '',
    install_date TEXT NOT NULL DEFAULT '',
    warranty_expiry TEXT NOT NULL DEFAULT '',
    purchase_cost REAL NOT NULL DEFAULT 0.0,
    qr_code TEXT NOT NULL DEFAULT '',
    manual_url TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    wideiot_enabled INTEGER NOT NULL DEFAULT 0,
    wideiot_gateway_id TEXT NOT NULL DEFAULT '',
    wideiot_device_id TEXT NOT NULL DEFAULT '',
    wideiot_topic TEXT NOT NULL DEFAULT '',
    wideiot_tag_map TEXT NOT NULL DEFAULT '{}',
    wideiot_last_seen TEXT NOT NULL DEFAULT '',
    wideiot_last_payload TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (location_id) REFERENCES locations(location_id) ON DELETE RESTRICT,
    FOREIGN KEY (parent_asset_id) REFERENCES assets(asset_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS asset_meters (
    meter_id INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id INTEGER NOT NULL,
    meter_type TEXT NOT NULL,
    current_reading REAL NOT NULL DEFAULT 0.0,
    unit TEXT NOT NULL DEFAULT 'hrs',
    updated_at TEXT NOT NULL,
    FOREIGN KEY (asset_id) REFERENCES assets(asset_id) ON DELETE CASCADE
);

-- ═══ MODULE 4: SPARE PARTS & INVENTORY ════════════════════════════════════════
CREATE TABLE IF NOT EXISTS parts (
    part_id INTEGER PRIMARY KEY AUTOINCREMENT,
    part_number TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    name_th TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT 'Other',
    is_tool INTEGER NOT NULL DEFAULT 0,
    uom TEXT NOT NULL DEFAULT 'pcs',
    unit_cost REAL NOT NULL DEFAULT 0.0,
    min_stock REAL NOT NULL DEFAULT 5.0,
    reorder_point REAL NOT NULL DEFAULT 8.0,
    supplier TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouses (
    warehouse_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    bin_location TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    UNIQUE(name, bin_location)
);

CREATE TABLE IF NOT EXISTS inventory_balances (
    balance_id INTEGER PRIMARY KEY AUTOINCREMENT,
    part_id INTEGER NOT NULL,
    warehouse_id INTEGER NOT NULL,
    qty_on_hand REAL NOT NULL DEFAULT 0.0,
    qty_reserved REAL NOT NULL DEFAULT 0.0,
    qty_available REAL NOT NULL DEFAULT 0.0,
    UNIQUE(part_id, warehouse_id),
    FOREIGN KEY (part_id) REFERENCES parts(part_id) ON DELETE CASCADE,
    FOREIGN KEY (warehouse_id) REFERENCES warehouses(warehouse_id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS asset_bom (
    bom_id INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id INTEGER NOT NULL,
    part_id INTEGER NOT NULL,
    quantity_required REAL NOT NULL DEFAULT 1.0,
    notes TEXT NOT NULL DEFAULT '',
    UNIQUE(asset_id, part_id),
    FOREIGN KEY (asset_id) REFERENCES assets(asset_id) ON DELETE CASCADE,
    FOREIGN KEY (part_id) REFERENCES parts(part_id) ON DELETE CASCADE
);

-- ═══ MODULE 5: WORKFORCE & VENDORS ════════════════════════════════════════════
CREATE TABLE IF NOT EXISTS technicians (
    tech_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    employee_code TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    skills TEXT NOT NULL DEFAULT '[]',
    shift_schedule TEXT NOT NULL DEFAULT 'Day (08:00-17:00)',
    hourly_rate REAL NOT NULL DEFAULT 350.0,
    phone TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Available',
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS vendors (
    vendor_id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_name TEXT NOT NULL,
    specialty TEXT NOT NULL DEFAULT '',
    contact_name TEXT NOT NULL DEFAULT '',
    phone TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    sla_hours REAL NOT NULL DEFAULT 24.0,
    amc_expiry TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT ''
);

-- ═══ MODULE 3: PM & SCHEDULING ════════════════════════════════════════════════
CREATE TABLE IF NOT EXISTS pm_templates (
    pm_id INTEGER PRIMARY KEY AUTOINCREMENT,
    pm_code TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    title_th TEXT NOT NULL DEFAULT '',
    estimated_hours REAL NOT NULL DEFAULT 2.0,
    safety_loto_note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pm_template_tasks (
    template_task_id INTEGER PRIMARY KEY AUTOINCREMENT,
    pm_id INTEGER NOT NULL,
    step_no INTEGER NOT NULL DEFAULT 1,
    instruction TEXT NOT NULL,
    input_type TEXT NOT NULL DEFAULT 'Checkbox',
    min_standard REAL,
    max_standard REAL,
    FOREIGN KEY (pm_id) REFERENCES pm_templates(pm_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS pm_schedules (
    schedule_id INTEGER PRIMARY KEY AUTOINCREMENT,
    pm_id INTEGER NOT NULL,
    asset_id INTEGER NOT NULL,
    assigned_tech_id INTEGER,
    trigger_type TEXT NOT NULL DEFAULT 'Time',
    schedule_mode TEXT NOT NULL DEFAULT 'Fixed',
    interval_value REAL NOT NULL DEFAULT 30.0,
    interval_unit TEXT NOT NULL DEFAULT 'Days',
    lead_time_days INTEGER NOT NULL DEFAULT 3,
    next_due_date TEXT NOT NULL DEFAULT '',
    meter_id INTEGER,
    next_due_meter REAL,
    condition_threshold REAL,
    last_triggered_at TEXT NOT NULL DEFAULT '',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    FOREIGN KEY (pm_id) REFERENCES pm_templates(pm_id) ON DELETE CASCADE,
    FOREIGN KEY (asset_id) REFERENCES assets(asset_id) ON DELETE CASCADE,
    FOREIGN KEY (assigned_tech_id) REFERENCES technicians(tech_id) ON DELETE SET NULL,
    FOREIGN KEY (meter_id) REFERENCES asset_meters(meter_id) ON DELETE SET NULL
);

-- ═══ MODULE 2: WORK ORDER MANAGEMENT (CENTRAL HUB) ════════════════════════════
CREATE TABLE IF NOT EXISTS work_requests (
    request_id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_number TEXT UNIQUE NOT NULL,
    requester_id INTEGER,
    requester_name TEXT NOT NULL DEFAULT 'Operator',
    asset_id INTEGER NOT NULL,
    symptom TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'Medium',
    images TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'Pending',
    converted_wo_id INTEGER,
    created_at TEXT NOT NULL,
    FOREIGN KEY (requester_id) REFERENCES users(user_id) ON DELETE SET NULL,
    FOREIGN KEY (asset_id) REFERENCES assets(asset_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS work_orders (
    wo_id INTEGER PRIMARY KEY AUTOINCREMENT,
    wo_number TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    request_id INTEGER,
    pm_schedule_id INTEGER,
    asset_id INTEGER NOT NULL,
    assigned_tech_id INTEGER,
    vendor_id INTEGER,
    wo_type TEXT NOT NULL DEFAULT 'CM',
    priority TEXT NOT NULL DEFAULT 'Medium',
    status TEXT NOT NULL DEFAULT 'Requested',
    problem_code TEXT NOT NULL DEFAULT '',
    cause_code TEXT NOT NULL DEFAULT '',
    action_code TEXT NOT NULL DEFAULT '',
    downtime_start TEXT NOT NULL DEFAULT '',
    downtime_end TEXT NOT NULL DEFAULT '',
    actual_start TEXT NOT NULL DEFAULT '',
    actual_end TEXT NOT NULL DEFAULT '',
    due_date TEXT NOT NULL DEFAULT '',
    resolution TEXT NOT NULL DEFAULT '',
    parts_cost REAL NOT NULL DEFAULT 0.0,
    labor_cost REAL NOT NULL DEFAULT 0.0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (request_id) REFERENCES work_requests(request_id) ON DELETE SET NULL,
    FOREIGN KEY (pm_schedule_id) REFERENCES pm_schedules(schedule_id) ON DELETE SET NULL,
    FOREIGN KEY (asset_id) REFERENCES assets(asset_id) ON DELETE CASCADE,
    FOREIGN KEY (assigned_tech_id) REFERENCES technicians(tech_id) ON DELETE SET NULL,
    FOREIGN KEY (vendor_id) REFERENCES vendors(vendor_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS wo_tasks (
    task_id INTEGER PRIMARY KEY AUTOINCREMENT,
    wo_id INTEGER NOT NULL,
    step_no INTEGER NOT NULL DEFAULT 1,
    description TEXT NOT NULL,
    input_type TEXT NOT NULL DEFAULT 'Checkbox',
    input_value TEXT NOT NULL DEFAULT '',
    min_standard REAL,
    max_standard REAL,
    is_abnormal INTEGER NOT NULL DEFAULT 0,
    is_completed INTEGER NOT NULL DEFAULT 0,
    auto_cm_wo_id INTEGER,
    FOREIGN KEY (wo_id) REFERENCES work_orders(wo_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS wo_labor_logs (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    wo_id INTEGER NOT NULL,
    tech_id INTEGER NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL DEFAULT '',
    hours_worked REAL NOT NULL DEFAULT 0.0,
    hourly_rate_snapshot REAL NOT NULL DEFAULT 350.0,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (wo_id) REFERENCES work_orders(wo_id) ON DELETE CASCADE,
    FOREIGN KEY (tech_id) REFERENCES technicians(tech_id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS inventory_transactions (
    tx_id INTEGER PRIMARY KEY AUTOINCREMENT,
    part_id INTEGER NOT NULL,
    warehouse_id INTEGER NOT NULL,
    wo_id INTEGER,
    tx_type TEXT NOT NULL,
    qty REAL NOT NULL,
    unit_cost_snapshot REAL NOT NULL DEFAULT 0.0,
    reference TEXT NOT NULL DEFAULT '',
    performed_by TEXT NOT NULL DEFAULT 'System',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (part_id) REFERENCES parts(part_id) ON DELETE RESTRICT,
    FOREIGN KEY (warehouse_id) REFERENCES warehouses(warehouse_id) ON DELETE RESTRICT,
    FOREIGN KEY (wo_id) REFERENCES work_orders(wo_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS work_permits (
    permit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    permit_number TEXT UNIQUE NOT NULL,
    wo_id INTEGER NOT NULL,
    permit_type TEXT NOT NULL DEFAULT 'LOTO',
    hazards TEXT NOT NULL DEFAULT '',
    precautions TEXT NOT NULL DEFAULT '',
    approved_by TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Pending',
    valid_from TEXT NOT NULL DEFAULT '',
    valid_to TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (wo_id) REFERENCES work_orders(wo_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_locations_parent ON locations(parent_location_id);
CREATE INDEX IF NOT EXISTS idx_assets_loc ON assets(location_id);
CREATE INDEX IF NOT EXISTS idx_assets_parent ON assets(parent_asset_id);
CREATE INDEX IF NOT EXISTS idx_assets_status ON assets(status);
CREATE INDEX IF NOT EXISTS idx_meters_asset ON asset_meters(asset_id);
CREATE INDEX IF NOT EXISTS idx_wo_asset ON work_orders(asset_id);
CREATE INDEX IF NOT EXISTS idx_wo_status ON work_orders(status);
CREATE INDEX IF NOT EXISTS idx_wo_type ON work_orders(wo_type);
CREATE INDEX IF NOT EXISTS idx_wo_tech ON work_orders(assigned_tech_id);
CREATE INDEX IF NOT EXISTS idx_wo_tasks_wo ON wo_tasks(wo_id);
CREATE INDEX IF NOT EXISTS idx_labor_wo ON wo_labor_logs(wo_id);
CREATE INDEX IF NOT EXISTS idx_pm_sched_asset ON pm_schedules(asset_id);
CREATE INDEX IF NOT EXISTS idx_inv_bal_part ON inventory_balances(part_id);
CREATE INDEX IF NOT EXISTS idx_inv_tx_part ON inventory_transactions(part_id);
CREATE INDEX IF NOT EXISTS idx_inv_tx_wo ON inventory_transactions(wo_id);
CREATE INDEX IF NOT EXISTS idx_permits_wo ON work_permits(wo_id);
"""


def _backup_legacy_v1_if_needed(db_path: Path) -> None:
    """Safely archive a legacy v1 database file before migrating to v2 7-module schema."""
    if not db_path.exists():
        return
    conn = sqlite3.connect(str(db_path))
    try:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        tables = {
            r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
    finally:
        conn.close()

    if version < SCHEMA_VERSION and tables and "locations" not in tables:
        backup = db_path.with_name(f"{db_path.stem}_v1_backup{db_path.suffix}")
        if not backup.exists():
            shutil.copy2(db_path, backup)
        for suffix in ("", "-wal", "-shm"):
            p = Path(f"{db_path}{suffix}")
            if p.exists():
                p.unlink()


def _purge_v2_demo_data_if_needed(conn: sqlite3.Connection) -> None:
    """One-time migration from legacy v2 (demo-seeded DB) to v3+ (clean production DB)."""
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if 0 < version <= 2:
        conn.execute("PRAGMA foreign_keys = OFF;")
        tables = [
            "work_permits",
            "inventory_transactions",
            "wo_labor_logs",
            "wo_tasks",
            "work_orders",
            "work_requests",
            "pm_schedules",
            "pm_template_tasks",
            "pm_templates",
            "vendors",
            "technicians",
            "asset_bom",
            "inventory_balances",
            "warehouses",
            "parts",
            "asset_meters",
            "assets",
            "locations",
            "integration_logs",
            "integration_configs",
            "users",
        ]
        for tbl in tables:
            conn.execute(f"DELETE FROM {tbl};")
        conn.execute("DELETE FROM sqlite_sequence;")
        conn.execute("PRAGMA foreign_keys = ON;")


def _ensure_wideiot_asset_columns(conn: sqlite3.Connection) -> None:
    """Non-destructively add WideIOT Gateway columns to existing production assets tables."""
    existing = {r[1] for r in conn.execute("PRAGMA table_info(assets)").fetchall()}
    additions = [
        ("wideiot_enabled", "INTEGER NOT NULL DEFAULT 0"),
        ("wideiot_gateway_id", "TEXT NOT NULL DEFAULT ''"),
        ("wideiot_device_id", "TEXT NOT NULL DEFAULT ''"),
        ("wideiot_topic", "TEXT NOT NULL DEFAULT ''"),
        ("wideiot_tag_map", "TEXT NOT NULL DEFAULT '{}'"),
        ("wideiot_last_seen", "TEXT NOT NULL DEFAULT ''"),
        ("wideiot_last_payload", "TEXT NOT NULL DEFAULT '{}'"),
    ]
    for col_name, col_def in additions:
        if col_name not in existing:
            conn.execute(f"ALTER TABLE assets ADD COLUMN {col_name} {col_def};")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_assets_wideiot_gw ON assets(wideiot_gateway_id);")


def init_db() -> None:
    """Create 7-Module CMMS production schema and apply non-destructive column migrations."""
    db_path = get_db_path()
    _backup_legacy_v1_if_needed(db_path)
    with db_session() as conn:
        conn.executescript(SCHEMA_SQL)
        _purge_v2_demo_data_if_needed(conn)
        _ensure_wideiot_asset_columns(conn)
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION};")
