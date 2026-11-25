"""Industrial KPI Dashboard & Reliability Analytics API router."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter

from app.database import db_session

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


def _last_n_months(n: int = 6) -> list[str]:
    """Return list of YYYY-MM strings from oldest to current month."""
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


@router.get("")
def get_dashboard_metrics() -> dict:
    """Compute real-time factory maintenance KPIs, reliability metrics, and alerts."""
    today = date.today()
    today_str = today.isoformat()
    soon_str = (today + timedelta(days=7)).isoformat()
    window_start = (today - timedelta(days=180)).isoformat()

    with db_session() as conn:
        # 1. Asset health metrics
        asset_status_rows = conn.execute(
            "SELECT status, COUNT(*) AS cnt FROM assets GROUP BY status"
        ).fetchall()
        status_map = {r["status"]: r["cnt"] for r in asset_status_rows}
        total_assets = sum(status_map.values())
        decommissioned = status_map.get("Decommissioned", 0)
        active_assets = max(total_assets - decommissioned, 0)
        running_assets = status_map.get("Running", 0)
        availability_pct = (
            round((running_assets / active_assets) * 100.0, 1) if active_assets > 0 else 100.0
        )

        asset_cat_rows = conn.execute(
            "SELECT category, COUNT(*) AS cnt FROM assets GROUP BY category ORDER BY cnt DESC"
        ).fetchall()

        # 2. Work Order metrics
        wo_status_rows = conn.execute(
            "SELECT status, COUNT(*) AS cnt FROM work_orders GROUP BY status"
        ).fetchall()
        wo_status_map = {r["status"]: r["cnt"] for r in wo_status_rows}

        wo_type_rows = conn.execute(
            "SELECT wo_type, COUNT(*) AS cnt FROM work_orders GROUP BY wo_type"
        ).fetchall()
        wo_type_map = {r["wo_type"]: r["cnt"] for r in wo_type_rows}

        wo_prio_rows = conn.execute(
            """
            SELECT priority, COUNT(*) AS cnt
            FROM work_orders
            WHERE status IN ('Open', 'In Progress', 'Waiting Parts')
            GROUP BY priority
            """
        ).fetchall()

        failure_rows = conn.execute(
            """
            SELECT failure_code, COUNT(*) AS cnt, ROUND(SUM(downtime_hours), 1) AS downtime
            FROM work_orders
            WHERE failure_code != ''
            GROUP BY failure_code
            ORDER BY cnt DESC
            """
        ).fetchall()

        overdue_wo_count = conn.execute(
            """
            SELECT COUNT(*) FROM work_orders
            WHERE due_date != '' AND due_date < ?
              AND status IN ('Open', 'In Progress', 'Waiting Parts')
            """,
            (today_str,),
        ).fetchone()[0]

        # 3. Reliability KPIs (MTTR, MTBF, Downtime, PM Compliance)
        mttr_row = conn.execute(
            """
            SELECT AVG(downtime_hours) AS avg_dt, COUNT(*) AS cnt
            FROM work_orders
            WHERE wo_type IN ('Corrective', 'Emergency')
              AND status IN ('Completed', 'Closed')
              AND downtime_hours > 0
            """
        ).fetchone()
        mttr_hours = round(float(mttr_row["avg_dt"] or 0.0), 2)

        # Failures in last 180 days (Corrective + Emergency)
        failures_180d = conn.execute(
            """
            SELECT COUNT(*) FROM work_orders
            WHERE wo_type IN ('Corrective', 'Emergency')
              AND substr(created_at, 1, 10) >= ?
            """,
            (window_start,),
        ).fetchone()[0]

        # Operating hours across active plant fleet (180 days * 16 operating hrs/day per asset)
        fleet_operating_hours = active_assets * 180 * 16.0
        mtbf_hours = (
            round(fleet_operating_hours / failures_180d, 1)
            if failures_180d > 0
            else round(fleet_operating_hours, 1)
        )

        total_downtime_hours = conn.execute(
            "SELECT COALESCE(ROUND(SUM(downtime_hours), 1), 0.0) FROM work_orders"
        ).fetchone()[0]

        # PM Metrics & Compliance
        pm_active = conn.execute(
            "SELECT COUNT(*) FROM pm_plans WHERE is_active = 1"
        ).fetchone()[0]
        pm_overdue = conn.execute(
            "SELECT COUNT(*) FROM pm_plans WHERE is_active = 1 AND next_due_date < ?",
            (today_str,),
        ).fetchone()[0]
        pm_due_soon = conn.execute(
            """
            SELECT COUNT(*) FROM pm_plans
            WHERE is_active = 1 AND next_due_date >= ? AND next_due_date <= ?
            """,
            (today_str, soon_str),
        ).fetchone()[0]

        # PM Compliance combines on-time completed PM WOs + active schedule health
        pm_wo_stats = conn.execute(
            """
            SELECT
                COUNT(*) AS total_pm,
                SUM(CASE
                    WHEN status IN ('Completed', 'Closed')
                         AND (due_date = '' OR substr(completed_at, 1, 10) <= due_date)
                    THEN 1 ELSE 0
                END) AS on_time_pm
            FROM work_orders
            WHERE wo_type = 'Preventive'
              AND (status IN ('Completed', 'Closed') OR (due_date != '' AND due_date < ?))
            """,
            (today_str,),
        ).fetchone()
        total_pm_eval = int(pm_wo_stats["total_pm"] or 0) + pm_overdue
        on_time_pm_eval = int(pm_wo_stats["on_time_pm"] or 0)
        if total_pm_eval > 0:
            pm_compliance_pct = round((on_time_pm_eval / total_pm_eval) * 100.0, 1)
        elif pm_active > 0:
            pm_compliance_pct = round(((pm_active - pm_overdue) / pm_active) * 100.0, 1)
        else:
            pm_compliance_pct = 100.0

        # 4. Costs & Inventory
        cost_row = conn.execute(
            """
            SELECT
                COALESCE(ROUND(SUM(labor_cost), 2), 0.0) AS total_labor,
                COALESCE(ROUND(SUM(parts_cost), 2), 0.0) AS total_parts
            FROM work_orders
            WHERE status != 'Cancelled'
            """
        ).fetchone()
        total_labor = float(cost_row["total_labor"])
        total_parts = float(cost_row["total_parts"])

        inv_row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_parts,
                SUM(CASE WHEN quantity <= 0 THEN 1 ELSE 0 END) AS out_count,
                SUM(CASE WHEN quantity > 0 AND quantity <= min_stock THEN 1 ELSE 0 END) AS low_count,
                COALESCE(ROUND(SUM(quantity * unit_cost), 2), 0.0) AS total_value
            FROM spare_parts
            """
        ).fetchone()

        low_stock_rows = conn.execute(
            """
            SELECT id, part_number, name, name_th, quantity, min_stock, unit, warehouse_location
            FROM spare_parts
            WHERE quantity <= min_stock
            ORDER BY quantity ASC, part_number ASC
            LIMIT 8
            """
        ).fetchall()

        # 5. Monthly Maintenance Cost & Downtime Trend (last 6 months)
        months = _last_n_months(6)
        trend_rows = conn.execute(
            """
            SELECT
                substr(created_at, 1, 7) AS ym,
                COUNT(*) AS wo_count,
                SUM(CASE WHEN wo_type = 'Preventive' THEN 1 ELSE 0 END) AS pm_count,
                SUM(CASE WHEN wo_type IN ('Corrective', 'Emergency') THEN 1 ELSE 0 END) AS cm_count,
                COALESCE(ROUND(SUM(labor_cost), 2), 0.0) AS labor_cost,
                COALESCE(ROUND(SUM(parts_cost), 2), 0.0) AS parts_cost,
                COALESCE(ROUND(SUM(downtime_hours), 1), 0.0) AS downtime_hours
            FROM work_orders
            WHERE status != 'Cancelled'
            GROUP BY ym
            """
        ).fetchall()
        trend_map = {r["ym"]: dict(r) for r in trend_rows}
        monthly_trends = []
        for ym in months:
            item = trend_map.get(ym, {})
            labor = float(item.get("labor_cost", 0.0))
            parts = float(item.get("parts_cost", 0.0))
            monthly_trends.append(
                {
                    "month": ym,
                    "wo_count": int(item.get("wo_count", 0)),
                    "pm_count": int(item.get("pm_count", 0)),
                    "cm_count": int(item.get("cm_count", 0)),
                    "labor_cost": labor,
                    "parts_cost": parts,
                    "total_cost": round(labor + parts, 2),
                    "downtime_hours": float(item.get("downtime_hours", 0.0)),
                }
            )

        # 6. Upcoming / Overdue PMs & Recent Active WOs
        upcoming_pms = conn.execute(
            """
            SELECT p.id, p.pm_code, p.title, p.title_th, p.frequency,
                   p.next_due_date, p.priority, p.assigned_to,
                   a.asset_code, a.name AS asset_name, a.name_th AS asset_name_th
            FROM pm_plans p
            JOIN assets a ON a.id = p.asset_id
            WHERE p.is_active = 1
            ORDER BY p.next_due_date ASC
            LIMIT 6
            """
        ).fetchall()

        upcoming_pm_list = []
        for pm in upcoming_pms:
            d = dict(pm)
            try:
                delta = (date.fromisoformat(d["next_due_date"]) - today).days
            except ValueError:
                delta = 0
            d["days_until_due"] = delta
            d["due_status"] = "overdue" if delta < 0 else ("due_soon" if delta <= 7 else "scheduled")
            upcoming_pm_list.append(d)

        recent_wos = conn.execute(
            """
            SELECT w.id, w.wo_number, w.title, w.wo_type, w.priority, w.status,
                   w.assigned_to, w.due_date, w.downtime_hours,
                   ROUND(w.labor_cost + w.parts_cost, 2) AS total_cost,
                   a.asset_code, a.name AS asset_name, a.name_th AS asset_name_th
            FROM work_orders w
            JOIN assets a ON a.id = w.asset_id
            ORDER BY
                CASE w.status
                    WHEN 'Open' THEN 1
                    WHEN 'In Progress' THEN 2
                    WHEN 'Waiting Parts' THEN 3
                    ELSE 4
                END,
                w.created_at DESC
            LIMIT 6
            """
        ).fetchall()

        return {
            "assets": {
                "total": total_assets,
                "active": active_assets,
                "running": running_assets,
                "warning": status_map.get("Warning", 0),
                "under_maintenance": status_map.get("Under Maintenance", 0),
                "breakdown": status_map.get("Breakdown", 0),
                "decommissioned": decommissioned,
                "availability_pct": availability_pct,
                "by_category": [dict(r) for r in asset_cat_rows],
            },
            "work_orders": {
                "total": sum(wo_status_map.values()),
                "open": wo_status_map.get("Open", 0),
                "in_progress": wo_status_map.get("In Progress", 0),
                "waiting_parts": wo_status_map.get("Waiting Parts", 0),
                "completed": wo_status_map.get("Completed", 0),
                "closed": wo_status_map.get("Closed", 0),
                "cancelled": wo_status_map.get("Cancelled", 0),
                "active_total": (
                    wo_status_map.get("Open", 0)
                    + wo_status_map.get("In Progress", 0)
                    + wo_status_map.get("Waiting Parts", 0)
                ),
                "overdue_count": overdue_wo_count,
                "by_type": wo_type_map,
                "active_by_priority": {r["priority"]: r["cnt"] for r in wo_prio_rows},
                "by_failure_code": [dict(r) for r in failure_rows],
            },
            "reliability": {
                "mttr_hours": mttr_hours,
                "mtbf_hours": mtbf_hours,
                "total_downtime_hours": float(total_downtime_hours),
                "pm_compliance_pct": pm_compliance_pct,
                "pm_active_count": pm_active,
                "pm_overdue_count": pm_overdue,
                "pm_due_soon_count": pm_due_soon,
            },
            "costs": {
                "total_labor_cost": total_labor,
                "total_parts_cost": total_parts,
                "total_maintenance_cost": round(total_labor + total_parts, 2),
                "inventory_total_value": float(inv_row["total_value"] or 0.0),
            },
            "inventory": {
                "total_parts": int(inv_row["total_parts"] or 0),
                "out_of_stock_count": int(inv_row["out_count"] or 0),
                "low_stock_count": int(inv_row["low_count"] or 0),
                "low_stock_items": [dict(r) for r in low_stock_rows],
            },
            "monthly_trends": monthly_trends,
            "upcoming_pms": upcoming_pm_list,
            "recent_work_orders": [dict(r) for r in recent_wos],
        }
