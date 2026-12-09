"""Production-mode automated test suite verifying clean bootstrap, v2->v3 demo purge, strict RBAC auth, and all 7 Modules."""

from __future__ import annotations

import io
import sqlite3
from pathlib import Path

import openpyxl
import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Isolated clean production SQLite DB per test."""
    db_file = tmp_path / "prod_cmms.db"
    monkeypatch.setenv("CMMS_DB_PATH", str(db_file))
    monkeypatch.setenv("CMMS_ADMIN_USERNAME", "admin")
    monkeypatch.setenv("CMMS_ADMIN_PASSWORD", "Admin@1234")
    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture()
def auth_headers(client: TestClient) -> dict[str, str]:
    """Authenticate as initial Admin and return Bearer authorization headers."""
    res = client.post("/api/auth/login", json={"username": "admin", "password": "Admin@1234"})
    assert res.status_code == 200
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_clean_production_bootstrap_has_zero_simulated_data(client: TestClient, auth_headers: dict):
    # No demo UI elements on Login page
    html = client.get("/").text
    assert 'id="loginScreen"' in html
    assert "loginDemoGrid" not in html
    assert "cmms1234" not in html

    # Database starts 100% clean: 0 assets, 0 locations, 0 WOs, 0 parts, 0 techs, ONLY 1 admin user
    assert client.get("/api/assets").json() == []
    assert client.get("/api/locations").json() == []
    assert client.get("/api/work-orders").json() == []
    assert client.get("/api/work-requests").json() == []
    assert client.get("/api/parts").json() == []
    assert client.get("/api/warehouses").json() == []
    assert client.get("/api/pm/templates").json() == []
    assert client.get("/api/pm/schedules").json() == []
    assert client.get("/api/workforce/technicians").json() == []
    assert client.get("/api/workforce/vendors").json() == []

    users = client.get("/api/admin/users", headers=auth_headers).json()
    assert len(users) == 1
    assert users[0]["username"] == "admin"
    assert users[0]["role"] == "Admin"

    # Dashboard & Andon render cleanly on empty production database without division-by-zero
    dash = client.get("/api/dashboard").json()
    assert dash["assets"]["total"] == 0
    assert dash["work_orders"]["total"] == 0
    assert client.get("/api/andon").status_code == 200


def test_v2_demo_db_auto_purged_once_to_v3_and_v3_data_preserved(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "legacy_v2.db"
    monkeypatch.setenv("CMMS_DB_PATH", str(db_file))
    from app.database import SCHEMA_SQL, init_db
    from app.seed import seed_if_empty

    # Simulate an existing v2 demo database with fake rows
    conn = sqlite3.connect(str(db_file))
    conn.executescript(SCHEMA_SQL)
    conn.execute("INSERT INTO locations (location_code, location_type, name, created_at) VALUES ('DEMO-LOC', 'Site', 'Fake Demo Plant', '2026-01-01')")
    conn.execute("INSERT INTO users (username, full_name, password_hash, role, is_active, created_at) VALUES ('tech1', 'Demo Tech', 'x', 'Technician', 1, '2026-01-01')")
    conn.execute("PRAGMA user_version = 2;")
    conn.commit()
    conn.close()

    # Booting production v3 purges v2 demo data once and bootstraps clean admin
    init_db()
    seed_if_empty()

    conn = sqlite3.connect(str(db_file))
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 3
    assert conn.execute("SELECT COUNT(*) FROM locations").fetchone()[0] == 0
    users = conn.execute("SELECT username FROM users").fetchall()
    assert [u[0] for u in users] == ["admin"]

    # Insert real production data, re-run init_db() -> MUST be preserved on subsequent restarts!
    conn.execute("INSERT INTO locations (location_code, location_type, name, created_at) VALUES ('REAL-PLANT', 'Site', 'Real Factory', '2026-12-09')")
    conn.commit()
    conn.close()

    init_db()
    seed_if_empty()

    conn = sqlite3.connect(str(db_file))
    assert conn.execute("SELECT COUNT(*) FROM locations WHERE location_code = 'REAL-PLANT'").fetchone()[0] == 1
    conn.close()


def test_strict_auth_and_change_password_flow(client: TestClient, auth_headers: dict):
    # Unauthenticated calls to protected endpoints are strictly rejected with 401
    assert client.get("/api/admin/users").status_code == 401
    assert client.post("/api/locations", json={"location_code": "L1", "name": "Line 1"}).status_code == 401

    # Change own password
    wrong_curr = client.post(
        "/api/auth/change-password",
        headers=auth_headers,
        json={"current_password": "WrongPassword", "new_password": "NewSecurePassword!99"},
    )
    assert wrong_curr.status_code == 400

    changed = client.post(
        "/api/auth/change-password",
        headers=auth_headers,
        json={"current_password": "Admin@1234", "new_password": "NewSecurePassword!99"},
    )
    assert changed.status_code == 200

    # Old password no longer works; new password succeeds
    assert client.post("/api/auth/login", json={"username": "admin", "password": "Admin@1234"}).status_code == 401
    relogin = client.post("/api/auth/login", json={"username": "admin", "password": "NewSecurePassword!99"})
    assert relogin.status_code == 200


def test_end_to_end_7_modules_from_clean_production_db(client: TestClient, auth_headers: dict):
    # M1: Create Location + Machine + Sensor Meter + QR SVG
    loc = client.post(
        "/api/locations",
        headers=auth_headers,
        json={"location_code": "LINE-01", "location_type": "Line", "name": "Production Line 1", "cost_center": "CC-100"},
    ).json()
    asset = client.post(
        "/api/assets",
        headers=auth_headers,
        json={"asset_code": "MCH-001", "name": "Main Press #1", "location_id": loc["location_id"], "criticality": "A"},
    ).json()
    assert "<svg" in client.get(f"/api/assets/{asset['asset_id']}/qr.svg").text
    vib_meter = client.post(
        f"/api/assets/{asset['asset_id']}/meters",
        headers=auth_headers,
        json={"meter_type": "Vibration", "current_reading": 1.5, "unit": "mm/s"},
    ).json()

    # M4: Create Warehouse + Spare Part + Asset BOM + Reserve/Issue
    wh = client.post(
        "/api/warehouses",
        headers=auth_headers,
        json={"name": "Main Store", "bin_location": "A-01"},
    ).json()
    part = client.post(
        "/api/parts",
        headers=auth_headers,
        json={
            "part_number": "SP-001",
            "name": "Hydraulic Seal",
            "uom": "set",
            "unit_cost": 1200.0,
            "warehouse_id": wh["warehouse_id"],
            "initial_qty": 10,
        },
    ).json()
    assert client.post(
        f"/api/assets/{asset['asset_id']}/bom",
        headers=auth_headers,
        json={"part_id": part["part_id"], "quantity_required": 1},
    ).status_code == 201

    # M5: Create Technician & Vendor
    tech = client.post(
        "/api/workforce/technicians",
        headers=auth_headers,
        json={"employee_code": "T-001", "full_name": "Somchai", "skills": ["Hydraulics"], "hourly_rate": 400.0},
    ).json()
    assert client.post(
        "/api/workforce/vendors",
        headers=auth_headers,
        json={"company_name": "OEM Service Co.", "sla_hours": 12},
    ).status_code == 201

    # M2: Public QR Work Request -> Supervisor/Admin Convert -> Labor -> Issue Part -> PTW -> Close
    wr = client.post(
        "/api/work-requests",
        json={"asset_code": "MCH-001", "requester_name": "Operator A", "symptom": "Oil leak", "priority": "High"},
    )
    assert wr.status_code == 201
    conv = client.post(
        f"/api/work-requests/{wr.json()['request_id']}/convert",
        headers=auth_headers,
        json={"assigned_tech_id": tech["tech_id"], "wo_type": "CM"},
    ).json()
    wo_id = conv["wo_id"]

    assert client.post(
        f"/api/work-orders/{wo_id}/labor",
        headers=auth_headers,
        json={"tech_id": tech["tech_id"], "hours_worked": 2.5},
    ).status_code == 201
    assert client.post(
        f"/api/work-orders/{wo_id}/parts",
        headers=auth_headers,
        json={"part_id": part["part_id"], "warehouse_id": wh["warehouse_id"], "tx_type": "Issue", "qty": 1},
    ).status_code == 201

    ptw = client.post(
        "/api/workforce/permits",
        headers=auth_headers,
        json={"wo_id": wo_id, "permit_type": "LOTO", "hazards": "High pressure"},
    ).json()
    assert client.patch(
        f"/api/workforce/permits/{ptw['permit_id']}",
        headers=auth_headers,
        json={"status": "Active"},
    ).status_code == 200

    closed = client.put(
        f"/api/work-orders/{wo_id}",
        headers=auth_headers,
        json={"status": "Closed", "problem_code": "LEAK", "cause_code": "SEAL", "action_code": "REPLACE"},
    )
    assert closed.status_code == 200
    assert closed.json()["total_cost"] == 2200.0  # (2.5 * 400) + 1200

    # M3 & M7: PM Template + Condition PdM Schedule + IIoT Telemetry Auto-Trigger + Fail -> Auto-CM
    tpl = client.post(
        "/api/pm/templates",
        headers=auth_headers,
        json={
            "title": "Vibration Diagnostic",
            "estimated_hours": 1.5,
            "tasks": [{"step_no": 1, "instruction": "Check vibration", "input_type": "Number", "min_standard": 0.0, "max_standard": 4.5}],
        },
    ).json()
    client.post(
        "/api/pm/schedules",
        headers=auth_headers,
        json={
            "pm_id": tpl["pm_id"],
            "asset_id": asset["asset_id"],
            "assigned_tech_id": tech["tech_id"],
            "trigger_type": "Condition",
            "meter_id": vib_meter["meter_id"],
            "condition_threshold": 4.5,
        },
    )

    iot = client.post(
        "/api/integrations/iot/telemetry",
        json={"asset_code": "MCH-001", "meter_type": "Vibration", "value": 6.2, "unit": "mm/s"},
    ).json()
    assert len(iot["triggered_work_orders"]) == 1
    pdm_wo_id = iot["triggered_work_orders"][0]["wo_id"]
    pdm_wo = client.get(f"/api/work-orders/{pdm_wo_id}").json()
    fail_step = client.patch(
        f"/api/work-orders/{pdm_wo_id}/tasks/{pdm_wo['tasks'][0]['task_id']}",
        headers=auth_headers,
        json={"input_value": "6.2", "is_completed": True, "auto_create_cm_on_fail": True},
    ).json()
    assert fail_step["auto_created_cm"] is not None

    # M6: Native Excel (.xlsx) Export
    xlsx = client.get("/api/export/work-orders.xlsx")
    assert xlsx.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(xlsx.content))
    assert wb.active.max_row >= 3

    # M7: RBAC role enforcement (Requester cannot manage users)
    client.post(
        "/api/admin/users",
        headers=auth_headers,
        json={"username": "req1", "full_name": "Requester One", "password": "User@1234", "role": "Requester"},
    )
    req_token = client.post("/api/auth/login", json={"username": "req1", "password": "User@1234"}).json()["access_token"]
    assert client.post(
        "/api/admin/users",
        headers={"Authorization": f"Bearer {req_token}"},
        json={"username": "bad", "full_name": "Bad", "password": "User@1234", "role": "Admin"},
    ).status_code == 403


def test_wideiot_gateway_asset_binding_webhook_and_auto_pdm(client: TestClient, auth_headers: dict):
    loc = client.post(
        "/api/locations",
        headers=auth_headers,
        json={"location_code": "LINE-W1", "location_type": "Line", "name": "WideIOT CNC Line", "cost_center": "CC-900"},
    ).json()

    # Register machine with WideIOT Gateway ID, PLC Device ID, Running/Alarm tags, and Tag -> Meter map
    asset = client.post(
        "/api/assets",
        headers=auth_headers,
        json={
            "asset_code": "CNC-WIDE-01",
            "name": "Mazak CNC with WideIOT WG783",
            "location_id": loc["location_id"],
            "criticality": "A",
            "wideiot_enabled": True,
            "wideiot_gateway_id": "WG783-2026-9901",
            "wideiot_device_id": "PLC_S7_01",
            "wideiot_topic": "wideiot/gateway/WG783-2026-9901/telemetry",
            "wideiot_tag_map": {
                "running_tag": "running_state",
                "alarm_tag": "plc_fault",
                "auto_discover": True,
                "meters": [
                    {"tag": "spindle_hours", "meter_type": "Run Hours", "unit": "hrs"},
                    {"tag": "spindle_vib", "meter_type": "Vibration", "unit": "mm/s"},
                ],
            },
        },
    ).json()
    assert asset["wideiot_enabled"] is True
    assert asset["wideiot_gateway_id"] == "WG783-2026-9901"

    # Push real WideIOT W-JSON payload #1 (normal running telemetry + extra auto-discovered tag)
    wjson_normal = {
        "gateway_id": "WG783-2026-9901",
        "device_id": "PLC_S7_01",
        "timestamp": 1775733600,
        "status": "online",
        "data": {
            "values": {
                "running_state": 1,
                "plc_fault": 0,
                "spindle_hours": 1520.5,
                "spindle_vib": 2.3,
                "coolant_temp": 28.4,
            }
        },
    }
    r1 = client.post("/api/integrations/wideiot/webhook", json=wjson_normal)
    assert r1.status_code == 200
    assert r1.json()["matched"] is True

    # Verify asset meters updated + coolant_temp auto-discovered + last_seen populated
    detail = client.get(f"/api/assets/{asset['asset_id']}").json()
    assert detail["wideiot_last_seen"] != ""
    meters_by_type = {m["meter_type"]: m for m in detail["meters"]}
    assert meters_by_type["Run Hours"]["current_reading"] == 1520.5
    assert meters_by_type["Vibration"]["current_reading"] == 2.3
    assert meters_by_type["coolant_temp"]["current_reading"] == 28.4

    # Attach Condition-based PdM schedule on Vibration >= 4.5 mm/s
    tpl = client.post(
        "/api/pm/templates",
        headers=auth_headers,
        json={"title": "WideIOT Spindle PdM", "tasks": [{"step_no": 1, "instruction": "Inspect bearing", "input_type": "Checkbox"}]},
    ).json()
    client.post(
        "/api/pm/schedules",
        headers=auth_headers,
        json={
            "pm_id": tpl["pm_id"],
            "asset_id": asset["asset_id"],
            "trigger_type": "Condition",
            "meter_id": meters_by_type["Vibration"]["meter_id"],
            "condition_threshold": 4.5,
        },
    )

    # Push WideIOT point-array payload #2 with high vibration + PLC fault alarm!
    wjson_fault = {
        "sn": "WG783-2026-9901",
        "dev": "PLC_S7_01",
        "points": [
            {"name": "spindle_vib", "val": 6.1, "unit": "mm/s"},
            {"name": "plc_fault", "val": 1},
        ],
    }
    r2 = client.post("/api/integrations/wideiot/webhook", json=wjson_fault)
    assert r2.status_code == 200
    body2 = r2.json()
    assert len(body2["triggered_work_orders"]) == 1
    assert body2["triggered_work_orders"][0]["wo_type"] == "PdM"
    assert body2["assets_updated"][0]["status"] == "Breakdown"

    # Optional gateway token enforcement check
    client.put(
        "/api/integrations/configs/iot_mqtt",
        headers=auth_headers,
        json={"is_enabled": False, "config_value": {"gateway_token": "secret-gw-token"}},
    )
    assert client.post("/api/integrations/wideiot/webhook", json=wjson_normal).status_code == 401
    assert client.post(
        "/api/integrations/wideiot/webhook",
        headers={"X-Gateway-Token": "secret-gw-token"},
        json=wjson_normal,
    ).status_code == 200

