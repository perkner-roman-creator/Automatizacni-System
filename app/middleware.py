"""Idempotency middleware for FastAPI"""
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
import hashlib
import json
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.retry import IdempotencyKey
import logging

logger = logging.getLogger(__name__)

class IdempotencyMiddleware(BaseHTTPMiddleware):
    """Middleware to handle idempotency keys"""
    
    def __init__(self, app, ttl_hours: int = 24):
        super().__init__(app)
        self.ttl_hours = ttl_hours
        self.idempotent_methods = {"POST", "PUT", "PATCH"}
    
    async def dispatch(self, request: Request, call_next):
        # Only apply to idempotent methods
        if request.method not in self.idempotent_methods:
            return await call_next(request)
        
        # Get idempotency key from header
        idempotency_key = request.headers.get("X-Idempotency-Key")
        
        if not idempotency_key:
            # No idempotency key, proceed normally
            return await call_next(request)
        
        # Check if we've seen this key before
        db = SessionLocal()
        try:
            existing = db.query(IdempotencyKey).filter(
                IdempotencyKey.key == idempotency_key
            ).first()
            
            if existing and existing.expires_at > datetime.utcnow():  # type: ignore
                # Return cached response
                logger.info(f"Idempotency hit for key: {idempotency_key}")
                return JSONResponse(
                    content=existing.response_data,
                    status_code=200,
                    headers={"X-Idempotency-Replay": "true"}
                )
            
            # Process request
            response = await call_next(request)
            
            # Store response if successful (2xx status code)
            if 200 <= response.status_code < 300:
                # Read response body
                body = b""
                async for chunk in response.body_iterator:  # type: ignore
                    body += chunk
                
                try:
                    response_data = json.loads(body.decode())
                except:
                    response_data = {"status": "success"}
                
                # Store in database
                if existing:
                    existing.response_data = response_data  # type: ignore
                    existing.expires_at = datetime.utcnow() + timedelta(hours=self.ttl_hours)  # type: ignore
                else:
                    idempotency_record = IdempotencyKey(
                        key=idempotency_key,
                        response_data=response_data,
                        expires_at=datetime.utcnow() + timedelta(hours=self.ttl_hours)
                    )
                    db.add(idempotency_record)
                
                db.commit()
                
                # Return response with body
                return Response(
                    content=body,
                    status_code=response.status_code,
                    headers=dict(response.headers),
                    media_type=response.media_type
                )
            
            return response
            
        finally:
            db.close()
