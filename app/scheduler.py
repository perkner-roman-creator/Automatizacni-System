import logging
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from datetime import datetime, timedelta
from app.config import DATA_COLLECTION_INTERVAL, CLEANUP_INTERVAL, SCHEDULER_ENABLED, SIMULATOR_ENABLED
from app.database import SessionLocal
from app.simulator import MachineSimulator
from app.services import DataService, ETLService, AnomalyService, IntegrationService
from app.integration import SyncService, NotificationService
from app.schemas import MachineDataCreate

logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler()
machine_simulator = None

def init_scheduler():
    """Initialize the background scheduler"""
    global machine_simulator
    
    if not SCHEDULER_ENABLED:
        logger.info("Scheduler is disabled")
        return
    
    if SIMULATOR_ENABLED:
        machine_simulator = MachineSimulator()
    
    # Add jobs
    scheduler.add_job(
        collect_machine_data,
        IntervalTrigger(seconds=DATA_COLLECTION_INTERVAL),
        id="collect_data",
        name="Collect machine data",
        replace_existing=True
    )
    
    scheduler.add_job(
        detect_anomalies_job,
        IntervalTrigger(seconds=600),  # Every 10 minutes
        id="detect_anomalies",
        name="Detect anomalies",
        replace_existing=True
    )
    
    scheduler.add_job(
        cleanup_old_data,
        IntervalTrigger(seconds=CLEANUP_INTERVAL),
        id="cleanup_data",
        name="Cleanup old data",
        replace_existing=True
    )
    
    scheduler.add_job(
        sync_with_minimes,
        IntervalTrigger(seconds=300),  # Every 5 minutes
        id="sync_minimes",
        name="Sync with Mini-MES",
        replace_existing=True
    )
    
    if not scheduler.running:
        scheduler.start()
        logger.info("Scheduler started successfully")

def collect_machine_data():
    """Collect machine data from simulator and store in database"""
    try:
        if not SIMULATOR_ENABLED or machine_simulator is None:
            return
        
        db = SessionLocal()
        
        # Get all machines
        machines = DataService.get_all_machines(db)
        
        if not machines:
            # Create default machines if they don't exist
            from app.config import SIMULATOR_MACHINES
            for machine_config in SIMULATOR_MACHINES:
                DataService.create_machine(
                    db,
                    machine_config["id"],
                    machine_config["name"],
                    machine_config["type"]
                )
            machines = DataService.get_all_machines(db)
        
        # Collect data from simulator
        for machine in machines:
            try:
                sim_data = machine_simulator.get_machine_data(str(machine.machine_code))
                
                # Create machine data record
                data = MachineDataCreate(
                    machine_id=int(machine.id),  # type: ignore
                    temperature=sim_data.get("temperature"),
                    pressure=sim_data.get("pressure"),
                    vibration=sim_data.get("vibration"),
                    humidity=sim_data.get("humidity"),
                    rpm=sim_data.get("rpm"),
                    power_consumption=sim_data.get("power_consumption"),
                    status=sim_data.get("status", "running"),
                    error_code=sim_data.get("error_code"),
                    error_message=sim_data.get("error_message"),
                    metadata_info={
                        "uptime": sim_data.get("uptime"),
                        "source": "simulator"
                    }
                )
                
                DataService.record_machine_data(db, int(machine.id), data)  # type: ignore

                # Threshold-based alerts
                DataService.evaluate_thresholds_and_alert(db, int(machine.id), data)
                
                # Create alert if there's an error
                if sim_data.get("error_code"):
                    from app.schemas import AlertCreate, AlertSeverity, AlertType
                    alert = AlertCreate(
                        machine_id=int(machine.id),  # type: ignore
                        alert_type=AlertType.ERROR,
                        severity=AlertSeverity.WARNING,
                        title=f"Machine Error: {sim_data.get('error_code')}",
                        description=sim_data.get("error_message", "Unknown error")
                    )
                    DataService.create_alert(db, alert)
                
            except Exception as e:
                logger.error(f"Error collecting data for machine {machine.id}: {e}")
        
        # Log ETL job
        ETLService.log_job(
            db,
            "collect_machine_data",
            "extract",
            "success",
            records_processed=len(machines)
        )
        
        db.close()
        logger.info(f"Collected data from {len(machines)} machines")
        
    except Exception as e:
        logger.error(f"Error in collect_machine_data: {e}")

def detect_anomalies_job():
    """Detect anomalies in machine data"""
    try:
        db = SessionLocal()
        
        machines = DataService.get_all_machines(db)
        total_anomalies = 0
        
        for machine in machines:
            anomalies = AnomalyService.detect_anomalies(db, int(machine.id))  # type: ignore
            total_anomalies += len(anomalies)
        
        if total_anomalies > 0:
            logger.info(f"Detected {total_anomalies} anomalies")
        
        db.close()
        
    except Exception as e:
        logger.error(f"Error in detect_anomalies_job: {e}")

def cleanup_old_data():
    """Clean up old data from database"""
    try:
        db = SessionLocal()
        
        # Delete data older than 30 days
        cutoff_date = datetime.utcnow() - timedelta(days=30)
        
        from app.models import MachineData
        deleted = db.query(MachineData).filter(
            MachineData.timestamp < cutoff_date
        ).delete()
        
        db.commit()
        
        ETLService.log_job(
            db,
            "cleanup_old_data",
            "cleanup",
            "success",
            records_processed=deleted
        )
        
        db.close()
        logger.info(f"Cleaned up {deleted} old records")
        
    except Exception as e:
        logger.error(f"Error in cleanup_old_data: {e}")

def sync_with_minimes():
    """Sync data with Mini-MES"""
    try:
        db = SessionLocal()
        
        sync_service = SyncService()
        result = sync_service.fetch_and_sync_work_orders(db)
        
        IntegrationService.log_integration(
            db,
            "minimes_sync",
            response_data=result,
            is_success=result.get("status") == "success"
        )
        
        db.close()
        logger.info(f"Mini-MES sync result: {result}")
        
    except Exception as e:
        logger.error(f"Error in sync_with_minimes: {e}")

def stop_scheduler():
    """Stop the scheduler"""
    if scheduler.running:
        scheduler.shutdown()
        logger.info("Scheduler stopped")
