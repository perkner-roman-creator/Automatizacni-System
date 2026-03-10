import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

# Database
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./automation.db")

# FastAPI
API_TITLE = "Python Automation & Integration Toolkit"
API_VERSION = "1.0.0"
DEBUG = os.getenv("DEBUG", "True") == "True"

# Mini-MES Integration
MINIMES_API_URL = os.getenv("MINIMES_API_URL", "http://localhost:5000/api")
MINIMES_API_TOKEN = os.getenv("MINIMES_API_TOKEN", "")

# Machine Simulator
SIMULATOR_ENABLED = os.getenv("SIMULATOR_ENABLED", "True") == "True"
SIMULATOR_MACHINES = [
    {"id": "MACHINE_001", "name": "CNC Fréza 1", "type": "CNC"},
    {"id": "MACHINE_002", "name": "CNC Soustruh 1", "type": "CNC"},
    {"id": "MACHINE_003", "name": "Svářečka 1", "type": "Svařování"},
    {"id": "MACHINE_004", "name": "Montážní linka 1", "type": "Montáž"}
]

# Scheduler
SCHEDULER_ENABLED = os.getenv("SCHEDULER_ENABLED", "True") == "True"
DATA_COLLECTION_INTERVAL = int(os.getenv("DATA_COLLECTION_INTERVAL", "60"))  # seconds
CLEANUP_INTERVAL = int(os.getenv("CLEANUP_INTERVAL", "86400"))  # 24 hours

# Notifications
ENABLE_EMAIL_NOTIFICATIONS = os.getenv("ENABLE_EMAIL_NOTIFICATIONS", "False") == "True"
SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
EMAIL_FROM = os.getenv("EMAIL_FROM", "noreply@automation.local")

# Webhook Notifications
WEBHOOK_URL = os.getenv("WEBHOOK_URL", "")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")

# Logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_DIR = os.path.join(BASE_DIR, "logs")

# Security
SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-change-in-production-12345678901234567890")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))  # 24 hours
os.makedirs(LOG_DIR, exist_ok=True)
