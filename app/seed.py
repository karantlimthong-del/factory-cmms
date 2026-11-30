"""Realistic 7-Module Industrial Factory CMMS v2 seed data."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta

from app.database import db_session
from app.security import hash_password


def _dt(days_offset: int = 0, hour: int = 8, minute: int = 0) -> str:
    d = date.today() + timedelta(days=days_offset)
    return datetime(d.year, d.month, d.day, hour, minute, 0).isoformat(timespec="seconds")


def _d(days_offset: int = 0) -> str:
    return (date.today() + timedelta(days=days_offset)).isoformat()


def seed_if_empty() -> bool:
    """Populate realistic 7-Module industrial CMMS demo data if DB is empty."""
    with db_session() as conn:
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 0:
            return False

        now = _dt(0, 8, 0)
        year = date.today().year
        demo_pw = hash_password("cmms1234")

        # ── 1. MODULE 7: RBAC Users & Integration Configs ──────────────────────
        users_seed = [
            ("admin", "Karan Limthong (Admin)", "admin@factorycore.local", demo_pw, "Admin"),
            ("supervisor", "Somkiat W. (Maint. Supervisor)", "supervisor@factorycore.local", demo_pw, "Supervisor"),
            ("tech1", "Somchai K. (Mechanical Lead)", "somchai@factorycore.local", demo_pw, "Technician"),
            ("tech2", "Prasert T. (Electrical/PLC)", "prasert@factorycore.local", demo_pw, "Technician"),
            ("tech3", "Nattapong P. (Utility/HVAC)", "nattapong@factorycore.local", demo_pw, "Technician"),
            ("store1", "Suda M. (Storekeeper)", "store@factorycore.local", demo_pw, "Storekeeper"),
            ("operator1", "Wiroj S. (Line B Operator)", "operator@factorycore.local", demo_pw, "Requester"),
        ]
        user_ids: dict[str, int] = {}
        for u in users_seed:
            cur = conn.execute(
                """
                INSERT INTO users (username, full_name, email, password_hash, role, is_active, created_at)
                VALUES (?, ?, ?, ?, ?, 1, ?)
                """,
                (*u, now),
            )
            user_ids[u[0]] = cur.lastrowid

        configs = [
            (
                "line_messaging",
                json.dumps({
                    "channel_access_token": "",
                    "target_id": "",
                    "notify_on_request": True,
                    "notify_on_emergency": True,
                    "notify_on_pdm": True,
                    "notify_on_low_stock": True,
                }),
                0,
            ),
            (
                "iot_mqtt",
                json.dumps({
                    "broker_host": "127.0.0.1",
                    "broker_port": 1883,
                    "topic_pattern": "factory/+/telemetry",
                    "auto_trigger_pdm": True,
                }),
                1,
            ),
            (
                "erp_webhook",
                json.dumps({
                    "system": "Odoo / SAP",
                    "webhook_url": "",
                    "api_key": "",
                    "sync_on_wo_close": True,
                    "sync_on_part_issue": True,
                }),
                0,
            ),
        ]
        for k, val, en in configs:
            conn.execute(
                "INSERT INTO integration_configs (config_key, config_value, is_enabled, updated_at) VALUES (?, ?, ?, ?)",
                (k, val, en, now),
            )

        # ── 2. MODULE 1: ISO 14224 Location Hierarchy ──────────────────────────
        def add_loc(parent, code, ltype, name, name_th, cc):
            c = conn.execute(
                """
                INSERT INTO locations (parent_location_id, location_code, location_type, name, name_th, cost_center, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (parent, code, ltype, name, name_th, cc, now),
            )
            return c.lastrowid

        site_id = add_loc(None, "SITE-RYG1", "Site", "Rayong Industrial Plant #1", "โรงงานอุตสาหกรรมระยอง แห่งที่ 1", "CC-0000")
        area_prod = add_loc(site_id, "AREA-PROD", "Area", "Main Production Building", "อาคารผลิตหลัก", "CC-1000")
        area_util = add_loc(site_id, "AREA-UTIL", "Area", "Utility & Energy Center", "อาคารระบบสาธารณูปโภคและพลังงาน", "CC-2000")

        line_a = add_loc(area_prod, "LINE-A", "Line", "Line A — Precision CNC Machining", "สายการผลิต A — งานกัดกลึง CNC", "CC-1100")
        line_b = add_loc(area_prod, "LINE-B", "Line", "Line B — Injection Molding Hall", "สายการผลิต B — โรงฉีดพลาสติก", "CC-1200")
        line_c = add_loc(area_prod, "LINE-C", "Line", "Line C — Automated Packaging", "สายการผลิต C — บรรจุภัณฑ์อัตโนมัติ", "CC-1300")
        line_util = add_loc(area_util, "UTIL-BAY1", "Line", "Compressed Air, Chiller & Power Substation", "ห้องปั๊มลม ชิลเลอร์ และสถานีไฟฟ้า", "CC-2100")

        # ── 3. MODULE 1: Assets (Machine -> Sub-assembly -> Component) ─────────
        def add_asset(
            code, name, name_th, cat, loc_id, parent_id, level, crit, status,
            mfr, model, sn, inst, warr, cost, manual_url, notes,
        ):
            c = conn.execute(
                """
                INSERT INTO assets (
                    asset_code, name, name_th, category, location_id, parent_asset_id,
                    asset_level, criticality, status, manufacturer, model, serial_number,
                    install_date, warranty_expiry, purchase_cost, qr_code, manual_url,
                    notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    code, name, name_th, cat, loc_id, parent_id, level, crit, status,
                    mfr, model, sn, inst, warr, cost, f"/?qr={code}", manual_url,
                    notes, _dt(-300), now,
                ),
            )
            return c.lastrowid

        a_cnc1 = add_asset(
            "CNC-001", "5-Axis CNC Machining Center #1", "เครื่องกัด CNC 5 แกน #1",
            "Machinery", line_a, None, "Machine", "A", "Running",
            "DMG MORI", "DMU 50 3rd Gen", "DMG-2022-88412", "2022-03-15", "2027-03-15",
            4850000.0, "https://docs.factorycore.local/manuals/DMU50.pdf",
            "Primary aerospace aluminum housing center.",
        )
        a_cnc1_spdl = add_asset(
            "CNC-001-SPDL", "High-Speed 18k RPM Spindle Unit", "ชุดสปินเดิลความเร็วสูง 18,000 RPM",
            "Machinery", line_a, a_cnc1, "Sub-assembly", "A", "Running",
            "DMG MORI", "speedMASTER 18000", "SPD-2022-9102", "2022-03-15", "2027-03-15",
            680000.0, "", "Equipped with IIoT triaxial vibration sensor.",
        )
        a_cnc2 = add_asset(
            "CNC-002", "CNC Turning Lathe #2", "เครื่องกลึง CNC อัตโนมัติ #2",
            "Machinery", line_a, None, "Machine", "B", "Under Maintenance",
            "Mazak", "QUICK TURN 250MSY", "MZK-2021-44019", "2021-07-10", "2026-07-10",
            3200000.0, "", "Chuck hydraulic seal overhaul in progress.",
        )
        a_inj1 = add_asset(
            "INJ-001", "Hydraulic Injection Molding 350T", "เครื่องฉีดพลาสติกไฮดรอลิก 350 ตัน",
            "Hydraulics", line_b, None, "Machine", "A", "Breakdown",
            "Sumitomo Demag", "SE350EV-A", "SDM-2023-10294", "2023-05-01", "2028-05-01",
            5600000.0, "https://docs.factorycore.local/manuals/SE350EV.pdf",
            "Clamping proportional valve pressure alarm E-402.",
        )
        a_inj1_hyd = add_asset(
            "INJ-001-HYD", "Clamping Hydraulic Power Pack", "ชุดต้นกำลังไฮดรอลิกชุดปิดแม่พิมพ์",
            "Hydraulics", line_b, a_inj1, "Sub-assembly", "A", "Breakdown",
            "Bosch Rexroth", "4WRPEH-Pack", "BRX-2023-4410", "2023-05-01", "2028-05-01",
            420000.0, "", "Proportional valve spool inspection ongoing.",
        )
        a_conv1 = add_asset(
            "CONV-001", "Automated Packaging Conveyor Line 1", "สายพานลำเลียงบรรจุภัณฑ์อัตโนมัติ สาย 1",
            "Conveyor", line_c, None, "Machine", "B", "Running",
            "Interroll", "MCP-24V-40M", "ITR-2022-66102", "2022-08-22", "2027-08-22",
            920000.0, "", "40m automated roller conveyor with barcode diverters.",
        )
        a_rob1 = add_asset(
            "ROB-001", "6-Axis Welding Robot Cell #1", "แขนกลเชื่อมอัตโนมัติ 6 แกน #1",
            "Robotics", line_a, None, "Machine", "A", "Running",
            "FANUC", "ARC Mate 100iD", "FNC-2023-99031", "2023-02-18", "2028-02-18",
            2750000.0, "", "MIG welding cell with light curtain safety interlock.",
        )
        a_comp1 = add_asset(
            "COMP-001", "Rotary Screw Air Compressor 75kW", "เครื่องปั๊มลมสกรูหลัก #1 (75 kW)",
            "Utility", line_util, None, "Machine", "A", "Running",
            "Atlas Copco", "GA 75 VSD+", "ATC-2020-77105", "2020-01-20", "2025-01-20",
            1450000.0, "", "Main plant 7.5 bar compressed air supply.",
        )
        a_chill1 = add_asset(
            "CHILL-001", "Industrial Water Chiller 120RT", "เครื่องทำน้ำเย็นอุตสาหกรรม 120 ตัน",
            "HVAC", line_util, None, "Machine", "B", "Warning",
            "Trane", "CGAM 120", "TRN-2021-55210", "2021-11-12", "2026-11-12",
            1980000.0, "", "Condenser approach temperature elevated (6.8°C).",
        )
        a_sub1 = add_asset(
            "SUB-001", "Main 1600kVA MDB Switchgear", "ตู้ควบคุมไฟฟ้าหลัก MDB 1600 kVA",
            "Electrical", line_util, None, "Machine", "A", "Running",
            "Schneider Electric", "BlokSeT 1600A", "SCH-2019-33180", "2019-06-05", "2024-06-05",
            2400000.0, "", "Annual IR thermography & ACB relay test required.",
        )

        # Asset Meters (Run Hours, Vibration, Temp, Cycles)
        def add_meter(asset_id, mtype, val, unit):
            c = conn.execute(
                "INSERT INTO asset_meters (asset_id, meter_type, current_reading, unit, updated_at) VALUES (?, ?, ?, ?, ?)",
                (asset_id, mtype, val, unit, now),
            )
            return c.lastrowid

        m_cnc1_hrs = add_meter(a_cnc1, "Run Hours", 14820.0, "hrs")
        m_cnc1_vib = add_meter(a_cnc1_spdl, "Vibration", 2.4, "mm/s")
        add_meter(a_cnc2, "Run Hours", 18450.0, "hrs")
        add_meter(a_inj1, "Cycles", 482100.0, "cycles")
        m_inj1_temp = add_meter(a_inj1_hyd, "Oil Temperature", 52.0, "°C")
        m_comp1_hrs = add_meter(a_comp1, "Run Hours", 31980.0, "hrs")
        m_chill1_temp = add_meter(a_chill1, "Condenser Approach Temp", 6.8, "°C")
        add_meter(a_conv1, "Run Hours", 13400.0, "hrs")
        add_meter(a_rob1, "Run Hours", 9840.0, "hrs")

        # ── 4. MODULE 4: Warehouses, Spare Parts, Tool Crib, Balances & BOM ────
        def add_wh(name, bin_loc, desc):
            c = conn.execute(
                "INSERT INTO warehouses (name, bin_location, description) VALUES (?, ?, ?)",
                (name, bin_loc, desc),
            )
            return c.lastrowid

        wh_mech = add_wh("Main Spare Store", "Rack A-01", "Bearings, belts, seals & hydraulic components")
        wh_elec = add_wh("Electrical & PLC Store", "Cabinet E-01", "Contactors, sensors, breakers & PLC modules")
        wh_chem = add_wh("Lube & Filter Bay", "Zone C-01", "Hydraulic oils, greases & compressor filters")
        wh_tool = add_wh("Precision Tool Crib", "Locker T-01", "Calibrated special maintenance tools (Borrow/Return)")

        def add_part(pnum, name, name_th, cat, is_tool, uom, cost, min_s, rop, supp, wh_id, on_hand, reserved):
            c = conn.execute(
                """
                INSERT INTO parts (
                    part_number, name, name_th, category, is_tool, uom,
                    unit_cost, min_stock, reorder_point, supplier, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, ?)
                """,
                (pnum, name, name_th, cat, is_tool, uom, cost, min_s, rop, supp, _dt(-180), now),
            )
            pid = c.lastrowid
            avail = round(on_hand - reserved, 4)
            conn.execute(
                """
                INSERT INTO inventory_balances (part_id, warehouse_id, qty_on_hand, qty_reserved, qty_available)
                VALUES (?, ?, ?, ?, ?)
                """,
                (pid, wh_id, on_hand, reserved, avail),
            )
            if on_hand > 0:
                conn.execute(
                    """
                    INSERT INTO inventory_transactions (
                        part_id, warehouse_id, wo_id, tx_type, qty, unit_cost_snapshot,
                        reference, performed_by, notes, created_at
                    ) VALUES (?, ?, NULL, 'Receive', ?, ?, 'OPENING', 'Suda M.', 'Opening inventory balance', ?)
                    """,
                    (pid, wh_id, on_hand, cost, _dt(-160)),
                )
            return pid

        p_brg = add_part("SP-BRG-6205", "Deep Groove Ball Bearing 6205-2RS", "ลูกปืนตลับ 6205-2RS (SKF)", "Bearings", 0, "pcs", 285.0, 10, 14, "SKF Thailand", wh_mech, 24, 2)
        p_air = add_part("SP-FIL-AIR75", "Compressor Air Filter GA75", "ไส้กรองอากาศเครื่องปั๊มลม GA75", "Filters", 0, "pcs", 1850.0, 4, 6, "Atlas Copco", wh_chem, 3, 1)
        p_oil = add_part("SP-OIL-HYD46", "Hydraulic Oil ISO VG 46 (20L)", "น้ำมันไฮดรอลิก ISO VG 46 (20 ลิตร)", "Lubricants", 0, "pail", 2450.0, 6, 8, "Shell Industrial", wh_chem, 12, 0)
        p_vlv = add_part("SP-VLV-PROP01", "Proportional Valve 4WRPEH", "วาล์วไฮดรอลิกสัดส่วน 4WRPEH", "Pneumatics & Hydraulics", 0, "pcs", 18500.0, 2, 2, "Bosch Rexroth", wh_mech, 1, 1)
        p_sen = add_part("SP-SEN-PROX12", "Inductive Sensor M12 NPN", "เซ็นเซอร์ตรวจจับโลหะ M12 NPN", "Sensors & PLC", 0, "pcs", 690.0, 8, 10, "Omron Thailand", wh_elec, 16, 0)
        p_blt = add_part("SP-BLT-HTD8M", "Timing Belt HTD 8M-1200-30", "สายพานไทม์มิ่ง HTD 8M-1200-30", "Belts & Chains", 0, "pcs", 940.0, 4, 5, "Gates Industrial", wh_mech, 2, 0)
        p_slk = add_part("SP-SLK-HYD80", "Hydraulic Seal Kit Ø80mm", "ชุดซีลกระบอกไฮดรอลิก Ø80 มม.", "Seals & Gaskets", 0, "set", 2150.0, 3, 4, "NOK Seals", wh_mech, 5, 1)
        p_con = add_part("SP-ELC-CON65", "Magnetic Contactor 65A 220V", "แมกเนติกคอนแทคเตอร์ 65A 220V", "Electrical", 0, "pcs", 1620.0, 4, 5, "Schneider Electric", wh_elec, 4, 0)
        p_sep = add_part("SP-FIL-OIL75", "Screw Compressor Oil Separator", "ไส้กรองแยกน้ำมันปั๊มลมสกรู", "Filters", 0, "pcs", 4650.0, 2, 3, "Atlas Copco", wh_chem, 0, 0)
        # Tool Crib items (is_tool = 1)
        add_part("TL-FLIR-E8", "FLIR E8 Pro Thermal Imaging Camera", "กล้องถ่ายภาพความร้อน FLIR E8 Pro", "Special Tools", 1, "unit", 85000.0, 1, 1, "FLIR Thailand", wh_tool, 2, 0)
        add_part("TL-LASER-ALN", "SKF Laser Shaft Alignment Kit", "ชุดตั้งศูนย์เพลาด้วยเลเซอร์ SKF", "Special Tools", 1, "set", 125000.0, 1, 1, "SKF Thailand", wh_tool, 1, 0)

        # Asset BOM links
        for aid, pid, qty, note in [
            (a_cnc1, p_brg, 2, "Spindle cooling blower bearings"),
            (a_cnc1, p_sen, 4, "Tool changer & door interlock sensors"),
            (a_cnc2, p_slk, 1, "Chuck rotary hydraulic union seal kit"),
            (a_inj1, p_vlv, 1, "Clamping pressure proportional valve"),
            (a_inj1, p_oil, 4, "Full hydraulic tank oil refill"),
            (a_comp1, p_air, 1, "2000h PM air filter element"),
            (a_comp1, p_sep, 1, "4000h oil separator cartridge"),
            (a_conv1, p_blt, 2, "Drive pulley timing belt"),
            (a_chill1, p_con, 2, "Compressor starter contactor"),
        ]:
            conn.execute(
                "INSERT INTO asset_bom (asset_id, part_id, quantity_required, notes) VALUES (?, ?, ?, ?)",
                (aid, pid, qty, note),
            )

        # ── 5. MODULE 5: Workforce (Technicians, Vendors, Permits) ─────────────
        def add_tech(uid, code, name, skills, shift, rate, phone, status):
            c = conn.execute(
                """
                INSERT INTO technicians (user_id, employee_code, full_name, skills, shift_schedule, hourly_rate, phone, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (uid, code, name, json.dumps(skills), shift, rate, phone, status),
            )
            return c.lastrowid

        t_somchai = add_tech(user_ids["tech1"], "TECH-001", "Somchai K.", ["Mechanical", "Hydraulics", "CNC Spindle", "Welding"], "Day (08:00-17:00)", 420.0, "081-234-5601", "Busy")
        t_prasert = add_tech(user_ids["tech2"], "TECH-002", "Prasert T.", ["Electrical", "PLC/Automation", "Thermography", "HV Switchgear"], "Day (08:00-17:00)", 450.0, "081-234-5602", "Available")
        t_nattapong = add_tech(user_ids["tech3"], "TECH-003", "Nattapong P.", ["HVAC/Chiller", "Air Compressor", "Utilities", "Piping"], "Swing (14:00-23:00)", 390.0, "081-234-5603", "Available")
        t_wichai = add_tech(None, "TECH-004", "Wichai S.", ["Robotics", "PLC/Automation", "Conveyors", "Sensors"], "Day (08:00-17:00)", 410.0, "081-234-5604", "Available")

        def add_vendor(comp, spec, contact, phone, email, sla, amc, notes):
            c = conn.execute(
                """
                INSERT INTO vendors (company_name, specialty, contact_name, phone, email, sla_hours, amc_expiry, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (comp, spec, contact, phone, email, sla, amc, notes),
            )
            return c.lastrowid

        v_atlas = add_vendor("Atlas Copco Industrial (Thailand)", "Air Compressor OEM Service", "K. Anucha", "02-555-8100", "service@atlascopco.th", 12.0, _d(180), "Annual 4000h screw element AMC")
        v_sumi = add_vendor("Sumitomo Demag Service Center", "Injection Molding Hydraulics & Controls", "K. Manop", "02-555-8200", "support@sumitomo-demag.th", 8.0, _d(240), "Priority 8-hour breakdown SLA")
        v_sch = add_vendor("Schneider Field Services", "MDB Switchgear & Thermography", "K. Jiraporn", "02-555-8300", "field@se.th", 24.0, _d(95), "Semi-annual IR thermography & relay testing")

        # ── 6. MODULE 3: PM Templates, Tasks & Multi-Trigger Schedules ─────────
        def add_pm_tpl(code, title, title_th, est, loto, tasks):
            c = conn.execute(
                "INSERT INTO pm_templates (pm_code, title, title_th, estimated_hours, safety_loto_note, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (code, title, title_th, est, loto, _dt(-180)),
            )
            pmid = c.lastrowid
            for idx, (instr, itype, min_v, max_v) in enumerate(tasks, start=1):
                conn.execute(
                    """
                    INSERT INTO pm_template_tasks (pm_id, step_no, instruction, input_type, min_standard, max_standard)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (pmid, idx, instr, itype, min_v, max_v),
                )
            return pmid

        pm_cnc = add_pm_tpl(
            "PM-TPL-01", "CNC 5-Axis Monthly Precision & Spindle PM", "ตรวจเช็คสปินเดิลและระบบหล่อลื่น CNC รายเดือน",
            3.0, "Apply LOTO Lock #L-101 on main breaker before opening spindle guard.",
            [
                ("Verify spindle drawbar clamping force & taper clean", "Checkbox", None, None),
                ("Measure coolant Brix concentration (%)", "Number", 6.0, 8.5),
                ("Measure spindle bearing vibration velocity (mm/s)", "Number", 0.0, 4.5),
                ("Inspect X/Y/Z linear guideway lubrication flow", "Checkbox", None, None),
                ("Attach photo of spindle taper & filter basket", "Photo", None, None),
            ],
        )
        pm_comp = add_pm_tpl(
            "PM-TPL-02", "Air Compressor 2,000-Hour Filter & Oil Service", "เปลี่ยนไส้กรองอากาศและตรวจเช็คน้ำมันปั๊มลมทุก 2,000 ชม.",
            4.0, "Isolate discharge valve and depressurize separator vessel to 0 bar.",
            [
                ("Replace air intake filter element (SP-FIL-AIR75)", "Checkbox", None, None),
                ("Record oil separator differential pressure (bar)", "Number", 0.0, 0.8),
                ("Record discharge air temperature (°C)", "Number", 65.0, 92.0),
                ("Check auto-drain valve operation & condensate trap", "Checkbox", None, None),
            ],
        )
        pm_pdm_vib = add_pm_tpl(
            "PDM-TPL-01", "Spindle Vibration Anomaly Diagnostic (PdM)", "ตรวจสอบความสั่นสะเทือนสปินเดิลผิดปกติ (PdM)",
            2.5, "Perform FFT vibration spectrum measurement at 6k, 12k, 18k RPM.",
            [
                ("Record axial & radial peak vibration (mm/s)", "Number", 0.0, 4.5),
                ("Inspect spindle bearing noise & temperature (°C)", "Number", 25.0, 55.0),
                ("Verify tool holder balance grade (G2.5)", "Checkbox", None, None),
                ("Diagnostic conclusion notes", "Text", None, None),
            ],
        )
        pm_sub = add_pm_tpl(
            "PM-TPL-03", "MDB Switchgear IR Thermography & ACB Inspection", "ถ่ายภาพความร้อนตู้ MDB และตรวจเช็คเบรกเกอร์หลัก",
            4.5, "Arc-flash PPE Category 2 + Electrical PTW mandatory.",
            [
                ("Scan busbar & cable lug hot-spots with FLIR camera (°C)", "Number", 20.0, 65.0),
                ("Check power factor capacitor bank balance", "Checkbox", None, None),
                ("Measure earth ground resistance (Ohm)", "Number", 0.0, 2.0),
            ],
        )

        def add_sched(pm_id, asset_id, tech_id, ttype, smode, ival, iunit, lead, due_d, mid, due_m, cond_th):
            c = conn.execute(
                """
                INSERT INTO pm_schedules (
                    pm_id, asset_id, assigned_tech_id, trigger_type, schedule_mode,
                    interval_value, interval_unit, lead_time_days, next_due_date,
                    meter_id, next_due_meter, condition_threshold, is_active, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (pm_id, asset_id, tech_id, ttype, smode, ival, iunit, lead, due_d, mid, due_m, cond_th, _dt(-180)),
            )
            return c.lastrowid

        s_cnc_time = add_sched(pm_cnc, a_cnc1, t_somchai, "Time", "Fixed", 30, "Days", 3, _d(2), None, None, None)
        s_comp_meter = add_sched(pm_comp, a_comp1, t_nattapong, "Meter", "Floating", 2000, "Hours", 0, "", m_comp1_hrs, 32000.0, None)
        s_spdl_pdm = add_sched(pm_pdm_vib, a_cnc1_spdl, t_somchai, "Condition", "Floating", 1, "Event", 0, "", m_cnc1_vib, None, 4.5)
        s_sub_time = add_sched(pm_sub, a_sub1, t_prasert, "Time", "Fixed", 180, "Days", 7, _d(-3), None, None, None)

        # ── 7. MODULE 2: Work Requests + Work Orders + Tasks + Labor Logs ──────
        cur_req1 = conn.execute(
            """
            INSERT INTO work_requests (request_number, requester_id, requester_name, asset_id, symptom, priority, images, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, '[]', 'Pending', ?)
            """,
            (f"WR-{year}-0002", user_ids["operator1"], "Wiroj S. (Line B Operator)", a_chill1,
             "Chiller condenser fan making metallic rattling noise and approach temp alarm flashing (6.8°C).", "High", _dt(0, 7, 15)),
        )
        conn.execute(
            """
            INSERT INTO work_requests (request_number, requester_id, requester_name, asset_id, symptom, priority, images, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, '[]', 'Pending', ?)
            """,
            (f"WR-{year}-0003", user_ids["operator1"], "Line C Leader", a_conv1,
             "Carton diverter pusher #2 sluggish on high-speed batch.", "Medium", _dt(0, 7, 45)),
        )
        cur_req0 = conn.execute(
            """
            INSERT INTO work_requests (request_number, requester_id, requester_name, asset_id, symptom, priority, images, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, '[]', 'Converted', ?)
            """,
            (f"WR-{year}-0001", user_ids["operator1"], "Wiroj S. (Line B Operator)", a_inj1,
             "Alarm E-402 Clamping Pressure Drop — machine stopped mid-cycle.", "Critical", _dt(0, 5, 30)),
        )
        req0_id = cur_req0.lastrowid

        def add_wo(
            num, title, desc, req_id, sched_id, asset_id, tech_id, vend_id,
            wtype, prio, status, pcode, ccode, acode, dt_s, dt_e, act_s, act_e,
            due_d, res, created_at,
        ):
            c = conn.execute(
                """
                INSERT INTO work_orders (
                    wo_number, title, description, request_id, pm_schedule_id, asset_id,
                    assigned_tech_id, vendor_id, wo_type, priority, status,
                    problem_code, cause_code, action_code,
                    downtime_start, downtime_end, actual_start, actual_end,
                    due_date, resolution, parts_cost, labor_cost, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0.0, 0.0, ?, ?)
                """,
                (
                    num, title, desc, req_id, sched_id, asset_id, tech_id, vend_id,
                    wtype, prio, status, pcode, ccode, acode,
                    dt_s, dt_e, act_s, act_e, due_d, res, created_at, now,
                ),
            )
            return c.lastrowid

        # Active WOs across State Machine
        wo12 = add_wo(
            f"WO-{year}-0012", "Clamping hydraulic pressure drop (Alarm E-402)",
            "Proportional valve 4WRPEH erratic response causing clamping failure.",
            req0_id, None, a_inj1, t_somchai, v_sumi, "CM", "Critical", "In Progress",
            "HYD-PRESS-LOW", "VALVE-CONTAM", "REPLACE-VALVE",
            _dt(0, 5, 30), "", _dt(0, 6, 15), "", _d(0),
            "Flushing hydraulic manifold and installing replacement 4WRPEH valve.", _dt(0, 5, 45),
        )
        conn.execute("UPDATE work_requests SET converted_wo_id = ? WHERE request_id = ?", (wo12, req0_id))

        wo11 = add_wo(
            f"WO-{year}-0011", "CNC Lathe #2 rotary chuck hydraulic seal leak",
            "Hydraulic oil seepage at rotary union during 3,500 RPM turning cycle.",
            None, None, a_cnc2, t_somchai, None, "CM", "High", "On Hold",
            "OIL-LEAK", "SEAL-WEAR", "REPLACE-SEAL",
            _dt(-1, 9, 0), "", _dt(-1, 10, 0), "", _d(1),
            "Cylinder disassembled; awaiting final QA measurement on Ø80mm seal kit.", _dt(-1, 9, 15),
        )
        wo10 = add_wo(
            f"WO-{year}-0010", "[PM-TPL-03] MDB Switchgear IR Thermography & ACB Inspection",
            "Semi-annual IR thermography and ACB trip coil test.",
            None, s_sub_time, a_sub1, t_prasert, v_sch, "PM", "High", "Assigned",
            "", "", "", "", "", "", "", _d(2), "", _dt(-2, 8, 0),
        )
        wo09 = add_wo(
            f"WO-{year}-0009", "Welding Robot #1 wire feeder torch alignment check",
            "Approved inspection request before Q4 production ramp-up.",
            None, None, a_rob1, t_wichai, None, "CM", "Medium", "Approved",
            "", "", "", "", "", "", "", _d(4), "", _dt(-3, 10, 0),
        )

        # Historical Completed/Closed WOs over 5 months (for real MTBF/MTTR/Availability/Trends)
        wo08 = add_wo(
            f"WO-{year}-0008", "Conveyor Line 1 diverter proximity sensor fault",
            "Intermittent carton miss at diverter gate #1.",
            None, None, a_conv1, t_wichai, None, "CM", "Medium", "Closed",
            "SENSOR-FAULT", "CABLE-VIBRATION", "REPLACE-SENSOR",
            _dt(-8, 8, 30), _dt(-8, 11, 0), _dt(-8, 9, 0), _dt(-8, 11, 0), _d(-7),
            "Replaced M12 proximity sensor and reinforced conduit clamp.", _dt(-8, 8, 35),
        )
        wo07 = add_wo(
            f"WO-{year}-0007", "[PM-TPL-01] CNC 5-Axis Monthly Precision & Spindle PM",
            "Scheduled monthly spindle and guideway calibration.",
            None, s_cnc_time, a_cnc1, t_somchai, None, "PM", "High", "Closed",
            "", "", "PM-COMPLETED",
            _dt(-28, 8, 0), _dt(-28, 10, 30), _dt(-28, 8, 0), _dt(-28, 10, 30), _d(-25),
            "All spindle metrics within ISO standard. Coolant 7.2% Brix.", _dt(-30, 8, 0),
        )
        wo06 = add_wo(
            f"WO-{year}-0006", "Conveyor Line 1 drive timing belt slipping",
            "Audible squealing on main drive pulley under full load.",
            None, None, a_conv1, t_somchai, None, "CM", "High", "Closed",
            "BELT-SLIP", "FATIGUE-WEAR", "REPLACE-BELT",
            _dt(-42, 9, 0), _dt(-42, 12, 30), _dt(-42, 9, 30), _dt(-42, 12, 30), _d(-40),
            "Installed new HTD 8M-1200-30 belt and laser-aligned motor pulley.", _dt(-42, 9, 5),
        )
        wo05 = add_wo(
            f"WO-{year}-0005", "Chiller #1 starter contactor trip on peak load",
            "Compressor tripped on thermal overload relay.",
            None, None, a_chill1, t_prasert, None, "CM", "Critical", "Closed",
            "ELEC-TRIP", "CONTACT-PITTED", "REPLACE-CONTACTOR",
            _dt(-68, 13, 0), _dt(-68, 17, 0), _dt(-68, 13, 30), _dt(-68, 17, 0), _d(-66),
            "Replaced 65A TeSys D contactor and torqued all bus lugs.", _dt(-68, 13, 10),
        )
        wo04 = add_wo(
            f"WO-{year}-0004", "CNC #1 spindle blower bearing abnormal vibration",
            "Detected via Condition-Based PdM vibration sensor threshold.",
            None, s_spdl_pdm, a_cnc1_spdl, t_somchai, None, "PdM", "High", "Closed",
            "HIGH-VIBRATION", "BEARING-DRY", "REPLACE-BEARING",
            _dt(-92, 8, 0), _dt(-92, 10, 30), _dt(-92, 8, 15), _dt(-92, 10, 30), _d(-90),
            "Replaced pair of 6205-2RS bearings; vibration dropped from 5.1 to 1.8 mm/s.", _dt(-92, 7, 50),
        )
        wo03 = add_wo(
            f"WO-{year}-0003", "[PM-TPL-02] Air Compressor 2000h Filter & Oil PM",
            "Meter-triggered 2,000-hour air compressor maintenance.",
            None, s_comp_meter, a_comp1, t_nattapong, v_atlas, "PM", "High", "Completed",
            "", "", "PM-COMPLETED",
            _dt(-120, 8, 0), _dt(-120, 11, 30), _dt(-120, 8, 0), _dt(-120, 11, 30), _d(-118),
            "Replaced intake filter and drained separator condensate.", _dt(-122, 8, 0),
        )
        wo02 = add_wo(
            f"WO-{year}-0002", "Injection Molding 350T hydraulic oil flush",
            "Elevated oil moisture and viscosity detected in lab oil sample.",
            None, None, a_inj1, t_somchai, v_sumi, "CM", "High", "Closed",
            "OIL-CONTAM", "COOLER-WEEP", "FLUSH-REFILL",
            _dt(-148, 8, 0), _dt(-148, 12, 30), _dt(-148, 8, 30), _dt(-148, 12, 30), _d(-145),
            "Flushed reservoir, replaced 4 pails ISO VG 46 oil.", _dt(-149, 8, 0),
        )

        # Tasks for active WOs
        for wo_id, items in [
            (wo12, [
                (1, "Apply LOTO & depressurize hydraulic accumulator", "Checkbox", "true", None, None, 0, 1),
                (2, "Measure clamping pressure before replacement (bar)", "Number", "82", 140.0, 165.0, 1, 1),
                (3, "Install replacement proportional valve 4WRPEH", "Checkbox", "", None, None, 0, 0),
                (4, "Verify clamping pressure after calibration (bar)", "Number", "", 140.0, 165.0, 0, 0),
            ]),
            (wo10, [
                (1, "Scan busbar & cable lug hot-spots with FLIR camera (°C)", "Number", "", 20.0, 65.0, 0, 0),
                (2, "Check power factor capacitor bank balance", "Checkbox", "", None, None, 0, 0),
                (3, "Measure earth ground resistance (Ohm)", "Number", "", 0.0, 2.0, 0, 0),
            ]),
        ]:
            for row in items:
                conn.execute(
                    """
                    INSERT INTO wo_tasks (wo_id, step_no, description, input_type, input_value, min_standard, max_standard, is_abnormal, is_completed)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (wo_id, *row),
                )

        # Labor logs + compute labor_cost on WOs
        labor_seed = [
            (wo12, t_somchai, _dt(0, 6, 15), _dt(0, 8, 0), 1.75, 420.0, "Valve removal & manifold flushing"),
            (wo11, t_somchai, _dt(-1, 10, 0), _dt(-1, 13, 0), 3.0, 420.0, "Rotary cylinder disassembly"),
            (wo08, t_wichai, _dt(-8, 9, 0), _dt(-8, 11, 0), 2.0, 410.0, "Replaced M12 sensor & conduit"),
            (wo07, t_somchai, _dt(-28, 8, 0), _dt(-28, 10, 30), 2.5, 420.0, "Monthly CNC PM execution"),
            (wo06, t_somchai, _dt(-42, 9, 30), _dt(-42, 12, 30), 3.0, 420.0, "Belt replacement & laser alignment"),
            (wo05, t_prasert, _dt(-68, 13, 30), _dt(-68, 17, 0), 3.5, 450.0, "Contactor swap & phase load test"),
            (wo04, t_somchai, _dt(-92, 8, 15), _dt(-92, 10, 30), 2.25, 420.0, "Spindle fan bearing replacement"),
            (wo03, t_nattapong, _dt(-120, 8, 0), _dt(-120, 11, 30), 3.5, 390.0, "2000h Compressor PM"),
            (wo02, t_somchai, _dt(-148, 8, 30), _dt(-148, 12, 30), 4.0, 420.0, "Hydraulic oil flush & pressure test"),
        ]
        for wo_id, tid, st, et, hrs, rate, notes in labor_seed:
            conn.execute(
                """
                INSERT INTO wo_labor_logs (wo_id, tech_id, start_time, end_time, hours_worked, hourly_rate_snapshot, notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (wo_id, tid, st, et, hrs, rate, notes, st),
            )
            conn.execute(
                "UPDATE work_orders SET labor_cost = ROUND(labor_cost + ?, 2) WHERE wo_id = ?",
                (round(hrs * rate, 2), wo_id),
            )

        # Historical Part Issue Transactions + parts_cost on WOs
        part_issues = [
            (wo08, p_sen, wh_elec, 1, 690.0, f"WO-{year}-0008", _dt(-8, 10, 0)),
            (wo06, p_blt, wh_mech, 1, 940.0, f"WO-{year}-0006", _dt(-42, 11, 0)),
            (wo05, p_con, wh_elec, 1, 1620.0, f"WO-{year}-0005", _dt(-68, 15, 0)),
            (wo04, p_brg, wh_mech, 2, 285.0, f"WO-{year}-0004", _dt(-92, 9, 30)),
            (wo03, p_air, wh_chem, 1, 1850.0, f"WO-{year}-0003", _dt(-120, 9, 30)),
            (wo02, p_oil, wh_chem, 4, 2450.0, f"WO-{year}-0002", _dt(-148, 10, 0)),
        ]
        for wo_id, pid, wh_id, qty, cost, ref, ts in part_issues:
            conn.execute(
                """
                INSERT INTO inventory_transactions (
                    part_id, warehouse_id, wo_id, tx_type, qty, unit_cost_snapshot,
                    reference, performed_by, notes, created_at
                ) VALUES (?, ?, ?, 'Issue', ?, ?, ?, 'Suda M.', ?, ?)
                """,
                (pid, wh_id, wo_id, qty, cost, ref, f"Issued to {ref}", ts),
            )
            conn.execute(
                "UPDATE work_orders SET parts_cost = ROUND(parts_cost + ?, 2) WHERE wo_id = ?",
                (round(qty * cost, 2), wo_id),
            )

        # Work Permits (PTW / LOTO)
        conn.execute(
            """
            INSERT INTO work_permits (
                permit_number, wo_id, permit_type, hazards, precautions,
                approved_by, status, valid_from, valid_to, created_at
            ) VALUES (?, ?, 'LOTO', ?, ?, ?, 'Active', ?, ?, ?)
            """,
            (
                f"PTW-{year}-001", wo12,
                "High-pressure hydraulic stored energy (180 bar) & 380VAC main motor.",
                "Lock #L-204 applied to main disconnect; accumulator bled to 0 bar and verified.",
                "Somkiat W. (Maint. Supervisor)", _dt(0, 6, 0), _dt(0, 18, 0), _dt(0, 5, 50),
            ),
        )
        conn.execute(
            """
            INSERT INTO work_permits (
                permit_number, wo_id, permit_type, hazards, precautions,
                approved_by, status, valid_from, valid_to, created_at
            ) VALUES (?, ?, 'Electrical', ?, ?, ?, 'Pending', ?, ?, ?)
            """,
            (
                f"PTW-{year}-002", wo10,
                "Arc-flash hazard on live 1600A MDB busbars during IR thermography.",
                "Arc-flash suit Cat 2, insulated gloves, safety boundary cone 2m.",
                "", _dt(2, 8, 0), _dt(2, 16, 0), _dt(-1, 14, 0),
            ),
        )

        # Sample Integration Logs
        conn.execute(
            """
            INSERT INTO integration_logs (channel, event_type, status, payload, response_summary, created_at)
            VALUES ('LINE', 'wo.emergency', 'DryRun', ?, 'LINE token not configured yet (demo dry-run)', ?)
            """,
            (json.dumps({"wo_number": f"WO-{year}-0012", "asset": "INJ-001", "msg": "Alarm E-402 Clamping Pressure Drop"}), _dt(0, 5, 45)),
        )
        conn.execute(
            """
            INSERT INTO integration_logs (channel, event_type, status, payload, response_summary, created_at)
            VALUES ('IoT', 'mqtt.telemetry', 'Success', ?, 'Updated meter Vibration=2.4 mm/s on CNC-001-SPDL (within 4.5 mm/s)', ?)
            """,
            (json.dumps({"asset_code": "CNC-001-SPDL", "meter_type": "Vibration", "value": 2.4, "unit": "mm/s"}), _dt(0, 7, 30)),
        )
        return True
