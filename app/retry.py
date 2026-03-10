"""Retry mechanism with exponential backoff and dead letter queue"""
import logging
import hashlib
import json
from datetime import datetime, timedelta
from typing import Callable, Any, Optional
from functools import wraps
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log
)
import requests
from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, JSON
from sqlalchemy.orm import Session
from app.database import Base

logger = logging.getLogger(__name__)

# Dead Letter Queue Model
class DeadLetterQueue(Base):
    """Store failed messages for later retry"""
    __tablename__ = "dead_letter_queue"
    
    id = Column(Integer, primary_key=True, index=True)
    message_id = Column(String(100), unique=True, index=True)
    operation = Column(String(100), index=True)
    payload = Column(JSON)
    error_message = Column(Text)
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=5)
    next_retry_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_attempt_at = Column(DateTime, default=datetime.utcnow)
    is_resolved = Column(Boolean, default=False)
    resolved_at = Column(DateTime, nullable=True)

# Idempotency Keys Model
class IdempotencyKey(Base):
    """Store idempotency keys to prevent duplicate operations"""
    __tablename__ = "idempotency_keys"
    
    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(255), unique=True, index=True, nullable=False)
    response_data = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    expires_at = Column(DateTime, index=True)

def create_retry_decorator(
    max_attempts: int = 3,
    min_wait: int = 1,
    max_wait: int = 10,
    exceptions: tuple = (Exception,)
):
    """Create a retry decorator with configurable parameters"""
    return retry(
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential(multiplier=1, min=min_wait, max=max_wait),
        retry=retry_if_exception_type(exceptions),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True
    )

# Default retry decorator for API calls
retry_api_call = create_retry_decorator(
    max_attempts=3,
    min_wait=2,
    max_wait=30,
    exceptions=(requests.exceptions.RequestException, ConnectionError, TimeoutError)
)

def with_idempotency(operation: str):
    """Decorator to make operations idempotent"""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Extract idempotency key from kwargs or generate one
            idempotency_key = kwargs.pop('idempotency_key', None)
            db = kwargs.get('db')
            
            if not idempotency_key or not db:
                # If no key or db, just execute
                return func(*args, **kwargs)
            
            # Check if this operation was already performed
            existing = db.query(IdempotencyKey).filter(
                IdempotencyKey.key == idempotency_key
            ).first()
            
            if existing and existing.expires_at > datetime.utcnow():  # type: ignore
                # Return cached response
                logger.info(f"Idempotent operation {operation}: returning cached response for key {idempotency_key}")
                return existing.response_data
            
            # Execute the operation
            result = func(*args, **kwargs)
            
            # Store the result
            if existing:
                existing.response_data = result  # type: ignore
                existing.expires_at = datetime.utcnow() + timedelta(hours=24)  # type: ignore
            else:
                idempotency_record = IdempotencyKey(
                    key=idempotency_key,
                    response_data=result,
                    expires_at=datetime.utcnow() + timedelta(hours=24)
                )
                db.add(idempotency_record)
            
            db.commit()
            return result
        
        return wrapper
    return decorator

def generate_message_id(operation: str, payload: dict) -> str:
    """Generate a unique message ID based on operation and payload"""
    content = f"{operation}:{json.dumps(payload, sort_keys=True)}"
    return hashlib.sha256(content.encode()).hexdigest()

def add_to_dlq(
    db: Session,
    operation: str,
    payload: dict,
    error: Exception,
    max_retries: int = 5
) -> DeadLetterQueue:
    """Add a failed message to the dead letter queue"""
    message_id = generate_message_id(operation, payload)
    
    # Check if message already in DLQ
    existing = db.query(DeadLetterQueue).filter(
        DeadLetterQueue.message_id == message_id
    ).first()
    
    if existing and not existing.is_resolved:  # type: ignore
        # Update existing
        existing.retry_count += 1  # type: ignore
        existing.error_message = str(error)  # type: ignore
        existing.last_attempt_at = datetime.utcnow()  # type: ignore
        
        if existing.retry_count < max_retries:  # type: ignore
            # Calculate next retry time with exponential backoff
            wait_minutes = 2 ** int(existing.retry_count)  # type: ignore
            existing.next_retry_at = datetime.utcnow() + timedelta(minutes=wait_minutes)  # type: ignore
        else:
            logger.error(f"Message {message_id} exceeded max retries ({max_retries})")
        
        db.commit()
        return existing
    elif not existing:
        # Create new DLQ entry
        dlq_entry = DeadLetterQueue(
            message_id=message_id,
            operation=operation,
            payload=payload,
            error_message=str(error),
            max_retries=max_retries,
            next_retry_at=datetime.utcnow() + timedelta(minutes=2)
        )
        db.add(dlq_entry)
        db.commit()
        db.refresh(dlq_entry)
        return dlq_entry
    
    return existing

def retry_from_dlq(db: Session, dlq_id: int, execute_func: Callable) -> bool:
    """Retry a message from the dead letter queue"""
    dlq_entry = db.query(DeadLetterQueue).filter(DeadLetterQueue.id == dlq_id).first()
    
    if not dlq_entry:
        raise ValueError(f"DLQ entry {dlq_id} not found")
    
    if dlq_entry.is_resolved:  # type: ignore
        raise ValueError(f"DLQ entry {dlq_id} is already resolved")
    
    try:
        # Execute the operation
        result = execute_func(dlq_entry.payload)  # type: ignore
        
        # Mark as resolved
        dlq_entry.is_resolved = True  # type: ignore
        dlq_entry.resolved_at = datetime.utcnow()  # type: ignore
        db.commit()
        
        logger.info(f"Successfully retried DLQ entry {dlq_id}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to retry DLQ entry {dlq_id}: {e}")
        add_to_dlq(db, str(dlq_entry.operation), dict(dlq_entry.payload) if dlq_entry.payload else {}, e, int(dlq_entry.max_retries))  # type: ignore
        return False

def get_pending_dlq_messages(db: Session, limit: int = 10):
    """Get messages from DLQ that are ready for retry"""
    now = datetime.utcnow()
    return db.query(DeadLetterQueue).filter(
        DeadLetterQueue.is_resolved == False,  # type: ignore
        DeadLetterQueue.retry_count < DeadLetterQueue.max_retries,  # type: ignore
        DeadLetterQueue.next_retry_at <= now  # type: ignore
    ).limit(limit).all()
