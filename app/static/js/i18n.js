/* Bilingual TH / EN dictionary for 7-Module Enterprise CMMS v2 */

const I18N = {
  th: {
    "brand.sub": "สถาปัตยกรรม CMMS 7 โมดูล",
    "nav.grpOps": "ศูนย์ควบคุมและวิเคราะห์",
    "nav.grpCore": "งานซ่อมบำรุงและทรัพย์สิน",
    "nav.grpRes": "ทรัพยากรและความปลอดภัย",
    "nav.grpAdmin": "ระบบและเชื่อมต่อภายนอก",
    "nav.dashboard": "แดชบอร์ด KPI",
    "nav.andon": "จอ Andon โรงงาน",
    "nav.workOrders": "ใบสั่งงาน & แจ้งซ่อม",
    "nav.assets": "เครื่องจักร & โครงสร้าง",
    "nav.pmPlans": "แผน PM / PdM",
    "nav.spareParts": "คลังอะไหล่ & เครื่องมือ",
    "nav.workforce": "ช่าง ผู้รับเหมา & PTW",
    "nav.admin": "RBAC, LINE, IoT & ERP",
    "nav.apiDocs": "เอกสาร REST API (Swagger)",

    "page.dashboard.title": "M6: แดชบอร์ด KPI และผลวิเคราะห์",
    "page.dashboard.sub": "สูตรคำนวณมาตรฐาน MTBF, MTTR, Availability, PM Compliance, ต้นทุนแยก Cost Center และ Export Excel",
    "page.andon.title": "M6: จอ Andon TV Board แบบเรียลไทม์",
    "page.andon.sub": "มอนิเตอร์สถานะเครื่องจักรแยกตามสายการผลิต อัปเดตอัตโนมัติทุก 15 วินาที",
    "page.workOrders.title": "M2: ระบบใบสั่งงานและรับแจ้งซ่อม (Work Orders & Requests)",
    "page.workOrders.sub": "State Machine 7 ขั้นตอน · แยก Downtime / Wrench Time · รหัส RCA · Fail → Auto CM",
    "page.assets.title": "M1: ทะเบียนเครื่องจักรและสถานที่ (ISO 14224)",
    "page.assets.sub": "โครงสร้าง Site → Area → Line → Machine → Sub-assembly · Criticality A/B/C · QR Code · BOM · Meters",
    "page.pmPlans.title": "M3: แผนซ่อมบำรุงเชิงป้องกัน (PM & PdM Scheduling)",
    "page.pmPlans.sub": "กระตุ้นอัตโนมัติแบบ Time / Meter / Condition (PdM) · Checklist Template · ปฏิทิน & เกลี่ยภาระงานช่าง",
    "page.spareParts.title": "M4: คลังอะไหล่และเครื่องมือพิเศษ (Inventory & Tool Crib)",
    "page.spareParts.sub": "ควบคุมยอด On Hand / Reserved / Available · หลายคลังจัดเก็บ · จอง-ตัดเบิก-คืนผูกใบงาน",
    "page.workforce.title": "M5: ช่างซ่อม ผู้รับเหมา และใบอนุญาตทำงาน (PTW / LOTO)",
    "page.workforce.sub": "Skill Matrix · ตารางกะและอัตราค่าแรง · สัญญา Vendor SLA/AMC · ใบอนุญาตความปลอดภัย LOTO",
    "page.admin.title": "M7: ความปลอดภัย RBAC และการเชื่อมต่อภายนอก",
    "page.admin.sub": "จัดการสิทธิ์ผู้ใช้ 5 ระดับ · LINE Messaging API · IIoT / MQTT / PLC Simulator · ERP Webhook",

    "action.quickReq": "แจ้งซ่อมด่วน (WR)",
    "action.newWO": "สร้างใบสั่งงาน (WO)",
    "action.newAsset": "เพิ่มเครื่องจักร",
    "action.newLocation": "เพิ่มสถานที่/สายผลิต",
    "action.newPMTpl": "สร้างแม่แบบ PM",
    "action.newPMSched": "ตั้งแผน PM/PdM",
    "action.runTriggers": "รัน Auto-Trigger PM/PdM",
    "action.newPart": "เพิ่มอะไหล่ / เครื่องมือ",
    "action.newWarehouse": "เพิ่มคลังจัดเก็บ",
    "action.newTech": "เพิ่มช่างซ่อม",
    "action.newVendor": "เพิ่มผู้รับเหมา",
    "action.newPermit": "ขอใบอนุญาต PTW/LOTO",
    "action.newUser": "เพิ่มผู้ใช้งาน",
    "action.exportExcel": "Export Excel (.xlsx)",
    "action.save": "บันทึก",
    "action.cancel": "ยกเลิก",
    "action.close": "ปิด",
    "action.edit": "แก้ไข",
    "action.delete": "ลบ",
    "action.view": "รายละเอียด",
    "action.print": "พิมพ์",
    "action.qrTag": "QR Code",
    "action.approveConvert": "อนุมัติ → ออก WO",
    "action.reject": "ปฏิเสธ",
    "action.triggerNow": "สร้าง WO ทันที",
    "action.logout": "ออกจากระบบ",
    "action.confirmDelete": "ยืนยันการลบข้อมูลรายการนี้?",

    "login.title": "เข้าสู่ระบบ",
    "login.subtitle": "ลงชื่อเข้าใช้ด้วยบัญชีผู้ใช้งานตามสิทธิ์ RBAC ของคุณ",
    "login.username": "ชื่อผู้ใช้งาน (Username)",
    "login.password": "รหัสผ่าน (Password)",
    "login.submit": "เข้าสู่ระบบ CMMS",
    "login.heroTitle": "ระบบบริหารงานซ่อมบำรุงโรงงานอุตสาหกรรมครบวงจร",
    "login.heroDesc": "จัดการโครงสร้างเครื่องจักรมาตรฐาน ISO 14224, ใบสั่งงาน 7 สถานะ, แผน PM/PdM อัตโนมัติ, คลังอะไหล่, ช่างและ PTW/LOTO พร้อมจอ Andon และวิเคราะห์ MTBF/MTTR แบบเรียลไทม์",
    "login.shopfloorTitle": "พนักงานหน้างานต้องการแจ้งเครื่องจักรเสียด่วน?",
    "login.shopfloorSub": "แจ้งซ่อมหรือสแกน QR หน้าเครื่องได้ทันทีโดยไม่ต้องเข้าสู่ระบบ",
    "login.reportNoLogin": "แจ้งซ่อมด่วน (ไม่ต้องล็อกอิน)",
    "login.demoTitle": "บัญชีทดสอบ RBAC (คลิกเพื่อกรอกอัตโนมัติ)",
    "login.loggedOut": "ออกจากระบบเรียบร้อยแล้ว",

    "kpi.availability": "Availability (MTBF/MTTR)",
    "kpi.mtbf": "MTBF (ระยะห่างการเสีย)",
    "kpi.mttr": "MTTR (เวลาซ่อมเฉลี่ย)",
    "kpi.pmCompliance": "PM Compliance",
    "kpi.activeWO": "ใบสั่งงานค้าง / แจ้งซ่อม",
    "kpi.totalCost": "ต้นทุนซ่อมบำรุงรวม",

    "status.Running": "ทำงานปกติ",
    "status.Warning": "เฝ้าระวัง",
    "status.Under Maintenance": "กำลังซ่อมบำรุง",
    "status.Breakdown": "ขัดข้องฉุกเฉิน",
    "status.Decommissioned": "ปลดระวาง",

    "woStatus.Requested": "แจ้งซ่อม",
    "woStatus.Approved": "อนุมัติแล้ว",
    "woStatus.Assigned": "จ่ายงานแล้ว",
    "woStatus.In Progress": "กำลังซ่อม",
    "woStatus.On Hold": "รออะไหล่/ผู้รับเหมา",
    "woStatus.Completed": "ซ่อมเสร็จ-รอตรวจรับ",
    "woStatus.Closed": "ปิดงาน (ล็อกต้นทุน)",

    "woType.CM": "ซ่อมแก้ไข (CM)",
    "woType.PM": "บำรุงรักษา (PM)",
    "woType.PdM": "คาดการณ์ (PdM)",

    "prio.Critical": "วิกฤต",
    "prio.High": "สูง",
    "prio.Medium": "ปานกลาง",
    "prio.Low": "ต่ำ",

    "msg.saved": "บันทึกข้อมูลเรียบร้อยแล้ว",
    "msg.deleted": "ลบข้อมูลเรียบร้อยแล้ว",
    "msg.empty": "ไม่พบข้อมูล",
    "unit.hrs": "ชม.",
  },
  en: {
    "brand.sub": "7-Module Enterprise CMMS",
    "nav.grpOps": "Analytics & Control",
    "nav.grpCore": "Maintenance & Assets",
    "nav.grpRes": "Resources & Safety",
    "nav.grpAdmin": "Admin & Integration",
    "nav.dashboard": "KPI Dashboard",
    "nav.andon": "Andon TV Board",
    "nav.workOrders": "Work Orders & WR",
    "nav.assets": "Assets & Locations",
    "nav.pmPlans": "PM / PdM Schedules",
    "nav.spareParts": "Spare Parts & Tools",
    "nav.workforce": "Workforce & PTW",
    "nav.admin": "RBAC, LINE, IoT & ERP",
    "nav.apiDocs": "REST API Docs (Swagger)",

    "page.dashboard.title": "M6: KPI, Analytics & Dashboard",
    "page.dashboard.sub": "Standard MTBF, MTTR, Availability, PM Compliance, Cost Center Breakdown & Excel Export",
    "page.andon.title": "M6: Real-Time Plant Andon TV Board",
    "page.andon.sub": "Live production line status monitor with automatic 15-second refresh",
    "page.workOrders.title": "M2: Work Order Management & QR Requests",
    "page.workOrders.sub": "7-State Workflow · Downtime vs Wrench Time · RCA Failure Coding · Fail → Auto CM",
    "page.assets.title": "M1: Asset & Location Management (ISO 14224)",
    "page.assets.sub": "Site → Area → Line → Machine → Sub-assembly · Criticality A/B/C · QR Codes · BOM · Meters",
    "page.pmPlans.title": "M3: PM & PdM Scheduling Engine",
    "page.pmPlans.sub": "Time / Meter / Condition (PdM) Auto-Triggers · Checklist Templates · Calendar & Load Leveling",
    "page.spareParts.title": "M4: Spare Parts, Warehouses & Tool Crib",
    "page.spareParts.sub": "On Hand / Reserved / Available · Multi-Warehouse Bins · WO Issue/Return & Stock Alerts",
    "page.workforce.title": "M5: Workforce, Vendors & Work Permits (PTW/LOTO)",
    "page.workforce.sub": "Technician Skill Matrix · Shifts & Hourly Rates · Vendor SLA/AMC · LOTO Permits",
    "page.admin.title": "M7: RBAC Security & External Integrations",
    "page.admin.sub": "5-Role Access Control · LINE Messaging API · IIoT/MQTT/PLC Simulator · ERP Webhooks",

    "action.quickReq": "Quick Request (WR)",
    "action.newWO": "New Work Order",
    "action.newAsset": "Add Asset",
    "action.newLocation": "Add Location",
    "action.newPMTpl": "New PM Template",
    "action.newPMSched": "New PM/PdM Schedule",
    "action.runTriggers": "Run Auto-Triggers",
    "action.newPart": "Add Part / Tool",
    "action.newWarehouse": "Add Warehouse",
    "action.newTech": "Add Technician",
    "action.newVendor": "Add Vendor",
    "action.newPermit": "New PTW / LOTO",
    "action.newUser": "Add User",
    "action.exportExcel": "Export Excel (.xlsx)",
    "action.save": "Save",
    "action.cancel": "Cancel",
    "action.close": "Close",
    "action.edit": "Edit",
    "action.delete": "Delete",
    "action.view": "Manage",
    "action.print": "Print",
    "action.qrTag": "QR Tag",
    "action.approveConvert": "Approve → WO",
    "action.reject": "Reject",
    "action.triggerNow": "Trigger WO",
    "action.logout": "Sign Out",
    "action.confirmDelete": "Are you sure you want to delete this record?",

    "login.title": "Sign In",
    "login.subtitle": "Authenticate with your RBAC role account",
    "login.username": "Username",
    "login.password": "Password",
    "login.submit": "Sign In to CMMS",
    "login.heroTitle": "Enterprise Industrial Maintenance Platform",
    "login.heroDesc": "ISO 14224 asset hierarchy, 7-state work order hub, automated Time/Meter/PdM scheduling, multi-warehouse inventory, workforce & LOTO permits, live Andon TV board, and Excel analytics.",
    "login.shopfloorTitle": "Shop-floor operator reporting a breakdown?",
    "login.shopfloorSub": "Submit a quick Work Request or scan an asset QR tag without signing in.",
    "login.reportNoLogin": "Quick Report (No Login)",
    "login.demoTitle": "RBAC Demo Accounts (click to autofill)",
    "login.loggedOut": "Signed out successfully",

    "kpi.availability": "Availability (MTBF/MTTR)",
    "kpi.mtbf": "MTBF (Reliability)",
    "kpi.mttr": "MTTR (Avg Repair)",
    "kpi.pmCompliance": "PM Compliance",
    "kpi.activeWO": "Active WOs & Requests",
    "kpi.totalCost": "Total Maint. Cost",

    "status.Running": "Running",
    "status.Warning": "Warning",
    "status.Under Maintenance": "Under Maint.",
    "status.Breakdown": "Breakdown",
    "status.Decommissioned": "Decommissioned",

    "woStatus.Requested": "Requested",
    "woStatus.Approved": "Approved",
    "woStatus.Assigned": "Assigned",
    "woStatus.In Progress": "In Progress",
    "woStatus.On Hold": "On Hold",
    "woStatus.Completed": "Completed",
    "woStatus.Closed": "Closed (Locked)",

    "woType.CM": "Corrective (CM)",
    "woType.PM": "Preventive (PM)",
    "woType.PdM": "Predictive (PdM)",

    "prio.Critical": "Critical",
    "prio.High": "High",
    "prio.Medium": "Medium",
    "prio.Low": "Low",

    "msg.saved": "Saved successfully",
    "msg.deleted": "Deleted successfully",
    "msg.empty": "No records found",
    "unit.hrs": "hrs",
  },
};

let currentLang = localStorage.getItem("cmms_lang") || "th";

function t(key, vars = {}) {
  const dict = I18N[currentLang] || I18N.th;
  let str = dict[key] ?? I18N.en[key] ?? key;
  for (const [k, v] of Object.entries(vars)) {
    str = str.replaceAll(`{${k}}`, String(v));
  }
  return str;
}

function localizedName(enName, thName) {
  if (currentLang === "th" && thName && thName.trim()) return thName;
  return enName || thName || "";
}

function localizedSubName(enName, thName) {
  if (currentLang === "th" && thName && thName.trim() && enName && enName !== thName) return enName;
  if (currentLang === "en" && thName && thName.trim() && thName !== enName) return thName;
  return "";
}

function applyStaticI18n() {
  document.documentElement.lang = currentLang;
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = t(el.getAttribute("data-i18n"));
  });
  document.querySelectorAll(".lang-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.lang === currentLang);
  });
}

function fmtMoney(val) {
  return "฿" + Number(val || 0).toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: 0 });
}

function fmtMoneyExact(val) {
  return "฿" + Number(val || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function fmtNum(val, dec = 1) {
  return Number(val || 0).toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: dec });
}

function esc(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}
