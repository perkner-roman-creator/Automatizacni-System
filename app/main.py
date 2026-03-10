from fastapi import FastAPI, Depends, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import text
from datetime import datetime, timedelta
import logging
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import API_TITLE, API_VERSION, DEBUG
from app.database import init_db, get_db
from app.scheduler import init_scheduler, stop_scheduler
from app.services import DataService, ETLService, AnomalyService, IntegrationService, ExportService
from app.models import AuditLog
from app.schemas import (
    MachineCreate, MachineUpdate, MachineResponse, MachineDataCreate, MachineDataResponse,
    AlertCreate, AlertResponse, ETLJobResponse, MachineStatistics, HealthCheck,
    IntegrationSyncRequest, IntegrationSyncResponse, WebhookNotification,
    AlertThresholdCreate, AlertThresholdResponse, AlertThresholdUpdate
)
from app.integration import MinimesClient, SyncService
from app.auth import create_access_token, get_password_hash, verify_password, require_auth, require_admin
from app.user_models import User, UserCreate, UserLogin, UserResponse, Token
from app.middleware import IdempotencyMiddleware
from app.mes_routes import router as mes_router

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize rate limiter
limiter = Limiter(key_func=get_remote_address)

# Initialize FastAPI
app = FastAPI(
    title=API_TITLE,
    version=API_VERSION,
    debug=DEBUG
)

# Add rate limiter to app
app.state.limiter = limiter

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Idempotency Middleware
app.add_middleware(IdempotencyMiddleware, ttl_hours=24)

# Include MES Router
app.include_router(mes_router)

# Initialize database and scheduler on startup
@app.on_event("startup")
async def startup_event():
    """Initialize application"""
    logger.info("Starting application...")
    init_db()
    init_scheduler()
    logger.info("Application started successfully")

@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("Shutting down application...")
    stop_scheduler()
    logger.info("Application shut down")

# ==================== Authentication ====================

@app.post("/api/auth/register", response_model=UserResponse)
async def register(user: UserCreate, request: Request, db: Session = Depends(get_db)):
    """Register a new user"""
    # Check if user exists
    existing_user = db.query(User).filter(
        (User.username == user.username) | (User.email == user.email)
    ).first()
    
    if existing_user:
        raise HTTPException(status_code=400, detail="Username or email already registered")
    
    # Create new user
    db_user = User(
        username=user.username,
        email=user.email,
        hashed_password=get_password_hash(user.password),
        full_name=user.full_name
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

@app.post("/api/auth/login", response_model=Token)
async def login(request: Request, form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Login and get access token"""
    user = db.query(User).filter(User.username == form_data.username).first()
    
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=401,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Mark all users inactive, then activate the current one
    db.query(User).update({User.is_active: False})
    user.is_active = True
    user.last_login = datetime.utcnow()
    db.commit()
    
    # Create access token
    access_token = create_access_token(
        data={"sub": user.username, "user_id": user.id}
    )
    
    return {"access_token": access_token, "token_type": "bearer"}

@app.post("/api/auth/logout")
async def logout(request: Request, current_user: dict = Depends(require_auth), db: Session = Depends(get_db)):
    """Logout current user"""
    user = db.query(User).filter(User.username == current_user["username"]).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = False
    db.commit()
    return {"detail": "Logged out"}

@app.get("/api/auth/me", response_model=UserResponse)
async def get_me(request: Request, current_user: dict = Depends(require_auth), db: Session = Depends(get_db)):
    """Get current user info"""
    user = db.query(User).filter(User.username == current_user["username"]).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user

# ==================== User Management ====================

@app.get("/api/users", response_model=list[UserResponse])
async def list_users(request: Request, current_user: dict = Depends(require_auth), db: Session = Depends(get_db)):
    """List all users (auth required)"""
    users = db.query(User).all()
    return users

@app.post("/api/users", response_model=UserResponse)
async def create_user(request: Request, user_data: UserCreate, current_user: dict = Depends(require_admin), db: Session = Depends(get_db)):
    """Create new user (admin only)"""
    existing = db.query(User).filter(User.username == user_data.username).first()
    if existing:
        raise HTTPException(status_code=400, detail="User already exists")
    
    new_user = User(
        username=user_data.username,
        email=user_data.email,
        full_name=user_data.full_name,
        hashed_password=get_password_hash(user_data.password),
        is_active=True,
        is_admin=user_data.is_admin or False
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    DataService.log_user_audit(db, current_user, new_user.id, "create_user", f"Vytvořen uživatel {new_user.username}")
    return new_user

@app.patch("/api/users/{user_id}", response_model=UserResponse)
async def update_user(request: Request, user_id: int, user_data: dict, current_user: dict = Depends(require_admin), db: Session = Depends(get_db)):
    """Update user (admin only)"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    if "full_name" in user_data:
        user.full_name = user_data["full_name"]
    if "email" in user_data:
        user.email = user_data["email"]
    if "is_active" in user_data:
        user.is_active = user_data["is_active"]
    if "is_admin" in user_data:
        user.is_admin = user_data["is_admin"]
    if "password" in user_data:
        user.hashed_password = get_password_hash(user_data["password"])
    
    db.commit()
    db.refresh(user)
    DataService.log_user_audit(db, current_user, user.id, "update_user", f"Upraven uživatel {user.username}")
    return user

@app.delete("/api/users/{user_id}")
async def delete_user(request: Request, user_id: int, current_user: dict = Depends(require_admin), db: Session = Depends(get_db)):
    """Delete user (admin only)"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    if user.id == current_user["user_id"]:
        raise HTTPException(status_code=400, detail="Cannot delete yourself")
    
    db.delete(user)
    db.commit()
    DataService.log_user_audit(db, current_user, user.id, "delete_user", f"Smazán uživatel {user.username}")
    return {"detail": "User deleted"}


# ==================== Audit Logs ====================

@app.get("/api/audit/logs")
@limiter.limit("60/minute")
async def list_audit_logs(request: Request, current_user: dict = Depends(require_admin), db: Session = Depends(get_db)):
    """List audit logs for user management (admin only)"""
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(200).all()
    return [
        {
            "id": log.id,
            "actor_id": log.actor_id,
            "actor_username": log.actor_username,
            "target_user_id": log.target_user_id,
            "action": log.action,
            "detail": log.detail,
            "created_at": log.created_at
        }
        for log in logs
    ]

# ==================== Health Check ====================

@app.get("/health", response_model=HealthCheck)
@limiter.limit("120/minute")
async def health_check(request: Request, db: Session = Depends(get_db)):
    """Health check endpoint"""
    try:
        # Test database
        db.execute(text("SELECT 1"))
        db_status = "healthy"
    except:
        db_status = "unhealthy"
    
    # Check scheduler
    from app.scheduler import scheduler
    scheduler_status = "running" if scheduler.running else "stopped"
    
    # Check simulator
    from app.config import SIMULATOR_ENABLED
    simulator_status = "enabled" if SIMULATOR_ENABLED else "disabled"
    
    return HealthCheck(
        status="healthy" if db_status == "healthy" else "degraded",
        timestamp=datetime.utcnow(),
        database=db_status,
        scheduler=scheduler_status,
        simulator=simulator_status
    )

# ==================== Machines ====================

@app.post("/api/machines", response_model=MachineResponse)
@limiter.limit("30/minute")
async def create_machine(machine: MachineCreate, request: Request, db: Session = Depends(get_db), current_user: dict = Depends(require_admin)):
    """Create a new machine"""
    db_machine = DataService.create_machine(
        db, machine.machine_code, machine.name, machine.type, machine.location
    )
    return db_machine

@app.get("/api/machines", response_model=list[MachineResponse])
@limiter.limit("120/minute")
async def list_machines(request: Request, db: Session = Depends(get_db)):
    """List all machines"""
    machines = DataService.get_all_machines(db)
    return machines

@app.get("/api/machines/{machine_id}", response_model=MachineResponse)
@limiter.limit("120/minute")
async def get_machine(machine_id: int, request: Request, db: Session = Depends(get_db)):
    """Get machine details"""
    machine = DataService.get_machine(db, machine_id)
    if not machine:
        raise HTTPException(status_code=404, detail="Machine not found")
    return machine

# ==================== Machine Data ====================

@app.post("/api/machine-data", response_model=MachineDataResponse)
@limiter.limit("300/minute")
async def record_data(data: MachineDataCreate, request: Request, db: Session = Depends(get_db)):
    """Record machine sensor data"""
    machine = DataService.get_machine(db, data.machine_id)
    if not machine:
        raise HTTPException(status_code=404, detail="Machine not found")
    
    recorded = DataService.record_machine_data(db, data.machine_id, data)
    return recorded

@app.get("/api/machines/{machine_id}/data", response_model=list[MachineDataResponse])
@limiter.limit("180/minute")
async def get_machine_data(
    machine_id: int,
    request: Request,
    hours: int = Query(24, ge=1, le=720),
    db: Session = Depends(get_db)
):
    """Get machine data for last N hours"""
    machine = DataService.get_machine(db, machine_id)
    if not machine:
        raise HTTPException(status_code=404, detail="Machine not found")
    
    data = DataService.get_machine_data(db, machine_id, hours)
    return data

# ==================== Statistics ====================

@app.get("/api/machines/{machine_id}/statistics", response_model=MachineStatistics)
@limiter.limit("120/minute")
async def get_statistics(
    machine_id: int,
    request: Request,
    hours: int = Query(24, ge=1, le=720),
    db: Session = Depends(get_db)
):
    """Get machine statistics"""
    try:
        stats = DataService.get_machine_statistics(db, machine_id, hours)
        return stats
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

# ==================== Alerts ====================

@app.post("/api/alerts", response_model=AlertResponse)
@limiter.limit("60/minute")
async def create_alert(alert: AlertCreate, request: Request, db: Session = Depends(get_db)):
    """Create an alert"""
    machine = DataService.get_machine(db, alert.machine_id)
    if not machine:
        raise HTTPException(status_code=404, detail="Machine not found")
    
    created = DataService.create_alert(db, alert)
    return created

@app.get("/api/alerts", response_model=list[AlertResponse])
@limiter.limit("120/minute")
async def get_active_alerts(request: Request, db: Session = Depends(get_db), machine_id: int | None = None):
    """Get active (unresolved) alerts, optional filter by machine_id"""
    alerts = DataService.get_active_alerts(db)
    if machine_id is not None:
        alerts = [a for a in alerts if int(a.machine_id) == int(machine_id)]
    return alerts

# ==================== Alert Resolution ====================

@app.patch("/api/alerts/{alert_id}/resolve", response_model=AlertResponse)
@limiter.limit("60/minute")
async def resolve_alert(alert_id: int, request: Request, db: Session = Depends(get_db)):
    """Mark an alert as resolved"""
    try:
        alert = DataService.resolve_alert(db, alert_id)
        return alert
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

# ==================== Thresholds ====================

@app.get("/api/machines/{machine_id}/thresholds", response_model=list[AlertThresholdResponse])
@limiter.limit("120/minute")
async def get_machine_thresholds(machine_id: int, request: Request, db: Session = Depends(get_db)):
    """List thresholds for a machine"""
    machine = DataService.get_machine(db, machine_id)
    if not machine:
        raise HTTPException(status_code=404, detail="Machine not found")
    thresholds = DataService.get_thresholds(db, machine_id)
    return thresholds

@app.post("/api/thresholds", response_model=AlertThresholdResponse)
@limiter.limit("30/minute")
async def create_threshold(payload: AlertThresholdCreate, request: Request, db: Session = Depends(get_db), current_user: dict = Depends(require_admin)):
    """Create or update threshold for a metric"""
    machine = DataService.get_machine(db, payload.machine_id)
    if not machine:
        raise HTTPException(status_code=404, detail="Machine not found")
    threshold = DataService.upsert_threshold(db, payload)
    return threshold

@app.patch("/api/thresholds/{threshold_id}", response_model=AlertThresholdResponse)
@limiter.limit("30/minute")
async def update_threshold(threshold_id: int, payload: AlertThresholdUpdate, request: Request, db: Session = Depends(get_db), current_user: dict = Depends(require_admin)):
    """Update existing threshold"""
    try:
        threshold = DataService.update_threshold(db, threshold_id, payload)
        return threshold
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@app.delete("/api/thresholds/{threshold_id}")
@limiter.limit("30/minute")
async def delete_threshold(threshold_id: int, request: Request, db: Session = Depends(get_db), current_user: dict = Depends(require_admin)):
    """Delete threshold"""
    deleted = DataService.delete_threshold(db, threshold_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Threshold not found")
    return {"status": "deleted", "id": threshold_id}

# ==================== Anomaly Detection ====================

@app.get("/api/anomalies")
@limiter.limit("120/minute")
async def get_anomalies(
    request: Request,
    machine_id: int = Query(None),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db)
):
    """Get detected anomalies"""
    anomalies = AnomalyService.get_anomalies(db, machine_id, limit)
    return [
        {
            "id": a.id,
            "machine_id": a.machine_id,
            "timestamp": a.timestamp,
            "type": a.anomaly_type,
            "confidence": a.confidence,
            "description": a.description,
            "actual_value": a.actual_value,
            "expected_value": a.expected_value,
            "deviation": a.deviation
        } for a in anomalies
    ]

# ==================== ETL Jobs ====================

@app.get("/api/etl-jobs", response_model=list[ETLJobResponse])
@limiter.limit("60/minute")
async def get_etl_jobs(
    request: Request,
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db)
):
    """Get ETL job execution logs"""
    jobs = ETLService.get_etl_jobs(db, limit)
    return jobs

# ==================== Dead Letter Queue ====================

@app.get("/api/dlq/messages")
@limiter.limit("60/minute")
async def get_dlq_messages(
    request: Request,
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db)
):
    """Get messages from dead letter queue"""
    from app.retry import DeadLetterQueue
    messages = db.query(DeadLetterQueue).filter(
        DeadLetterQueue.is_resolved == False
    ).order_by(DeadLetterQueue.created_at.desc()).limit(limit).all()
    
    return [
        {
            "id": msg.id,
            "message_id": msg.message_id,
            "operation": msg.operation,
            "error_message": msg.error_message,
            "retry_count": msg.retry_count,
            "max_retries": msg.max_retries,
            "next_retry_at": msg.next_retry_at,
            "created_at": msg.created_at,
            "last_attempt_at": msg.last_attempt_at
        } for msg in messages
    ]

@app.post("/api/dlq/retry/{dlq_id}")
@limiter.limit("30/minute")
async def retry_dlq_message(
    dlq_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_auth)
):
    """Manually retry a message from DLQ"""
    from app.retry import retry_from_dlq, DeadLetterQueue
    
    dlq_entry = db.query(DeadLetterQueue).filter(DeadLetterQueue.id == dlq_id).first()
    if not dlq_entry:
        raise HTTPException(status_code=404, detail="DLQ message not found")
    
    # Mark for immediate retry
    dlq_entry.next_retry_at = datetime.utcnow()
    db.commit()
    
    return {
        "status": "scheduled",
        "message": f"DLQ message {dlq_id} scheduled for retry",
        "dlq_id": dlq_id
    }

@app.delete("/api/dlq/{dlq_id}")
@limiter.limit("30/minute")
async def delete_dlq_message(
    dlq_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_auth)
):
    """Mark a DLQ message as resolved"""
    from app.retry import DeadLetterQueue
    
    dlq_entry = db.query(DeadLetterQueue).filter(DeadLetterQueue.id == dlq_id).first()
    if not dlq_entry:
        raise HTTPException(status_code=404, detail="DLQ message not found")
    
    dlq_entry.is_resolved = True
    dlq_entry.resolved_at = datetime.utcnow()
    db.commit()
    
    return {"status": "resolved", "dlq_id": dlq_id}

# ==================== Integration ====================

@app.post("/api/integration/sync-minimes", response_model=IntegrationSyncResponse)
@limiter.limit("15/minute")
async def sync_minimes(
    payload: IntegrationSyncRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    """Sync data with Mini-MES"""
    try:
        sync_service = SyncService()
        result = sync_service.fetch_and_sync_work_orders(db)
        
        return IntegrationSyncResponse(
            status=str(result.get("status", "unknown")),
            message=str(result.get("message", "")),
            records_synced=result.get("synced_count", 0),
            timestamp=datetime.utcnow()
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/integration/logs")
@limiter.limit("60/minute")
async def get_integration_logs(
    request: Request,
    integration_type: str = Query(None),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db)
):
    """Get integration logs"""
    logs = IntegrationService.get_integration_logs(db, integration_type, limit)
    return [
        {
            "id": log.id,
            "type": log.integration_type,
            "timestamp": log.timestamp,
            "success": log.is_success,
            "status_code": log.status_code,
            "error": log.error_message
        } for log in logs
    ]

# ==================== Export ====================

@app.get("/api/export/machine-data")
@limiter.limit("30/minute")
async def export_machine_data(
    machine_id: int,
    request: Request,
    hours: int = Query(24, ge=1, le=720),
    db: Session = Depends(get_db)
):
    """Export machine data as CSV"""
    try:
        csv_data = ExportService.export_machine_data_to_csv(db, machine_id, hours)
        return {
            "format": "csv",
            "data": csv_data,
            "exported_at": datetime.utcnow()
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@app.get("/api/export/machine-data-pdf")
@limiter.limit("30/minute")
async def export_machine_data_pdf(
    machine_id: int,
    request: Request,
    hours: int = Query(24, ge=1, le=720),
    db: Session = Depends(get_db)
):
    """Export machine data as PDF"""
    try:
        machine = DataService.get_machine(db, machine_id)
        if not machine:
            raise HTTPException(status_code=404, detail=f"Machine {machine_id} not found")
        
        pdf_data = ExportService.export_machine_data_to_pdf(db, machine_id, hours)
        
        filename = f"{machine.name.replace(' ', '_')}_data_{hours}h.pdf"
        
        return StreamingResponse(
            iter([pdf_data]),
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@app.get("/api/reports/daily")
@limiter.limit("30/minute")
async def get_daily_report(
    machine_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Get daily report for a machine"""
    try:
        report = ExportService.generate_daily_report(db, machine_id)
        return report
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

# ==================== Status ====================

@app.get("/api/status")
@limiter.limit("120/minute")
async def get_status(request: Request, db: Session = Depends(get_db)):
    """Get system status"""
    machines = DataService.get_all_machines(db)
    active_alerts = DataService.count_active_alerts(db)
    
    return {
        "timestamp": datetime.utcnow(),
        "total_machines": len(machines),
        "active_alerts": active_alerts,
        "active_machines": sum(1 for m in machines if bool(m.is_active)),
        "system_health": "healthy" if active_alerts == 0 else "warning"
    }

# Root
@app.get("/")
@limiter.limit("240/minute")
async def root(request: Request):
    """API root"""
    return {
        "name": API_TITLE,
        "version": API_VERSION,
        "status": "running"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
