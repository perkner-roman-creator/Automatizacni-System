"""Visualize machine data from the database"""
import sqlite3
import json
from datetime import datetime, timedelta

DB_PATH = "automation.db"

def generate_chart_data():
    """Generate data for charts"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Get temperature data for all machines
    cursor.execute("""
        SELECT m.name, md.timestamp, md.temperature, md.pressure, md.vibration, md.power_consumption
        FROM machine_data md
        JOIN machines m ON md.machine_id = m.id
        WHERE md.timestamp >= datetime('now', '-1 hour')
        ORDER BY md.timestamp DESC
        LIMIT 100
    """)
    
    data = cursor.fetchall()
    conn.close()
    
    # Group by machine
    machines = {}
    for row in data:
        machine_name = row[0]
        if machine_name not in machines:
            machines[machine_name] = {
                'timestamps': [],
                'temperature': [],
                'pressure': [],
                'vibration': [],
                'power': []
            }
        
        machines[machine_name]['timestamps'].append(row[1])
        machines[machine_name]['temperature'].append(row[2])
        machines[machine_name]['pressure'].append(row[3])
        machines[machine_name]['vibration'].append(row[4])
        machines[machine_name]['power'].append(row[5])
    
    # Print ASCII chart for first machine
    if machines:
        first_machine = list(machines.keys())[0]
        data = machines[first_machine]
        
        print(f"\n📊 GRAF TEPLOTY - {first_machine}")
        print("=" * 70)
        
        temps = data['temperature'][:20]  # Last 20 readings
        if temps:
            max_temp = max(temps)
            min_temp = min(temps)
            range_temp = max_temp - min_temp if max_temp != min_temp else 1
            
            # ASCII bar chart
            for i, temp in enumerate(reversed(temps)):
                bar_length = int(((temp - min_temp) / range_temp) * 40)
                bar = "█" * bar_length
                print(f"  {len(temps)-i:2d}. {bar} {temp:.1f}°C")
            
            print(f"\n  Min: {min_temp:.1f}°C  |  Max: {max_temp:.1f}°C  |  Avg: {sum(temps)/len(temps):.1f}°C")
    
    return machines

def show_machine_comparison():
    """Compare all machines"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    print(f"\n📊 POROVNÁNÍ VŠECH STROJŮ (poslední měření)")
    print("=" * 70)
    
    cursor.execute("""
        SELECT m.name, md.temperature, md.pressure, md.vibration, 
               md.power_consumption, md.rpm, md.status
        FROM machine_data md
        JOIN machines m ON md.machine_id = m.id
        WHERE md.id IN (
            SELECT MAX(id) FROM machine_data GROUP BY machine_id
        )
        ORDER BY m.name
    """)
    
    machines = cursor.fetchall()
    
    print(f"\n{'Stroj':<20} {'Temp':<8} {'Tlak':<8} {'Vibrace':<10} {'RPM':<8} {'Spotřeba':<10}")
    print("-" * 70)
    
    for machine in machines:
        name = machine[0][:19]
        temp = f"{machine[1]:.1f}°C"
        pressure = f"{machine[2]:.2f}bar"
        vibration = f"{machine[3]:.2f}G"
        rpm = f"{machine[5]:.0f}"
        power = f"{machine[4]:.1f}W"
        
        print(f"{name:<20} {temp:<8} {pressure:<8} {vibration:<10} {rpm:<8} {power:<10}")
    
    conn.close()

def show_data_collection_timeline():
    """Show when data was collected"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    print(f"\n⏰ ČASOVÁ OSA SBĚRU DAT")
    print("=" * 70)
    
    cursor.execute("""
        SELECT strftime('%Y-%m-%d %H:%M', timestamp) as time_bucket, COUNT(*) as count
        FROM machine_data
        GROUP BY time_bucket
        ORDER BY time_bucket DESC
        LIMIT 20
    """)
    
    timeline = cursor.fetchall()
    
    if timeline:
        max_count = max(t[1] for t in timeline)
        
        for time_bucket, count in timeline:
            bar_length = int((count / max_count) * 40)
            bar = "▓" * bar_length
            print(f"  {time_bucket}  {bar} {count} záznamů")
    
    conn.close()

if __name__ == "__main__":
    print("\n" + "="*70)
    print("  PYTHON AUTOMATION TOOLKIT - VIZUALIZACE DAT")
    print("="*70)
    
    generate_chart_data()
    show_machine_comparison()
    show_data_collection_timeline()
    
    print("\n" + "="*70)
    print("  ✓ VIZUALIZACE DOKONČENA")
    print("="*70 + "\n")
