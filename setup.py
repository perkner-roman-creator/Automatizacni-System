"""Quick setup script for first-time users"""
import sys
import os

# Add app to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.database import SessionLocal, init_db
from app.user_models import User
from app.auth import get_password_hash

def create_admin_user():
    """Create default admin user"""
    init_db()
    db = SessionLocal()
    
    try:
        # Check if admin exists
        existing = db.query(User).filter(User.username == "admin").first()
        
        if existing:
            print("❌ Admin user already exists!")
            print(f"   Username: {existing.username}")
            print(f"   Email: {existing.email}")
            return False
        
        # Create admin
        admin = User(
            username="admin",
            email="admin@automation.local",
            hashed_password=get_password_hash("admin123"),
            full_name="System Administrator",
            is_admin=True,
            is_active=True
        )
        
        db.add(admin)
        db.commit()
        db.refresh(admin)
        
        print("✅ Admin user created successfully!")
        print("")
        print("📝 Login credentials:")
        print("   Username: admin")
        print("   Password: admin123")
        print("")
        print("⚠️  IMPORTANT: Change the password after first login!")
        print("")
        print("🔐 Login at: POST http://localhost:8000/api/auth/login")
        print("")
        return True
        
    except Exception as e:
        print(f"❌ Error creating admin user: {e}")
        db.rollback()
        return False
    finally:
        db.close()

if __name__ == "__main__":
    print("="*60)
    print("  Python Automation Toolkit - Setup")
    print("="*60)
    print("")
    
    create_admin_user()
    
    print("="*60)
    print("  Next steps:")
    print("="*60)
    print("1. Start the server:")
    print("   python -m uvicorn app.main:app --reload")
    print("")
    print("2. Open Swagger UI:")
    print("   http://localhost:8000/docs")
    print("")
    print("3. Start frontend (optional):")
    print("   cd frontend && npm install && npm run dev")
    print("="*60)
