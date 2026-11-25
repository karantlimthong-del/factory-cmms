"""Realistic industrial factory seed data for first-time initialization."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta

from app.database import db_session


def _iso_dt(days_offset: int = 0, hour: int = 9) -> str:
    d = date.today() + timedelta(days=days_offset)
    return datetime(d.year, d.month, d.day, hour, 0, 0).isoformat(timespec="seconds")


def _iso_date(days_offset: int = 0) -> str:
    return (date.today() + timedelta(days=days_offset)).isoformat()


def seed_if_empty() -> bool:
    """Populate realistic Thai/English industrial CMMS demo data if DB is empty."""
    with db_session() as conn:
        count = conn.execute("SELECT COUNT(*) FROM assets").fetchone()[0]
        if count > 0:
            return False

        now = _iso_dt(0, 8)
        year = date.today().year

        # 1. Industrial Assets
        assets_data = [
            (
                "CNC-001", "5-Axis CNC Machining Center #1", "เครื่องกัด CNC 5 แกน #1",
                "Machinery", "Line A - Zone 1", "Precision Machining",
                "DMG MORI", "DMU 50 3rd Gen", "DMG-2022-88412",
                "2022-03-15", "2027-03-15", "Critical", "Running",
                14820.5, 4850000.0,
                "Primary aluminum aerospace housing line. High-speed spindle 18,000 RPM.",
                _iso_dt(-360), now,
            ),
            (
                "CNC-002", "CNC Turning Lathe #2", "เครื่องกลึง CNC อัตโนมัติ #2",
                "Machinery", "Line A - Zone 2", "Precision Machining",
                "Mazak", "QUICK TURN 250MSY", "MZK-2021-44019",
                "2021-07-10", "2026-07-10", "High", "Under Maintenance",
                18450.0, 3200000.0,
                "Scheduled chuck hydraulic cylinder seal inspection in progress.",
                _iso_dt(-350), now,
            ),
            (
                "COMP-001", "Rotary Screw Air Compressor #1", "เครื่องปั๊มลมสกรูหลัก #1 (75 kW)",
                "Utility", "Utility Plant - Bay 1", "Plant Utilities",
                "Atlas Copco", "GA 75 VSD+", "ATC-2020-77105",
                "2020-01-20", "2025-01-20", "Critical", "Running",
                31240.0, 1450000.0,
                "Main plant compressed air supply (7.5 bar). Variable speed drive.",
                _iso_dt(-340), now,
            ),
            (
                "INJ-001", "Hydraulic Injection Molding 350T", "เครื่องฉีดพลาสติกไฮดรอลิก 350 ตัน",
                "Hydraulics", "Line B - Molding Hall", "Injection Molding",
                "Sumitomo Demag", "SE350EV-A", "SDM-2023-10294",
                "2023-05-01", "2028-05-01", "Critical", "Breakdown",
                11290.0, 5600000.0,
                "Proportional hydraulic valve pressure drop detected on clamping unit.",
                _iso_dt(-320), now,
            ),
            (
                "CHILL-001", "Industrial Water Chiller 120RT", "เครื่องทำน้ำเย็นอุตสาหกรรม 120 ตันความเย็น",
                "HVAC", "Utility Plant - Cooling Pad", "Plant Utilities",
                "Trane", "CGAM 120", "TRN-2021-55210",
                "2021-11-12", "2026-11-12", "High", "Warning",
                22100.0, 1980000.0,
                "Condenser approach temperature slightly elevated; chemical cleaning scheduled.",
                _iso_dt(-310), now,
            ),
            (
                "CONV-001", "Automated Packaging Conveyor Line 1", "สายพานลำเลียงบรรจุภัณฑ์อัตโนมัติ สาย 1",
                "Conveyor", "Line C - Packaging", "Packaging & Logistics",
                "Interroll", "MCP-24V-40M", "ITR-2022-66102",
                "2022-08-22", "2027-08-22", "Medium", "Running",
                13400.0, 920000.0,
                "40-meter roller conveyor with barcode scanner & diverter gates.",
                _iso_dt(-300), now,
            ),
            (
                "ROB-001", "6-Axis Welding Robot Cell #1", "แขนกลเชื่อมอัตโนมัติ 6 แกน #1",
                "Robotics", "Line A - Welding Cell", "Fabrication",
                "FANUC", "ARC Mate 100iD", "FNC-2023-99031",
                "2023-02-18", "2028-02-18", "High", "Running",
                9840.0, 2750000.0,
                "Automated MIG welding cell with safety light curtain and fume extractor.",
                _iso_dt(-290), now,
            ),
            (
                "SUB-001", "Main 1600kVA MDB Switchgear", "ตู้ควบคุมไฟฟ้าหลัก MDB 1600 kVA",
                "Electrical", "Substation Room A", "Electrical & Facilities",
                "Schneider Electric", "BlokSeT 1600A", "SCH-2019-33180",
                "2019-06-05", "2024-06-05", "Critical", "Running",
                45600.0, 2400000.0,
                "Annual thermographic IR inspection and ACB relay calibration required.",
                _iso_dt(-280), now,
            ),
            (
                "CRN-001", "Overhead Bridge Crane 10-Ton", "เครนเหนือศีรษะ 10 ตัน (โรงหล่อ/ประกอบ)",
                "Facility", "Main Assembly Bay", "Heavy Assembly",
                "Konecranes", "CXT 10T-18M", "KNC-2020-12844",
                "2020-09-30", "2025-09-30", "High", "Running",
                6720.0, 1650000.0,
                "Requires quarterly wire rope inspection and annual statutory load test (ปจ.1).",
                _iso_dt(-270), now,
            ),
            (
                "BOIL-001", "Steam Boiler 2-Ton/hr (Gas)", "หม้อไอน้ำแก๊สธรรมชาติ 2 ตัน/ชม.",
                "Utility", "Boiler House", "Plant Utilities",
                "Miura", "SQ-2000AS", "MUR-2021-81004",
                "2021-04-14", "2026-04-14", "Critical", "Running",
                19320.0, 2150000.0,
                "Daily water softener hardness check and safety valve blowdown test.",
                _iso_dt(-260), now,
            ),
        ]

        asset_ids: dict[str, int] = {}
        for row in assets_data:
            cur = conn.execute(
                """
                INSERT INTO assets (
                    asset_code, name, name_th, category, location, department,
                    manufacturer, model, serial_number, install_date, warranty_expiry,
                    criticality, status, runtime_hours, purchase_cost, notes,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                row,
            )
            asset_ids[row[0]] = cur.lastrowid

        # 2. Spare Parts Inventory
        parts_data = [
            (
                "SP-BRG-6205", "Deep Groove Ball Bearing 6205-2RS", "ลูกปืนตลับ 6205-2RS (SKF)",
                "Bearings", "Rack A-01-02", 24, 10, "pcs", 285.0,
                "SKF Thailand Co., Ltd.", "CNC-001, CNC-002, CONV-001",
                "High-speed sealed ball bearing for spindle auxiliary & conveyor shafts.",
            ),
            (
                "SP-FIL-AIR75", "Compressor Air Intake Filter Element", "ไส้กรองอากาศเครื่องปั๊มลม GA75",
                "Filters", "Rack B-02-01", 3, 5, "pcs", 1850.0,
                "Atlas Copco Industrial", "COMP-001",
                "Replace every 2,000 operating hours or when delta-P exceeds 50 mbar.",
            ),
            (
                "SP-OIL-HYD46", "Hydraulic Oil ISO VG 46 (20L Pail)", "น้ำมันไฮดรอลิก ISO VG 46 (ถัง 20 ลิตร)",
                "Lubricants", "Chem Store C-01", 12, 6, "pail", 2450.0,
                "Shell Industrial Lubricants", "INJ-001, CNC-002",
                "Anti-wear hydraulic fluid for high-pressure injection molding systems.",
            ),
            (
                "SP-VLV-PROP01", "Proportional Hydraulic Valve 4WRPEH", "วาล์วไฮดรอลิกสัดส่วน 4WRPEH",
                "Pneumatics & Hydraulics", "Rack D-01-04", 1, 2, "pcs", 18500.0,
                "Bosch Rexroth Thailand", "INJ-001",
                "Critical clamping pressure proportional control valve. Lead time 3 weeks.",
            ),
            (
                "SP-SEN-PROX12", "Inductive Proximity Sensor M12 NPN", "เซ็นเซอร์ตรวจจับโลหะ M12 NPN (Omron)",
                "Sensors & PLC", "Cabinet E-03-01", 16, 8, "pcs", 690.0,
                "Omron Electronics", "CONV-001, ROB-001, CNC-001",
                "24VDC, 4mm sensing distance, IP67 oil-resistant cable.",
            ),
            (
                "SP-BLT-HTD8M", "Timing Belt HTD 8M-1200-30", "สายพานไทม์มิ่ง HTD 8M-1200-30",
                "Belts & Chains", "Rack A-04-03", 2, 4, "pcs", 940.0,
                "Gates Industrial Thailand", "CONV-001, CNC-002",
                "Reinforced fiberglass tensile cord timing belt.",
            ),
            (
                "SP-SLK-HYD80", "Hydraulic Cylinder Seal Kit Ø80mm", "ชุดซีลกระบอกไฮดรอลิก Ø80 มม.",
                "Seals & Gaskets", "Rack D-02-02", 5, 3, "set", 2150.0,
                "NOK Seals Thailand", "CNC-002, INJ-001",
                "Viton high-temperature rod seal, piston seal, and wiper kit.",
            ),
            (
                "SP-ELC-CON65", "Magnetic Contactor 65A 220VAC", "แมกเนติกคอนแทคเตอร์ 65A 220VAC",
                "Electrical", "Cabinet E-01-02", 4, 4, "pcs", 1620.0,
                "Schneider Electric", "SUB-001, CHILL-001, COMP-001",
                "TeSys D 3-pole contactor with auxiliary NO/NC block.",
            ),
            (
                "SP-GRS-EP2", "Lithium Complex EP2 Grease Cartridge", "จาระบีลิเธียมคอมเพล็กซ์ EP2 (หลอด 400g)",
                "Lubricants", "Chem Store C-02", 28, 12, "tube", 185.0,
                "Mobil Industrial", "CRN-001, ROB-001, CONV-001",
                "Multi-purpose high-load bearing grease.",
            ),
            (
                "SP-FIL-OIL75", "Screw Compressor Oil Separator", "ไส้กรองแยกน้ำมันปั๊มลมสกรู",
                "Filters", "Rack B-02-03", 0, 2, "pcs", 4650.0,
                "Atlas Copco Industrial", "COMP-001",
                "Out of stock — urgent purchase requisition needed before next 4,000h PM.",
            ),
        ]

        part_ids: dict[str, int] = {}
        part_costs: dict[str, float] = {}
        for p in parts_data:
            cur = conn.execute(
                """
                INSERT INTO spare_parts (
                    part_number, name, name_th, category, warehouse_location,
                    quantity, min_stock, unit, unit_cost, supplier,
                    compatible_assets, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (*p, _iso_dt(-180), now),
            )
            part_ids[p[0]] = cur.lastrowid
            part_costs[p[0]] = p[8]
            if p[5] > 0:
                conn.execute(
                    """
                    INSERT INTO stock_transactions (
                        spare_part_id, tx_type, quantity_change, balance_after,
                        reference, notes, performed_by, created_at
                    ) VALUES (?, 'IN', ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        cur.lastrowid, p[5], p[5], "INIT-STOCK",
                        "Initial warehouse opening balance", "Storekeeper Somchai", _iso_dt(-150),
                    ),
                )

        # 3. Preventive Maintenance (PM) Plans
        pm_data = [
            (
                "PM-001", "CNC 5-Axis Monthly Spindle & Axis Calibration",
                "ตรวจเช็คสปินเดิลและระบบหล่อลื่นเครื่อง CNC รายเดือน",
                asset_ids["CNC-001"], "Monthly", 30,
                json.dumps([
                    "Check spindle drawbar clamping force & taper cleanliness",
                    "Inspect coolant concentration (6-8% Brix) and filter mesh",
                    "Verify X/Y/Z linear guideway oil lubrication flow",
                    "Clean electrical cabinet filter mats and check fan airflow",
                    "Inspect tool magazine gripper alignment",
                ]),
                "Somchai K. (Mechanical)", "High", 3.0,
                _iso_date(-27), _iso_date(3), 1,
                "Perform during Saturday shift changeover.",
            ),
            (
                "PM-002", "Air Compressor 2000h Filter & Oil Inspection",
                "เปลี่ยนไส้กรองอากาศและตรวจเช็คน้ำมันปั๊มลมสกรู",
                asset_ids["COMP-001"], "Quarterly", 90,
                json.dumps([
                    "Replace air intake filter element (SP-FIL-AIR75)",
                    "Check oil separator pressure differential (< 0.8 bar)",
                    "Drain moisture trap and inspect auto-drain valve",
                    "Check VSD inverter heatsink temperature and log amps",
                    "Inspect discharge hose and safety relief valve",
                ]),
                "Nattapong P. (Utility)", "Critical", 4.0,
                _iso_date(-94), _iso_date(-4), 1,
                "Overdue by 4 days — coordinate with Utility Lead for backup compressor switchover.",
            ),
            (
                "PM-003", "Industrial Chiller Condenser & Refrigerant PM",
                "ล้างคอนเดนเซอร์และตรวจเช็คแรงดันน้ำยา Chiller",
                asset_ids["CHILL-001"], "Quarterly", 90,
                json.dumps([
                    "Measure chilled water inlet/outlet delta-T (target 5°C)",
                    "Clean condenser coils and check fan motor vibration",
                    "Log suction & discharge refrigerant pressures",
                    "Inspect chilled water strainer and glycol level",
                    "Tighten contactor power terminals (L1/L2/L3)",
                ]),
                "Nattapong P. (Utility)", "High", 4.5,
                _iso_date(-88), _iso_date(2), 1,
                "Approach temp rising; prepare chemical coil cleaner.",
            ),
            (
                "PM-004", "Packaging Conveyor Weekly Belt & Sensor Check",
                "ตรวจเช็คสายพานและเซ็นเซอร์สายพานบรรจุภัณฑ์รายสัปดาห์",
                asset_ids["CONV-001"], "Weekly", 7,
                json.dumps([
                    "Inspect belt tracking, tension, and edge wear",
                    "Clean photoelectric & inductive proximity sensors",
                    "Check roller bearings for abnormal noise/heat",
                    "Test E-Stop pull-cord and light curtain interlocks",
                ]),
                "Wichai S. (Automation)", "Medium", 1.5,
                _iso_date(-6), _iso_date(1), 1,
                "Quick 90-minute inspection before Monday startup.",
            ),
            (
                "PM-005", "6-Axis Welding Robot Grease & Torch Maintenance",
                "อัดจาระบีแขนกลเชื่อมและตรวจเช็คหัวเชื่อม 6 แกน",
                asset_ids["ROB-001"], "Monthly", 30,
                json.dumps([
                    "Clean welding torch nozzle, tip, and wire feeder liner",
                    "Inspect J1-J6 cable dress pack for abrasion",
                    "Verify safety light curtain & interlock gate response",
                    "Backup robot controller TP programs to USB/Server",
                ]),
                "Wichai S. (Automation)", "High", 2.5,
                _iso_date(-20), _iso_date(10), 1,
                "Use FANUC specified grease for reducer ports every 6 months.",
            ),
            (
                "PM-006", "Main MDB Substation IR Thermography & ACB Test",
                "ถ่ายภาพความร้อนตู้ MDB และทดสอบเซอร์กิตเบรกเกอร์หลัก",
                asset_ids["SUB-001"], "Semi-Annual", 180,
                json.dumps([
                    "Perform infrared thermography scan on all busbars & lugs",
                    "Inspect power factor capacitor bank current balance",
                    "Verify earth ground resistance (< 2 Ohm)",
                    "Test ACB trip coil and emergency generator transfer",
                ]),
                "Prasert T. (Electrical)", "Critical", 5.0,
                _iso_date(-182), _iso_date(-2), 1,
                "Requires LOTO permit and plant shutdown window.",
            ),
            (
                "PM-007", "Overhead Bridge Crane 10T Safety & Wire Rope PM",
                "ตรวจเช็คสลิง เบรก และลิมิตสวิตช์เครนเหนือศีรษะ 10 ตัน",
                asset_ids["CRN-001"], "Monthly", 30,
                json.dumps([
                    "Inspect wire rope for broken strands, kinks, and lubrication",
                    "Test hoist upper/lower limit switches and overload cutoff",
                    "Inspect brake pad wear gap and trolley wheel alignment",
                    "Check pendant controller buttons and warning horn",
                ]),
                "Somchai K. (Mechanical)", "High", 2.0,
                _iso_date(-15), _iso_date(15), 1,
                "Record findings in statutory crane logbook (ปจ.1).",
            ),
        ]

        pm_ids: dict[str, int] = {}
        for pm in pm_data:
            cur = conn.execute(
                """
                INSERT INTO pm_plans (
                    pm_code, title, title_th, asset_id, frequency, interval_days,
                    checklist, assigned_to, priority, estimated_hours,
                    last_completed_date, next_due_date, is_active, notes,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (*pm, _iso_dt(-180), now),
            )
            pm_ids[pm[0]] = cur.lastrowid

        # 4. Work Orders (Active + Historical across last 5 months for realistic KPIs & charts)
        wo_rows = [
            # Active Breakdown WO (Emergency)
            (
                f"WO-{year}-0012", "Hydraulic clamping pressure drop on Injection Machine 350T",
                "Machine stopped mid-cycle with Alarm E-402 (Clamping Pressure Below Target). Proportional valve response erratic.",
                asset_ids["INJ-001"], None, "Emergency", "Critical", "In Progress",
                "Line B Supervisor", "Somchai K. (Mechanical)", _iso_date(0),
                _iso_dt(0, 6), "", 4.5, 3.5, 450.0, 1575.0, 0.0,
                "Hydraulic", "Suspected proportional valve spool sticking due to oil contamination",
                "Replacing 4WRPEH proportional valve and flushing hydraulic line.",
                json.dumps([
                    {"task": "Lockout/Tagout (LOTO) & depressurize hydraulic accumulator", "done": True},
                    {"task": "Remove & inspect proportional valve 4WRPEH", "done": True},
                    {"task": "Install replacement valve and top up ISO VG 46 oil", "done": False},
                    {"task": "Run 20-cycle clamping pressure test", "done": False},
                ]),
                _iso_dt(0, 5), now,
            ),
            # Active In Progress WO (Corrective)
            (
                f"WO-{year}-0011", "CNC Turning Lathe #2 chuck hydraulic seal leak",
                "Noticeable hydraulic oil seepage near rotary cylinder union during high-RPM operation.",
                asset_ids["CNC-002"], None, "Corrective", "High", "Waiting Parts",
                "Machining Lead", "Somchai K. (Mechanical)", _iso_date(1),
                _iso_dt(-1, 10), "", 6.0, 4.0, 400.0, 1600.0, 0.0,
                "Hydraulic", "Worn Viton rod seal after 18,000+ operating hours",
                "Disassembled chuck cylinder; waiting QA check on replacement seal kit.",
                json.dumps([
                    {"task": "Drain hydraulic circuit & dismantle rotary union", "done": True},
                    {"task": "Clean cylinder bore and inspect for scoring", "done": True},
                    {"task": "Install Ø80mm Viton seal kit", "done": False},
                    {"task": "Pressure test at 40 bar for 30 minutes", "done": False},
                ]),
                _iso_dt(-1, 9), now,
            ),
            # Active Open WO (Inspection / Warning)
            (
                f"WO-{year}-0010", "Chiller #1 high condenser approach temperature investigation",
                "SCADA alert: condenser approach temp reached 6.8°C (normal < 4.0°C). Schedule coil cleaning and fan check.",
                asset_ids["CHILL-001"], None, "Inspection", "High", "Open",
                "Utility Operator", "Nattapong P. (Utility)", _iso_date(2),
                "", "", 0.0, 0.0, 350.0, 0.0, 0.0,
                "", "", "",
                json.dumps([
                    {"task": "Check condenser coil fouling & ambient intake airflow", "done": False},
                    {"task": "Verify condenser fan motor amp draw", "done": False},
                    {"task": "Chemical clean condenser fins", "done": False},
                ]),
                _iso_dt(-2, 14), now,
            ),
            # Active Open PM WO
            (
                f"WO-{year}-0009", "Overdue PM: Air Compressor 2000h Filter & Oil Inspection",
                "Scheduled quarterly PM for Atlas Copco GA 75 VSD+.",
                asset_ids["COMP-001"], pm_ids["PM-002"], "Preventive", "High", "Open",
                "PM Scheduler", "Nattapong P. (Utility)", _iso_date(-1),
                "", "", 0.0, 0.0, 350.0, 0.0, 0.0,
                "", "", "",
                json.dumps([
                    {"task": "Replace air intake filter element", "done": False},
                    {"task": "Check oil separator delta-P", "done": False},
                    {"task": "Inspect auto-drain & safety valve", "done": False},
                ]),
                _iso_dt(-5, 8), now,
            ),
            # Completed WOs over last 5 months (for rich MTBF/MTTR/Cost/Downtime trends!)
            (
                f"WO-{year}-0008", "Conveyor Line 1 diverter sensor intermittent fault",
                "Packaging diverter gate missed 3 cartons/hour due to loose inductive sensor.",
                asset_ids["CONV-001"], None, "Corrective", "Medium", "Completed",
                "Line C Leader", "Wichai S. (Automation)", _iso_date(-7),
                _iso_dt(-8, 9), _iso_dt(-8, 12), 2.5, 2.0, 380.0, 760.0, 0.0,
                "PLC/Control", "Damaged sensor cable insulation from vibration",
                "Replaced M12 inductive proximity sensor and secured conduit bracket.",
                "[]", _iso_dt(-8, 8), _iso_dt(-8, 12),
            ),
            (
                f"WO-{year}-0007", "Monthly PM: CNC 5-Axis Spindle & Axis Calibration",
                "Completed monthly preventive maintenance checklist on DMG MORI DMU 50.",
                asset_ids["CNC-001"], pm_ids["PM-001"], "Preventive", "High", "Closed",
                "PM Scheduler", "Somchai K. (Mechanical)", _iso_date(-25),
                _iso_dt(-27, 8), _iso_dt(-27, 11), 2.0, 3.0, 400.0, 1200.0, 0.0,
                "", "", "All axis lubrication flows normal. Coolant topped up to 7.2% Brix.",
                "[]", _iso_dt(-28, 8), _iso_dt(-27, 12),
            ),
            (
                f"WO-{year}-0006", "Conveyor Line 1 drive belt worn & slipping",
                "Audible belt squeal at drive pulley under heavy carton load.",
                asset_ids["CONV-001"], None, "Corrective", "High", "Closed",
                "Line C Leader", "Somchai K. (Mechanical)", _iso_date(-38),
                _iso_dt(-40, 10), _iso_dt(-40, 14), 3.5, 3.5, 380.0, 1330.0, 0.0,
                "Wear & Tear", "Timing belt tooth fatigue after 12,000 hrs",
                "Installed new HTD 8M-1200-30 timing belt and realigned motor pulley.",
                "[]", _iso_dt(-40, 9), _iso_dt(-40, 14),
            ),
            (
                f"WO-{year}-0005", "Chiller #1 compressor starter contactor chatter",
                "Chiller tripped on overload relay during afternoon peak load.",
                asset_ids["CHILL-001"], None, "Emergency", "Critical", "Closed",
                "Utility Operator", "Prasert T. (Electrical)", _iso_date(-62),
                _iso_dt(-64, 13), _iso_dt(-64, 17), 4.0, 3.5, 420.0, 1470.0, 0.0,
                "Electrical", "Pitted silver contacts on 65A magnetic contactor",
                "Replaced 65A contactor, torqued power lugs, verified balanced phase amps.",
                "[]", _iso_dt(-64, 13), _iso_dt(-64, 17),
            ),
            (
                f"WO-{year}-0004", "CNC Machining Center #1 spindle cooling fan bearing noise",
                "High-pitched vibration detected during morning TPM walkaround.",
                asset_ids["CNC-001"], None, "Corrective", "Medium", "Closed",
                "CNC Operator", "Somchai K. (Mechanical)", _iso_date(-82),
                _iso_dt(-85, 8), _iso_dt(-85, 11), 2.5, 2.5, 400.0, 1000.0, 0.0,
                "Mechanical", "Bearing grease dry-out on cooling blower shaft",
                "Replaced pair of 6205-2RS bearings and balanced fan impeller.",
                "[]", _iso_dt(-85, 7), _iso_dt(-85, 11),
            ),
            (
                f"WO-{year}-0003", "Monthly PM: Welding Robot Cell #1 Inspection",
                "Scheduled PM for FANUC ARC Mate 100iD.",
                asset_ids["ROB-001"], pm_ids["PM-005"], "Preventive", "High", "Closed",
                "PM Scheduler", "Wichai S. (Automation)", _iso_date(-95),
                _iso_dt(-96, 9), _iso_dt(-96, 12), 1.5, 2.5, 380.0, 950.0, 0.0,
                "", "", "Replaced contact tip, greased linear track, backed up controller.",
                "[]", _iso_dt(-98, 8), _iso_dt(-96, 12),
            ),
            (
                f"WO-{year}-0002", "Boiler water feed pump seal & bearing preventive overhaul",
                "Routine preventive replacement before annual boiler inspection.",
                asset_ids["BOIL-001"], None, "Preventive", "High", "Closed",
                "Utility Lead", "Nattapong P. (Utility)", _iso_date(-118),
                _iso_dt(-120, 8), _iso_dt(-120, 14), 5.0, 5.5, 400.0, 2200.0, 0.0,
                "Wear & Tear", "Planned overhaul at 18,000 operating hours",
                "Replaced pump bearings and flushed feedwater strainer.",
                "[]", _iso_dt(-122, 8), _iso_dt(-120, 14),
            ),
            (
                f"WO-{year}-0001", "Injection Molding 350T hydraulic oil replacement & filter flush",
                "Oil analysis showed elevated viscosity & moisture content.",
                asset_ids["INJ-001"], None, "Corrective", "High", "Closed",
                "Maintenance Engineer", "Somchai K. (Mechanical)", _iso_date(-145),
                _iso_dt(-148, 8), _iso_dt(-148, 13), 4.5, 4.0, 400.0, 1600.0, 0.0,
                "Lubrication", "Water cooling heat exchanger minor weeping",
                "Flushed hydraulic tank, replaced 4 pails ISO VG 46 oil, pressure tested cooler.",
                "[]", _iso_dt(-149, 8), _iso_dt(-148, 13),
            ),
        ]

        wo_ids: dict[str, int] = {}
        for wo in wo_rows:
            cur = conn.execute(
                """
                INSERT INTO work_orders (
                    wo_number, title, description, asset_id, pm_plan_id,
                    wo_type, priority, status, requester, assigned_to,
                    due_date, started_at, completed_at, downtime_hours,
                    labor_hours, labor_rate, labor_cost, parts_cost,
                    failure_code, root_cause, resolution, checklist,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                wo,
            )
            wo_ids[wo[0]] = cur.lastrowid

        # 5. Historical Spare Parts Usage linked to WOs (updates parts_cost on those WOs)
        wo_parts_seed = [
            (f"WO-{year}-0008", "SP-SEN-PROX12", 1, _iso_dt(-8, 11)),
            (f"WO-{year}-0006", "SP-BLT-HTD8M", 1, _iso_dt(-40, 12)),
            (f"WO-{year}-0005", "SP-ELC-CON65", 1, _iso_dt(-64, 15)),
            (f"WO-{year}-0004", "SP-BRG-6205", 2, _iso_dt(-85, 10)),
            (f"WO-{year}-0003", "SP-GRS-EP2", 2, _iso_dt(-96, 11)),
            (f"WO-{year}-0002", "SP-BRG-6205", 2, _iso_dt(-120, 12)),
            (f"WO-{year}-0001", "SP-OIL-HYD46", 4, _iso_dt(-148, 11)),
        ]

        for wo_num, part_num, qty, used_at in wo_parts_seed:
            wo_id = wo_ids[wo_num]
            part_id = part_ids[part_num]
            unit_cost = part_costs[part_num]
            total_cost = round(qty * unit_cost, 2)

            conn.execute(
                """
                INSERT INTO work_order_parts (
                    work_order_id, spare_part_id, quantity, unit_cost, total_cost, used_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (wo_id, part_id, qty, unit_cost, total_cost, used_at),
            )
            conn.execute(
                "UPDATE work_orders SET parts_cost = parts_cost + ? WHERE id = ?",
                (total_cost, wo_id),
            )
            bal = conn.execute(
                "SELECT quantity FROM spare_parts WHERE id = ?", (part_id,)
            ).fetchone()[0]
            conn.execute(
                """
                INSERT INTO stock_transactions (
                    spare_part_id, tx_type, quantity_change, balance_after,
                    reference, notes, performed_by, created_at
                ) VALUES (?, 'OUT', ?, ?, ?, ?, ?, ?)
                """,
                (
                    part_id, -qty, bal, wo_num,
                    f"Issued to work order {wo_num}", "Maintenance Technician", used_at,
                ),
            )

        return True
