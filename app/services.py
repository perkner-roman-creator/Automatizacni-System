import logging
import os
from datetime import datetime, timedelta
from typing import Optional, List
from sqlalchemy.orm import Session
from sqlalchemy import desc
import pandas as pd
import numpy as np
from io import BytesIO
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from app.models import (
    Machine, MachineData, Alert, ETLJob, IntegrationLog, AnomalyDetection, AlertThreshold, AuditLog
)
from app.schemas import (
    MachineDataCreate, AlertCreate, MachineStatistics, AlertSeverity, AlertType,
    AlertThresholdCreate, AlertThresholdUpdate
)

logger = logging.getLogger(__name__)

class DataService:
    """Service for data operations"""
    
    @staticmethod
    def create_machine(db: Session, machine_code: str, name: str, type_: str, location: Optional[str] = None) -> Machine:
        """Create a new machine"""
        db_machine = Machine(
            machine_code=machine_code,
            name=name,
            type=type_,
            location=location
        )
        db.add(db_machine)
        db.commit()
        db.refresh(db_machine)
        return db_machine
    
    @staticmethod
    def get_machine(db: Session, machine_id: int) -> Optional[Machine]:
        """Get machine by ID"""
        return db.query(Machine).filter(Machine.id == machine_id).first()
    
    @staticmethod
    def get_all_machines(db: Session) -> List[Machine]:
        """Get all active machines"""
        return db.query(Machine).filter(Machine.is_active == True).all()
    
    @staticmethod
    def record_machine_data(db: Session, machine_id: int, data: MachineDataCreate) -> MachineData:
        """Record machine sensor data"""
        db_data = MachineData(
            machine_id=machine_id,
            temperature=data.temperature,
            pressure=data.pressure,
            vibration=data.vibration,
            humidity=data.humidity,
            rpm=data.rpm,
            power_consumption=data.power_consumption,
            status=data.status,
            error_code=data.error_code,
            error_message=data.error_message,
            metadata_info=data.metadata_info
        )
        db.add(db_data)
        db.commit()
        db.refresh(db_data)
        return db_data
    
    @staticmethod
    def get_machine_data(
        db: Session, 
        machine_id: int, 
        hours: int = 24
    ) -> List[MachineData]:
        """Get machine data for last N hours"""
        since = datetime.utcnow() - timedelta(hours=hours)
        return db.query(MachineData).filter(
            MachineData.machine_id == machine_id,
            MachineData.timestamp >= since
        ).order_by(desc(MachineData.timestamp)).all()
    
    @staticmethod
    def create_alert(db: Session, alert: AlertCreate) -> Alert:
        """Create an alert"""
        db_alert = Alert(
            machine_id=alert.machine_id,
            alert_type=alert.alert_type,
            severity=alert.severity,
            title=alert.title,
            description=alert.description
        )
        db.add(db_alert)
        db.commit()
        db.refresh(db_alert)
        return db_alert
    
    @staticmethod
    def get_active_alerts(db: Session) -> List[Alert]:
        """Get unresolved alerts"""
        return db.query(Alert).filter(Alert.is_resolved.is_(False)).all()

    @staticmethod
    def count_active_alerts(db: Session) -> int:
        """Count unresolved alerts"""
        return db.query(Alert).filter(Alert.is_resolved.is_(False)).count()

    @staticmethod
    def resolve_alert(db: Session, alert_id: int) -> Alert:
        """Mark an alert as resolved"""
        alert = db.query(Alert).filter(Alert.id == alert_id).first()
        if not alert:
            raise ValueError("Alert not found")
        if not alert.is_resolved:
            alert.is_resolved = True
            alert.resolved_at = datetime.utcnow()
            db.commit()
            db.refresh(alert)
        return alert

    @staticmethod
    def get_thresholds(db: Session, machine_id: Optional[int] = None) -> List[AlertThreshold]:
        query = db.query(AlertThreshold)
        if machine_id is not None:
            query = query.filter(AlertThreshold.machine_id == machine_id)
        return query.order_by(AlertThreshold.metric).all()

    @staticmethod
    def upsert_threshold(db: Session, payload: AlertThresholdCreate) -> AlertThreshold:
        existing = db.query(AlertThreshold).filter(
            AlertThreshold.machine_id == payload.machine_id,
            AlertThreshold.metric == payload.metric
        ).first()

        if existing:
            existing.warn_threshold = payload.warn_threshold
            existing.critical_threshold = payload.critical_threshold
            existing.is_active = payload.is_active if payload.is_active is not None else existing.is_active
            existing.updated_at = datetime.utcnow()
            db.commit()
            db.refresh(existing)
            return existing

        threshold = AlertThreshold(
            machine_id=payload.machine_id,
            metric=payload.metric,
            warn_threshold=payload.warn_threshold,
            critical_threshold=payload.critical_threshold,
            is_active=payload.is_active if payload.is_active is not None else True
        )
        db.add(threshold)
        db.commit()
        db.refresh(threshold)
        return threshold

    @staticmethod
    def update_threshold(db: Session, threshold_id: int, payload: AlertThresholdUpdate) -> AlertThreshold:
        threshold = db.query(AlertThreshold).filter(AlertThreshold.id == threshold_id).first()
        if not threshold:
            raise ValueError("Threshold not found")
        if payload.warn_threshold is not None:
            threshold.warn_threshold = payload.warn_threshold
        if payload.critical_threshold is not None:
            threshold.critical_threshold = payload.critical_threshold
        if payload.is_active is not None:
            threshold.is_active = payload.is_active
        threshold.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(threshold)
        return threshold

    @staticmethod
    def delete_threshold(db: Session, threshold_id: int) -> bool:
        deleted = db.query(AlertThreshold).filter(AlertThreshold.id == threshold_id).delete()
        db.commit()
        return bool(deleted)

    @staticmethod
    def evaluate_thresholds_and_alert(db: Session, machine_id: int, data: MachineDataCreate):
        """Evaluate configured thresholds and create alerts when exceeded"""
        thresholds = DataService.get_thresholds(db, machine_id)
        metric_map = {
            "temperature": data.temperature,
            "pressure": data.pressure,
            "vibration": data.vibration,
        }

        for th in thresholds:
            if not th.is_active:
                continue
            value = metric_map.get(th.metric)
            if value is None:
                continue

            triggered = None
            if th.critical_threshold is not None and value >= th.critical_threshold:
                triggered = (AlertSeverity.CRITICAL, f"{th.metric.title()} kritická: {value}")
            elif th.warn_threshold is not None and value >= th.warn_threshold:
                triggered = (AlertSeverity.WARNING, f"{th.metric.title()} varování: {value}")

            if triggered:
                severity, msg = triggered
                alert = AlertCreate(
                    machine_id=machine_id,
                    alert_type=AlertType.ANOMALY if th.metric == "vibration" else AlertType.TEMPERATURE if th.metric == "temperature" else AlertType.PRESSURE,
                    severity=severity,
                    title=f"{th.metric.title()} překročena",
                    description=msg
                )
                DataService.create_alert(db, alert)
    
    @staticmethod
    def get_machine_statistics(db: Session, machine_id: int, hours: int = 24) -> MachineStatistics:
        """Calculate machine statistics"""
        machine = DataService.get_machine(db, machine_id)
        if not machine:
            raise ValueError(f"Machine {machine_id} not found")
        
        since = datetime.utcnow() - timedelta(hours=hours)
        
        # Get measurements
        measurements = db.query(MachineData).filter(
            MachineData.machine_id == machine_id,
            MachineData.timestamp >= since
        ).all()
        
        # Get alerts
        alerts = db.query(Alert).filter(
            Alert.machine_id == machine_id,
            Alert.timestamp >= since
        ).all()
        
        # Calculate statistics
        if measurements:
            temps = [float(m.temperature) for m in measurements if m.temperature is not None]  # type: ignore
            pressures = [float(m.pressure) for m in measurements if m.pressure is not None]  # type: ignore
            vibrations = [float(m.vibration) for m in measurements if m.vibration is not None]  # type: ignore
            power = [float(m.power_consumption) for m in measurements if m.power_consumption is not None]  # type: ignore
            
            # Uptime calculation
            running_count = sum(1 for m in measurements if str(m.status) == "running")
            uptime = (running_count / len(measurements) * 100) if measurements else 0
            
            # Error count
            error_count = sum(1 for m in measurements if m.error_code is not None)
        else:
            temps = pressures = vibrations = power = []
            uptime = 0
            error_count = 0
        
        # Helper function to calculate mean
        def calc_mean(values: list) -> Optional[float]:
            return float(sum(values) / len(values)) if values else None
        
        return MachineStatistics(
            machine_id=machine_id,
            machine_name=str(machine.name),
            total_measurements=len(measurements),
            last_measurement_time=measurements[0].timestamp if measurements else None,  # type: ignore
            avg_temperature=calc_mean(temps),
            avg_pressure=calc_mean(pressures),
            avg_vibration=calc_mean(vibrations),
            avg_power_consumption=calc_mean(power),
            uptime_percentage=uptime,
            error_count=error_count,
            alert_count=len(alerts)
        )

    @staticmethod
    def log_user_audit(db: Session, actor: dict | None, target_user_id: int | None, action: str, detail: str | None = None):
        """Log user management actions to AuditLog."""
        try:
            entry = AuditLog(
                actor_id=actor.get("user_id") if actor else None,
                actor_username=actor.get("username") if actor else None,
                target_user_id=target_user_id,
                action=action,
                detail=detail
            )
            db.add(entry)
            db.commit()
        except Exception as e:
            logger.error("Failed to write audit log: %s", e)
            db.rollback()


class ETLService:
    """Service for ETL operations"""
    
    @staticmethod
    def log_job(
        db: Session,
        job_name: str,
        job_type: str,
        status: str,
        records_processed: int = 0,
        records_failed: int = 0,
        error_message: Optional[str] = None,
        metadata_info: Optional[dict] = None
    ) -> ETLJob:
        """Log an ETL job execution"""
        job = ETLJob(
            job_name=job_name,
            job_type=job_type,
            status=status,
            completed_at=datetime.utcnow() if status in ["success", "failed"] else None,
            records_processed=records_processed,
            records_failed=records_failed,
            error_message=error_message,
            metadata_info=metadata_info
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        return job
    
    @staticmethod
    def get_etl_jobs(db: Session, limit: int = 50) -> List[ETLJob]:
        """Get recent ETL job executions"""
        return db.query(ETLJob).order_by(desc(ETLJob.started_at)).limit(limit).all()

class AnomalyService:
    """Service for anomaly detection"""
    
    @staticmethod
    def detect_anomalies(db: Session, machine_id: int, threshold: float = 2.0) -> List[AnomalyDetection]:
        """Detect anomalies using statistical methods"""
        since = datetime.utcnow() - timedelta(hours=24)
        measurements = db.query(MachineData).filter(
            MachineData.machine_id == machine_id,
            MachineData.timestamp >= since
        ).all()
        
        anomalies = []
        
        if len(measurements) < 10:
            return anomalies
        
        # Analyze temperature
        temps = [float(m.temperature) for m in measurements if m.temperature is not None]  # type: ignore
        if temps:
            mean_temp = float(sum(temps) / len(temps))  # type: ignore
            variance = float(sum((float(x) - mean_temp) ** 2 for x in temps) / len(temps))  # type: ignore
            std_temp = float(variance ** 0.5)  # type: ignore
            
            for i, m in enumerate(measurements):
                temp_value = float(m.temperature) if m.temperature is not None else None
                if temp_value is not None and abs(temp_value - mean_temp) > threshold * std_temp:
                    anomaly = AnomalyDetection(
                        machine_id=machine_id,
                        timestamp=m.timestamp,
                        anomaly_type="statistical",
                        confidence=min(1.0, abs(temp_value - mean_temp) / (threshold * std_temp)),
                        description=f"Temperature anomaly detected",
                        actual_value=temp_value,
                        expected_value=mean_temp,
                        deviation=temp_value - mean_temp
                    )
                    db.add(anomaly)
                    anomalies.append(anomaly)
        
        db.commit()
        return anomalies
    
    @staticmethod
    def get_anomalies(db: Session, machine_id: Optional[int] = None, limit: int = 100):
        """Get detected anomalies"""
        query = db.query(AnomalyDetection).order_by(desc(AnomalyDetection.timestamp))
        
        if machine_id:
            query = query.filter(AnomalyDetection.machine_id == machine_id)
        
        return query.limit(limit).all()

class IntegrationService:
    """Service for external system integration"""
    
    @staticmethod
    def log_integration(
        db: Session,
        integration_type: str,
        request_data: Optional[dict] = None,
        response_data: Optional[dict] = None,
        status_code: Optional[int] = None,
        is_success: bool = True,
        error_message: Optional[str] = None
    ) -> IntegrationLog:
        """Log integration attempt"""
        log = IntegrationLog(
            integration_type=integration_type,
            request_data=request_data,
            response_data=response_data,
            status_code=status_code,
            is_success=is_success,
            error_message=error_message
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return log
    
    @staticmethod
    def get_integration_logs(db: Session, integration_type: Optional[str] = None, limit: int = 100):
        """Get integration logs"""
        query = db.query(IntegrationLog).order_by(desc(IntegrationLog.timestamp))
        
        if integration_type:
            query = query.filter(IntegrationLog.integration_type == integration_type)
        
        return query.limit(limit).all()

class ExportService:
    """Service for data export and reporting"""
    
    @staticmethod
    def export_machine_data_to_csv(db: Session, machine_id: int, hours: int = 24) -> str:
        """Export machine data to CSV format"""
        since = datetime.utcnow() - timedelta(hours=hours)
        measurements = db.query(MachineData).filter(
            MachineData.machine_id == machine_id,
            MachineData.timestamp >= since
        ).order_by(MachineData.timestamp).all()
        
        data = {
            "timestamp": [m.timestamp for m in measurements],
            "temperature": [m.temperature for m in measurements],
            "pressure": [m.pressure for m in measurements],
            "vibration": [m.vibration for m in measurements],
            "humidity": [m.humidity for m in measurements],
            "rpm": [m.rpm for m in measurements],
            "power_consumption": [m.power_consumption for m in measurements],
            "status": [m.status for m in measurements],
            "error_code": [m.error_code for m in measurements],
        }
        
        df = pd.DataFrame(data)
        
        # Export to CSV string
        csv_data = df.to_csv(index=False)
        return csv_data
    
    @staticmethod
    def export_machine_data_to_pdf(db: Session, machine_id: int, hours: int = 24) -> bytes:
        """Export machine data to PDF format"""
        since = datetime.utcnow() - timedelta(hours=hours)
        machine = DataService.get_machine(db, machine_id)
        measurements = db.query(MachineData).filter(
            MachineData.machine_id == machine_id,
            MachineData.timestamp >= since
        ).order_by(MachineData.timestamp).all()

        # Pick a Unicode-capable font (Windows paths first, fall back to DejaVu if available)
        normal_candidates = [
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/Arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        ]
        bold_candidates = [
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/Arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        ]

        def pick_font(candidates):
            for path in candidates:
                if os.path.exists(path):
                    return path
            raise ValueError("Nenalezen TTF font pro PDF export (zkuste nainstalovat Arial nebo DejaVu Sans)")

        normal_font_path = pick_font(normal_candidates)
        bold_font_path = pick_font(bold_candidates)

        normal_font_name = "ExportFont"
        bold_font_name = "ExportFont-Bold"

        # Register fonts only once per process
        if normal_font_name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(normal_font_name, normal_font_path))
        if bold_font_name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(bold_font_name, bold_font_path))
        
        # Create PDF in memory
        pdf_buffer = BytesIO()
        doc = SimpleDocTemplate(pdf_buffer, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
        
        # Container for PDF elements
        elements = []
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=20,
            textColor=colors.HexColor('#1a1a1a'),
            spaceAfter=12,
            alignment=1,  # Center
            fontName=bold_font_name
        )
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontSize=12,
            textColor=colors.HexColor('#333333'),
            spaceAfter=10,
            spaceBefore=6,
            fontName=bold_font_name
        )
        styles['Normal'].fontName = normal_font_name
        styles['BodyText'].fontName = normal_font_name
        
        # Add title
        elements.append(Paragraph(f"Sestava dat - {machine.name if machine else 'Stroj'}", title_style))
        elements.append(Spacer(1, 0.2*inch))
        
        # Add metadata
        metadata_text = f"Časový rozsah: {hours} hodin | Počet měření: {len(measurements)} | Vygenerováno: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')}"
        elements.append(Paragraph(metadata_text, styles['Normal']))
        elements.append(Spacer(1, 0.3*inch))
        
        # Create data table
        if measurements:
            table_data = [['Čas', 'Teplota (°C)', 'Tlak (bar)', 'Vibrace', 'Vlhkost (%)', 'RPM', 'Spotřeba (W)', 'Status']]
            
            for m in measurements:
                table_data.append([
                    m.timestamp.strftime('%Y-%m-%d %H:%M') if m.timestamp else '',
                    f"{m.temperature:.1f}" if m.temperature is not None else '-',
                    f"{m.pressure:.2f}" if m.pressure is not None else '-',
                    f"{m.vibration:.2f}" if m.vibration is not None else '-',
                    f"{m.humidity:.1f}" if m.humidity is not None else '-',
                    f"{m.rpm:.0f}" if m.rpm is not None else '-',
                    f"{m.power_consumption:.1f}" if m.power_consumption is not None else '-',
                    m.status or '-'
                ])
            
            # Create table
            table = Table(table_data, colWidths=[1*inch, 0.9*inch, 0.9*inch, 0.9*inch, 0.9*inch, 0.8*inch, 1*inch, 0.8*inch])
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2b303b')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), bold_font_name),
                ('FONTSIZE', (0, 0), (-1, 0), 9),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.grey),
                ('FONTSIZE', (0, 1), (-1, -1), 8),
                ('FONTNAME', (0, 1), (-1, -1), normal_font_name),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f5f5f5')]),
            ]))
            
            elements.append(table)
        else:
            elements.append(Paragraph("Žádná dostupná data.", styles['Normal']))
        
        # Build PDF
        doc.build(elements)
        pdf_buffer.seek(0)
        return pdf_buffer.getvalue()
    
    @staticmethod
    def generate_daily_report(db: Session, machine_id: int) -> dict:
        """Generate daily report for a machine"""
        machine = DataService.get_machine(db, machine_id)
        if not machine:
            raise ValueError(f"Machine {machine_id} not found")
        
        stats = DataService.get_machine_statistics(db, machine_id, hours=24)
        alerts = db.query(Alert).filter(
            Alert.machine_id == machine_id,
            Alert.timestamp >= datetime.utcnow() - timedelta(hours=24)
        ).all()
        
        return {
            "machine_id": machine_id,
            "machine_name": machine.name,
            "date": datetime.utcnow().date(),
            "statistics": stats.dict(),
            "alerts_count": len(alerts),
            "alerts": [
                {
                    "time": a.timestamp,
                    "type": a.alert_type,
                    "severity": a.severity,
                    "title": a.title
                } for a in alerts
            ]
        }
