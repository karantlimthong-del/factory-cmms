# FactoryCore CMMS v2.0 — 7-Module Industrial Architecture (Production Ready)

[![Live on Railway](https://img.shields.io/badge/Live_App-Railway_Cloud-0B0D0E?style=for-the-badge&logo=railway)](https://factory-cmms-production.up.railway.app)
[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/karantlimthong-del/factory-cmms)

ซอฟต์แวร์ **CMMS (Computerized Maintenance Management System)** สำหรับโรงงานอุตสาหกรรม พัฒนาตามโครงสร้างมาตรฐาน **7 โมดูล (7-Module Architecture)** ด้วย **Python FastAPI + SQLite (ISO 14224) + Bilingual Web UI (TH/EN)** — พร้อมสำหรับใช้งานจริง (ไม่มีข้อมูลจำลองปะปน)

ดูรายละเอียดสถาปัตยกรรมเต็มได้ที่ [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

---

## ลิงก์ระบบออนไลน์ (Railway Cloud Production)

- **หน้าโปรแกรมหลัก (Login Page)**: https://factory-cmms-production.up.railway.app
- **จอ Andon TV Board (เรียลไทม์ 15 วิ)**: https://factory-cmms-production.up.railway.app/?view=andon
- **สแกน QR แจ้งซ่อมหน้าเครื่อง (ไม่ต้องล็อกอิน)**: `https://factory-cmms-production.up.railway.app/?qr=<ASSET_CODE>`
- **เอกสาร REST API (Swagger UI)**: https://factory-cmms-production.up.railway.app/docs

---

## ขั้นตอนเริ่มต้นใช้งานจริงครั้งแรก (First-Time Production Setup)

1. **เข้าสู่ระบบด้วยบัญชีผู้ดูแลระบบเริ่มต้น**
   - ค่าเริ่มต้นครั้งแรก: `CMMS_ADMIN_USERNAME` (ค่าเริ่มต้น `admin`) / `CMMS_ADMIN_PASSWORD`
   - **สำคัญ**: หลังเข้าสู่ระบบครั้งแรก ให้คลิกที่ชื่อผู้ใช้มุมขวาบน → **เปลี่ยนรหัสผ่าน (Change Password)** ทันที
2. **ตั้งค่าข้อมูลหลักของโรงงานตามลำดับ**
   - **M1 (Locations & Assets)**: เพิ่มโครงสร้างสถานที่ (`Site → Area → Production Line` พร้อมรหัส Cost Center) → เพิ่มทะเบียนเครื่องจักร และพิมพ์ป้าย **QR Code** ติดหน้าเครื่อง
   - **M4 (Warehouses & Parts)**: เพิ่มคลังจัดเก็บ/ชั้นวาง (`Warehouses & Bins`) → เพิ่มรายการอะไหล่และเครื่องมือพิเศษ (`Tool Crib`)
   - **M5 (Workforce & Vendors)**: เพิ่มรายชื่อช่างซ่อมพร้อมทักษะ/อัตราค่าแรง และรายชื่อผู้รับเหมา
   - **M7 (RBAC Users & Integrations)**: สร้างบัญชีผู้ใช้แยกตามบทบาท (`Supervisor`, `Technician`, `Storekeeper`, `Requester`) และตั้งค่า LINE Messaging API / MQTT / ERP Webhook
   - **M3 & M2 (PM & Work Orders)**: สร้างแม่แบบ PM Checklist, ผูกตารางเวลา PM/PdM และเริ่มรับแจ้งซ่อมจริง

---

## 7 โมดูลหลักของระบบ

| โมดูล | ชื่อโมดูล | ความสามารถหลัก |
|---|---|---|
| **Module 1** | Asset & Location Management | โครงสร้าง ISO 14224 (`Site → Area → Line → Machine → Sub-assembly → Component`), Criticality `A/B/C`, สร้าง/พิมพ์ **QR Code SVG**, Asset BOM, Multi-Meters, Manuals, **รับข้อมูลจริงจาก WideIOT Gateway รายเครื่อง** |
| **Module 2** | Work Order Management (Hub) | State Machine 7 สถานะ (`Requested → Approved → Assigned → In Progress → On Hold → Completed → Closed`), แยกฟอร์ม **Work Request (QR Scan)** จาก **Work Order**, แยก Downtime / Wrench Time, รหัส RCA (`Problem → Cause → Action`), Labor Logs (Rate Snapshot), **Fail → Auto CM**, ล็อกต้นทุนเมื่อปิดงาน |
| **Module 3** | PM & Scheduling | แม่แบบ Checklist (`Checkbox`, `Number` มี Min/Max, `Text`, `Photo`), Trigger 3 รูปแบบ (**Time Fixed/Floating**, **Meter**, **Condition/PdM**), ปฏิทิน PM & Load Leveling |
| **Module 4** | Spare Parts & Inventory | หลายคลังจัดเก็บ (`warehouses` + `inventory_balances`), ยอด `On Hand / Reserved / Available`, จอง-ตัดเบิก-คืนผูก WO, **Tool Crib** ยืม-คืนเครื่องมือพิเศษ, แจ้งเตือน Reorder Point |
| **Module 5** | Workforce & Vendors | **Skill Matrix**, ตารางกะและอัตราค่าแรงช่าง, ทะเบียนผู้รับเหมา (**Vendor SLA / AMC**), ใบอนุญาตทำงานปลอดภัย (**PTW / LOTO**) |
| **Module 6** | KPI, Analytics & Dashboard | สูตรมาตรฐาน **MTBF**, **MTTR**, **Availability**, **PM Compliance**, ต้นทุนแยก **Cost Center**, จอ **Andon TV Board** เรียลไทม์, ส่งออก **Excel (`.xlsx`)** ทุกตาราง |
| **Module 7** | Security, Admin & Integration | **หน้า Login + เปลี่ยนรหัสผ่าน + RBAC 5 สิทธิ์**, **LINE Messaging API**, **WideIOT Gateway (HTTP Webhook + Built-in MQTT Subscriber)**, **ERP Webhook & Cost Summary** |

---

## การเชื่อมต่อรับข้อมูลจริงจาก WideIOT Gateway (WG583 / WG585 / WG783 / WG793)

1. **ผูกเครื่องจักรกับอุปกรณ์ WideIOT**: เข้าเมนู **M1: เครื่องจักร → + เพิ่มเครื่องจักร (หรือแก้ไขเครื่องจักร)** → ติ๊กเปิด **📡 รับข้อมูลจริงจาก WideIOT Gateway** แล้วกรอก `Gateway ID / SN` (และ `PLC / Device ID` กรณี 1 Gateway พ่วงหลาย PLC) พร้อมตั้งค่า Tag Mapping ของค่ามิเตอร์/สัญญาณ Alarm
2. **ส่งข้อมูลเข้า CMMS ได้ 2 ช่องทาง**:
   - **HTTP/HTTPS POST Webhook (แนะนำสำหรับ Cloud)**: ตั้งค่า HTTP Push บนอุปกรณ์ WideIOT ชี้มาที่ `POST https://factory-cmms-production.up.railway.app/api/integrations/wideiot/webhook` (รองรับ Header `X-Gateway-Token` หรือ `?token=...` หากตั้งรหัสความปลอดภัยไว้ใน M7)
   - **Built-in MQTT Subscriber**: ตั้งค่า Broker Host / Port / Username / Password / Topic (เช่น `wideiot/#`) ในเมนู **M7: ระบบ & เชื่อมต่อ → WideIOT / MQTT Gateway** ระบบจะ Subscribe รับข้อมูล W-JSON อัปเดตมิเตอร์และสร้างใบงาน PM/PdM อัตโนมัติทันที

---

## วิธีรันใช้งานบนเครื่อง (Local Run & Tests)

```powershell
# รันเซิร์ฟเวอร์ในเครื่อง (หรือดับเบิลคลิก start.bat)
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# รันชุดทดสอบอัตโนมัติ
.venv\Scripts\python.exe -m pytest -v

# รันตัวเชื่อม MQTT Broker (กรณีเชื่อม PLC / IIoT ในโรงงาน)
.venv\Scripts\python.exe scripts/mqtt_bridge.py
```
