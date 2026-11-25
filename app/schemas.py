"""Pydantic v2 request and response schemas for FactoryCore CMMS."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field

AssetCategory = Literal[
    "Machinery", "Electrical", "HVAC", "Utility",
    "Conveyor", "Hydraulics", "Robotics", "Facility",
]
CriticalityLevel = Literal["Critical", "High", "Medium", "Low"]
AssetStatus = Literal[
    "Running", "Warning", "Under Maintenance", "Breakdown", "Decommissioned"
]

WOType = Literal["Corrective", "Preventive", "Emergency", "Inspection"]
WOStatus = Literal[
    "Open", "In Progress", "Waiting Parts", "Completed", "Closed", "Cancelled"
]

PMFrequency = Literal[
    "Daily", "Weekly", "Bi-Weekly", "Monthly",
    "Quarterly", "Semi-Annual", "Annual", "Custom",
]

PartCategory = Literal[
    "Bearings", "Belts & Chains", "Seals & Gaskets", "Electrical",
    "Sensors & PLC", "Filters", "Lubricants", "Pneumatics & Hydraulics",
    "Fasteners", "Other",
]


# ─── Assets ────────────────────────────────────────────────────────────────────

class AssetBase(BaseModel):
    asset_code: str = Field(..., min_length=1, max_length=60)
    name: str = Field(..., min_length=1, max_length=200)
    name_th: str = Field(default="", max_length=200)
    category: AssetCategory = "Machinery"
    location: str = Field(..., min_length=1, max_length=160)
    department: str = Field(default="", max_length=120)
    manufacturer: str = Field(default="", max_length=120)
    model: str = Field(default="", max_length=120)
    serial_number: str = Field(default="", max_length=120)
    install_date: str = Field(default="", max_length=20)
    warranty_expiry: str = Field(default="", max_length=20)
    criticality: CriticalityLevel = "Medium"
    status: AssetStatus = "Running"
    runtime_hours: float = Field(default=0.0, ge=0.0)
    purchase_cost: float = Field(default=0.0, ge=0.0)
    notes: str = Field(default="", max_length=2000)


class AssetCreate(AssetBase):
    pass


class AssetUpdate(BaseModel):
    asset_code: Optional[str] = Field(default=None, min_length=1, max_length=60)
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    name_th: Optional[str] = Field(default=None, max_length=200)
    category: Optional[AssetCategory] = None
    location: Optional[str] = Field(default=None, min_length=1, max_length=160)
    department: Optional[str] = Field(default=None, max_length=120)
    manufacturer: Optional[str] = Field(default=None, max_length=120)
    model: Optional[str] = Field(default=None, max_length=120)
    serial_number: Optional[str] = Field(default=None, max_length=120)
    install_date: Optional[str] = Field(default=None, max_length=20)
    warranty_expiry: Optional[str] = Field(default=None, max_length=20)
    criticality: Optional[CriticalityLevel] = None
    status: Optional[AssetStatus] = None
    runtime_hours: Optional[float] = Field(default=None, ge=0.0)
    purchase_cost: Optional[float] = Field(default=None, ge=0.0)
    notes: Optional[str] = Field(default=None, max_length=2000)


class AssetMeterUpdate(BaseModel):
    runtime_hours: float = Field(..., ge=0.0)


# ─── Work Orders ───────────────────────────────────────────────────────────────

class ChecklistItem(BaseModel):
    task: str
    done: bool = False


class WorkOrderCreate(BaseModel):
    wo_number: Optional[str] = Field(default=None, max_length=40)
    title: str = Field(..., min_length=1, max_length=240)
    description: str = Field(default="", max_length=4000)
    asset_id: int
    pm_plan_id: Optional[int] = None
    wo_type: WOType = "Corrective"
    priority: CriticalityLevel = "Medium"
    status: WOStatus = "Open"
    requester: str = Field(default="", max_length=120)
    assigned_to: str = Field(default="", max_length=120)
    due_date: str = Field(default="", max_length=20)
    downtime_hours: float = Field(default=0.0, ge=0.0)
    labor_hours: float = Field(default=0.0, ge=0.0)
    labor_rate: float = Field(default=350.0, ge=0.0)
    failure_code: str = Field(default="", max_length=80)
    root_cause: str = Field(default="", max_length=1000)
    resolution: str = Field(default="", max_length=2000)
    checklist: list[ChecklistItem] = Field(default_factory=list)
    sync_asset_status: bool = False


class WorkOrderUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=240)
    description: Optional[str] = Field(default=None, max_length=4000)
    asset_id: Optional[int] = None
    wo_type: Optional[WOType] = None
    priority: Optional[CriticalityLevel] = None
    status: Optional[WOStatus] = None
    requester: Optional[str] = Field(default=None, max_length=120)
    assigned_to: Optional[str] = Field(default=None, max_length=120)
    due_date: Optional[str] = Field(default=None, max_length=20)
    downtime_hours: Optional[float] = Field(default=None, ge=0.0)
    labor_hours: Optional[float] = Field(default=None, ge=0.0)
    labor_rate: Optional[float] = Field(default=None, ge=0.0)
    failure_code: Optional[str] = Field(default=None, max_length=80)
    root_cause: Optional[str] = Field(default=None, max_length=1000)
    resolution: Optional[str] = Field(default=None, max_length=2000)
    checklist: Optional[list[ChecklistItem]] = None
    sync_asset_status: bool = False


class WorkOrderPartAdd(BaseModel):
    spare_part_id: int
    quantity: float = Field(..., gt=0.0)
    performed_by: str = Field(default="Technician", max_length=120)


# ─── Preventive Maintenance Plans ──────────────────────────────────────────────

class PMPlanCreate(BaseModel):
    pm_code: Optional[str] = Field(default=None, max_length=40)
    title: str = Field(..., min_length=1, max_length=240)
    title_th: str = Field(default="", max_length=240)
    asset_id: int
    frequency: PMFrequency = "Monthly"
    interval_days: Optional[int] = Field(default=None, ge=1, le=1825)
    checklist: list[str] = Field(default_factory=list)
    assigned_to: str = Field(default="", max_length=120)
    priority: CriticalityLevel = "Medium"
    estimated_hours: float = Field(default=1.0, ge=0.0)
    last_completed_date: str = Field(default="", max_length=20)
    next_due_date: str = Field(..., min_length=8, max_length=20)
    is_active: bool = True
    notes: str = Field(default="", max_length=2000)


class PMPlanUpdate(BaseModel):
    pm_code: Optional[str] = Field(default=None, max_length=40)
    title: Optional[str] = Field(default=None, min_length=1, max_length=240)
    title_th: Optional[str] = Field(default=None, max_length=240)
    asset_id: Optional[int] = None
    frequency: Optional[PMFrequency] = None
    interval_days: Optional[int] = Field(default=None, ge=1, le=1825)
    checklist: Optional[list[str]] = None
    assigned_to: Optional[str] = Field(default=None, max_length=120)
    priority: Optional[CriticalityLevel] = None
    estimated_hours: Optional[float] = Field(default=None, ge=0.0)
    last_completed_date: Optional[str] = Field(default=None, max_length=20)
    next_due_date: Optional[str] = Field(default=None, min_length=8, max_length=20)
    is_active: Optional[bool] = None
    notes: Optional[str] = Field(default=None, max_length=2000)


# ─── Spare Parts ───────────────────────────────────────────────────────────────

class SparePartCreate(BaseModel):
    part_number: str = Field(..., min_length=1, max_length=60)
    name: str = Field(..., min_length=1, max_length=200)
    name_th: str = Field(default="", max_length=200)
    category: PartCategory = "Other"
    warehouse_location: str = Field(default="", max_length=120)
    quantity: float = Field(default=0.0, ge=0.0)
    min_stock: float = Field(default=5.0, ge=0.0)
    unit: str = Field(default="pcs", max_length=30)
    unit_cost: float = Field(default=0.0, ge=0.0)
    supplier: str = Field(default="", max_length=160)
    compatible_assets: str = Field(default="", max_length=400)
    notes: str = Field(default="", max_length=2000)


class SparePartUpdate(BaseModel):
    part_number: Optional[str] = Field(default=None, min_length=1, max_length=60)
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    name_th: Optional[str] = Field(default=None, max_length=200)
    category: Optional[PartCategory] = None
    warehouse_location: Optional[str] = Field(default=None, max_length=120)
    min_stock: Optional[float] = Field(default=None, ge=0.0)
    unit: Optional[str] = Field(default=None, max_length=30)
    unit_cost: Optional[float] = Field(default=None, ge=0.0)
    supplier: Optional[str] = Field(default=None, max_length=160)
    compatible_assets: Optional[str] = Field(default=None, max_length=400)
    notes: Optional[str] = Field(default=None, max_length=2000)


class StockAdjustRequest(BaseModel):
    tx_type: Literal["IN", "OUT", "ADJUST"]
    quantity: float = Field(..., ge=0.0)
    reference: str = Field(default="", max_length=100)
    notes: str = Field(default="", max_length=500)
    performed_by: str = Field(default="Storekeeper", max_length=120)
