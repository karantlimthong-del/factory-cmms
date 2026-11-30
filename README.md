# FactoryCore CMMS v2.0 — 7-Module Industrial Architecture

[![Live on Railway](https://img.shields.io/badge/Live_Demo-Railway_Cloud-0B0D0E?style=for-the-badge&logo=railway)](https://factory-cmms-production.up.railway.app)
[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/karantlimthong-del/factory-cmms)

ซอฟต์แวร์ **CMMS (Computerized Maintenance Management System)** ระดับโรงงานอุตสาหกรรม พัฒนาตามโครงสร้างมาตรฐาน **7 โมดูล (7-Module Architecture)** ด้วย **Python FastAPI + SQLite (ISO 14224) + Bilingual Web UI (TH/EN)**

ดูรายละเอียดสถาปัตยกรรมเต็มได้ที่ [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

---

## ทดลองใช้งานออนไลน์ (Live Cloud Demo — Railway)

เปิดใช้งานได้ทันทีทั้งบนคอมพิวเตอร์ แท็บเล็ต และมือถือ (รองรับฐานข้อมูลถาวรผ่าน Railway Persistent Volume `/app/data`):

- **หน้าโปรแกรมหลัก (Login Page)**: https://factory-cmms-production.up.railway.app
- **จอ Andon TV Board (เรียลไทม์ 15 วิ)**: https://factory-cmms-production.up.railway.app/?view=andon
- **สแกน QR แจ้งซ่อมหน้าเครื่อง (ไม่ต้องล็อกอิน)**: https://factory-cmms-production.up.railway.app/?qr=CNC-001
- **เอกสาร REST API (Swagger UI)**: https://factory-cmms-production.up.railway.app/docs

### บัญชีทดสอบ RBAC *(รหัสผ่านทุกบัญชี: `cmms1234`)*

| Username | บทบาท (Role) | ขอบเขตสิทธิ์หลัก |
|---|---|---|
| `admin` | **Admin** | จัดการครบทุกโมดูล, ผู้ใช้ RBAC, LINE Messaging, IIoT/MQTT, ERP Webhook |
| `supervisor` | **Supervisor** | อนุมัติ Work Request → ออก WO, จ่ายงาน, อนุมัติ PTW/LOTO, ปิดงาน (ล็อกต้นทุน) |
| `tech1` | **Technician** | รับใบงาน, บันทึก Checklist / Wrench Time Labor Logs, เบิกอะไหล่ |
| `store1` | **Storekeeper** | รับเข้า/ปรับสต็อกอะไหล่หลายคลัง, จอง-คืนอะไหล่, Tool Crib |
| `operator1` | **Requester** | แจ้งซ่อมหน้างาน (Work Request) และติดตามสถานะเครื่องจักร |

---

## 7 โมดูลหลักที่พัฒนาครบถ้วน

| โมดูล | ชื่อโมดูล | ความสามารถหลัก |
|---|---|---|
| **Module 1** | Asset & Location Management | โครงสร้าง ISO 14224 (`Site → Area → Line → Machine → Sub-assembly → Component`), Criticality `A/B/C`, สร้าง/พิมพ์ **QR Code SVG**, Asset BOM, Multi-Meters, Manuals |
| **Module 2** | Work Order Management (Hub) | State Machine 7 สถานะ (`Requested → Approved → Assigned → In Progress → On Hold → Completed → Closed`), แยกฟอร์ม **Work Request (QR Scan)** จาก **Work Order**, แยก Downtime / Wrench Time, รหัส RCA (`Problem → Cause → Action`), Labor Logs (Rate Snapshot), **Fail → Auto CM**, ล็อกต้นทุนเมื่อปิดงาน |
| **Module 3** | PM & Scheduling | แม่แบบ Checklist (`Checkbox`, `Number` มี Min/Max, `Text`, `Photo`), Trigger 3 รูปแบบ (**Time Fixed/Floating**, **Meter**, **Condition/PdM**), ปฏิทิน PM & Load Leveling |
| **Module 4** | Spare Parts & Inventory | หลายคลังจัดเก็บ (`warehouses` + `inventory_balances`), ยอด `On Hand / Reserved / Available`, จอง-ตัดเบิก-คืนผูก WO, **Tool Crib** ยืม-คืนเครื่องมือพิเศษ, แจ้งเตือน Reorder Point |
| **Module 5** | Workforce & Vendors | **Skill Matrix**, ตารางกะและอัตราค่าแรงช่าง, ทะเบียนผู้รับเหมา (**Vendor SLA / AMC**), ใบอนุญาตทำงานปลอดภัย (**PTW / LOTO**) |
| **Module 6** | KPI, Analytics & Dashboard | สูตรมาตรฐาน **MTBF**, **MTTR**, **Availability**, **PM Compliance**, ต้นทุนแยก **Cost Center**, จอ **Andon TV Board** เรียลไทม์, ส่งออก **Excel (`.xlsx`)** ทุกตาราง |
| **Module 7** | Security, Admin & Integration | **หน้า Login + RBAC 5 สิทธิ์**, **LINE Messaging API**, **IIoT / MQTT / PLC Telemetry & Simulator**, **ERP Webhook & Cost Summary** |

---

## วิธีรันใช้งานบนเครื่อง (Local Quick Start)

### 1. รันเซิร์ฟเวอร์ (Windows)
ดับเบิลคลิก `start.bat` หรือรันผ่าน PowerShell:
```powershell
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
- **หน้าโปรแกรม CMMS**: http://127.0.0.1:8000
- **จอ Andon TV Board**: http://127.0.0.1:8000/?view=andon
- **สแกน QR แจ้งซ่อมหน้าเครื่อง**: http://127.0.0.1:8000/?qr=CNC-001
- **เอกสาร REST API (Swagger)**: http://127.0.0.1:8000/docs

### 2. การ Deploy ขึ้น Cloud (Docker / Railway / Render / Codespaces)
- **Railway**: ใช้ `Dockerfile` + `railway.toml` และตั้งค่า Volume ที่ `/app/data` พร้อมตัวแปร `CMMS_DB_PATH=/app/data/cmms.db`
- **Render**: กดปุ่ม **Deploy to Render** ด้านบน (ใช้ `render.yaml`)
- **GitHub Codespaces**: กด `Code → Codespaces → Create codespace on main` (ใช้ `.devcontainer/devcontainer.json`)

### 3. เชื่อมต่อ MQTT Broker จริง (Optional IIoT Bridge)
```powershell
.venv\Scripts\python.exe scripts/mqtt_bridge.py
```

### 4. รันชุดทดสอบอัตโนมัติ (Automated Tests)
```powershell
.venv\Scripts\python.exe -m pytest -v
```
