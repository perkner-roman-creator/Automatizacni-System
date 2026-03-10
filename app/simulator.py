import random
import math
from datetime import datetime
from app.config import SIMULATOR_MACHINES

class MachineSimulator:
    """Simulates machine sensor data"""
    
    def __init__(self):
        self.machines = {m["id"]: self._initialize_machine(m) for m in SIMULATOR_MACHINES}
    
    def _initialize_machine(self, machine_config):
        """Initialize machine state"""
        return {
            "config": machine_config,
            "state": {
                "temperature": 40.0,
                "pressure": 1.0,
                "vibration": 0.5,
                "humidity": 45.0,
                "rpm": 1000.0,
                "power_consumption": 50.0,
                "status": "running",
                "error_code": None,
                "error_message": None,
                "uptime": 100.0
            },
            "cycle_count": 0
        }
    
    def get_machine_data(self, machine_id: str):
        """Get current sensor data for a machine"""
        if machine_id not in self.machines:
            raise ValueError(f"Machine {machine_id} not found")
        
        machine = self.machines[machine_id]
        
        # Simulate machine behavior
        self._update_machine_state(machine)
        
        # Check for anomalies
        error_code, error_msg = self._check_anomalies(machine)
        
        return {
            "machine_id": machine_id,
            "machine_name": machine["config"]["name"],
            "timestamp": datetime.utcnow(),
            "temperature": round(machine["state"]["temperature"], 2),
            "pressure": round(machine["state"]["pressure"], 2),
            "vibration": round(machine["state"]["vibration"], 2),
            "humidity": round(machine["state"]["humidity"], 2),
            "rpm": round(machine["state"]["rpm"], 2),
            "power_consumption": round(machine["state"]["power_consumption"], 2),
            "status": machine["state"]["status"],
            "error_code": error_code,
            "error_message": error_msg,
            "uptime": round(machine["state"]["uptime"], 1)
        }
    
    def _update_machine_state(self, machine):
        """Update machine state with realistic variations"""
        state = machine["state"]
        
        # Simulate normal operation with small variations
        if state["status"] == "running":
            # Temperature increase during operation
            state["temperature"] += random.uniform(-0.5, 2.0)
            state["temperature"] = max(35, min(95, state["temperature"]))
            
            # Pressure variations
            state["pressure"] += random.uniform(-0.1, 0.1)
            state["pressure"] = max(0.5, min(2.5, state["pressure"]))
            
            # Vibration increases with operation
            state["vibration"] += random.uniform(-0.2, 0.5)
            state["vibration"] = max(0, min(5, state["vibration"]))
            
            # Humidity
            state["humidity"] += random.uniform(-2, 2)
            state["humidity"] = max(30, min(60, state["humidity"]))
            
            # RPM
            state["rpm"] += random.uniform(-100, 100)
            state["rpm"] = max(800, min(2000, state["rpm"]))
            
            # Power consumption
            state["power_consumption"] += random.uniform(-5, 10)
            state["power_consumption"] = max(30, min(150, state["power_consumption"]))
            
            machine["cycle_count"] += 1
        
        elif state["status"] == "idle":
            # Temperature cooling down
            state["temperature"] -= random.uniform(0.2, 1.0)
            state["temperature"] = max(25, state["temperature"])
            
            # Vibration decreases
            state["vibration"] = max(0, state["vibration"] - 0.2)
            
            # Power consumption reduced
            state["power_consumption"] = random.uniform(5, 15)
            
            state["rpm"] = 0
        
        # Randomly simulate machine stopping
        if random.random() < 0.02 and state["status"] == "running":
            state["status"] = "idle"
        elif random.random() < 0.01 and state["status"] == "idle":
            state["status"] = "running"
            state["temperature"] = random.uniform(40, 55)
            machine["cycle_count"] = 0
    
    def _check_anomalies(self, machine):
        """Check for anomalies and return error if found"""
        state = machine["state"]
        
        # Critical temperature
        if state["temperature"] > 85:
            return "TEMP_HIGH", f"Temperature too high: {state['temperature']:.1f}°C"
        
        # Critical pressure
        if state["pressure"] > 2.0:
            return "PRESS_HIGH", f"Pressure too high: {state['pressure']:.2f} bar"
        
        # High vibration
        if state["vibration"] > 4.0:
            return "VIB_HIGH", f"Vibration too high: {state['vibration']:.2f}G"
        
        # Simulation of random errors
        if random.random() < 0.01:
            return "SYS_ERROR", "Random system error simulation"
        
        return None, None
    
    def get_all_machines_data(self):
        """Get data for all machines"""
        return [self.get_machine_data(mid) for mid in self.machines.keys()]
    
    def reset_machine(self, machine_id: str):
        """Reset machine to initial state"""
        if machine_id in self.machines:
            self.machines[machine_id] = self._initialize_machine(
                self.machines[machine_id]["config"]
            )
            return True
        return False
