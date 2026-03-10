from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, Dict, Any, List
from enum import Enum

# Enums
class MachineStatus(str, Enum):
    RUNNING = "running"
    IDLE = "idle"
    ERROR = "error"
    MAINTENANCE = "maintenance"

class AlertSeverity(str, Enum):
    CRITICAL = "critical"
    WARNING = "warning"
    INFO = "info"

class AlertType(str, Enum):
    TEMPERATURE = "temperature"
    PRESSURE = "pressure"
    VIBRATION = "vibration"
    ANOMALY = "anomaly"
    ERROR = "error"

# Machine Schemas
class MachineCreate(BaseModel):
    machine_code: str
    name: str
    type: str
    location: Optional[str] = None

class MachineUpdate(BaseModel):
    name: Optional[str] = None
    type: Optional[str] = None
    location: Optional[str] = None
    is_active: Optional[bool] = None

class MachineResponse(BaseModel):
    id: int
    machine_code: str
    name: str
    type: str
    location: Optional[str]
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True

# Machine Data Schemas
class MachineDataCreate(BaseModel):
    machine_id: int
    temperature: Optional[float] = None
    pressure: Optional[float] = None
    vibration: Optional[float] = None
    humidity: Optional[float] = None
    rpm: Optional[float] = None
    power_consumption: Optional[float] = None
    status: MachineStatus = MachineStatus.RUNNING
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    metadata_info: Optional[Dict[str, Any]] = None

class MachineDataResponse(BaseModel):
    id: int
    machine_id: int
    timestamp: datetime
    temperature: Optional[float]
    pressure: Optional[float]
    vibration: Optional[float]
    humidity: Optional[float]
    rpm: Optional[float]
    power_consumption: Optional[float]
    status: str
    error_code: Optional[str]
    error_message: Optional[str]

    class Config:
        from_attributes = True

# Alert Schemas
class AlertCreate(BaseModel):
    machine_id: int
    alert_type: AlertType
    severity: AlertSeverity
    title: str
    description: str

class AlertResponse(BaseModel):
    id: int
    machine_id: int
    timestamp: datetime
    alert_type: str
    severity: str
    title: str
    description: str
    is_resolved: bool
    resolved_at: Optional[datetime]

    class Config:
        from_attributes = True

# ETL Job Schemas
class ETLJobResponse(BaseModel):
    id: int
    job_name: str
    job_type: str
    status: str
    started_at: datetime
    completed_at: Optional[datetime]
    records_processed: int
    records_failed: int
    error_message: Optional[str]

    class Config:
        from_attributes = True

# Health Check
class HealthCheck(BaseModel):
    status: str
    timestamp: datetime
    database: str
    scheduler: str
    simulator: str

# Statistics
class MachineStatistics(BaseModel):
    machine_id: int
    machine_name: str
    total_measurements: int
    last_measurement_time: Optional[datetime]
    avg_temperature: Optional[float]
    avg_pressure: Optional[float]
    avg_vibration: Optional[float]
    avg_power_consumption: Optional[float]
    uptime_percentage: Optional[float]
    error_count: int
    alert_count: int

# Integration
class IntegrationSyncRequest(BaseModel):
    workorder_id: Optional[int] = None
    machine_id: Optional[int] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None

class IntegrationSyncResponse(BaseModel):
    status: str
    message: str
    records_synced: int
    timestamp: datetime

# Webhook Notification
class WebhookNotification(BaseModel):
    event_type: str
    machine_id: int
    machine_name: str
    severity: str
    message: str
    timestamp: datetime
    metadata: Optional[Dict[str, Any]] = None

# Alert thresholds
class AlertThresholdBase(BaseModel):
    metric: str
    warn_threshold: Optional[float] = None
    critical_threshold: Optional[float] = None
    is_active: Optional[bool] = True

class AlertThresholdCreate(AlertThresholdBase):
    machine_id: int

class AlertThresholdUpdate(BaseModel):
    warn_threshold: Optional[float] = None
    critical_threshold: Optional[float] = None
    is_active: Optional[bool] = None

class AlertThresholdResponse(AlertThresholdBase):
    id: int
    machine_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
