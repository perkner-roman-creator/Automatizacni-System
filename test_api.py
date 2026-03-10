"""Script to test the Python Automation Toolkit API"""
import os
import requests
import json
from datetime import datetime
import pytest

if not os.getenv("RUN_LIVE_API_TESTS"):
    pytest.skip("Vyžaduje běžící API server na http://localhost:8000 (nastav RUN_LIVE_API_TESTS=1)", allow_module_level=True)

BASE_URL = "http://localhost:8000"


@pytest.fixture(scope="session")
def machines_list():
    """Načte seznam strojů pro další testy"""
    machines = test_machines()
    if not machines:
        pytest.skip("Žádné stroje nejsou dostupné pro live testy")
    return machines


@pytest.fixture(scope="session")
def machine_id(machines_list):
    """ID prvního stroje pro detailní testy"""
    return machines_list[0]["id"]

def print_section(title):
    """Print a formatted section header"""
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")

def test_health():
    """Test health endpoint"""
    print_section("1. HEALTH CHECK")
    response = requests.get(f"{BASE_URL}/health")
    print(json.dumps(response.json(), indent=2, default=str))
    return response.json()

def test_machines():
    """Test machines endpoint"""
    print_section("2. LIST MACHINES")
    response = requests.get(f"{BASE_URL}/api/machines")
    machines = response.json()
    print(f"Found {len(machines)} machines")
    for machine in machines[:3]:  # Show first 3
        status = "Active" if machine.get('is_active', True) else "Inactive"
        print(f"  - {machine['name']} ({machine['machine_code']}) - Type: {machine['type']}")
    return machines

def test_machine_data(machine_id):
    """Test machine data endpoint"""
    print_section(f"3. MACHINE DATA (ID: {machine_id})")
    response = requests.get(f"{BASE_URL}/api/machines/{machine_id}/data?hours=1")
    data = response.json()
    print(f"Found {len(data)} data points in last hour")
    if data:
        latest = data[-1]
        print(f"\nLatest reading:")
        print(f"  - Temperature: {latest['temperature']}°C")
        print(f"  - Pressure: {latest['pressure']} bar")
        print(f"  - Vibration: {latest['vibration']}G")
        print(f"  - RPM: {latest['rpm']}")
        print(f"  - Power: {latest['power_consumption']}W")
        print(f"  - Status: {latest['status']}")
    return data

def test_statistics(machine_id):
    """Test statistics endpoint"""
    print_section(f"4. MACHINE STATISTICS (ID: {machine_id})")
    response = requests.get(f"{BASE_URL}/api/machines/{machine_id}/statistics?hours=24")
    stats = response.json()
    print(f"Machine: {stats['machine_name']}")
    print(f"Total measurements: {stats['total_measurements']}")
    print(f"\nTemperature:")
    print(f"  - Average: {stats.get('avg_temperature', 0):.2f}°C")
    print(f"\nPressure:")
    print(f"  - Average: {stats.get('avg_pressure', 0):.2f} bar")
    print(f"\nVibration:")
    print(f"  - Average: {stats.get('avg_vibration', 0):.2f}G")
    print(f"\nPower Consumption:")
    print(f"  - Average: {stats.get('avg_power_consumption', 0):.2f}W")
    print(f"\nUptime: {stats.get('uptime_percentage', 0):.1f}%")
    print(f"Errors: {stats.get('error_count', 0)}, Alerts: {stats.get('alert_count', 0)}")
    return stats

def test_alerts():
    """Test alerts endpoint"""
    print_section("5. ACTIVE ALERTS")
    response = requests.get(f"{BASE_URL}/api/alerts")
    alerts = response.json()
    print(f"Found {len(alerts)} active alerts")
    for alert in alerts[:5]:  # Show first 5
        # Některé záznamy mohou používat jiné pole popisu; zkusíme je postupně
        msg = alert.get("message") or alert.get("description") or alert.get("error_message") or "(bez popisu)"
        print(f"  - {alert.get('severity', 'n/a')}: {msg} (Machine ID: {alert.get('machine_id', 'n/a')})")
    return alerts

def test_anomalies():
    """Test anomalies endpoint"""
    print_section("6. DETECTED ANOMALIES")
    response = requests.get(f"{BASE_URL}/api/anomalies?limit=10")
    anomalies = response.json()
    print(f"Found {len(anomalies)} recent anomalies")
    for anomaly in anomalies[:5]:
        print(f"  - {anomaly['type']}: {anomaly['description']}")
        print(f"    Confidence: {anomaly['confidence']:.1%}, Deviation: {anomaly.get('deviation', 'N/A')}")
    return anomalies

def test_etl_jobs():
    """Test ETL jobs endpoint"""
    print_section("7. ETL JOB LOGS")
    response = requests.get(f"{BASE_URL}/api/etl-jobs?limit=10")
    jobs = response.json()
    print(f"Found {len(jobs)} recent ETL jobs")
    for job in jobs[:5]:
        status_icon = "✓" if job['status'] == 'success' else "✗"
        duration = (job.get('completed_at') and job.get('started_at')) 
        duration_str = "N/A"
        if duration and job.get('completed_at') and job.get('started_at'):
            try:
                from datetime import datetime
                completed = datetime.fromisoformat(job['completed_at'].replace('Z', '+00:00'))
                started = datetime.fromisoformat(job['started_at'].replace('Z', '+00:00'))
                duration_sec = (completed - started).total_seconds()
                duration_str = f"{duration_sec:.2f}s"
            except:
                pass
        print(f"  {status_icon} {job['job_type']}: {job['records_processed']} records, Duration: {duration_str}")
    return jobs

def main():
    """Run all tests"""
    try:
        print("\n" + "="*60)
        print("  PYTHON AUTOMATION TOOLKIT - API TEST")
        print("="*60)
        
        # Health check
        health = test_health()
        
        if health['status'] != 'healthy':
            print("\n⚠️  Warning: System is not fully healthy")
            return
        
        # Get machines
        machines = test_machines()
        
        if not machines:
            print("\n⚠️  No machines found in database")
            return
        
        # Test first machine
        first_machine_id = machines[0]['id']
        
        test_machine_data(first_machine_id)
        test_statistics(first_machine_id)
        test_alerts()
        test_anomalies()
        test_etl_jobs()
        
        print_section("TEST COMPLETED SUCCESSFULLY")
        print("\n✓ All API endpoints working correctly!")
        print(f"\n📊 Swagger Documentation: {BASE_URL}/docs")
        print(f"📈 ReDoc Documentation: {BASE_URL}/redoc")
        
    except requests.exceptions.ConnectionError:
        print("\n❌ Error: Cannot connect to API server")
        print("   Make sure the server is running: python -m uvicorn app.main:app --reload")
    except Exception as e:
        print(f"\n❌ Error: {e}")

if __name__ == "__main__":
    main()
