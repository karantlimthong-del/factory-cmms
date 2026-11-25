# FactoryCore CMMS — Industrial Factory Maintenance Management System

โปรแกรม **CMMS (Computerized Maintenance Management System)** สำหรับโรงงานอุตสาหกรรม พัฒนาด้วย **Python FastAPI + SQLite + Modern Web UI** รองรับการทำงานแบบ Offline บนเครือข่ายภายในโรงงาน (LAN) และสลับภาษา **ไทย / อังกฤษ (TH/EN)** ได้ทันที

## ฟีเจอร์หลัก (Core Modules)

1. **แดชบอร์ด KPI ซ่อมบำรุง (KPI Dashboard)**
   - แสดงค่า **Asset Availability %**, **Active / Overdue Work Orders**, **PM Compliance %**, **MTTR**, **MTBF**, และ **ต้นทุนซ่อมบำรุงรวม (ค่าแรง + ค่าอะไหล่)**
   - กราฟ SVG แนวโน้มค่าใช้จ่ายซ่อมบำรุงและ Downtime ย้อนหลัง 6 เดือน + สถานะเครื่องจักรและสถิติ Failure Code
   - แผงแจ้งเตือน **แผน PM เกินกำหนด / ใกล้ถึงกำหนด** (กดออกใบงานได้ทันที) และ **อะไหล่ใกล้หมด / หมดสต็อก** (กดรับเข้าคลังได้ทันที)
2. **ใบงานแจ้งซ่อม (Work Orders — CM / PM / Emergency / Inspection)**
   - สร้างและติดตามสถานะใบงาน (`Open → In Progress → Waiting Parts → Completed → Closed`)
   - คำนวณค่าแรงช่าง (`Labor Hours × Labor Rate`) และเบิกใช้อะไหล่จากคลังพร้อมตัดสต็อกอัตโนมัติ (คืนสต็อกอัตโนมัติเมื่อยกเลิกรายการ)
   - รองรับ Checklist ตรวจเช็คหน้างาน, บันทึก Failure Code / Root Cause / Resolution, อัปเดตสถานะเครื่องจักรอัตโนมัติ, **พิมพ์ใบงาน (Print Job Card)** และส่งออก CSV
3. **ทะเบียนเครื่องจักรและอุปกรณ์ (Asset Registry)**
   - เก็บข้อมูลจำเพาะเครื่องจักร (Brand, Model, S/N, Install Date, Warranty, Location/Line, Criticality, Status, Runtime Hours)
   - อัปเดตชั่วโมงเดินเครื่อง (Meter Reading), ดูประวัติใบงานซ่อมและแผน PM ของแต่ละเครื่อง, และพิมพ์บัตรทะเบียนเครื่องจักร
4. **แผนบำรุงรักษาเชิงป้องกัน (PM Schedules)**
   - ตั้งรอบการตรวจเช็ค (`Daily`, `Weekly`, `Bi-Weekly`, `Monthly`, `Quarterly`, `Semi-Annual`, `Annual`, `Custom`) พร้อม Checklist
   - กดสร้างใบงาน PM รายแผน หรือสร้างใบงานทั้งหมดที่ถึงกำหนดใน 7 วันด้วยคลิกเดียว พร้อมเลื่อนรอบ `Next Due Date` อัตโนมัติ
5. **คลังอะไหล่และสต็อก (Spare Parts Inventory)**
   - ควบคุมยอดคงเหลือ, Min Stock (จุดสั่งซื้อขั้นต่ำ), ตำแหน่งจัดเก็บ (Bin/Rack), มูลค่าคลังอะไหล่
   - บันทึก **รับเข้า (IN) / เบิกออก (OUT) / ปรับยอดตรวจนับจริง (ADJUST)** พร้อมสมุดบัญชีประวัติรับ-จ่ายอะไหล่ (Stock Ledger)
6. **REST API มาตรฐาน (OpenAPI / Swagger)**
   - เปิดเอกสารและทดสอบ API ได้ที่ `http://127.0.0.1:8000/docs` สำหรับต่อยอดเชื่อมระบบ ERP, SCADA หรือเซ็นเซอร์ IoT

## วิธีเริ่มต้นใช้งาน (Quick Start)

### วิธีที่ 1: ดับเบิลคลิกไฟล์ `start.bat` (Windows)
คลิกที่ `start.bat` เพื่อเปิดเซิร์ฟเวอร์และหน้าเว็บอัตโนมัติที่ `http://127.0.0.1:8000`

### วิธีที่ 2: รันผ่าน Terminal (PowerShell)
```powershell
# เปิดใช้งานเซิร์ฟเวอร์
.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```
จากนั้นเปิดเบราว์เซอร์ไปที่:
- **หน้าโปรแกรม CMMS**: http://127.0.0.1:8000
- **เอกสาร REST API (Swagger UI)**: http://127.0.0.1:8000/docs

## การรันชุดทดสอบอัตโนมัติ (Automated Tests)
```powershell
.venv\Scripts\python.exe -m pytest -v
```

## โครงสร้างโปรเจกต์
```text
CMMS/
├── app/
│   ├── main.py               # FastAPI App + Static SPA + Lifespan Init
│   ├── database.py           # SQLite Schema & WAL Connection Manager
│   ├── seed.py               # ข้อมูลจำลองโรงงานอุตสาหกรรม (Seed Data)
│   ├── schemas.py            # Pydantic v2 Validation Models
│   ├── routers/              # REST API Endpoints (dashboard, assets, work_orders, pm_plans, spare_parts)
│   └── static/               # Modern Bilingual Web UI (HTML, CSS, Vanilla JS + Offline SVG Charts)
├── data/cmms.db              # ฐานข้อมูล SQLite (สร้างอัตโนมัติเมื่อรันครั้งแรก)
├── tests/test_api.py         # ชุดทดสอบ API และ Business Logic
├── start.bat                 # ตัวเปิดโปรแกรมแบบ 1-Click สำหรับ Windows
├── pyproject.toml
└── requirements.txt
```
