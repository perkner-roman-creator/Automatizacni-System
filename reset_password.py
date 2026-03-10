#!/usr/bin/env python
"""Reset admin password"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from app.database import SessionLocal
from app.user_models import User
from app.auth import get_password_hash, verify_password

db = SessionLocal()
admin = db.query(User).filter(User.username == 'admin').first()
if admin:
    new_hash = get_password_hash('admin123')
    admin.hashed_password = new_hash
    db.commit()
    print(f'✅ Heslo admina aktualizováno')
    
    # Ověřit
    is_valid = verify_password('admin123', admin.hashed_password)
    print(f'✅ Ověření hesla: {is_valid}')
else:
    print('❌ Admin nenalezen')
db.close()
