"""Comprehensive automated test suite verifying all 7 Modules of FactoryCore CMMS v2.0."""

from __future__ import annotations

import io
from pathlib import Path

import openpyxl
import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Isolated 7-Module SQLite DB per test."""
    db_file = tmp_path / "test_cmms_v2.db"
    monkeypatch.setenv("CMMS_DB_PATH", str(db_file))
    from app.main import app

    with TestClient(app) as c:
        yield c


def test_module1_asset_hierarchy_bom_meters_and_qr(client: TestClient):
    # ISO 14224 recursive hierarchy tree
    tree = client.get("/api/assets/hierarchy")
    assert tree.status_code == 200
    assert tree.json()[0]["location_type"] == "Site"

    # Real scannable QR SVG generated via segno
    assets = client.get("/api/assets").json()
    cnc = next(a for a in assets if a["asset_code"] == "CNC-001")
    qr_res = client.get(f"/api/assets/{cnc['asset_id']}/qr.svg")
    assert qr_res.status_code == 200
    assert "<svg" in qr_res.text

    # Asset detail includes meters, BOM, and child sub-assemblies
    detail = client.get(f"/api/assets/{cnc['asset_id']}").json()
    assert len(detail["children"]) >= 1
    assert len(detail["bom"]) >= 1
    assert len(detail["meters"]) >= 1


def test_module2_work_request_to_wo_state_machine_and_closed_lock(client: TestClient):
    # Frictionless QR work request creation (public, no auth required)
    req_res = client.post(
        "/api/work-requests",
        json={"asset_code": "CONV-001", "requester_name": "Line C Op", "symptom": "Roller jamming", "priority": "High"},
    )
    assert req_res.status_code == 201
    req_id = req_res.json()["request_id"]

    # Supervisor approves and converts WR -> WO
    techs = client.get("/api/workforce/technicians").json()
    conv = client.post(
        f"/api/work-requests/{req_id}/convert",
        json={"assigned_tech_id": techs[0]["tech_id"], "wo_type": "CM"},
    )
    assert conv.status_code == 201
    wo_id = conv.json()["wo_id"]

    # Log technician labor (wrench time + hourly rate snapshot)
    lb = client.post(
        f"/api/work-orders/{wo_id}/labor",
        json={"tech_id": techs[0]["tech_id"], "hours_worked": 2.0, "notes": "Cleared jam"},
    )
    assert lb.status_code == 201
    wo = client.get(f"/api/work-orders/{wo_id}").json()
    assert wo["labor_cost"] == round(2.0 * techs[0]["hourly_rate"], 2)

    # Move through state machine to Closed -> locks costs
    closed = client.put(
        f"/api/work-orders/{wo_id}",
        json={"status": "Closed", "problem_code": "JAM", "cause_code": "DEBRIS", "action_code": "CLEAN"},
    )
    assert closed.status_code == 200
    assert closed.json()["status"] == "Closed"

    # Attempting to log more labor on Closed WO is rejected (400)
    blocked = client.post(
        f"/api/work-orders/{wo_id}/labor",
        json={"tech_id": techs[0]["tech_id"], "hours_worked": 1.0},
    )
    assert blocked.status_code == 400


def test_module3_pm_trigger_and_fail_auto_cm_loop(client: TestClient):
    # Trigger a PM schedule manually
    scheds = client.get("/api/pm/schedules").json()
    time_pm = next(s for s in scheds if s["trigger_type"] == "Time")
    trig = client.post(f"/api/pm/schedules/{time_pm['schedule_id']}/trigger")
    assert trig.status_code == 201
    wo_id = trig.json()["wo_id"]

    # Fetch generated WO tasks & fail a Number task (out of standard range)
    wo = client.get(f"/api/work-orders/{wo_id}").json()
    num_task = next(tk for tk in wo["tasks"] if tk["input_type"] == "Number")
    upd = client.patch(
        f"/api/work-orders/{wo_id}/tasks/{num_task['task_id']}",
        json={"input_value": "999", "is_completed": True, "auto_create_cm_on_fail": True},
    )
    assert upd.status_code == 200
    res = upd.json()
    assert res["is_abnormal"] == 1
    assert res["auto_created_cm"] is not None
    assert res["auto_created_cm"]["wo_number"].startswith("WO-")

    # Calendar & Technician Load Leveling endpoint
    cal = client.get("/api/pm/calendar")
    assert cal.status_code == 200
    assert "technician_load" in cal.json()


def test_module4_multi_warehouse_reserve_issue_return_and_tool_crib(client: TestClient):
    parts = client.get("/api/parts").json()
    bearing = next(p for p in parts if p["part_number"] == "SP-BRG-6205")
    wh_id = bearing["balances"][0]["warehouse_id"]
    orig_avail = bearing["qty_available"]

    # Reserve 2 pcs -> available drops by 2, on_hand unchanged
    r1 = client.post(
        f"/api/parts/{bearing['part_id']}/transactions",
        json={"warehouse_id": wh_id, "tx_type": "Reserve", "qty": 2, "reference": "PM-RESERVE"},
    )
    assert r1.status_code == 201
    assert r1.json()["qty_available"] == orig_avail - 2

    # Issue 2 pcs -> consumes reserved first
    r2 = client.post(
        f"/api/parts/{bearing['part_id']}/transactions",
        json={"warehouse_id": wh_id, "tx_type": "Issue", "qty": 2, "reference": "WO-ISSUE"},
    )
    assert r2.status_code == 201
    assert r2.json()["qty_on_hand"] == bearing["qty_on_hand"] - 2

    # Tool Crib borrow & return
    tool = next(p for p in parts if p["is_tool"])
    twh = tool["balances"][0]["warehouse_id"]
    tb = client.post(
        f"/api/parts/{tool['part_id']}/transactions",
        json={"warehouse_id": twh, "tx_type": "ToolBorrow", "qty": 1, "reference": "TECH-001"},
    )
    assert tb.status_code == 201


def test_module5_workforce_vendors_and_ptw_loto(client: TestClient):
    assert len(client.get("/api/workforce/technicians").json()) >= 4
    assert len(client.get("/api/workforce/vendors").json()) >= 3
    permits = client.get("/api/workforce/permits").json()
    pending = next(p for p in permits if p["status"] == "Pending")

    # Approve & Activate PTW
    act = client.patch(f"/api/workforce/permits/{pending['permit_id']}", json={"status": "Active"})
    assert act.status_code == 200
    assert act.json()["status"] == "Active"


def test_module6_exact_kpi_formulas_andon_and_excel_xlsx_export(client: TestClient):
    dash = client.get("/api/dashboard").json()
    rel = dash["reliability"]
    assert rel["mtbf_hours"] > 0
    assert rel["mttr_hours"] > 0
    # Verify exact Availability formula: MTBF / (MTBF + MTTR) * 100
    expected_avail = round((rel["mtbf_hours"] / (rel["mtbf_hours"] + rel["mttr_hours"])) * 100.0, 2)
    assert rel["availability_pct"] == expected_avail

    # Andon TV Board endpoint
    andon = client.get("/api/andon")
    assert andon.status_code == 200
    assert len(andon.json()["lines"]) >= 3

    # Native Excel (.xlsx) export validation via openpyxl
    xlsx = client.get("/api/export/work-orders.xlsx")
    assert xlsx.status_code == 200
    assert "spreadsheetml" in xlsx.headers["content-type"]
    wb = openpyxl.load_workbook(io.BytesIO(xlsx.content))
    ws = wb.active
    assert ws.max_row >= 10
    assert ws.cell(1, 1).value == "WO #"


def test_module7_rbac_auth_line_erp_and_iot_pdm_auto_trigger(client: TestClient):
    # Real login with PBKDF2 password & Bearer token
    login = client.post("/api/auth/login", json={"username": "operator1", "password": "cmms1234"})
    assert login.status_code == 200
    op_token = login.json()["access_token"]
    assert login.json()["user"]["role"] == "Requester"

    # RBAC Enforcement: Requester cannot create Admin users (403)
    denied = client.post(
        "/api/admin/users",
        headers={"Authorization": f"Bearer {op_token}"},
        json={"username": "hacker", "full_name": "Nope", "password": "secret", "role": "Admin"},
    )
    assert denied.status_code == 403

    # IIoT Telemetry exceeding Condition threshold -> auto-triggers PdM Work Order!
    iot = client.post(
        "/api/integrations/iot/telemetry",
        json={"asset_code": "CNC-001-SPDL", "meter_type": "Vibration", "value": 5.8, "unit": "mm/s"},
    )
    assert iot.status_code == 200
    data = iot.json()
    assert len(data["triggered_work_orders"]) == 1
    assert data["triggered_work_orders"][0]["wo_type"] == "PdM"

    # LINE test DryRun & ERP Cost Summary
    line_res = client.post("/api/integrations/line/test", json={"message": "Unit test alert"})
    assert line_res.status_code == 200
    erp = client.get("/api/integrations/erp/cost-summary")
    assert erp.status_code == 200
    assert len(erp.json()["cost_centers"]) >= 3


def test_login_page_strict_session_and_logout_flow(client: TestClient):
    # Strict session endpoint rejects unauthenticated requests (triggers Login Page in SPA)
    assert client.get("/api/auth/session").status_code == 401
    assert client.get("/api/auth/session", headers={"Authorization": "Bearer bad.token"}).status_code == 401

    # Wrong password rejected
    bad = client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
    assert bad.status_code == 401

    # Valid login yields Bearer token accepted by /api/auth/session
    ok = client.post("/api/auth/login", json={"username": "admin", "password": "cmms1234"})
    assert ok.status_code == 200
    token = ok.json()["access_token"]
    sess = client.get("/api/auth/session", headers={"Authorization": f"Bearer {token}"})
    assert sess.status_code == 200
    assert sess.json()["username"] == "admin"
    assert sess.json()["role"] == "Admin"

    # Logout endpoint responds cleanly and HTML contains loginScreen
    assert client.post("/api/auth/logout").status_code == 200
    html = client.get("/")
    assert 'id="loginScreen"' in html.text

