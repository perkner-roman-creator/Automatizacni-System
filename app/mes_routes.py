"""
MES (Manufacturing Execution System) API Routes
Endpointy pro řízení výroby, zakázek, materiálů a OEE metrik
"""
from datetime import datetime, timedelta
from typing import Optional, List
import asyncio
import json
import random
from fastapi import APIRouter, Depends, HTTPException, Query, Header
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, desc

from app.database import get_db, SessionLocal
from app.models import (
    WorkOrder, ProductionOperation, ProductionLog,
    QualityCheck, Material, MaterialTransaction, OEEMetric, Machine,
    ProductionPlan, MaintenanceTask
)
from app.auth import require_admin
from app.mes_schemas import (
    WorkOrderCreate, WorkOrderUpdate, WorkOrderResponse,
    ProductionOperationCreate, ProductionOperationResponse,
    ProductionLogCreate, ProductionLogResponse,
    QualityCheckCreate, QualityCheckResponse,
    MaterialCreate, MaterialUpdate, MaterialResponse,
    MaterialTransactionCreate, MaterialTransactionResponse,
    OEEMetricResponse, OEECalculation,
    ProductionPlanCreate, ProductionPlanUpdate, ProductionPlanResponse,
    MaintenanceTaskCreate, MaintenanceTaskUpdate, MaintenanceTaskResponse
)
from app.auth import get_current_user, decode_access_token
from app.user_models import User

router = APIRouter(prefix="/api/mes", tags=["MES"])

_simulation_tasks: dict[int, asyncio.Task] = {}


def get_current_user_sse(
    token: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None)
):
    """Auth helper for SSE: accepts token in query or Authorization header."""
    raw_token = None
    if token:
        raw_token = token
    elif authorization and authorization.startswith("Bearer "):
        raw_token = authorization.split(" ", 1)[1]

    payload = decode_access_token(raw_token) if raw_token else None
    if payload is None:
        raise HTTPException(status_code=401, detail="Could not validate credentials")

    username = payload.get("sub")
    if not username:
        raise HTTPException(status_code=401, detail="Could not validate credentials")
    return {"username": username, "user_id": payload.get("user_id")}


async def _run_production_simulation(machine_id: int, interval: int) -> None:
    while True:
        db = SessionLocal()
        try:
            work_order = (
                db.query(WorkOrder)
                .filter(
                    and_(
                        WorkOrder.machine_id == machine_id,
                        WorkOrder.status == "in_progress"
                    )
                )
                .order_by(desc(WorkOrder.updated_at))
                .first()
            )

            if not work_order:
                await asyncio.sleep(interval)
                continue

            quantity = random.randint(1, 3)
            is_good = random.random() > 0.05
            db_log = ProductionLog(
                machine_id=machine_id,
                work_order_id=work_order.id,
                quantity=quantity,
                is_good=is_good,
                timestamp=datetime.utcnow()
            )
            db.add(db_log)

            if is_good:
                work_order.produced_quantity += quantity  # type: ignore
            else:
                work_order.rejected_quantity += quantity  # type: ignore
            work_order.updated_at = datetime.utcnow()  # type: ignore

            if work_order.target_quantity and work_order.produced_quantity >= work_order.target_quantity:  # type: ignore
                work_order.status = "completed"  # type: ignore
                work_order.actual_end = datetime.utcnow()  # type: ignore
                work_order.updated_at = datetime.utcnow()  # type: ignore

            db.commit()
        finally:
            db.close()

        await asyncio.sleep(interval)


# ============================================================================
# WORK ORDERS (Výrobní zakázky)
# ============================================================================

@router.post("/work-orders", response_model=WorkOrderResponse)
def create_work_order(
    work_order: WorkOrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Vytvoření nové výrobní zakázky"""
    db_work_order = WorkOrder(**work_order.dict())
    db.add(db_work_order)
    db.commit()
    db.refresh(db_work_order)
    return db_work_order


@router.get("/work-orders", response_model=List[WorkOrderResponse])
def get_work_orders(
    status: Optional[str] = None,
    machine_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Seznam výrobních zakázek"""
    query = db.query(WorkOrder)
    
    if status:
        query = query.filter(WorkOrder.status == status)
    if machine_id:
        query = query.filter(WorkOrder.machine_id == machine_id)
    
    return query.order_by(desc(WorkOrder.created_at)).offset(skip).limit(limit).all()


@router.get("/work-orders/{order_id}", response_model=WorkOrderResponse)
def get_work_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Detail výrobní zakázky"""
    work_order = db.query(WorkOrder).filter(WorkOrder.id == order_id).first()
    if not work_order:
        raise HTTPException(status_code=404, detail="Work order not found")
    return work_order


@router.put("/work-orders/{order_id}", response_model=WorkOrderResponse)
def update_work_order(
    order_id: int,
    work_order_update: WorkOrderUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Aktualizace výrobní zakázky"""
    work_order = db.query(WorkOrder).filter(WorkOrder.id == order_id).first()
    if not work_order:
        raise HTTPException(status_code=404, detail="Work order not found")
    
    for key, value in work_order_update.dict(exclude_unset=True).items():
        setattr(work_order, key, value)
    
    work_order.updated_at = datetime.utcnow()  # type: ignore
    db.commit()
    db.refresh(work_order)
    return work_order


@router.post("/work-orders/{order_id}/start")
def start_work_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Spuštění výrobní zakázky"""
    work_order = db.query(WorkOrder).filter(WorkOrder.id == order_id).first()
    if not work_order:
        raise HTTPException(status_code=404, detail="Work order not found")
    
    work_order.status = "in_progress"  # type: ignore
    work_order.actual_start = datetime.utcnow()  # type: ignore
    work_order.updated_at = datetime.utcnow()  # type: ignore
    db.commit()
    
    return {"message": "Work order started", "order_id": order_id}


@router.post("/work-orders/{order_id}/complete")
def complete_work_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Dokončení výrobní zakázky"""
    work_order = db.query(WorkOrder).filter(WorkOrder.id == order_id).first()
    if not work_order:
        raise HTTPException(status_code=404, detail="Work order not found")
    
    work_order.status = "completed"  # type: ignore
    work_order.actual_end = datetime.utcnow()  # type: ignore
    work_order.updated_at = datetime.utcnow()  # type: ignore
    db.commit()
    
    return {"message": "Work order completed", "order_id": order_id}


# ============================================================================
# PRODUCTION LOGS (Záznamy výroby)
# ============================================================================

@router.post("/production-logs", response_model=ProductionLogResponse)
def create_production_log(
    log: ProductionLogCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Záznam vyrobené jednotky"""
    db_log = ProductionLog(**log.dict())
    db.add(db_log)
    
    # Aktualizace work order quantity
    work_order = db.query(WorkOrder).filter(WorkOrder.id == log.work_order_id).first()
    if work_order:
        if log.is_good:
            work_order.produced_quantity += log.quantity  # type: ignore
        else:
            work_order.rejected_quantity += log.quantity  # type: ignore
        work_order.updated_at = datetime.utcnow()  # type: ignore
    
    db.commit()
    db.refresh(db_log)
    return db_log


@router.get("/production-logs", response_model=List[ProductionLogResponse])
def get_production_logs(
    work_order_id: Optional[int] = None,
    machine_id: Optional[int] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Seznam záznamů výroby"""
    query = db.query(ProductionLog)
    
    if work_order_id:
        query = query.filter(ProductionLog.work_order_id == work_order_id)
    if machine_id:
        query = query.filter(ProductionLog.machine_id == machine_id)
    if start_date:
        query = query.filter(ProductionLog.timestamp >= start_date)
    if end_date:
        query = query.filter(ProductionLog.timestamp <= end_date)
    
    return query.order_by(desc(ProductionLog.timestamp)).offset(skip).limit(limit).all()


# ============================================================================
# PRODUCTION PLANNING
# ============================================================================

@router.post("/production-plans", response_model=ProductionPlanResponse)
def create_production_plan(
    plan: ProductionPlanCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    db_plan = ProductionPlan(**plan.dict())
    db.add(db_plan)
    db.commit()
    db.refresh(db_plan)
    return db_plan


@router.get("/production-plans", response_model=List[ProductionPlanResponse])
def get_production_plans(
    status: Optional[str] = None,
    machine_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(ProductionPlan)
    if status:
        query = query.filter(ProductionPlan.status == status)
    if machine_id:
        query = query.filter(ProductionPlan.machine_id == machine_id)
    return query.order_by(desc(ProductionPlan.created_at)).offset(skip).limit(limit).all()


@router.put("/production-plans/{plan_id}", response_model=ProductionPlanResponse)
def update_production_plan(
    plan_id: int,
    plan_update: ProductionPlanUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    plan = db.query(ProductionPlan).filter(ProductionPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Production plan not found")

    for key, value in plan_update.dict(exclude_unset=True).items():
        setattr(plan, key, value)

    plan.updated_at = datetime.utcnow()  # type: ignore
    db.commit()
    db.refresh(plan)
    return plan


# ============================================================================
# MAINTENANCE TASKS
# ============================================================================

@router.post("/maintenance-tasks", response_model=MaintenanceTaskResponse)
def create_maintenance_task(
    task: MaintenanceTaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    db_task = MaintenanceTask(**task.dict())
    db.add(db_task)
    db.commit()
    db.refresh(db_task)
    return db_task


@router.get("/maintenance-tasks", response_model=List[MaintenanceTaskResponse])
def get_maintenance_tasks(
    status: Optional[str] = None,
    machine_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(MaintenanceTask)
    if status:
        query = query.filter(MaintenanceTask.status == status)
    if machine_id:
        query = query.filter(MaintenanceTask.machine_id == machine_id)
    return query.order_by(desc(MaintenanceTask.created_at)).offset(skip).limit(limit).all()


@router.put("/maintenance-tasks/{task_id}", response_model=MaintenanceTaskResponse)
def update_maintenance_task(
    task_id: int,
    task_update: MaintenanceTaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    task = db.query(MaintenanceTask).filter(MaintenanceTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Maintenance task not found")

    for key, value in task_update.dict(exclude_unset=True).items():
        setattr(task, key, value)

    task.updated_at = datetime.utcnow()  # type: ignore
    db.commit()
    db.refresh(task)
    return task


@router.get("/machines/{machine_id}/live")
async def stream_machine_live(
    machine_id: int,
    hours: int = 1,
    interval: int = 5,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_sse)
):
    """Stream live production metrics for a machine (SSE)."""
    async def event_generator():
        while True:
            since = datetime.utcnow() - timedelta(hours=hours)
            logs = db.query(ProductionLog).filter(
                and_(
                    ProductionLog.machine_id == machine_id,
                    ProductionLog.timestamp >= since
                )
            ).order_by(ProductionLog.timestamp).all()

            order_query = db.query(WorkOrder).filter(WorkOrder.machine_id == machine_id)
            active_order = (
                order_query.filter(WorkOrder.status == "in_progress")
                .order_by(desc(WorkOrder.updated_at))
                .first()
            )
            latest_order = order_query.order_by(desc(WorkOrder.updated_at)).first()
            current_order = active_order or latest_order

            produced = sum(log.quantity for log in logs)
            good = sum(log.quantity for log in logs if log.is_good)
            rejects = produced - good
            last_ts = logs[-1].timestamp.isoformat() if logs else None

            payload = {
                "produced": produced,
                "good": good,
                "rejects": rejects,
                "quality_rate": (good / produced) if produced > 0 else 0,
                "last_production_at": last_ts,
                "work_order": {
                    "id": current_order.id,
                    "order_number": current_order.order_number,
                    "product_name": current_order.product_name,
                    "produced_quantity": current_order.produced_quantity,
                    "target_quantity": current_order.target_quantity,
                    "rejected_quantity": current_order.rejected_quantity,
                    "status": current_order.status,
                    "priority": current_order.priority,
                    "planned_end": current_order.planned_end.isoformat() if current_order.planned_end else None
                } if current_order else None
            }

            yield f"data: {json.dumps(payload)}\n\n"
            await asyncio.sleep(interval)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/machines/{machine_id}/simulate/status")
def get_simulation_status(
    machine_id: int,
    current_user: User = Depends(get_current_user)
):
    task = _simulation_tasks.get(machine_id)
    return {"running": bool(task and not task.done())}


@router.post("/machines/{machine_id}/simulate/start")
async def start_simulation(
    machine_id: int,
    interval: int = 5,
    current_user: User = Depends(require_admin)
):
    existing = _simulation_tasks.get(machine_id)
    if existing and not existing.done():
        return {"running": True, "message": "Simulation already running"}

    db = SessionLocal()
    try:
        active_order = (
            db.query(WorkOrder)
            .filter(
                and_(
                    WorkOrder.machine_id == machine_id,
                    WorkOrder.status == "in_progress"
                )
            )
            .order_by(desc(WorkOrder.updated_at))
            .first()
        )
        if not active_order:
            latest_order = (
                db.query(WorkOrder)
                .filter(WorkOrder.machine_id == machine_id)
                .order_by(desc(WorkOrder.updated_at))
                .first()
            )
            if not latest_order:
                raise HTTPException(status_code=400, detail="No work order for this machine")
            latest_order.status = "in_progress"  # type: ignore
            if not latest_order.actual_start:
                latest_order.actual_start = datetime.utcnow()  # type: ignore
            latest_order.updated_at = datetime.utcnow()  # type: ignore
            db.commit()
    finally:
        db.close()

    loop = asyncio.get_running_loop()
    task = loop.create_task(_run_production_simulation(machine_id, interval))
    _simulation_tasks[machine_id] = task
    return {"running": True, "message": "Simulation started"}


@router.post("/machines/{machine_id}/simulate/stop")
def stop_simulation(
    machine_id: int,
    current_user: User = Depends(require_admin)
):
    task = _simulation_tasks.get(machine_id)
    if task and not task.done():
        task.cancel()
        return {"running": False, "message": "Simulation stopped"}
    return {"running": False, "message": "Simulation not running"}


# ============================================================================
# QUALITY CHECKS (Kontroly kvality)
# ============================================================================

@router.post("/quality-checks", response_model=QualityCheckResponse)
def create_quality_check(
    quality_check: QualityCheckCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Záznam kontroly kvality"""
    db_check = QualityCheck(**quality_check.dict())
    db.add(db_check)
    db.commit()
    db.refresh(db_check)
    return db_check


@router.get("/quality-checks", response_model=List[QualityCheckResponse])
def get_quality_checks(
    work_order_id: Optional[int] = None,
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Seznam kontrol kvality"""
    query = db.query(QualityCheck)
    
    if work_order_id:
        query = query.filter(QualityCheck.work_order_id == work_order_id)
    if status:
        query = query.filter(QualityCheck.status == status)
    
    return query.order_by(desc(QualityCheck.timestamp)).offset(skip).limit(limit).all()


# ============================================================================
# MATERIALS (Materiály)
# ============================================================================

@router.post("/materials", response_model=MaterialResponse)
def create_material(
    material: MaterialCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Vytvoření nového materiálu"""
    db_material = Material(**material.dict())
    db.add(db_material)
    db.commit()
    db.refresh(db_material)
    return db_material


@router.get("/materials", response_model=List[MaterialResponse])
def get_materials(
    material_type: Optional[str] = None,
    low_stock: bool = False,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Seznam materiálů"""
    query = db.query(Material).filter(Material.is_active == True)
    
    if material_type:
        query = query.filter(Material.material_type == material_type)
    
    if low_stock:
        query = query.filter(Material.current_stock < Material.min_stock)
    
    return query.offset(skip).limit(limit).all()


@router.get("/materials/{material_id}", response_model=MaterialResponse)
def get_material(
    material_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Detail materiálu"""
    material = db.query(Material).filter(Material.id == material_id).first()
    if not material:
        raise HTTPException(status_code=404, detail="Material not found")
    return material


@router.put("/materials/{material_id}", response_model=MaterialResponse)
def update_material(
    material_id: int,
    material_update: MaterialUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Aktualizace materiálu"""
    material = db.query(Material).filter(Material.id == material_id).first()
    if not material:
        raise HTTPException(status_code=404, detail="Material not found")
    
    for key, value in material_update.dict(exclude_unset=True).items():
        setattr(material, key, value)
    
    db.commit()
    db.refresh(material)
    return material


# ============================================================================
# MATERIAL TRANSACTIONS (Pohyby materiálu)
# ============================================================================

@router.post("/material-transactions", response_model=MaterialTransactionResponse)
def create_material_transaction(
    transaction: MaterialTransactionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Záznam pohybu materiálu"""
    db_transaction = MaterialTransaction(
        **transaction.dict(),
        user=current_user.username
    )
    
    # Aktualizace skladové zásoby
    material = db.query(Material).filter(Material.id == transaction.material_id).first()
    if material:
        if transaction.transaction_type in ["receipt", "adjustment"]:
            if transaction.quantity > 0:
                material.current_stock += transaction.quantity  # type: ignore
        elif transaction.transaction_type == "issue":
            material.current_stock -= transaction.quantity  # type: ignore
    
    db.add(db_transaction)
    db.commit()
    db.refresh(db_transaction)
    return db_transaction


@router.get("/material-transactions", response_model=List[MaterialTransactionResponse])
def get_material_transactions(
    material_id: Optional[int] = None,
    transaction_type: Optional[str] = None,
    work_order_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Seznam pohybů materiálu"""
    query = db.query(MaterialTransaction)
    
    if material_id:
        query = query.filter(MaterialTransaction.material_id == material_id)
    if transaction_type:
        query = query.filter(MaterialTransaction.transaction_type == transaction_type)
    if work_order_id:
        query = query.filter(MaterialTransaction.work_order_id == work_order_id)
    
    return query.order_by(desc(MaterialTransaction.timestamp)).offset(skip).limit(limit).all()


# ============================================================================
# OEE METRICS (OEE metriky)
# ============================================================================

@router.get("/oee/{machine_id}", response_model=List[OEEMetricResponse])
def get_oee_metrics(
    machine_id: int,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    shift: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """OEE metriky pro stroj"""
    query = db.query(OEEMetric).filter(OEEMetric.machine_id == machine_id)
    
    if start_date:
        query = query.filter(OEEMetric.date >= start_date)
    if end_date:
        query = query.filter(OEEMetric.date <= end_date)
    if shift:
        query = query.filter(OEEMetric.shift == shift)
    
    return query.order_by(OEEMetric.date).all()


@router.post("/oee/calculate/{machine_id}", response_model=OEECalculation)
def calculate_oee(
    machine_id: int,
    date: datetime,
    shift: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Vypočítat OEE metriku pro daný den/směnu"""
    
    # Get machine
    machine = db.query(Machine).filter(Machine.id == machine_id).first()
    if not machine:
        raise HTTPException(status_code=404, detail="Machine not found")
    
    # Calculate time range
    start_time = date.replace(hour=0, minute=0, second=0, microsecond=0)
    end_time = start_time + timedelta(days=1)
    
    total_downtime = 0
    
    # Get production logs
    production_logs = db.query(ProductionLog).filter(
        and_(
            ProductionLog.machine_id == machine_id,
            ProductionLog.timestamp >= start_time,
            ProductionLog.timestamp < end_time
        )
    ).all()
    
    total_count = sum([log.quantity for log in production_logs])
    good_count = sum([log.quantity for log in production_logs if bool(log.is_good)])
    reject_count = total_count - good_count
    
    # Constants
    planned_production_time = 480  # 8 hours = 480 minutes
    ideal_cycle_time = 30  # 30 seconds per unit (example)
    
    # Calculate OEE components
    operating_time = planned_production_time - total_downtime
    availability = operating_time / planned_production_time if planned_production_time > 0 else 0
    
    ideal_production_time = (ideal_cycle_time * total_count) / 60  # convert to minutes
    performance = ideal_production_time / operating_time if operating_time > 0 else 0  # type: ignore
    
    quality = good_count / total_count if total_count > 0 else 0  # type: ignore
    
    oee = availability * performance * quality
    
    # Save to database
    oee_metric = OEEMetric(
        machine_id=machine_id,
        date=date,
        shift=shift,
        planned_production_time=planned_production_time,
        downtime=total_downtime,
        operating_time=operating_time,
        ideal_cycle_time=ideal_cycle_time,
        total_count=total_count,
        good_count=good_count,
        reject_count=reject_count,
        availability=availability,
        performance=performance,
        quality=quality,
        oee=oee
    )
    
    db.add(oee_metric)
    db.commit()
    db.refresh(oee_metric)
    
    return OEECalculation(
        machine_id=machine_id,
        date=date,
        shift=shift,
        availability=float(availability),  # type: ignore
        performance=float(performance),  # type: ignore
        quality=float(quality),  # type: ignore
        oee=float(oee),  # type: ignore
        total_count=int(total_count),  # type: ignore
        good_count=int(good_count),  # type: ignore
        reject_count=int(reject_count),  # type: ignore
        downtime_minutes=int(total_downtime)  # type: ignore
    )


# ============================================================================
# DASHBOARD & STATISTICS
# ============================================================================

@router.get("/dashboard/overview")
def get_mes_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """MES Dashboard - přehled"""
    
    # Work orders summary
    total_orders = db.query(WorkOrder).count()
    active_orders = db.query(WorkOrder).filter(WorkOrder.status == "in_progress").count()
    completed_orders = db.query(WorkOrder).filter(WorkOrder.status == "completed").count()
    
    # Production today
    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    production_today = db.query(func.sum(ProductionLog.quantity)).filter(
        ProductionLog.timestamp >= today_start,
        ProductionLog.is_good == True
    ).scalar() or 0
    
    rejected_today = db.query(func.sum(ProductionLog.quantity)).filter(
        ProductionLog.timestamp >= today_start,
        ProductionLog.is_good == False
    ).scalar() or 0
    
    # Low stock materials
    low_stock_count = db.query(Material).filter(
        Material.current_stock < Material.min_stock
    ).filter(
        Material.is_active == True  # type: ignore
    ).count()
    
    # OEE average (last 7 days)
    week_ago = datetime.utcnow() - timedelta(days=7)
    avg_oee = db.query(func.avg(OEEMetric.oee)).filter(
        OEEMetric.date >= week_ago
    ).scalar() or 0
    
    return {
        "work_orders": {
            "total": total_orders,
            "active": active_orders,
            "completed": completed_orders
        },
        "production_today": {
            "good": int(production_today),
            "rejected": int(rejected_today),
            "total": int(production_today + rejected_today)
        },
        "low_stock_materials": low_stock_count,
        "avg_oee_7days": round(float(avg_oee), 3)
    }
