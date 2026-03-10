from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, JSON, Boolean, Text, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base

class WebhookConfig(Base):
    """Webhook configuration"""
    __tablename__ = "webhook_configs"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100))
    url = Column(String(500))
    secret = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True)
    event_types = Column(JSON)  # ["alert_created", "machine_offline", etc]
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)

class WebhookDelivery(Base):
    """Webhook delivery log"""
    __tablename__ = "webhook_deliveries"
    
    id = Column(Integer, primary_key=True, index=True)
    webhook_id = Column(Integer, ForeignKey("webhook_configs.id"))
    event_type = Column(String(50))
    payload = Column(JSON)
    response_status = Column(Integer, nullable=True)
    response_body = Column(Text, nullable=True)
    is_success = Column(Boolean)
    error_message = Column(Text, nullable=True)
    delivered_at = Column(DateTime, default=datetime.utcnow)
    
    webhook = relationship("WebhookConfig")

class MaintenanceSchedule(Base):
    """Planned maintenance schedule"""
    __tablename__ = "maintenance_schedules"
    
    id = Column(Integer, primary_key=True, index=True)
    machine_id = Column(Integer, ForeignKey("machines.id"))
    title = Column(String(200))
    description = Column(Text, nullable=True)
    scheduled_date = Column(DateTime)
    completed_date = Column(DateTime, nullable=True)
    is_completed = Column(Boolean, default=False)
    performed_by = Column(String(100), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    machine = relationship("Machine")
