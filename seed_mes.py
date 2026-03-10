"""
Seed MES test data
Vytvoření testovacích dat pro MES modul
"""
from datetime import datetime, timedelta
import random
from app.database import SessionLocal
from app.models import (
    Machine, WorkOrder, ProductionOperation, ProductionLog, 
    QualityCheck, Material, MaterialTransaction, OEEMetric,
    ProductionPlan, MaintenanceTask
)

def seed_mes_data():
    """Create test MES data"""
    db = SessionLocal()
    
    try:
        print("🌱 Seeding MES test data...")
        
        # Get existing machines
        machines = db.query(Machine).all()
        if not machines:
            print("❌ No machines found. Please seed machines first.")
            return
        
        # ============================================================
        # MATERIALS
        # ============================================================
        materials_data = [
            {
                "material_code": "MAT-001",
                "material_name": "Ocelový plech 1.5mm",
                "material_type": "raw_material",
                "unit": "kg",
                "current_stock": 500.0,
                "min_stock": 100.0,
                "max_stock": 1000.0,
                "unit_cost": 45.50,
                "supplier": "Steel Corp s.r.o.",
                "location": "Sklad A-01"
            },
            {
                "material_code": "MAT-002",
                "material_name": "Svařovací drát",
                "material_type": "raw_material",
                "unit": "kg",
                "current_stock": 85.0,
                "min_stock": 100.0,  # Low stock!
                "max_stock": 500.0,
                "unit_cost": 120.00,
                "supplier": "Welding Pro",
                "location": "Sklad A-02"
            },
            {
                "material_code": "MAT-003",
                "material_name": "Šroub M8x25",
                "material_type": "component",
                "unit": "pcs",
                "current_stock": 5000.0,
                "min_stock": 1000.0,
                "max_stock": 10000.0,
                "unit_cost": 0.50,
                "supplier": "Fasteners Ltd.",
                "location": "Sklad B-05"
            },
            {
                "material_code": "MAT-004",
                "material_name": "Hydraulický olej",
                "material_type": "raw_material",
                "unit": "l",
                "current_stock": 200.0,
                "min_stock": 50.0,
                "max_stock": 500.0,
                "unit_cost": 85.00,
                "supplier": "Oil Solutions",
                "location": "Sklad C-01"
            }
        ]
        
        materials = []
        for mat_data in materials_data:
            existing = db.query(Material).filter(Material.material_code == mat_data["material_code"]).first()
            if not existing:
                material = Material(**mat_data)
                db.add(material)
                materials.append(material)
                print(f"✅ Created material: {mat_data['material_name']}")
            else:
                materials.append(existing)
                print(f"⏭️  Material already exists: {mat_data['material_name']}")
        
        db.commit()
        
        # ============================================================
        # WORK ORDERS
        # ============================================================
        products = [
            ("WO-2026-001", "Hydraulický lis HP-500", "HP-500"),
            ("WO-2026-002", "Robotické rameno RR-3", "RR-3"),
            ("WO-2026-003", "Díl podvozku C-100", "C-100"),
            ("WO-2026-004", "Motor M-250", "M-250")
        ]
        
        work_orders = []
        for i, (order_num, prod_name, prod_code) in enumerate(products):
            existing = db.query(WorkOrder).filter(WorkOrder.order_number == order_num).first()
            if not existing:
                # Random dates
                days_ago = random.randint(1, 7)
                planned_start = datetime.utcnow() - timedelta(days=days_ago)
                planned_end = planned_start + timedelta(days=random.randint(2, 5))
                
                # Determine status
                if i == 0:
                    status = "in_progress"
                    actual_start = planned_start
                    actual_end = None
                    produced_qty = random.randint(50, 80)
                elif i == 1:
                    status = "completed"
                    actual_start = planned_start
                    actual_end = planned_start + timedelta(days=3)
                    produced_qty = 100
                elif i == 2:
                    status = "planned"
                    actual_start = None
                    actual_end = None
                    produced_qty = 0
                else:
                    status = "in_progress"
                    actual_start = planned_start
                    actual_end = None
                    produced_qty = random.randint(20, 45)
                
                work_order = WorkOrder(
                    order_number=order_num,
                    product_name=prod_name,
                    product_code=prod_code,
                    target_quantity=100,
                    produced_quantity=produced_qty,
                    rejected_quantity=random.randint(0, 5),
                    status=status,
                    priority=random.randint(3, 8),
                    machine_id=machines[i % len(machines)].id,
                    planned_start=planned_start,
                    planned_end=planned_end,
                    actual_start=actual_start,
                    actual_end=actual_end,
                    customer=f"Zákazník {chr(65 + i)}"
                )
                db.add(work_order)
                work_orders.append(work_order)
                print(f"✅ Created work order: {order_num} - {prod_name}")
            else:
                work_orders.append(existing)
                print(f"⏭️  Work order already exists: {order_num}")
        
        db.commit()
        
        # ============================================================
        # PRODUCTION OPERATIONS
        # ============================================================
        operations_template = [
            ("OP-010", "Příprava materiálu", 1),
            ("OP-020", "Řezání", 2),
            ("OP-030", "Ohýbání", 3),
            ("OP-040", "Svařování", 4),
            ("OP-050", "Kontrola kvality", 5)
        ]
        
        for work_order in work_orders[:2]:  # Only for first 2 orders
            for op_code, op_name, seq in operations_template:
                existing = db.query(ProductionOperation).filter(
                    ProductionOperation.work_order_id == work_order.id,
                    ProductionOperation.operation_code == op_code
                ).first()
                
                if not existing:
                    status = "completed" if seq <= 3 else ("in_progress" if seq == 4 else "pending")
                    operation = ProductionOperation(
                        work_order_id=work_order.id,
                        operation_code=op_code,
                        operation_name=op_name,
                        sequence=seq,
                        planned_duration_minutes=random.randint(30, 120),
                        actual_duration_minutes=random.randint(30, 120) if status == "completed" else None,
                        status=status,
                        operator=f"Operátor {random.randint(1, 5)}"
                    )
                    db.add(operation)
        
        db.commit()
        print("✅ Created production operations")
        
        # ============================================================
        # PRODUCTION LOGS
        # ============================================================
        for work_order in work_orders:
            if work_order.status in ["in_progress", "completed"]:
                # Create random production logs
                num_logs = work_order.produced_quantity + work_order.rejected_quantity
                for _ in range(min(num_logs, 20)):  # Limit to 20 logs
                    existing_count = db.query(ProductionLog).filter(
                        ProductionLog.work_order_id == work_order.id
                    ).count()
                    
                    if existing_count < 20:
                        log = ProductionLog(
                            work_order_id=work_order.id,
                            machine_id=work_order.machine_id,
                            timestamp=work_order.actual_start + timedelta(hours=random.randint(0, 48)),
                            quantity=1,
                            is_good=random.random() > 0.05,  # 95% good rate
                            defect_type="Deformace" if random.random() > 0.95 else None,
                            operator=f"Operátor {random.randint(1, 5)}",
                            shift=random.choice(["Ranní", "Odpolední", "Noční"])
                        )
                        db.add(log)
        
        db.commit()
        print("✅ Created production logs")
        
        # ============================================================
        # QUALITY CHECKS
        # ============================================================
        for work_order in work_orders[:3]:
            existing = db.query(QualityCheck).filter(
                QualityCheck.work_order_id == work_order.id
            ).count()
            
            if existing < 2:
                for check_type in ["in_process", "final"]:
                    quality_check = QualityCheck(
                        work_order_id=work_order.id,
                        timestamp=datetime.utcnow() - timedelta(days=random.randint(0, 3)),
                        check_type=check_type,
                        inspector=f"Inspektor {random.randint(1, 3)}",
                        status=random.choice(["passed", "passed", "passed", "conditional"]),
                        sample_size=random.randint(5, 20),
                        defects_found=random.randint(0, 2),
                        measurements={"dimension_a": 10.5, "dimension_b": 25.3, "weight": 2.45},
                        notes="Kontrola proběhla v pořádku" if random.random() > 0.3 else "Nalezeny drobné odchylky"
                    )
                    db.add(quality_check)
        
        db.commit()
        print("✅ Created quality checks")
        
        # ============================================================
        # MATERIAL TRANSACTIONS
        # ============================================================
        transaction_types = ["receipt", "issue", "issue", "issue"]  # More issues than receipts
        
        for material in materials:
            existing = db.query(MaterialTransaction).filter(
                MaterialTransaction.material_id == material.id
            ).count()
            
            if existing < 3:
                for _ in range(random.randint(2, 4)):
                    trans_type = random.choice(transaction_types)
                    quantity = random.uniform(10, 50) if trans_type == "receipt" else random.uniform(5, 20)
                    
                    transaction = MaterialTransaction(
                        material_id=material.id,
                        timestamp=datetime.utcnow() - timedelta(days=random.randint(0, 7)),
                        transaction_type=trans_type,
                        quantity=quantity,
                        unit=material.unit,
                        work_order_id=work_orders[0].id if trans_type == "issue" and random.random() > 0.5 else None,
                        reference_number=f"REF-{random.randint(1000, 9999)}",
                        from_location=material.location if trans_type == "issue" else "Příjem",
                        to_location="Výroba" if trans_type == "issue" else material.location,
                        user=f"User {random.randint(1, 5)}"
                    )
                    db.add(transaction)
        
        db.commit()
        print("✅ Created material transactions")
        
        # ============================================================
        # OEE METRICS
        # ============================================================
        for machine in machines:
            for days_ago in range(1, 8):
                date = datetime.utcnow() - timedelta(days=days_ago)
                
                existing = db.query(OEEMetric).filter(
                    OEEMetric.machine_id == machine.id,
                    OEEMetric.date == date.replace(hour=0, minute=0, second=0, microsecond=0)
                ).first()
                
                if not existing:
                    # Generate realistic OEE data
                    planned_time = 480  # 8 hours
                    downtime = random.randint(10, 60)
                    operating_time = planned_time - downtime
                    
                    total_count = random.randint(80, 120)
                    good_count = int(total_count * random.uniform(0.92, 0.98))
                    reject_count = total_count - good_count
                    
                    ideal_cycle_time = 30  # 30 seconds
                    
                    availability = operating_time / planned_time
                    ideal_production_time = (ideal_cycle_time * total_count) / 60
                    performance = min(ideal_production_time / operating_time, 1.0) if operating_time > 0 else 0
                    quality = good_count / total_count if total_count > 0 else 0
                    oee = availability * performance * quality
                    
                    oee_metric = OEEMetric(
                        machine_id=machine.id,
                        date=date.replace(hour=0, minute=0, second=0, microsecond=0),
                        shift="Ranní",
                        planned_production_time=planned_time,
                        downtime=downtime,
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
        print("✅ Created OEE metrics")

        # ============================================================
        # PRODUCTION PLANS
        # ============================================================
        plan_data = [
            ("PLAN-2026-001", "Hydraulický lis HP-500", "HP-500"),
            ("PLAN-2026-002", "Robotické rameno RR-3", "RR-3"),
            ("PLAN-2026-003", "Díl podvozku C-100", "C-100")
        ]

        for idx, (plan_code, product_name, product_code) in enumerate(plan_data):
            existing = db.query(ProductionPlan).filter(ProductionPlan.plan_code == plan_code).first()
            if not existing:
                planned_start = datetime.utcnow() + timedelta(days=idx)
                planned_end = planned_start + timedelta(days=2)
                plan = ProductionPlan(
                    plan_code=plan_code,
                    product_name=product_name,
                    product_code=product_code,
                    target_quantity=120,
                    status="planned" if idx < 2 else "released",
                    priority=random.randint(3, 8),
                    machine_id=machines[idx % len(machines)].id,
                    planned_start=planned_start,
                    planned_end=planned_end,
                    notes="Plán výroby - demo data"
                )
                db.add(plan)
        db.commit()
        print("✅ Created production plans")

        # ============================================================
        # MAINTENANCE TASKS
        # ============================================================
        for idx, machine in enumerate(machines[:3]):
            existing = db.query(MaintenanceTask).filter(MaintenanceTask.machine_id == machine.id).count()
            if existing < 2:
                task = MaintenanceTask(
                    machine_id=machine.id,
                    task_type=random.choice(["preventive", "inspection", "corrective"]),
                    status=random.choice(["planned", "in_progress"]),
                    scheduled_at=datetime.utcnow() + timedelta(days=idx),
                    assigned_to=f"Technik {idx + 1}",
                    description=f"Údržba stroje {machine.name}",
                    notes="Pravidelná kontrola"
                )
                db.add(task)
        db.commit()
        print("✅ Created maintenance tasks")

        print("\n🎉 MES test data seeded successfully!")
        print("\n📊 Summary:")
        print(f"   - Materials: {db.query(Material).count()}")
        print(f"   - Work Orders: {db.query(WorkOrder).count()}")
        print(f"   - Production Logs: {db.query(ProductionLog).count()}")
        print(f"   - Quality Checks: {db.query(QualityCheck).count()}")
        print(f"   - Material Transactions: {db.query(MaterialTransaction).count()}")
        print(f"   - OEE Metrics: {db.query(OEEMetric).count()}")
        print(f"   - Production Plans: {db.query(ProductionPlan).count()}")
        print(f"   - Maintenance Tasks: {db.query(MaintenanceTask).count()}")
        
    except Exception as e:
        print(f"❌ Error seeding MES data: {e}")
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_mes_data()
