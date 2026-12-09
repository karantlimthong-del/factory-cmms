"""Pydantic v2 request and response schemas for the 7-Module CMMS v2 Architecture."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field

# ── Shared Enumerations ────────────────────────────────────────────────────────
LocationType = Literal["Site", "Area", "Line"]
AssetLevel = Literal["Machine", "Sub-assembly", "Component"]
CriticalityABC = Literal["A", "B", "C"]
AssetStatus = Literal["Running", "Warning", "Under Maintenance", "Breakdown", "Decommissioned"]

WOType = Literal["CM", "PM", "PdM"]
PriorityLevel = Literal["Critical", "High", "Medium", "Low"]
WOStatus = Literal["Requested", "Approved", "Assigned", "In Progress", "On Hold", "Completed", "Closed"]
TaskInputType = Literal["Checkbox", "Number", "Text", "Photo"]

TriggerType = Literal["Time", "Meter", "Condition"]
ScheduleMode = Literal["Fixed", "Floating"]

TxType = Literal["Receive", "Issue", "Return", "Reserve", "Release", "Adjust", "ToolBorrow", "ToolReturn"]
TechStatus = Literal["Available", "Busy", "Off-Duty", "On Leave"]
PermitType = Literal["LOTO", "Hot Work", "Confined Space", "Working at Height", "Electrical"]
PermitStatus = Literal["Pending", "Approved", "Active", "Closed"]
UserRole = Literal["Admin", "Supervisor", "Technician", "Storekeeper", "Requester"]


# ── Module 1: Locations, Assets, BOM, Meters ───────────────────────────────────
class LocationCreate(BaseModel):
    parent_location_id: Optional[int] = None
    location_code: str = Field(..., min_length=1, max_length=60)
    location_type: LocationType = "Line"
    name: str = Field(..., min_length=1, max_length=200)
    name_th: str = Field(default="", max_length=200)
    cost_center: str = Field(default="", max_length=60)


class AssetCreate(BaseModel):
    asset_code: str = Field(..., min_length=1, max_length=60)
    name: str = Field(..., min_length=1, max_length=200)
    name_th: str = Field(default="", max_length=200)
    category: str = Field(default="Machinery", max_length=80)
    location_id: int
    parent_asset_id: Optional[int] = None
    asset_level: AssetLevel = "Machine"
    criticality: CriticalityABC = "B"
    status: AssetStatus = "Running"
    manufacturer: str = Field(default="", max_length=120)
    model: str = Field(default="", max_length=120)
    serial_number: str = Field(default="", max_length=120)
    install_date: str = Field(default="", max_length=20)
    warranty_expiry: str = Field(default="", max_length=20)
    purchase_cost: float = Field(default=0.0, ge=0.0)
    manual_url: str = Field(default="", max_length=500)
    notes: str = Field(default="", max_length=2000)
    wideiot_enabled: bool = False
    wideiot_gateway_id: str = Field(default="", max_length=120)
    wideiot_device_id: str = Field(default="", max_length=120)
    wideiot_topic: str = Field(default="", max_length=240)
    wideiot_tag_map: dict = Field(default_factory=dict)


class AssetUpdate(BaseModel):
    asset_code: Optional[str] = Field(default=None, min_length=1, max_length=60)
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    name_th: Optional[str] = Field(default=None, max_length=200)
    category: Optional[str] = Field(default=None, max_length=80)
    location_id: Optional[int] = None
    parent_asset_id: Optional[int] = None
    asset_level: Optional[AssetLevel] = None
    criticality: Optional[CriticalityABC] = None
    status: Optional[AssetStatus] = None
    manufacturer: Optional[str] = Field(default=None, max_length=120)
    model: Optional[str] = Field(default=None, max_length=120)
    serial_number: Optional[str] = Field(default=None, max_length=120)
    install_date: Optional[str] = Field(default=None, max_length=20)
    warranty_expiry: Optional[str] = Field(default=None, max_length=20)
    purchase_cost: Optional[float] = Field(default=None, ge=0.0)
    manual_url: Optional[str] = Field(default=None, max_length=500)
    notes: Optional[str] = Field(default=None, max_length=2000)
    wideiot_enabled: Optional[bool] = None
    wideiot_gateway_id: Optional[str] = Field(default=None, max_length=120)
    wideiot_device_id: Optional[str] = Field(default=None, max_length=120)
    wideiot_topic: Optional[str] = Field(default=None, max_length=240)
    wideiot_tag_map: Optional[dict] = None


class AssetBOMCreate(BaseModel):
    part_id: int
    quantity_required: float = Field(default=1.0, gt=0.0)
    notes: str = Field(default="", max_length=300)


class AssetMeterCreate(BaseModel):
    meter_type: str = Field(..., min_length=1, max_length=80)
    current_reading: float = Field(default=0.0)
    unit: str = Field(default="hrs", max_length=30)


class AssetMeterReadingUpdate(BaseModel):
    current_reading: float


# ── Module 2: Work Requests, Work Orders, Tasks, Labor Logs ────────────────────
class WorkRequestCreate(BaseModel):
    asset_id: Optional[int] = None
    asset_code: Optional[str] = None
    requester_name: str = Field(default="Operator", max_length=120)
    symptom: str = Field(..., min_length=2, max_length=2000)
    priority: PriorityLevel = "Medium"
    images: list[str] = Field(default_factory=list)


class WorkRequestConvert(BaseModel):
    assigned_tech_id: Optional[int] = None
    priority: Optional[PriorityLevel] = None
    due_date: str = Field(default="", max_length=20)
    wo_type: WOType = "CM"


class WorkOrderCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=240)
    description: str = Field(default="", max_length=4000)
    asset_id: int
    assigned_tech_id: Optional[int] = None
    vendor_id: Optional[int] = None
    wo_type: WOType = "CM"
    priority: PriorityLevel = "Medium"
    status: WOStatus = "Requested"
    problem_code: str = Field(default="", max_length=80)
    cause_code: str = Field(default="", max_length=80)
    action_code: str = Field(default="", max_length=80)
    downtime_start: str = Field(default="", max_length=30)
    downtime_end: str = Field(default="", max_length=30)
    due_date: str = Field(default="", max_length=20)
    sync_asset_status: bool = True


class WorkOrderUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=240)
    description: Optional[str] = Field(default=None, max_length=4000)
    asset_id: Optional[int] = None
    assigned_tech_id: Optional[int] = None
    vendor_id: Optional[int] = None
    wo_type: Optional[WOType] = None
    priority: Optional[PriorityLevel] = None
    status: Optional[WOStatus] = None
    problem_code: Optional[str] = Field(default=None, max_length=80)
    cause_code: Optional[str] = Field(default=None, max_length=80)
    action_code: Optional[str] = Field(default=None, max_length=80)
    downtime_start: Optional[str] = Field(default=None, max_length=30)
    downtime_end: Optional[str] = Field(default=None, max_length=30)
    actual_start: Optional[str] = Field(default=None, max_length=30)
    actual_end: Optional[str] = Field(default=None, max_length=30)
    due_date: Optional[str] = Field(default=None, max_length=20)
    resolution: Optional[str] = Field(default=None, max_length=2000)
    sync_asset_status: bool = False


class WOTaskCreate(BaseModel):
    step_no: int = Field(default=1, ge=1)
    description: str = Field(..., min_length=1, max_length=400)
    input_type: TaskInputType = "Checkbox"
    min_standard: Optional[float] = None
    max_standard: Optional[float] = None


class WOTaskUpdate(BaseModel):
    input_value: Optional[str] = None
    is_abnormal: Optional[bool] = None
    is_completed: Optional[bool] = None
    auto_create_cm_on_fail: bool = True


class WOLaborLogCreate(BaseModel):
    tech_id: int
    start_time: str = Field(default="", max_length=30)
    end_time: str = Field(default="", max_length=30)
    hours_worked: float = Field(..., gt=0.0, le=240.0)
    notes: str = Field(default="", max_length=400)


class WOPartIssueCreate(BaseModel):
    part_id: int
    warehouse_id: int
    qty: float = Field(..., gt=0.0)
    tx_type: Literal["Issue", "Return", "Reserve", "Release"] = "Issue"
    notes: str = Field(default="", max_length=300)


# ── Module 3: PM Templates & Schedules ─────────────────────────────────────────
class PMTemplateTaskIn(BaseModel):
    step_no: int = Field(default=1, ge=1)
    instruction: str = Field(..., min_length=1, max_length=400)
    input_type: TaskInputType = "Checkbox"
    min_standard: Optional[float] = None
    max_standard: Optional[float] = None


class PMTemplateCreate(BaseModel):
    pm_code: Optional[str] = Field(default=None, max_length=40)
    title: str = Field(..., min_length=1, max_length=240)
    title_th: str = Field(default="", max_length=240)
    estimated_hours: float = Field(default=2.0, ge=0.0)
    safety_loto_note: str = Field(default="", max_length=1000)
    tasks: list[PMTemplateTaskIn] = Field(default_factory=list)


class PMScheduleCreate(BaseModel):
    pm_id: int
    asset_id: int
    assigned_tech_id: Optional[int] = None
    trigger_type: TriggerType = "Time"
    schedule_mode: ScheduleMode = "Fixed"
    interval_value: float = Field(default=30.0, gt=0.0)
    interval_unit: str = Field(default="Days", max_length=30)
    lead_time_days: int = Field(default=3, ge=0, le=90)
    next_due_date: str = Field(default="", max_length=20)
    meter_id: Optional[int] = None
    next_due_meter: Optional[float] = None
    condition_threshold: Optional[float] = None
    is_active: bool = True


class PMScheduleUpdate(BaseModel):
    assigned_tech_id: Optional[int] = None
    schedule_mode: Optional[ScheduleMode] = None
    interval_value: Optional[float] = Field(default=None, gt=0.0)
    interval_unit: Optional[str] = Field(default=None, max_length=30)
    lead_time_days: Optional[int] = Field(default=None, ge=0, le=90)
    next_due_date: Optional[str] = Field(default=None, max_length=20)
    next_due_meter: Optional[float] = None
    condition_threshold: Optional[float] = None
    is_active: Optional[bool] = None


# ── Module 4: Spare Parts, Warehouses & Inventory ──────────────────────────────
class WarehouseCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    bin_location: str = Field(..., min_length=1, max_length=80)
    description: str = Field(default="", max_length=300)


class PartCreate(BaseModel):
    part_number: str = Field(..., min_length=1, max_length=60)
    name: str = Field(..., min_length=1, max_length=200)
    name_th: str = Field(default="", max_length=200)
    category: str = Field(default="Other", max_length=80)
    is_tool: bool = False
    uom: str = Field(default="pcs", max_length=30)
    unit_cost: float = Field(default=0.0, ge=0.0)
    min_stock: float = Field(default=5.0, ge=0.0)
    reorder_point: float = Field(default=8.0, ge=0.0)
    supplier: str = Field(default="", max_length=160)
    notes: str = Field(default="", max_length=1000)
    warehouse_id: Optional[int] = None
    initial_qty: float = Field(default=0.0, ge=0.0)


class PartUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    name_th: Optional[str] = Field(default=None, max_length=200)
    category: Optional[str] = Field(default=None, max_length=80)
    is_tool: Optional[bool] = None
    uom: Optional[str] = Field(default=None, max_length=30)
    unit_cost: Optional[float] = Field(default=None, ge=0.0)
    min_stock: Optional[float] = Field(default=None, ge=0.0)
    reorder_point: Optional[float] = Field(default=None, ge=0.0)
    supplier: Optional[str] = Field(default=None, max_length=160)
    notes: Optional[str] = Field(default=None, max_length=1000)


class InventoryTxCreate(BaseModel):
    warehouse_id: int
    tx_type: TxType
    qty: float = Field(..., ge=0.0)
    wo_id: Optional[int] = None
    reference: str = Field(default="", max_length=100)
    notes: str = Field(default="", max_length=400)


# ── Module 5: Technicians, Vendors, Work Permits ───────────────────────────────
class TechnicianCreate(BaseModel):
    user_id: Optional[int] = None
    employee_code: str = Field(..., min_length=1, max_length=40)
    full_name: str = Field(..., min_length=1, max_length=120)
    skills: list[str] = Field(default_factory=list)
    shift_schedule: str = Field(default="Day (08:00-17:00)", max_length=80)
    hourly_rate: float = Field(default=350.0, ge=0.0)
    phone: str = Field(default="", max_length=40)
    status: TechStatus = "Available"


class TechnicianUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    skills: Optional[list[str]] = None
    shift_schedule: Optional[str] = Field(default=None, max_length=80)
    hourly_rate: Optional[float] = Field(default=None, ge=0.0)
    phone: Optional[str] = Field(default=None, max_length=40)
    status: Optional[TechStatus] = None


class VendorCreate(BaseModel):
    company_name: str = Field(..., min_length=1, max_length=160)
    specialty: str = Field(default="", max_length=160)
    contact_name: str = Field(default="", max_length=120)
    phone: str = Field(default="", max_length=40)
    email: str = Field(default="", max_length=120)
    sla_hours: float = Field(default=24.0, ge=0.0)
    amc_expiry: str = Field(default="", max_length=20)
    notes: str = Field(default="", max_length=1000)


class WorkPermitCreate(BaseModel):
    wo_id: int
    permit_type: PermitType = "LOTO"
    hazards: str = Field(default="", max_length=1000)
    precautions: str = Field(default="", max_length=1000)
    valid_from: str = Field(default="", max_length=30)
    valid_to: str = Field(default="", max_length=30)


class WorkPermitStatusUpdate(BaseModel):
    status: PermitStatus
    approved_by: Optional[str] = None


# ── Module 7: Auth, Users & Integrations ───────────────────────────────────────
class LoginRequest(BaseModel):
    username: str
    password: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=6, max_length=128)


class UserCreate(BaseModel):
    username: str = Field(..., min_length=2, max_length=60)
    full_name: str = Field(..., min_length=1, max_length=120)
    email: str = Field(default="", max_length=160)
    password: str = Field(..., min_length=4, max_length=128)
    role: UserRole = "Requester"


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    email: Optional[str] = Field(default=None, max_length=160)
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=4, max_length=128)


class IntegrationConfigUpdate(BaseModel):
    is_enabled: bool
    config_value: dict


class IoTTelemetryIn(BaseModel):
    asset_code: str
    meter_type: str
    value: float
    unit: str = ""
    source: str = "MQTT/PLC"


class LineTestRequest(BaseModel):
    message: str = Field(default="[FactoryCore CMMS] Test notification from LINE integration module.")
