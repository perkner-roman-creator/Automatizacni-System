"""
MES Pydantic Schemas
Validační schémata pro MES API endpointy
"""
from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field


# ============================================================================
# WORK ORDER SCHEMAS
# ============================================================================

class WorkOrderBase(BaseModel):
    order_number: str
    product_name: str
    product_code: str
    target_quantity: int
    priority: int = 5
    machine_id: Optional[int] = None
    planned_start: Optional[datetime] = None
    planned_end: Optional[datetime] = None
    customer: Optional[str] = None
    notes: Optional[str] = None


class WorkOrderCreate(WorkOrderBase):
    pass


class WorkOrderUpdate(BaseModel):
    product_name: Optional[str] = None
    target_quantity: Optional[int] = None
    produced_quantity: Optional[int] = None
    rejected_quantity: Optional[int] = None
    status: Optional[str] = None
    priority: Optional[int] = None
    machine_id: Optional[int] = None
    planned_start: Optional[datetime] = None
    planned_end: Optional[datetime] = None
    actual_start: Optional[datetime] = None
    actual_end: Optional[datetime] = None
    customer: Optional[str] = None
    notes: Optional[str] = None


class WorkOrderResponse(WorkOrderBase):
    id: int
    produced_quantity: int
    rejected_quantity: int
    status: str
    actual_start: Optional[datetime]
    actual_end: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# PRODUCTION OPERATION SCHEMAS
# ============================================================================

class ProductionOperationBase(BaseModel):
    work_order_id: int
    operation_code: str
    operation_name: str
    sequence: int
    planned_duration_minutes: Optional[int] = None
    operator: Optional[str] = None
    notes: Optional[str] = None


class ProductionOperationCreate(ProductionOperationBase):
    pass


class ProductionOperationResponse(ProductionOperationBase):
    id: int
    status: str
    actual_duration_minutes: Optional[int]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]

    class Config:
        from_attributes = True


# ============================================================================
# PRODUCTION LOG SCHEMAS
# ============================================================================

class ProductionLogBase(BaseModel):
    work_order_id: int
    machine_id: int
    quantity: int = 1
    is_good: bool = True
    defect_type: Optional[str] = None
    scrap_reason: Optional[str] = None
    operator: Optional[str] = None
    shift: Optional[str] = None


class ProductionLogCreate(ProductionLogBase):
    pass


class ProductionLogResponse(ProductionLogBase):
    id: int
    timestamp: datetime

    class Config:
        from_attributes = True


# ============================================================================
# QUALITY CHECK SCHEMAS
# ============================================================================

class QualityCheckBase(BaseModel):
    work_order_id: int
    check_type: str  # incoming, in_process, final
    inspector: str
    status: str  # passed, failed, conditional
    sample_size: Optional[int] = None
    defects_found: int = 0
    measurements: Optional[Dict[str, Any]] = None
    notes: Optional[str] = None
    corrective_actions: Optional[str] = None


class QualityCheckCreate(QualityCheckBase):
    pass


class QualityCheckResponse(QualityCheckBase):
    id: int
    timestamp: datetime

    class Config:
        from_attributes = True


# ============================================================================
# MATERIAL SCHEMAS
# ============================================================================

class MaterialBase(BaseModel):
    material_code: str
    material_name: str
    material_type: str  # raw_material, component, packaging
    unit: str  # kg, pcs, m, l
    min_stock: float = 0
    max_stock: Optional[float] = None
    unit_cost: Optional[float] = None
    supplier: Optional[str] = None
    supplier_code: Optional[str] = None
    location: Optional[str] = None


class MaterialCreate(MaterialBase):
    current_stock: float = 0


class MaterialUpdate(BaseModel):
    material_name: Optional[str] = None
    material_type: Optional[str] = None
    unit: Optional[str] = None
    current_stock: Optional[float] = None
    min_stock: Optional[float] = None
    max_stock: Optional[float] = None
    unit_cost: Optional[float] = None
    supplier: Optional[str] = None
    supplier_code: Optional[str] = None
    location: Optional[str] = None
    is_active: Optional[bool] = None


class MaterialResponse(MaterialBase):
    id: int
    current_stock: float
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# MATERIAL TRANSACTION SCHEMAS
# ============================================================================

class MaterialTransactionBase(BaseModel):
    material_id: int
    transaction_type: str  # receipt, issue, transfer, adjustment
    quantity: float
    unit: str
    work_order_id: Optional[int] = None
    reference_number: Optional[str] = None
    from_location: Optional[str] = None
    to_location: Optional[str] = None
    notes: Optional[str] = None


class MaterialTransactionCreate(MaterialTransactionBase):
    pass


class MaterialTransactionResponse(MaterialTransactionBase):
    id: int
    timestamp: datetime
    user: Optional[str]

    class Config:
        from_attributes = True


# ============================================================================
# OEE METRIC SCHEMAS
# ============================================================================

class OEEMetricResponse(BaseModel):
    id: int
    machine_id: int
    date: datetime
    shift: Optional[str]
    planned_production_time: int
    downtime: int
    operating_time: int
    ideal_cycle_time: float
    total_count: int
    good_count: int
    reject_count: int
    availability: float
    performance: float
    quality: float
    oee: float
    notes: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class OEECalculation(BaseModel):
    machine_id: int
    date: datetime
    shift: Optional[str]
    availability: float
    performance: float
    quality: float
    oee: float
    total_count: int
    good_count: int
    reject_count: int
    downtime_minutes: int


# ============================================================================
# PRODUCTION PLANNING SCHEMAS
# ============================================================================

class ProductionPlanBase(BaseModel):
    plan_code: str
    product_name: str
    product_code: str
    target_quantity: int
    status: str = "planned"
    priority: int = 5
    machine_id: Optional[int] = None
    planned_start: Optional[datetime] = None
    planned_end: Optional[datetime] = None
    notes: Optional[str] = None


class ProductionPlanCreate(ProductionPlanBase):
    pass


class ProductionPlanUpdate(BaseModel):
    product_name: Optional[str] = None
    product_code: Optional[str] = None
    target_quantity: Optional[int] = None
    status: Optional[str] = None
    priority: Optional[int] = None
    machine_id: Optional[int] = None
    planned_start: Optional[datetime] = None
    planned_end: Optional[datetime] = None
    notes: Optional[str] = None


class ProductionPlanResponse(ProductionPlanBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# MAINTENANCE SCHEMAS
# ============================================================================

class MaintenanceTaskBase(BaseModel):
    machine_id: int
    task_type: str  # preventive, corrective, inspection
    status: str = "planned"
    scheduled_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    assigned_to: Optional[str] = None
    description: Optional[str] = None
    notes: Optional[str] = None


class MaintenanceTaskCreate(MaintenanceTaskBase):
    pass


class MaintenanceTaskUpdate(BaseModel):
    task_type: Optional[str] = None
    status: Optional[str] = None
    scheduled_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    assigned_to: Optional[str] = None
    description: Optional[str] = None
    notes: Optional[str] = None


class MaintenanceTaskResponse(MaintenanceTaskBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


