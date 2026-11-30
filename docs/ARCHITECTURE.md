# โครงสร้างสถาปัตยกรรมระบบ CMMS (7-Module Architecture Template)

เอกสารฉบับนี้เป็นแม่แบบสถาปัตยกรรมหลักของ **FactoryCore CMMS v2.0** แบ่งออกเป็น **7 โมดูลหลัก** โดยมี **Module 2 (Work Order Management)** เป็นศูนย์กลางเชื่อมโยงข้อมูลทุกส่วน

## System Data Flow

```text
[1. Asset & Location] ──(ผูกรหัสเครื่องจักร / ประวัติซ่อม / Asset Data)──► [2. Work Order Management]
                                                                         │          ▲
                   ┌──(แจ้งเตือนอะไหล่ / จอง / ตัดเบิก & คำนวณต้นทุน)─────────┤          │ (สร้างใบงาน PM อัตโนมัติ)
                   ▼                                                     ▼          │
      [4. Spare Parts & Inventory]                             [5. Workforce]  [3. PM & Scheduling]
                   │                                                     │          │
                   └──────────────────────┬──────────────────────────────┴──────────┘
                                          ▼ (ส่งรายงาน / วิเคราะห์ MTBF, MTTR, ต้นทุน)
                             [6. KPI, Analytics & Dashboard]
                                          ▲
      [7. Security, Admin & Integration (เชื่อมต่อ ERP, IoT, LINE Messaging, กำหนดสิทธิ์ RBAC)]
```

## 7 Core Modules Implemented

1. **Module 1: Asset & Location Management**
   - ISO 14224 Hierarchy (`locations`: Site → Area/Building → Production Line → `assets`: Machine → Sub-assembly → Component)
   - Criticality Matrix (`A`, `B`, `C`), QR Code Generation & Scan-to-Report, `asset_bom`, `asset_meters`, Manuals/Drawings
2. **Module 2: Work Order Management**
   - State Machine: `Requested → Approved → Assigned → In Progress → On Hold → Completed → Closed`
   - Separated simple `work_requests` (QR-friendly) and detailed `work_orders`, `wo_tasks`, `wo_labor_logs`
   - Separate Downtime (`downtime_start/end`) vs Wrench Time (`actual_start/end`), RCA Failure Coding (`problem_code → cause_code → action_code`), Fail → Auto CM Work Order
3. **Module 3: PM & Scheduling**
   - `pm_templates`, `pm_template_tasks` (`Checkbox`, `Number` with Min/Max, `Text`, `Photo`), `pm_schedules`
   - Triggers: Time-based (Fixed/Floating), Meter-based (Run Hours/Cycles), Condition-based (PdM Sensor Threshold)
   - PM Calendar & Technician Load Leveling
4. **Module 4: Spare Parts & Inventory**
   - `parts` (incl. Tool Crib `is_tool`), `warehouses`, `inventory_balances` (`qty_on_hand`, `qty_reserved`, `qty_available`), `inventory_transactions`
   - Reserve/Release, Issue/Return linked to WOs, Min Stock & Reorder Point Alerts
5. **Module 5: Workforce & Vendors**
   - `technicians` (Skill Matrix, Shift Schedule, Hourly Rate), `vendors` (SLA/AMC), `work_permits` (PTW / LOTO)
6. **Module 6: KPI, Analytics & Dashboard**
   - Exact formulas: `MTBF = (Total Operating Time - Breakdown Downtime) / Failures`, `MTTR = Total Maintenance Time / Repairs`, `Availability = MTBF / (MTBF + MTTR) × 100`, `PM Compliance %`
   - Real-time Andon TV Board & Native Excel (`.xlsx`) Export on every table
7. **Module 7: Security, Admin & Integration**
   - RBAC (`Admin`, `Supervisor`, `Technician`, `Storekeeper`, `Requester`), LINE Messaging API / OA, IIoT / MQTT / PLC Telemetry & PdM Triggering, ERP Webhook & Cost Center API
