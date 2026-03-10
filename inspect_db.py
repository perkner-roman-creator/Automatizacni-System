"""Script to inspect the automation database"""
import sqlite3
from datetime import datetime

DB_PATH = "automation.db"

def print_section(title):
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}")

def inspect_database():
    """Inspect the automation database"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # List all tables
    print_section("📊 DATABÁZOVÉ TABULKY")
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = cursor.fetchall()
    for table in tables:
        print(f"  • {table[0]}")
    
    # Machines
    print_section("🏭 STROJE (machines)")
    cursor.execute("SELECT COUNT(*) FROM machines")
    count = cursor.fetchone()[0]
    print(f"Celkem strojů: {count}\n")
    
    cursor.execute("SELECT id, machine_code, name, type, location, is_active FROM machines LIMIT 10")
    machines = cursor.fetchall()
    for machine in machines:
        status = "✓ Aktivní" if machine[5] else "✗ Neaktivní"
        print(f"  ID {machine[0]}: {machine[2]} ({machine[1]})")
        print(f"           Typ: {machine[3]}, Lokace: {machine[4] or 'N/A'}, {status}")
    
    # Machine Data
    print_section("📈 DATA ZE STROJŮ (machine_data)")
    cursor.execute("SELECT COUNT(*) FROM machine_data")
    count = cursor.fetchone()[0]
    print(f"Celkem záznamů: {count}\n")
    
    cursor.execute("""
        SELECT MIN(timestamp), MAX(timestamp)
        FROM machine_data
    """)
    time_range = cursor.fetchone()
    if time_range[0]:
        print(f"První záznam: {time_range[0]}")
        print(f"Poslední záznam: {time_range[1]}\n")
    
    # Latest readings
    print("Poslední záznamy:")
    cursor.execute("""
        SELECT md.id, m.name, md.timestamp, md.temperature, md.pressure, 
               md.vibration, md.rpm, md.power_consumption, md.status
        FROM machine_data md
        JOIN machines m ON md.machine_id = m.id
        ORDER BY md.timestamp DESC
        LIMIT 5
    """)
    readings = cursor.fetchall()
    for reading in readings:
        print(f"\n  {reading[1]} - {reading[2]}")
        print(f"    Teplota: {reading[3]:.1f}°C, Tlak: {reading[4]:.2f}bar, Vibrace: {reading[5]:.2f}G")
        print(f"    Otáčky: {reading[6]:.0f}RPM, Spotřeba: {reading[7]:.1f}W, Status: {reading[8]}")
    
    # Alerts
    print_section("🚨 ALERTY (alerts)")
    cursor.execute("SELECT COUNT(*) FROM alerts")
    count = cursor.fetchone()[0]
    print(f"Celkem alertů: {count}")
    
    cursor.execute("SELECT COUNT(*) FROM alerts WHERE is_resolved = 0")
    active = cursor.fetchone()[0]
    print(f"Aktivních alertů: {active}\n")
    
    if active > 0:
        cursor.execute("""
            SELECT a.id, m.name, a.alert_type, a.severity, a.message, a.created_at
            FROM alerts a
            JOIN machines m ON a.machine_id = m.id
            WHERE a.is_resolved = 0
            ORDER BY a.created_at DESC
            LIMIT 5
        """)
        alerts = cursor.fetchall()
        for alert in alerts:
            print(f"  [{alert[3]}] {alert[1]}: {alert[4]}")
    
    # Anomalies
    print_section("⚠️ ANOMÁLIE (anomaly_detection)")
    cursor.execute("SELECT COUNT(*) FROM anomaly_detection")
    count = cursor.fetchone()[0]
    print(f"Celkem anomálií: {count}\n")
    
    if count > 0:
        cursor.execute("""
            SELECT a.id, m.name, a.anomaly_type, a.confidence, a.description, a.timestamp
            FROM anomaly_detection a
            JOIN machines m ON a.machine_id = m.id
            ORDER BY a.timestamp DESC
            LIMIT 5
        """)
        anomalies = cursor.fetchall()
        print("Poslední anomálie:")
        for anomaly in anomalies:
            print(f"  {anomaly[1]}: {anomaly[2]} (Jistota: {anomaly[3]:.0%})")
            print(f"    {anomaly[4]}")
    
    # ETL Jobs
    print_section("⚙️ ETL JOBY (etl_jobs)")
    cursor.execute("SELECT COUNT(*) FROM etl_jobs")
    count = cursor.fetchone()[0]
    print(f"Celkem ETL jobů: {count}\n")
    
    cursor.execute("""
        SELECT job_type, COUNT(*), SUM(records_processed), SUM(records_failed)
        FROM etl_jobs
        GROUP BY job_type
    """)
    job_stats = cursor.fetchall()
    print("Statistiky podle typu:")
    for stat in job_stats:
        print(f"  {stat[0]}: {stat[1]} běhů, {stat[2]} úspěšných, {stat[3]} chybných záznamů")
    
    # Database file size
    print_section("💾 INFORMACE O DATABÁZI")
    import os
    size = os.path.getsize(DB_PATH)
    size_mb = size / (1024 * 1024)
    print(f"Soubor: {DB_PATH}")
    print(f"Velikost: {size:,} bytů ({size_mb:.2f} MB)")
    print(f"Umístění: {os.path.abspath(DB_PATH)}")
    
    conn.close()

if __name__ == "__main__":
    print("\n" + "="*70)
    print("  PYTHON AUTOMATION TOOLKIT - INSPEKCE DATABÁZE")
    print("="*70)
    inspect_database()
    print("\n" + "="*70)
    print("  ✓ INSPEKCE DOKONČENA")
    print("="*70 + "\n")
