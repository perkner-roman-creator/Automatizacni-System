from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker, declarative_base
from app.config import DATABASE_URL

sqlite_kwargs = {}
pool_kwargs = {}

if "sqlite" in DATABASE_URL:
    sqlite_kwargs = {"check_same_thread": False}
    # In-memory SQLite needs StaticPool so connections share the same DB
    if ":memory:" in DATABASE_URL:
        pool_kwargs = {"poolclass": StaticPool}

engine = create_engine(
    DATABASE_URL,
    connect_args=sqlite_kwargs,
    **pool_kwargs
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    """Dependency for getting database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    """Initialize database tables"""
    # Ensure all SQLAlchemy models are imported before create_all.
    import app.models  # noqa: F401
    import app.user_models  # noqa: F401
    import app.extended_models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _seed_default_users()
    _seed_default_machines()
    _seed_sample_machine_data()

def _seed_default_users():
    """Seed default admin user if none exists"""
    from app.user_models import User
    from app.auth import get_password_hash
    
    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.username == "admin").first()
        if not existing:
            admin = User(
                username="admin",
                email="admin@localhost",
                hashed_password=get_password_hash("admin123"),
                full_name="Administrator",
                is_active=True,
                is_admin=True
            )
            db.add(admin)
            db.commit()
            print("✅ Default admin user created (username: admin, password: admin123)")
        elif not (existing.hashed_password or "").startswith("$argon2"):
            existing.hashed_password = get_password_hash("admin123")
            db.commit()
            print("✅ Default admin user password rehashed to argon2")
    finally:
        db.close()

def _seed_default_machines():
    """Seed default machines if none exist"""
    from app.models import Machine
    from app.config import SIMULATOR_MACHINES
    
    db = SessionLocal()
    try:
        test_machine = db.query(Machine).filter(Machine.machine_code == "TEST-001").first()
        if test_machine:
            db.delete(test_machine)
            db.commit()
            print("✅ Removed test machine TEST-001")

        # Check if machines exist
        existing = db.query(Machine).first()
        if not existing:
            for machine_config in SIMULATOR_MACHINES:
                machine = Machine(
                    machine_code=machine_config["id"],
                    name=machine_config["name"],
                    type=machine_config["type"],
                    is_active=True
                )
                db.add(machine)
            db.commit()
            print(f"✅ Created {len(SIMULATOR_MACHINES)} default machines")
    finally:
        db.close()


def _seed_sample_machine_data():
    """Seed a small historical dataset so charts show range differences"""
    from datetime import datetime, timedelta
    import random
    from app.models import Machine, MachineData

    db = SessionLocal()
    try:
        existing_count = db.query(MachineData).count()
        if existing_count >= 50:
            return

        machines = db.query(Machine).all()
        if not machines:
            return

        now = datetime.utcnow()
        hours_back = 7 * 24  # last 7 days, hourly
        rows = []

        for machine in machines:
            base_temp = random.uniform(50, 65)
            base_pressure = random.uniform(1.1, 1.6)
            base_vibration = random.uniform(0.6, 1.4)
            base_power = random.uniform(60, 90)

            for h in range(hours_back):
                ts = now - timedelta(hours=h)
                rows.append(MachineData(
                    machine_id=machine.id,
                    timestamp=ts,
                    temperature=round(base_temp + random.uniform(-5, 5), 2),
                    pressure=round(base_pressure + random.uniform(-0.2, 0.2), 2),
                    vibration=round(base_vibration + random.uniform(-0.5, 0.5), 2),
                    humidity=round(random.uniform(35, 60), 2),
                    rpm=round(random.uniform(900, 1600), 2),
                    power_consumption=round(base_power + random.uniform(-15, 15), 2),
                    status="running",
                    metadata_info={"source": "seed", "synthetic": True}
                ))

        if rows:
            db.bulk_save_objects(rows)
            db.commit()
            print(f"✅ Seeded {len(rows)} historical measurements across {len(machines)} machines (existing: {existing_count})")
    finally:
        db.close()
