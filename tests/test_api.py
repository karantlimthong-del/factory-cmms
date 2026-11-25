"""Automated API & business logic test suite for FactoryCore CMMS."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Create an isolated SQLite DB per test run and return a TestClient."""
    db_file = tmp_path / "test_cmms.db"
    monkeypatch.setenv("CMMS_DB_PATH", str(db_file))

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


def test_health_and_frontend_served(client: TestClient):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    html = client.get("/")
    assert html.status_code == 200
    assert "FactoryCore" in html.text


def test_seed_data_and_dashboard_kpis(client: TestClient):
    res = client.get("/api/dashboard")
    assert res.status_code == 200
    data = res.json()

    assert data["assets"]["total"] == 10
    assert data["assets"]["breakdown"] >= 1
    assert data["work_orders"]["total"] >= 12
    assert data["reliability"]["mttr_hours"] > 0
    assert data["reliability"]["mtbf_hours"] > 0
    assert 0.0 <= data["reliability"]["pm_compliance_pct"] <= 100.0
    assert len(data["monthly_trends"]) == 6
    assert data["inventory"]["total_parts"] == 10
    assert data["inventory"]["out_of_stock_count"] >= 1


def test_asset_crud_and_meter_update(client: TestClient):
    # Create
    payload = {
        "asset_code": "PRESS-900",
        "name": "Stamping Press 250T",
        "name_th": "เครื่องปั๊มโลหะ 250 ตัน",
        "category": "Machinery",
        "location": "Line D - Stamping",
        "criticality": "High",
        "status": "Running",
        "runtime_hours": 120.5,
    }
    res = client.post("/api/assets", json=payload)
    assert res.status_code == 201
    asset = res.json()
    asset_id = asset["id"]
    assert asset["asset_code"] == "PRESS-900"

    # Duplicate code rejected
    dup = client.post("/api/assets", json=payload)
    assert dup.status_code == 409

    # Update meter reading
    meter = client.patch(f"/api/assets/{asset_id}/meter", json={"runtime_hours": 250.0})
    assert meter.status_code == 200
    assert meter.json()["runtime_hours"] == 250.0

    # Detail view includes summary
    detail = client.get(f"/api/assets/{asset_id}")
    assert detail.status_code == 200
    assert "summary" in detail.json()

    # Delete
    deleted = client.delete(f"/api/assets/{asset_id}")
    assert deleted.status_code == 200
    assert client.get(f"/api/assets/{asset_id}").status_code == 404


def test_work_order_lifecycle_parts_and_inventory_integrity(client: TestClient):
    assets = client.get("/api/assets").json()
    target_asset = assets[0]

    # Create spare part with 10 pcs
    part_res = client.post(
        "/api/spare-parts",
        json={
            "part_number": "SP-TEST-001",
            "name": "Test Bearing",
            "category": "Bearings",
            "quantity": 10,
            "min_stock": 3,
            "unit": "pcs",
            "unit_cost": 500.0,
        },
    )
    assert part_res.status_code == 201
    part = part_res.json()

    # Create Emergency Work Order with asset status sync
    wo_res = client.post(
        "/api/work-orders",
        json={
            "title": "Emergency spindle vibration",
            "asset_id": target_asset["id"],
            "wo_type": "Emergency",
            "priority": "Critical",
            "status": "Open",
            "labor_hours": 2.0,
            "labor_rate": 400.0,
            "sync_asset_status": True,
        },
    )
    assert wo_res.status_code == 201
    wo = wo_res.json()
    assert wo["labor_cost"] == 800.0
    assert wo["wo_number"].startswith("WO-")

    # Verify asset synced to Breakdown
    asset_after = client.get(f"/api/assets/{target_asset['id']}").json()
    assert asset_after["status"] == "Breakdown"

    # Issue 3 parts -> stock becomes 7, WO parts_cost becomes 1500
    issue = client.post(
        f"/api/work-orders/{wo['id']}/parts",
        json={"spare_part_id": part["id"], "quantity": 3, "performed_by": "Tech A"},
    )
    assert issue.status_code == 201
    wo_part_id = issue.json()["id"]

    part_check = client.get(f"/api/spare-parts/{part['id']}").json()
    assert part_check["quantity"] == 7.0
    assert len(part_check["transactions"]) == 2  # Opening IN + WO OUT

    wo_detail = client.get(f"/api/work-orders/{wo['id']}").json()
    assert wo_detail["parts_cost"] == 1500.0
    assert wo_detail["total_cost"] == 2300.0

    # Issuing more than available fails with 400
    over = client.post(
        f"/api/work-orders/{wo['id']}/parts",
        json={"spare_part_id": part["id"], "quantity": 99},
    )
    assert over.status_code == 400

    # Cannot delete spare part while referenced in WO
    del_part_fail = client.delete(f"/api/spare-parts/{part['id']}")
    assert del_part_fail.status_code == 409

    # Return part from WO restores stock to 10
    ret = client.delete(f"/api/work-orders/{wo['id']}/parts/{wo_part_id}")
    assert ret.status_code == 200
    assert client.get(f"/api/spare-parts/{part['id']}").json()["quantity"] == 10.0

    # Complete WO with asset sync -> asset returns to Running
    upd = client.put(
        f"/api/work-orders/{wo['id']}",
        json={
            "status": "Completed",
            "downtime_hours": 3.5,
            "resolution": "Replaced spindle bearing",
            "sync_asset_status": True,
        },
    )
    assert upd.status_code == 200
    assert upd.json()["completed_at"] != ""
    assert client.get(f"/api/assets/{target_asset['id']}").json()["status"] == "Running"


def test_pm_schedule_generation_and_completion_sync(client: TestClient):
    assets = client.get("/api/assets").json()
    pm_res = client.post(
        "/api/pm-plans",
        json={
            "title": "Weekly Filter Check",
            "title_th": "ตรวจเช็คไส้กรองรายสัปดาห์",
            "asset_id": assets[0]["id"],
            "frequency": "Weekly",
            "checklist": ["Check pressure gauge", "Clean mesh filter"],
            "next_due_date": "2025-01-01",
            "priority": "High",
        },
    )
    assert pm_res.status_code == 201
    pm = pm_res.json()
    assert pm["due_status"] == "overdue"

    # Generate WO from PM
    gen = client.post(f"/api/pm-plans/{pm['id']}/generate-wo")
    assert gen.status_code == 201
    wo_id = gen.json()["work_order_id"]

    wo = client.get(f"/api/work-orders/{wo_id}").json()
    assert wo["wo_type"] == "Preventive"
    assert len(wo["checklist"]) == 2

    # Complete generated PM WO -> updates PM last_completed_date
    done = client.put(f"/api/work-orders/{wo_id}", json={"status": "Completed"})
    assert done.status_code == 200
    pm_after = client.get(f"/api/pm-plans/{pm['id']}").json()
    assert pm_after["last_completed_date"] != ""

    # Bulk generate due PMs endpoint works cleanly
    bulk = client.post("/api/pm-plans/generate-due?days_ahead=7")
    assert bulk.status_code == 201
    assert "generated_count" in bulk.json()


def test_spare_part_stock_movements(client: TestClient):
    parts = client.get("/api/spare-parts").json()
    part_id = parts[0]["id"]
    orig_qty = parts[0]["quantity"]

    # Stock IN
    r_in = client.post(
        f"/api/spare-parts/{part_id}/stock",
        json={"tx_type": "IN", "quantity": 5, "reference": "PO-101"},
    )
    assert r_in.status_code == 200
    assert r_in.json()["quantity"] == orig_qty + 5

    # Stock OUT
    r_out = client.post(
        f"/api/spare-parts/{part_id}/stock",
        json={"tx_type": "OUT", "quantity": 2, "reference": "REQ-202"},
    )
    assert r_out.status_code == 200
    assert r_out.json()["quantity"] == orig_qty + 3

    # Exact physical count ADJUST
    r_adj = client.post(
        f"/api/spare-parts/{part_id}/stock",
        json={"tx_type": "ADJUST", "quantity": 15, "reference": "CYCLE-COUNT"},
    )
    assert r_adj.status_code == 200
    assert r_adj.json()["quantity"] == 15.0
