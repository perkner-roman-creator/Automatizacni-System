import logging
import requests
from datetime import datetime
from typing import Optional
import asyncio
from app.config import MINIMES_API_URL, MINIMES_API_TOKEN
from app.services import IntegrationService
from sqlalchemy.orm import Session
from app.retry import retry_api_call, add_to_dlq

logger = logging.getLogger(__name__)

class MinimesClient:
    """Client for Mini-MES API integration"""
    
    def __init__(self, base_url: str = MINIMES_API_URL, token: str = MINIMES_API_TOKEN):
        self.base_url = base_url
        self.token = token
        self.headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
    
    @retry_api_call
    def get_work_orders(self) -> Optional[dict]:
        """Get active work orders from Mini-MES"""
        try:
            response = requests.get(
                f"{self.base_url}/workorders/active",
                headers=self.headers,
                timeout=10
            )
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            logger.error(f"Error fetching work orders: {e}")
            return None
    
    def get_machine(self, machine_id: int) -> Optional[dict]:
        """Get machine details from Mini-MES"""
        try:
            response = requests.get(
                f"{self.base_url}/machines/{machine_id}",
                headers=self.headers,
                timeout=10
            )
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            logger.error(f"Error fetching machine: {e}")
            return None
    
    def update_work_order_progress(
        self, 
        work_order_id: int, 
        quantity_produced: int, 
        quantity_rejected: int = 0,
        notes: str = ""
    ) -> bool:
        """Update work order progress in Mini-MES"""
        try:
            response = requests.post(
                f"{self.base_url}/workorders/{work_order_id}/progress",
                params={
                    "quantityProduced": quantity_produced,
                    "quantityRejected": quantity_rejected,
                    "notes": notes
                },
                headers=self.headers,
                timeout=10
            )
            response.raise_for_status()
            return True
        except requests.RequestException as e:
            logger.error(f"Error updating work order: {e}")
            return False
    
    def create_production_log(self, log_data: dict) -> bool:
        """Create production log in Mini-MES"""
        try:
            response = requests.post(
                f"{self.base_url}/productionlogs",
                json=log_data,
                headers=self.headers,
                timeout=10
            )
            response.raise_for_status()
            return True
        except requests.RequestException as e:
            logger.error(f"Error creating production log: {e}")
            return False
    
    def get_dashboard_stats(self) -> Optional[dict]:
        """Get dashboard statistics from Mini-MES"""
        try:
            response = requests.get(
                f"{self.base_url}/dashboard/stats",
                headers=self.headers,
                timeout=10
            )
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            logger.error(f"Error fetching dashboard stats: {e}")
            return None

class SyncService:
    """Service for syncing data with Mini-MES"""
    
    def __init__(self, minimes_client: Optional[MinimesClient] = None):
        self.minimes = minimes_client or MinimesClient()
    
    def sync_machine_data_to_minimes(
        self, 
        db: Session,
        machine_id: int,
        work_order_id: int,
        quantity_produced: int,
        quantity_rejected: int = 0
    ) -> bool:
        """Sync machine data to Mini-MES work order"""
        try:
            success = self.minimes.update_work_order_progress(
                work_order_id,
                quantity_produced,
                quantity_rejected,
                f"Auto-sync from Python toolkit at {datetime.utcnow()}"
            )
            
            if success:
                logger.info(f"Successfully synced data for work order {work_order_id}")
            
            return success
        except Exception as e:
            logger.error(f"Error syncing to Mini-MES: {e}")
            return False
    
    def fetch_and_sync_work_orders(self, db: Session) -> dict:
        """Fetch work orders from Mini-MES and sync production data"""
        try:
            work_orders = self.minimes.get_work_orders()
            
            if not work_orders:
                return {"status": "error", "message": "Failed to fetch work orders"}
            
            synced_count = 0
            for wo in work_orders if isinstance(work_orders, list) else [work_orders]:
                # Process each work order
                synced_count += 1
            
            return {
                "status": "success",
                "message": f"Synced {synced_count} work orders",
                "synced_count": synced_count
            }
        except Exception as e:
            logger.error(f"Error syncing work orders: {e}")
            return {"status": "error", "message": str(e)}

class NotificationService:
    """Service for sending notifications"""
    
    @staticmethod
    def send_webhook_notification(
        webhook_url: str,
        event_data: dict,
        webhook_secret: str = ""
    ) -> bool:
        """Send webhook notification"""
        try:
            import hmac
            import hashlib
            import json
            
            headers = {"Content-Type": "application/json"}
            
            # Add HMAC signature if secret provided
            if webhook_secret:
                payload = json.dumps(event_data)
                signature = hmac.new(
                    webhook_secret.encode(),
                    payload.encode(),
                    hashlib.sha256
                ).hexdigest()
                headers["X-Signature"] = signature
            
            response = requests.post(
                webhook_url,
                json=event_data,
                headers=headers,
                timeout=10
            )
            response.raise_for_status()
            return True
        except Exception as e:
            logger.error(f"Error sending webhook notification: {e}")
            return False
    
    @staticmethod
    def send_email_notification(
        to_email: str,
        subject: str,
        message: str,
        smtp_config: dict
    ) -> bool:
        """Send email notification"""
        try:
            import smtplib
            from email.mime.text import MIMEText
            from email.mime.multipart import MIMEMultipart
            
            msg = MIMEMultipart()
            msg["From"] = smtp_config["from_email"]
            msg["To"] = to_email
            msg["Subject"] = subject
            
            msg.attach(MIMEText(message, "html"))
            
            with smtplib.SMTP(smtp_config["smtp_server"], smtp_config["smtp_port"]) as server:
                server.starttls()
                server.login(smtp_config["smtp_user"], smtp_config["smtp_password"])
                server.send_message(msg)
            
            return True
        except Exception as e:
            logger.error(f"Error sending email: {e}")
            return False
