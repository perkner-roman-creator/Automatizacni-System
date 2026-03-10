from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, JSON, Boolean, Text, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base

class Machine(Base):
    """Machine/Device entity"""
    __tablename__ = "machines"
    
    id = Column(Integer, primary_key=True, index=True)
    machine_code = Column(String(50), unique=True, index=True)
    name = Column(String(100))
    type = Column(String(50))
    location = Column(String(100), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    measurements = relationship("MachineData", back_populates="machine", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="machine", cascade="all, delete-orphan")

class MachineData(Base):
    """Machine measurement/sensor data"""
    __tablename__ = "machine_data"
    
    id = Column(Integer, primary_key=True, index=True)
    machine_id = Column(Integer, ForeignKey("machines.id"), index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    
    # Measurements
    temperature = Column(Float, nullable=True)
    pressure = Column(Float, nullable=True)
    vibration = Column(Float, nullable=True)
    humidity = Column(Float, nullable=True)
    rpm = Column(Float, nullable=True)
    power_consumption = Column(Float, nullable=True)
    
    # Status
    status = Column(String(50), default="running")  # running, idle, error, maintenance
    error_code = Column(String(50), nullable=True)
    error_message = Column(Text, nullable=True)
    
    # Additional data
    metadata_info = Column(JSON, nullable=True)
    
    # Relationships
    machine = relationship("Machine", back_populates="measurements")

class Alert(Base):
    """System alerts and anomalies"""
    __tablename__ = "alerts"
    
    id = Column(Integer, primary_key=True, index=True)
    machine_id = Column(Integer, ForeignKey("machines.id"), index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    
    # Alert details
    alert_type = Column(String(50), index=True)  # temperature, pressure, vibration, anomaly, error
    severity = Column(String(20))  # critical, warning, info
    title = Column(String(200))
    description = Column(Text)
    
    # Status
    is_resolved = Column(Boolean, default=False)
    resolved_at = Column(DateTime, nullable=True)
    resolved_by = Column(String(100), nullable=True)
    
    # Relationships
    machine = relationship("Machine", back_populates="alerts")

class ETLJob(Base):
    """ETL job execution log"""
    __tablename__ = "etl_jobs"
    
    id = Column(Integer, primary_key=True, index=True)
    job_name = Column(String(100), index=True)
    job_type = Column(String(50))  # extract, transform, load, sync
    status = Column(String(20))  # running, success, failed
    
    # Timing
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    
    # Details
    records_processed = Column(Integer, default=0)
    records_failed = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    
    # Metadata
    metadata_info = Column(JSON, nullable=True)

class IntegrationLog(Base):
    """Integration with Mini-MES and other systems"""
    __tablename__ = "integration_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    integration_type = Column(String(100))  # minimes_sync, data_export, webhook
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    
    # Request/Response
    request_data = Column(JSON, nullable=True)
    response_data = Column(JSON, nullable=True)
    status_code = Column(Integer, nullable=True)
    
    # Status
    is_success = Column(Boolean)
    error_message = Column(Text, nullable=True)

class AnomalyDetection(Base):
    """Anomaly detection results"""
    __tablename__ = "anomaly_detection"
    
    id = Column(Integer, primary_key=True, index=True)
    machine_id = Column(Integer, ForeignKey("machines.id"), index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    
    # Anomaly info
    anomaly_type = Column(String(50))  # statistical, threshold, pattern
    confidence = Column(Float)  # 0.0 - 1.0
    description = Column(Text)
    
    # Data
    actual_value = Column(Float, nullable=True)
    expected_value = Column(Float, nullable=True)
    deviation = Column(Float, nullable=True)
    
    # Status
    is_investigated = Column(Boolean, default=False)
    notes = Column(Text, nullable=True)


class AlertThreshold(Base):
    """Per-metric alert thresholds per machine"""
    __tablename__ = "alert_thresholds"

    id = Column(Integer, primary_key=True, index=True)
    machine_id = Column(Integer, ForeignKey("machines.id"), index=True)
    metric = Column(String(50), index=True)  # temperature, pressure, vibration
    warn_threshold = Column(Float, nullable=True)
    critical_threshold = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=True)

    machine = relationship("Machine")


class AuditLog(Base):
    """Audit log for user management actions"""
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor_id = Column(Integer, index=True, nullable=True)
    actor_username = Column(String(100), nullable=True)
    target_user_id = Column(Integer, index=True, nullable=True)
    action = Column(String(50), index=True)  # create_user, update_user, delete_user
    detail = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


# ============================================================================
# MES (Manufacturing Execution System) Models
# ============================================================================

class WorkOrder(Base):
    """Výrobní zakázka / Work Order"""
    __tablename__ = "work_orders"
    
    id = Column(Integer, primary_key=True, index=True)
    order_number = Column(String(50), unique=True, index=True)
    product_name = Column(String(200))
    product_code = Column(String(100), index=True)
    
    # Quantities
    target_quantity = Column(Integer)
    produced_quantity = Column(Integer, default=0)
    rejected_quantity = Column(Integer, default=0)
    
    # Status
    status = Column(String(50), default="planned")  # planned, in_progress, paused, completed, cancelled
    priority = Column(Integer, default=5)  # 1-10, higher = more important
    
    # Machine assignment
    machine_id = Column(Integer, ForeignKey("machines.id"), index=True, nullable=True)
    
    # Timing
    planned_start = Column(DateTime, nullable=True)
    planned_end = Column(DateTime, nullable=True)
    actual_start = Column(DateTime, nullable=True)
    actual_end = Column(DateTime, nullable=True)
    
    # Metadata
    customer = Column(String(200), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    machine = relationship("Machine")
    operations = relationship("ProductionOperation", back_populates="work_order", cascade="all, delete-orphan")
    production_logs = relationship("ProductionLog", back_populates="work_order", cascade="all, delete-orphan")
    quality_checks = relationship("QualityCheck", back_populates="work_order", cascade="all, delete-orphan")


class ProductionOperation(Base):
    """Výrobní operace v rámci zakázky"""
    __tablename__ = "production_operations"
    
    id = Column(Integer, primary_key=True, index=True)
    work_order_id = Column(Integer, ForeignKey("work_orders.id"), index=True)
    operation_code = Column(String(50), index=True)
    operation_name = Column(String(200))
    sequence = Column(Integer)  # pořadí operace
    
    # Status
    status = Column(String(50), default="pending")  # pending, in_progress, completed, failed
    
    # Timing
    planned_duration_minutes = Column(Integer, nullable=True)
    actual_duration_minutes = Column(Integer, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    
    # Details
    operator = Column(String(100), nullable=True)
    notes = Column(Text, nullable=True)
    
    # Relationships
    work_order = relationship("WorkOrder", back_populates="operations")


class ProductionLog(Base):
    """Průběžný záznam výroby (každá vyrobená jednotka)"""
    __tablename__ = "production_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    work_order_id = Column(Integer, ForeignKey("work_orders.id"), index=True)
    machine_id = Column(Integer, ForeignKey("machines.id"), index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    
    # Production data
    quantity = Column(Integer, default=1)
    is_good = Column(Boolean, default=True)
    defect_type = Column(String(100), nullable=True)
    scrap_reason = Column(String(200), nullable=True)
    
    # Operator
    operator = Column(String(100), nullable=True)
    shift = Column(String(50), nullable=True)
    
    # Relationships
    work_order = relationship("WorkOrder", back_populates="production_logs")
    machine = relationship("Machine")


class QualityCheck(Base):
    """Kontrola kvality"""
    __tablename__ = "quality_checks"
    
    id = Column(Integer, primary_key=True, index=True)
    work_order_id = Column(Integer, ForeignKey("work_orders.id"), index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    
    # Check details
    check_type = Column(String(50))  # incoming, in_process, final
    inspector = Column(String(100))
    
    # Results
    status = Column(String(50))  # passed, failed, conditional
    sample_size = Column(Integer, nullable=True)
    defects_found = Column(Integer, default=0)
    
    # Measurements (JSON pro flexibilitu)
    measurements = Column(JSON, nullable=True)  # {"dimension_a": 10.5, "weight": 250}
    
    # Notes
    notes = Column(Text, nullable=True)
    corrective_actions = Column(Text, nullable=True)
    
    # Relationships
    work_order = relationship("WorkOrder", back_populates="quality_checks")


class Material(Base):
    """Materiál / Surovin"""
    __tablename__ = "materials"
    
    id = Column(Integer, primary_key=True, index=True)
    material_code = Column(String(50), unique=True, index=True)
    material_name = Column(String(200))
    material_type = Column(String(50))  # raw_material, component, packaging
    
    # Inventory
    unit = Column(String(20))  # kg, pcs, m, l
    current_stock = Column(Float, default=0)
    min_stock = Column(Float, default=0)
    max_stock = Column(Float, nullable=True)
    
    # Cost
    unit_cost = Column(Float, nullable=True)
    
    # Supplier info
    supplier = Column(String(200), nullable=True)
    supplier_code = Column(String(100), nullable=True)
    
    # Metadata
    location = Column(String(100), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    transactions = relationship("MaterialTransaction", back_populates="material", cascade="all, delete-orphan")


class MaterialTransaction(Base):
    """Pohyb materiálu (příjem, výdej, převod)"""
    __tablename__ = "material_transactions"
    
    id = Column(Integer, primary_key=True, index=True)
    material_id = Column(Integer, ForeignKey("materials.id"), index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    
    # Transaction details
    transaction_type = Column(String(50), index=True)  # receipt, issue, transfer, adjustment
    quantity = Column(Float)
    unit = Column(String(20))
    
    # References
    work_order_id = Column(Integer, ForeignKey("work_orders.id"), nullable=True, index=True)
    reference_number = Column(String(100), nullable=True)
    
    # Location
    from_location = Column(String(100), nullable=True)
    to_location = Column(String(100), nullable=True)
    
    # User
    user = Column(String(100), nullable=True)
    notes = Column(Text, nullable=True)
    
    # Relationships
    material = relationship("Material", back_populates="transactions")
    work_order = relationship("WorkOrder")


class OEEMetric(Base):
    """OEE (Overall Equipment Effectiveness) metriky"""
    __tablename__ = "oee_metrics"
    
    id = Column(Integer, primary_key=True, index=True)
    machine_id = Column(Integer, ForeignKey("machines.id"), index=True)
    date = Column(DateTime, index=True)
    shift = Column(String(50), nullable=True)
    
    # Time components (in minutes)
    planned_production_time = Column(Integer)  # Plánovaný čas výroby
    downtime = Column(Integer, default=0)
    operating_time = Column(Integer)  # Skutečný provozní čas
    
    # Performance
    ideal_cycle_time = Column(Float)  # Ideální čas na jednotku (sekundy)
    total_count = Column(Integer)  # Celkový počet vyrobených kusů
    good_count = Column(Integer)  # Počet dobrých kusů
    reject_count = Column(Integer)  # Počet zmetků
    
    # OEE Calculations (0.0 - 1.0)
    availability = Column(Float)  # operating_time / planned_production_time
    performance = Column(Float)  # (ideal_cycle_time * total_count) / operating_time
    quality = Column(Float)  # good_count / total_count
    oee = Column(Float)  # availability * performance * quality
    
    # Metadata
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    machine = relationship("Machine")


class ProductionPlan(Base):
    """Plán výroby"""
    __tablename__ = "production_plans"

    id = Column(Integer, primary_key=True, index=True)
    plan_code = Column(String(50), unique=True, index=True)
    product_name = Column(String(200))
    product_code = Column(String(100), index=True)
    target_quantity = Column(Integer)
    status = Column(String(50), default="planned")  # planned, released, in_progress, completed
    priority = Column(Integer, default=5)
    machine_id = Column(Integer, ForeignKey("machines.id"), index=True, nullable=True)
    planned_start = Column(DateTime, nullable=True)
    planned_end = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    machine = relationship("Machine")


class MaintenanceTask(Base):
    """Údržbový úkol"""
    __tablename__ = "maintenance_tasks"

    id = Column(Integer, primary_key=True, index=True)
    machine_id = Column(Integer, ForeignKey("machines.id"), index=True)
    task_type = Column(String(50))  # preventive, corrective, inspection
    status = Column(String(50), default="planned")  # planned, in_progress, completed, cancelled
    scheduled_at = Column(DateTime, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    assigned_to = Column(String(100), nullable=True)
    description = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    machine = relationship("Machine")


