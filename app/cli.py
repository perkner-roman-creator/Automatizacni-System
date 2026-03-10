"""
Command Line Interface pro python-automation-toolkit
Umožňuje export dat, generování reportů a správu systému
"""

import click
import json
import csv
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional
import pandas as pd
from sqlalchemy import create_engine
from app.models import Machine, ProductionLog, Alert, AnomalyDetection
from app.database import SessionLocal, get_db
import sys


@click.group()
def cli():
    """Python Automation Toolkit CLI - Export, Reporty, Správa"""
    pass


@cli.group()
def export():
    """Exportovat data z databáze"""
    pass


@export.command()
@click.option('--format', type=click.Choice(['csv', 'json', 'excel']), default='csv',
              help='Formát výstupu (csv, json, excel)')
@click.option('--output', type=click.Path(), default='machines.csv',
              help='Cesta výstupního souboru')
@click.option('--active-only', is_flag=True, help='Pouze aktivní stroje')
def machines(format: str, output: str, active_only: bool):
    """Export seznamu všech strojů"""
    try:
        db = SessionLocal()
        
        # Query stroje
        query = db.query(Machine)
        if active_only:
            query = query.filter(Machine.status == 'active')
        
        machines = query.all()
        
        if not machines:
            click.echo("❌ Žádné stroje nenalezeny", err=True)
            return
        
        # Konverze na slovníky
        data = []
        for m in machines:
            data.append({
                'id': m.id,
                'name': m.name,
                'model': m.model,
                'status': m.status,
                'location': m.location,
                'installation_date': m.installation_date.isoformat() if m.installation_date else None,
                'last_maintenance': m.last_maintenance.isoformat() if m.last_maintenance else None,
            })
        
        # Export podle formátu
        if format == 'csv':
            df = pd.DataFrame(data)
            df.to_csv(output, index=False)
            click.echo(f"✅ Stroje exportovány do {output} (CSV)")
            
        elif format == 'json':
            with open(output, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False, default=str)
            click.echo(f"✅ Stroje exportovány do {output} (JSON)")
            
        elif format == 'excel':
            output = output.replace('.csv', '.xlsx')
            df = pd.DataFrame(data)
            df.to_excel(output, index=False, sheet_name='Stroje')
            click.echo(f"✅ Stroje exportovány do {output} (Excel)")
        
        click.echo(f"📊 Celkem záznamů: {len(data)}")
        db.close()
        
    except Exception as e:
        click.echo(f"❌ Chyba při exportu: {str(e)}", err=True)
        sys.exit(1)


@export.command()
@click.option('--machine-id', type=int, help='ID stroje (volitelné)')
@click.option('--days', type=int, default=30, help='Počet dní zpět')
@click.option('--format', type=click.Choice(['csv', 'json', 'excel']), default='csv')
@click.option('--output', type=click.Path(), default='production_logs.csv')
def logs(machine_id: Optional[int], days: int, format: str, output: str):
    """Export výrobních logů"""
    try:
        db = SessionLocal()
        
        # Filtrování podle času
        start_date = datetime.utcnow() - timedelta(days=days)
        query = db.query(ProductionLog).filter(ProductionLog.timestamp >= start_date)
        
        if machine_id:
            query = query.filter(ProductionLog.machine_id == machine_id)
        
        logs = query.all()
        
        if not logs:
            click.echo("❌ Žádné logy nenalezeny", err=True)
            return
        
        # Konverze dat
        data = []
        for log in logs:
            data.append({
                'timestamp': log.timestamp.isoformat(),
                'machine_id': log.machine_id,
                'machine_name': log.machine.name if log.machine else 'N/A',
                'temperature': log.temperature,
                'humidity': log.humidity,
                'pressure': log.pressure,
                'vibration': log.vibration,
                'status': log.status,
            })
        
        # Export
        if format == 'csv':
            df = pd.DataFrame(data)
            df.to_csv(output, index=False)
            click.echo(f"✅ Logy exportovány do {output} (CSV)")
        elif format == 'json':
            with open(output, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False, default=str)
            click.echo(f"✅ Logy exportovány do {output} (JSON)")
        elif format == 'excel':
            output = output.replace('.csv', '.xlsx')
            df = pd.DataFrame(data)
            df.to_excel(output, index=False, sheet_name='Logy')
            click.echo(f"✅ Logy exportovány do {output} (Excel)")
        
        click.echo(f"📊 Celkem logů: {len(data)} (posledních {days} dní)")
        db.close()
        
    except Exception as e:
        click.echo(f"❌ Chyba při exportu logů: {str(e)}", err=True)
        sys.exit(1)


@export.command()
@click.option('--machine-id', type=int, help='ID stroje (volitelné)')
@click.option('--output', type=click.Path(), default='alerts.json')
def alerts(machine_id: Optional[int], output: str):
    """Export alertů a anomálií"""
    try:
        db = SessionLocal()
        
        query = db.query(Alert)
        if machine_id:
            query = query.filter(Alert.machine_id == machine_id)
        
        alerts_data = query.all()
        
        if not alerts_data:
            click.echo("ℹ️  Žádné alerty nenalezeny", err=True)
            return
        
        data = []
        for alert in alerts_data:
            data.append({
                'id': alert.id,
                'machine_id': alert.machine_id,
                'timestamp': alert.timestamp.isoformat(),
                'alert_type': alert.alert_type,
                'message': alert.message,
                'severity': alert.severity,
                'resolved': alert.resolved,
            })
        
        with open(output, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=str)
        
        click.echo(f"✅ Alerty exportovány do {output}")
        click.echo(f"⚠️  Kritických: {sum(1 for a in data if a['severity'] == 'critical')}")
        click.echo(f"⚠️  Varování: {sum(1 for a in data if a['severity'] == 'warning')}")
        db.close()
        
    except Exception as e:
        click.echo(f"❌ Chyba při exportu alertů: {str(e)}", err=True)
        sys.exit(1)


@cli.group()
def report():
    """Generovat reporty"""
    pass


@report.command()
@click.option('--days', type=int, default=30, help='Počet dní pro report')
@click.option('--output', type=click.Path(), default='production_report.pdf')
def production(days: int, output: str):
    """Generovat produkční report"""
    try:
        db = SessionLocal()
        
        start_date = datetime.utcnow() - timedelta(days=days)
        
        # Statistiky
        total_logs = db.query(ProductionLog).filter(
            ProductionLog.timestamp >= start_date
        ).count()
        
        active_machines = db.query(Machine).filter(
            Machine.status == 'active'
        ).count()
        
        avg_temp = db.query(ProductionLog.temperature).filter(
            ProductionLog.timestamp >= start_date
        ).all()
        
        alerts_count = db.query(Alert).filter(
            Alert.timestamp >= start_date
        ).count()
        
        # Vytvoření reportu
        report_data = {
            'generated_at': datetime.utcnow().isoformat(),
            'period_days': days,
            'statistics': {
                'total_production_logs': total_logs,
                'active_machines': active_machines,
                'alerts_total': alerts_count,
                'average_temperature': float(sum(log[0] for log in avg_temp) / len(avg_temp)) if avg_temp else 0,
            },
            'period': {
                'start': start_date.isoformat(),
                'end': datetime.utcnow().isoformat(),
            }
        }
        
        # Uložit jako JSON (později může být PDF)
        report_output = output.replace('.pdf', '.json')
        with open(report_output, 'w', encoding='utf-8') as f:
            json.dump(report_data, f, indent=2, ensure_ascii=False, default=str)
        
        click.echo(f"✅ Report vygenerován: {report_output}")
        click.echo(f"📊 Statistiky za posledních {days} dní:")
        click.echo(f"   - Výrobních logů: {total_logs}")
        click.echo(f"   - Aktivních strojů: {active_machines}")
        click.echo(f"   - Alertů: {alerts_count}")
        click.echo(f"   - Průměrná teplota: {report_data['statistics']['average_temperature']:.2f}°C")
        
        db.close()
        
    except Exception as e:
        click.echo(f"❌ Chyba při generování reportu: {str(e)}", err=True)
        sys.exit(1)


@report.command()
@click.option('--machine-id', type=int, required=True, help='ID stroje')
@click.option('--output', type=click.Path(), default='machine_report.json')
def machine_health(machine_id: int, output: str):
    """Generovat report stavu stroje"""
    try:
        db = SessionLocal()
        
        machine = db.query(Machine).filter(Machine.id == machine_id).first()
        if not machine:
            click.echo(f"❌ Stroj s ID {machine_id} nenalezen", err=True)
            return
        
        # Poslední 7 dní
        start_date = datetime.utcnow() - timedelta(days=7)
        logs = db.query(ProductionLog).filter(
            ProductionLog.machine_id == machine_id,
            ProductionLog.timestamp >= start_date
        ).all()
        
        # Analýza
        if logs:
            temperatures = [log.temperature for log in logs if log.temperature]
            avg_temp = sum(temperatures) / len(temperatures) if temperatures else 0
            max_temp = max(temperatures) if temperatures else 0
            min_temp = min(temperatures) if temperatures else 0
        else:
            avg_temp = max_temp = min_temp = 0
        
        report_data = {
            'machine': {
                'id': machine.id,
                'name': machine.name,
                'model': machine.model,
                'status': machine.status,
                'location': machine.location,
            },
            'period': {
                'days': 7,
                'logs_count': len(logs),
            },
            'temperature_analysis': {
                'average': avg_temp,
                'maximum': max_temp,
                'minimum': min_temp,
            }
        }
        
        with open(output, 'w', encoding='utf-8') as f:
            json.dump(report_data, f, indent=2, ensure_ascii=False, default=str)
        
        click.echo(f"✅ Report stavu stroje vygenerován: {output}")
        click.echo(f"🔧 Stroj: {machine.name} ({machine.model})")
        click.echo(f"📊 Teplota - Průměr: {avg_temp:.1f}°C, Max: {max_temp:.1f}°C, Min: {min_temp:.1f}°C")
        
        db.close()
        
    except Exception as e:
        click.echo(f"❌ Chyba při generování health reportu: {str(e)}", err=True)
        sys.exit(1)


@cli.command()
@click.option('--limit', type=int, default=10, help='Kolik posledních alertů')
def alerts_list(limit: int):
    """Vypsat poslední alerty"""
    try:
        db = SessionLocal()
        
        alerts_data = db.query(Alert).order_by(Alert.timestamp.desc()).limit(limit).all()
        
        if not alerts_data:
            click.echo("ℹ️  Žádné alerty")
            return
        
        click.echo(f"\n🚨 Posledních {len(alerts_data)} alertů:\n")
        
        for alert in alerts_data:
            severity_icon = "🔴" if alert.severity == "critical" else "🟡" if alert.severity == "warning" else "🔵"
            resolved_icon = "✅" if alert.resolved else "⏳"
            
            click.echo(f"{severity_icon} {resolved_icon} [{alert.timestamp.strftime('%Y-%m-%d %H:%M')}] "
                      f"{alert.message}")
        
        db.close()
        
    except Exception as e:
        click.echo(f"❌ Chyba: {str(e)}", err=True)
        sys.exit(1)


@cli.command()
def status():
    """Zobrazit stav systému"""
    try:
        db = SessionLocal()
        
        machines_count = db.query(Machine).count()
        active_machines = db.query(Machine).filter(Machine.status == 'active').count()
        logs_count = db.query(ProductionLog).count()
        alerts_count = db.query(Alert).count()
        unresolved_alerts = db.query(Alert).filter(Alert.resolved == False).count()
        
        click.echo("\n📊 STAV SYSTÉMU\n")
        click.echo(f"🔧 Stroje: {machines_count} (Aktivní: {active_machines})")
        click.echo(f"📝 Logů: {logs_count}")
        click.echo(f"⚠️  Alertů: {alerts_count} (Nevyřešených: {unresolved_alerts})")
        
        db.close()
        
    except Exception as e:
        click.echo(f"❌ Chyba: {str(e)}", err=True)
        sys.exit(1)


if __name__ == '__main__':
    cli()
