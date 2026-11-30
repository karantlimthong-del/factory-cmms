"""Module 6: KPI Analytics (Exact MTBF/MTTR/Availability Formulas), Andon TV Board & Native Excel (.xlsx) Export."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from app.database import db_session
from app.services.excel_export import build_excel_workbook

router = APIRouter(tags=["Module 6: KPI, Analytics, Andon & Excel Export"])


def _hours_between(start_iso: str, end_iso: str) -> float:
    if not start_iso:
        return 0.0
    try:
        s = datetime.fromisoformat(start_iso)
        e = datetime.fromisoformat(end_iso) if end_iso else datetime.now()
        return max(0.0, (e - s).total_seconds() / 3600.0)
    except ValueError:
        return 0.0


def _last_n_months(n: int = 6) -> list[str]:
    today = date.today()
    y, m = today.year, today.month
    months: list[str] = []
    for _ in range(n):
        months.append(f"{y:04d}-{m:02d}")
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    months.reverse()
    return months


@router.get("/api/dashboard")
def get_dashboard_metrics() -> dict:
    """Compute enterprise CMMS KPIs using exact MTBF, MTTR, Availability, and PM Compliance formulas."""
    today = date.today()
    today_str = today.isoformat()
    soon_str = (today + timedelta(days=7)).isoformat()
    window_days = 180
    window_start = (today - timedelta(days=window_days)).isoformat()

    with db_session() as conn:
        # 1. Asset counts
        status_rows = conn.execute("SELECT status, COUNT(*) AS cnt FROM assets GROUP BY status").fetchall()
        st_map = {r["status"]: r["cnt"] for r in status_rows}
        total_assets = sum(st_map.values())
        decommissioned = st_map.get("Decommissioned", 0)
        active_assets = max(total_assets - decommissioned, 0)

        # 2. Work Order metrics + Downtime / Maintenance Time calculations
        all_wos = conn.execute(
            """
            SELECT w.*, a.asset_code, a.name AS asset_name, a.name_th AS asset_name_th,
                   l.name AS location_name, l.cost_center,
                   t.full_name AS tech_name,
                   COALESCE((SELECT SUM(ll.hours_worked) FROM wo_labor_logs ll WHERE ll.wo_id = w.wo_id), 0.0) AS logged_hours
            FROM work_orders w
            JOIN assets a ON a.asset_id = w.asset_id
            JOIN locations l ON l.location_id = a.location_id
            LEFT JOIN technicians t ON t.tech_id = w.assigned_tech_id
            ORDER BY w.wo_id DESC
            """
        ).fetchall()

        wo_by_status: dict[str, int] = {}
        wo_by_type: dict[str, int] = {}
        failure_stats: dict[str, dict] = {}
        cost_by_cc: dict[str, dict] = {}
        cost_by_asset: dict[str, dict] = {}

        total_labor = 0.0
        total_parts = 0.0
        total_downtime = 0.0
        breakdown_downtime_window = 0.0
        failure_count_window = 0
        repair_hours_sum = 0.0
        repair_count = 0
        overdue_wo_count = 0
        pm_total_eval = 0
        pm_on_time_eval = 0

        month_buckets: dict[str, dict] = {
            ym: {"month": ym, "wo_count": 0, "labor_cost": 0.0, "parts_cost": 0.0, "total_cost": 0.0, "downtime_hours": 0.0}
            for ym in _last_n_months(6)
        }

        for w in all_wos:
            st = w["status"]
            wt = w["wo_type"]
            wo_by_status[st] = wo_by_status.get(st, 0) + 1
            wo_by_type[wt] = wo_by_type.get(wt, 0) + 1

            dt_hrs = _hours_between(w["downtime_start"], w["downtime_end"])
            wrench_hrs = float(w["logged_hours"] or _hours_between(w["actual_start"], w["actual_end"]))
            labor = float(w["labor_cost"] or 0.0)
            parts = float(w["parts_cost"] or 0.0)
            tot = labor + parts

            total_labor += labor
            total_parts += parts
            total_downtime += dt_hrs

            if w["due_date"] and w["due_date"] < today_str and st not in ("Completed", "Closed"):
                overdue_wo_count += 1

            # Failures & Repairs for exact MTBF & MTTR
            if wt in ("CM", "PdM") and (w["created_at"] or "")[:10] >= window_start:
                failure_count_window += 1
                breakdown_downtime_window += dt_hrs
            if wt in ("CM", "PdM") and st in ("Completed", "Closed"):
                repair_time = wrench_hrs if wrench_hrs > 0 else dt_hrs
                if repair_time > 0:
                    repair_hours_sum += repair_time
                    repair_count += 1

            # PM Compliance
            if wt == "PM" and (st in ("Completed", "Closed") or (w["due_date"] and w["due_date"] < today_str)):
                pm_total_eval += 1
                completed_day = (w["actual_end"] or w["updated_at"] or "")[:10]
                if st in ("Completed", "Closed") and (not w["due_date"] or completed_day <= w["due_date"]):
                    pm_on_time_eval += 1

            # Problem -> Cause RCA breakdown
            if w["problem_code"]:
                key = w["problem_code"]
                bucket = failure_stats.setdefault(key, {"problem_code": key, "cnt": 0, "downtime": 0.0})
                bucket["cnt"] += 1
                bucket["downtime"] = round(bucket["downtime"] + dt_hrs, 1)

            # Cost by Cost Center & Asset
            cc = w["cost_center"] or "UNASSIGNED"
            cc_b = cost_by_cc.setdefault(cc, {"cost_center": cc, "location": w["location_name"], "cost": 0.0, "wo_count": 0})
            cc_b["cost"] = round(cc_b["cost"] + tot, 2)
            cc_b["wo_count"] += 1

            ac = w["asset_code"]
            ac_b = cost_by_asset.setdefault(ac, {"asset_code": ac, "asset_name": w["asset_name"], "cost": 0.0, "downtime": 0.0, "wo_count": 0})
            ac_b["cost"] = round(ac_b["cost"] + tot, 2)
            ac_b["downtime"] = round(ac_b["downtime"] + dt_hrs, 1)
            ac_b["wo_count"] += 1

            ym = (w["created_at"] or "")[:7]
            if ym in month_buckets:
                mb = month_buckets[ym]
                mb["wo_count"] += 1
                mb["labor_cost"] = round(mb["labor_cost"] + labor, 2)
                mb["parts_cost"] = round(mb["parts_cost"] + parts, 2)
                mb["total_cost"] = round(mb["labor_cost"] + mb["parts_cost"], 2)
                mb["downtime_hours"] = round(mb["downtime_hours"] + dt_hrs, 1)

        # ── Exact Reliability Formulas (Module 6 Spec) ────────────────────────
        # MTBF = (Total Operating Time - Total Breakdown Downtime) / Number of Failures
        total_operating_time = active_assets * window_days * 16.0  # 16 operating hrs/day across active fleet
        net_operating_time = max(0.0, total_operating_time - breakdown_downtime_window)
        mtbf_hours = round(net_operating_time / failure_count_window, 1) if failure_count_window > 0 else round(net_operating_time, 1)

        # MTTR = Total Maintenance Time / Number of Repairs
        mttr_hours = round(repair_hours_sum / repair_count, 2) if repair_count > 0 else 0.0

        # Availability = MTBF / (MTBF + MTTR) * 100
        availability_pct = round((mtbf_hours / (mtbf_hours + mttr_hours)) * 100.0, 2) if (mtbf_hours + mttr_hours) > 0 else 100.0
        fleet_running_pct = round((st_map.get("Running", 0) / active_assets) * 100.0, 1) if active_assets > 0 else 100.0

        # PM Overdue & Compliance
        pm_overdue = conn.execute(
            "SELECT COUNT(*) FROM pm_schedules WHERE is_active = 1 AND trigger_type = 'Time' AND next_due_date != '' AND next_due_date < ?",
            (today_str,),
        ).fetchone()[0]
        pm_due_soon = conn.execute(
            "SELECT COUNT(*) FROM pm_schedules WHERE is_active = 1 AND trigger_type = 'Time' AND next_due_date >= ? AND next_due_date <= ?",
            (today_str, soon_str),
        ).fetchone()[0]
        pm_active = conn.execute("SELECT COUNT(*) FROM pm_schedules WHERE is_active = 1").fetchone()[0]
        denom = pm_total_eval + pm_overdue
        pm_compliance_pct = round((pm_on_time_eval / denom) * 100.0, 1) if denom > 0 else 100.0

        # Inventory & Pending Requests & Permits
        pending_requests = conn.execute("SELECT COUNT(*) FROM work_requests WHERE status = 'Pending'").fetchone()[0]
        pending_permits = conn.execute("SELECT COUNT(*) FROM work_permits WHERE status = 'Pending'").fetchone()[0]

        inv_rows = conn.execute(
            """
            SELECT p.part_id, p.part_number, p.name, p.name_th, p.uom, p.unit_cost, p.min_stock, p.reorder_point, p.is_tool,
                   COALESCE(SUM(ib.qty_on_hand), 0.0) AS qty_on_hand,
                   COALESCE(SUM(ib.qty_reserved), 0.0) AS qty_reserved,
                   COALESCE(SUM(ib.qty_available), 0.0) AS qty_available
            FROM parts p
            LEFT JOIN inventory_balances ib ON ib.part_id = p.part_id
            GROUP BY p.part_id
            """
        ).fetchall()

        inv_value = 0.0
        out_count = 0
        low_count = 0
        low_items = []
        for p in inv_rows:
            oh = float(p["qty_on_hand"])
            av = float(p["qty_available"])
            inv_value += oh * float(p["unit_cost"])
            if oh <= 0:
                out_count += 1
                low_items.append(dict(p))
            elif av <= float(p["reorder_point"]) or oh <= float(p["min_stock"]):
                low_count += 1
                low_items.append(dict(p))

        upcoming_pms = [
            dict(r)
            for r in conn.execute(
                """
                SELECT s.schedule_id, s.trigger_type, s.next_due_date, s.next_due_meter, s.condition_threshold,
                       t.pm_code, t.title, t.title_th, a.asset_code, a.name AS asset_name, a.name_th AS asset_name_th,
                       m.current_reading, m.unit AS meter_unit
                FROM pm_schedules s
                JOIN pm_templates t ON t.pm_id = s.pm_id
                JOIN assets a ON a.asset_id = s.asset_id
                LEFT JOIN asset_meters m ON m.meter_id = s.meter_id
                WHERE s.is_active = 1
                ORDER BY CASE WHEN s.next_due_date = '' THEN '9999-12-31' ELSE s.next_due_date END ASC
                LIMIT 6
                """
            ).fetchall()
        ]

        recent_wos = [
            {
                "wo_id": w["wo_id"],
                "wo_number": w["wo_number"],
                "title": w["title"],
                "wo_type": w["wo_type"],
                "priority": w["priority"],
                "status": w["status"],
                "asset_code": w["asset_code"],
                "asset_name": w["asset_name"],
                "asset_name_th": w["asset_name_th"],
                "tech_name": w["tech_name"] or "-",
                "due_date": w["due_date"],
                "total_cost": round(float(w["labor_cost"]) + float(w["parts_cost"]), 2),
            }
            for w in all_wos[:6]
        ]

        active_wo_total = sum(wo_by_status.get(s, 0) for s in ("Requested", "Approved", "Assigned", "In Progress", "On Hold"))

        return {
            "assets": {
                "total": total_assets,
                "active": active_assets,
                "running": st_map.get("Running", 0),
                "warning": st_map.get("Warning", 0),
                "under_maintenance": st_map.get("Under Maintenance", 0),
                "breakdown": st_map.get("Breakdown", 0),
                "decommissioned": decommissioned,
                "availability_pct": availability_pct,
                "fleet_running_pct": fleet_running_pct,
            },
            "work_orders": {
                "total": len(all_wos),
                "active_total": active_wo_total,
                "overdue_count": overdue_wo_count,
                "pending_requests": pending_requests,
                "pending_permits": pending_permits,
                "by_status": wo_by_status,
                "by_type": wo_by_type,
                "by_failure_code": sorted(failure_stats.values(), key=lambda x: x["cnt"], reverse=True),
            },
            "reliability": {
                "mtbf_hours": mtbf_hours,
                "mttr_hours": mttr_hours,
                "availability_pct": availability_pct,
                "total_downtime_hours": round(total_downtime, 1),
                "pm_compliance_pct": pm_compliance_pct,
                "pm_active_count": pm_active,
                "pm_overdue_count": pm_overdue,
                "pm_due_soon_count": pm_due_soon,
            },
            "costs": {
                "total_labor_cost": round(total_labor, 2),
                "total_parts_cost": round(total_parts, 2),
                "total_maintenance_cost": round(total_labor + total_parts, 2),
                "inventory_total_value": round(inv_value, 2),
                "by_cost_center": sorted(cost_by_cc.values(), key=lambda x: x["cost"], reverse=True),
                "top_cost_assets": sorted(cost_by_asset.values(), key=lambda x: x["cost"], reverse=True)[:5],
            },
            "inventory": {
                "total_parts": len(inv_rows),
                "out_of_stock_count": out_count,
                "low_stock_count": low_count,
                "low_stock_items": sorted(low_items, key=lambda x: x["qty_available"])[:8],
            },
            "monthly_trends": list(month_buckets.values()),
            "upcoming_pms": upcoming_pms,
            "recent_work_orders": recent_wos,
        }


@router.get("/api/andon")
def get_andon_board() -> dict:
    """Real-time shop-floor Andon TV Board payload grouped by Production Line."""
    dash = get_dashboard_metrics()
    with db_session() as conn:
        lines = conn.execute(
            "SELECT * FROM locations WHERE location_type = 'Line' ORDER BY location_code ASC"
        ).fetchall()
        assets = conn.execute(
            """
            SELECT a.*,
                   (SELECT w.wo_number FROM work_orders w WHERE w.asset_id = a.asset_id AND w.status NOT IN ('Completed','Closed') ORDER BY w.wo_id DESC LIMIT 1) AS active_wo_number,
                   (SELECT w.title FROM work_orders w WHERE w.asset_id = a.asset_id AND w.status NOT IN ('Completed','Closed') ORDER BY w.wo_id DESC LIMIT 1) AS active_wo_title,
                   (SELECT w.downtime_start FROM work_orders w WHERE w.asset_id = a.asset_id AND w.status NOT IN ('Completed','Closed') ORDER BY w.wo_id DESC LIMIT 1) AS active_downtime_start,
                   (SELECT t.full_name FROM work_orders w LEFT JOIN technicians t ON t.tech_id = w.assigned_tech_id WHERE w.asset_id = a.asset_id AND w.status NOT IN ('Completed','Closed') ORDER BY w.wo_id DESC LIMIT 1) AS active_tech
            FROM assets a
            WHERE a.asset_level = 'Machine' AND a.status != 'Decommissioned'
            ORDER BY CASE a.status WHEN 'Breakdown' THEN 1 WHEN 'Warning' THEN 2 WHEN 'Under Maintenance' THEN 3 ELSE 4 END, a.asset_code ASC
            """
        ).fetchall()

    by_line: dict[int, list[dict]] = {}
    for a in assets:
        item = dict(a)
        item["elapsed_downtime_hrs"] = round(_hours_between(item.get("active_downtime_start") or "", ""), 1) if item.get("active_downtime_start") else 0.0
        by_line.setdefault(item["location_id"], []).append(item)

    line_boards = [
        {
            "location_id": ln["location_id"],
            "location_code": ln["location_code"],
            "name": ln["name"],
            "name_th": ln["name_th"],
            "cost_center": ln["cost_center"],
            "assets": by_line.get(ln["location_id"], []),
        }
        for ln in lines
    ]
    return {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "kpis": dash["reliability"],
        "asset_summary": dash["assets"],
        "pending_requests": dash["work_orders"]["pending_requests"],
        "active_wos": dash["work_orders"]["active_total"],
        "lines": line_boards,
    }


@router.get("/api/export/{module}.xlsx")
def export_module_excel(module: str) -> Response:
    """Download a native styled Excel (.xlsx) workbook for any CMMS module table."""
    with db_session() as conn:
        if module == "assets":
            rows = [dict(r) for r in conn.execute(
                """
                SELECT a.asset_code, a.name, a.name_th, a.asset_level, a.category,
                       l.location_code, l.name AS location_name, l.cost_center,
                       a.criticality, a.status, a.manufacturer, a.model, a.serial_number,
                       a.install_date, a.warranty_expiry, a.purchase_cost
                FROM assets a JOIN locations l ON l.location_id = a.location_id
                ORDER BY a.asset_code
                """
            ).fetchall()]
            headers = [
                ("asset_code", "Asset Code"), ("name", "Name (EN)"), ("name_th", "Name (TH)"),
                ("asset_level", "Level"), ("category", "Category"), ("location_name", "Location"),
                ("cost_center", "Cost Center"), ("criticality", "Criticality (A/B/C)"),
                ("status", "Status"), ("manufacturer", "Manufacturer"), ("model", "Model"),
                ("serial_number", "Serial #"), ("install_date", "Install Date"),
                ("warranty_expiry", "Warranty Expiry"), ("purchase_cost", "Purchase Cost (THB)"),
            ]
        elif module == "work-orders":
            rows = [dict(r) for r in conn.execute(
                """
                SELECT w.wo_number, w.title, a.asset_code, a.name AS asset_name, l.cost_center,
                       w.wo_type, w.priority, w.status, COALESCE(t.full_name,'') AS tech_name,
                       w.problem_code, w.cause_code, w.action_code,
                       w.downtime_start, w.downtime_end, w.actual_start, w.actual_end,
                       w.due_date, w.labor_cost, w.parts_cost,
                       ROUND(w.labor_cost + w.parts_cost, 2) AS total_cost, w.resolution
                FROM work_orders w
                JOIN assets a ON a.asset_id = w.asset_id
                JOIN locations l ON l.location_id = a.location_id
                LEFT JOIN technicians t ON t.tech_id = w.assigned_tech_id
                ORDER BY w.wo_id DESC
                """
            ).fetchall()]
            headers = [
                ("wo_number", "WO #"), ("title", "Title"), ("asset_code", "Asset Code"),
                ("asset_name", "Asset Name"), ("cost_center", "Cost Center"), ("wo_type", "Type"),
                ("priority", "Priority"), ("status", "Status"), ("tech_name", "Technician"),
                ("problem_code", "Problem"), ("cause_code", "Cause"), ("action_code", "Action"),
                ("downtime_start", "Downtime Start"), ("downtime_end", "Downtime End"),
                ("due_date", "Due Date"), ("labor_cost", "Labor Cost"), ("parts_cost", "Parts Cost"),
                ("total_cost", "Total Cost"), ("resolution", "Resolution"),
            ]
        elif module == "work-requests":
            rows = [dict(r) for r in conn.execute(
                """
                SELECT wr.request_number, wr.requester_name, a.asset_code, a.name AS asset_name,
                       wr.symptom, wr.priority, wr.status, wr.created_at
                FROM work_requests wr JOIN assets a ON a.asset_id = wr.asset_id
                ORDER BY wr.request_id DESC
                """
            ).fetchall()]
            headers = [
                ("request_number", "Request #"), ("requester_name", "Requester"),
                ("asset_code", "Asset Code"), ("asset_name", "Asset Name"),
                ("symptom", "Symptom"), ("priority", "Priority"), ("status", "Status"), ("created_at", "Created At"),
            ]
        elif module == "pm-schedules":
            rows = [dict(r) for r in conn.execute(
                """
                SELECT t.pm_code, t.title, t.title_th, a.asset_code, a.name AS asset_name,
                       s.trigger_type, s.schedule_mode, s.interval_value, s.interval_unit,
                       s.next_due_date, s.next_due_meter, s.condition_threshold,
                       COALESCE(tech.full_name,'') AS tech_name, s.is_active
                FROM pm_schedules s
                JOIN pm_templates t ON t.pm_id = s.pm_id
                JOIN assets a ON a.asset_id = s.asset_id
                LEFT JOIN technicians tech ON tech.tech_id = s.assigned_tech_id
                ORDER BY s.schedule_id ASC
                """
            ).fetchall()]
            headers = [
                ("pm_code", "PM Code"), ("title", "Title (EN)"), ("title_th", "Title (TH)"),
                ("asset_code", "Asset"), ("trigger_type", "Trigger"), ("schedule_mode", "Mode"),
                ("interval_value", "Interval"), ("interval_unit", "Unit"), ("next_due_date", "Next Due Date"),
                ("next_due_meter", "Next Due Meter"), ("condition_threshold", "PdM Threshold"),
                ("tech_name", "Assigned Tech"), ("is_active", "Active"),
            ]
        elif module == "parts":
            rows = [dict(r) for r in conn.execute(
                """
                SELECT p.part_number, p.name, p.name_th, p.category,
                       CASE WHEN p.is_tool = 1 THEN 'Tool Crib' ELSE 'Spare Part' END AS item_type,
                       p.uom, p.unit_cost, p.min_stock, p.reorder_point, p.supplier,
                       COALESCE(SUM(ib.qty_on_hand), 0) AS qty_on_hand,
                       COALESCE(SUM(ib.qty_reserved), 0) AS qty_reserved,
                       COALESCE(SUM(ib.qty_available), 0) AS qty_available,
                       ROUND(COALESCE(SUM(ib.qty_on_hand), 0) * p.unit_cost, 2) AS total_value
                FROM parts p
                LEFT JOIN inventory_balances ib ON ib.part_id = p.part_id
                GROUP BY p.part_id
                ORDER BY p.part_number
                """
            ).fetchall()]
            headers = [
                ("part_number", "Part #"), ("name", "Name (EN)"), ("name_th", "Name (TH)"),
                ("category", "Category"), ("item_type", "Class"), ("uom", "UOM"),
                ("qty_on_hand", "On Hand"), ("qty_reserved", "Reserved"), ("qty_available", "Available"),
                ("min_stock", "Min Stock"), ("reorder_point", "Reorder Pt"),
                ("unit_cost", "Unit Cost"), ("total_value", "Total Value"), ("supplier", "Supplier"),
            ]
        elif module == "inventory-transactions":
            rows = [dict(r) for r in conn.execute(
                """
                SELECT tx.tx_id, tx.created_at, tx.tx_type, p.part_number, p.name AS part_name,
                       w.name AS warehouse_name, w.bin_location, tx.qty, tx.unit_cost_snapshot,
                       tx.reference, tx.performed_by, tx.notes
                FROM inventory_transactions tx
                JOIN parts p ON p.part_id = tx.part_id
                JOIN warehouses w ON w.warehouse_id = tx.warehouse_id
                ORDER BY tx.tx_id DESC
                """
            ).fetchall()]
            headers = [
                ("tx_id", "Tx ID"), ("created_at", "Timestamp"), ("tx_type", "Type"),
                ("part_number", "Part #"), ("part_name", "Part Name"), ("warehouse_name", "Warehouse"),
                ("bin_location", "Bin"), ("qty", "Qty"), ("unit_cost_snapshot", "Unit Cost"),
                ("reference", "Reference"), ("performed_by", "Performed By"), ("notes", "Notes"),
            ]
        elif module == "technicians":
            rows = [dict(r) for r in conn.execute("SELECT * FROM technicians ORDER BY employee_code").fetchall()]
            headers = [
                ("employee_code", "Code"), ("full_name", "Full Name"), ("skills", "Skills"),
                ("shift_schedule", "Shift"), ("hourly_rate", "Hourly Rate (THB)"), ("phone", "Phone"), ("status", "Status"),
            ]
        elif module == "vendors":
            rows = [dict(r) for r in conn.execute("SELECT * FROM vendors ORDER BY company_name").fetchall()]
            headers = [
                ("company_name", "Company"), ("specialty", "Specialty"), ("contact_name", "Contact"),
                ("phone", "Phone"), ("email", "Email"), ("sla_hours", "SLA (hrs)"), ("amc_expiry", "AMC Expiry"),
            ]
        elif module == "work-permits":
            rows = [dict(r) for r in conn.execute(
                """
                SELECT p.permit_number, w.wo_number, a.asset_code, p.permit_type,
                       p.status, p.approved_by, p.valid_from, p.valid_to, p.hazards, p.precautions
                FROM work_permits p
                JOIN work_orders w ON w.wo_id = p.wo_id
                JOIN assets a ON a.asset_id = w.asset_id
                ORDER BY p.permit_id DESC
                """
            ).fetchall()]
            headers = [
                ("permit_number", "Permit #"), ("wo_number", "WO #"), ("asset_code", "Asset"),
                ("permit_type", "Type"), ("status", "Status"), ("approved_by", "Approved By"),
                ("valid_from", "Valid From"), ("valid_to", "Valid To"), ("hazards", "Hazards"), ("precautions", "Precautions"),
            ]
        elif module == "kpi-summary":
            d = get_dashboard_metrics()
            rows = [
                {"metric": "MTBF (Mean Time Between Failures)", "value": d["reliability"]["mtbf_hours"], "unit": "hours"},
                {"metric": "MTTR (Mean Time To Repair)", "value": d["reliability"]["mttr_hours"], "unit": "hours"},
                {"metric": "Availability = MTBF / (MTBF + MTTR) x 100", "value": d["reliability"]["availability_pct"], "unit": "%"},
                {"metric": "PM Compliance", "value": d["reliability"]["pm_compliance_pct"], "unit": "%"},
                {"metric": "Total Downtime", "value": d["reliability"]["total_downtime_hours"], "unit": "hours"},
                {"metric": "Total Labor Cost", "value": d["costs"]["total_labor_cost"], "unit": "THB"},
                {"metric": "Total Parts Cost", "value": d["costs"]["total_parts_cost"], "unit": "THB"},
                {"metric": "Total Maintenance Cost", "value": d["costs"]["total_maintenance_cost"], "unit": "THB"},
                {"metric": "Inventory Total Value", "value": d["costs"]["inventory_total_value"], "unit": "THB"},
            ]
            headers = [("metric", "KPI Metric"), ("value", "Value"), ("unit", "Unit")]
        else:
            raise HTTPException(status_code=404, detail=f"Unknown export module: {module}")

    xlsx_bytes = build_excel_workbook(module.replace("-", "_").title(), headers, rows)
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="cmms_{module}_{date.today().isoformat()}.xlsx"'},
    )
