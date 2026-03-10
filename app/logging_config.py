"""
Logging configuration pro Python Automation Toolkit
Strukturované JSON logging pro lepší monitorování
"""

import logging
import json
from datetime import datetime
from typing import Any, Dict
import sys


class JSONFormatter(logging.Formatter):
    """Custom JSON formatter pro strukturované logování"""

    def format(self, record: logging.LogRecord) -> str:
        """Formátuj log record jako JSON"""
        log_data: Dict[str, Any] = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        # Přidej extra pole pokud existují v record.__dict__
        # (custom atributy přidané do logger.info(..., extra={...}))
        extra_fields = {
            k: v for k, v in record.__dict__.items()
            if k not in [
                "name", "msg", "args", "created", "filename", "funcName", "levelname",
                "levelno", "lineno", "module", "msecs", "message", "pathname", "process",
                "processName", "relativeCreated", "thread", "threadName", "exc_info",
                "exc_text", "stack_info", "getMessage"
            ]
        }
        if extra_fields:
            log_data.update(extra_fields)

        # Přidej exception informace pokud existují
        if record.exc_info and record.exc_info[0] is not None:
            log_data["exception"] = {
                "type": record.exc_info[0].__name__,
                "message": str(record.exc_info[1]),
                "traceback": self.formatException(record.exc_info)
            }

        return json.dumps(log_data, default=str)


def setup_logging(level=logging.INFO):
    """Setup logging pro aplikaci"""
    
    # Root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    # Handler pro console
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)

    # JSON formatter
    json_formatter = JSONFormatter()
    console_handler.setFormatter(json_formatter)

    # Odstraň existující handlery
    root_logger.handlers.clear()

    # Přidej nový handler
    root_logger.addHandler(console_handler)

    # Vytlum noisy loggery
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy").setLevel(logging.WARNING)

    return root_logger


class RequestLogger:
    """Middleware pro logování requestů"""

    def __init__(self, logger: logging.Logger):
        self.logger = logger

    def log_request(self, method: str, path: str, status_code: int, duration: float, **extra):
        """Log HTTP request"""
        log_data = {
            "event": "http_request",
            "method": method,
            "path": path,
            "status_code": status_code,
            "duration_ms": duration * 1000,
        }
        log_data.update(extra)
        
        self.logger.info(
            f"{method} {path} {status_code}",
            extra={"extra_data": log_data}
        )

    def log_error(self, method: str, path: str, error: Exception, **extra):
        """Log HTTP error"""
        log_data = {
            "event": "http_error",
            "method": method,
            "path": path,
            "error_type": type(error).__name__,
            "error_message": str(error),
        }
        log_data.update(extra)
        
        self.logger.error(
            f"{method} {path} ERROR: {error}",
            extra={"extra_data": log_data},
            exc_info=True
        )


class ServiceLogger:
    """Logger pro service layer"""

    def __init__(self, logger: logging.Logger):
        self.logger = logger

    def log_operation(self, operation: str, entity: str, **data):
        """Log service operation"""
        log_data = {
            "event": "service_operation",
            "operation": operation,
            "entity": entity,
        }
        log_data.update(data)
        
        self.logger.info(
            f"{operation} {entity}",
            extra={"extra_data": log_data}
        )

    def log_data_collection(self, machine_id: int, records_count: int, duration: float):
        """Log data collection"""
        log_data = {
            "event": "data_collection",
            "machine_id": machine_id,
            "records_count": records_count,
            "duration_ms": duration * 1000,
        }
        
        self.logger.info(
            f"Collected {records_count} records from machine {machine_id}",
            extra={"extra_data": log_data}
        )

    def log_anomaly_detected(self, machine_id: int, anomaly_type: str, value: float, threshold: float):
        """Log anomaly detection"""
        log_data = {
            "event": "anomaly_detected",
            "machine_id": machine_id,
            "anomaly_type": anomaly_type,
            "value": value,
            "threshold": threshold,
            "severity": "high" if abs(value - threshold) > threshold * 0.5 else "medium"
        }
        
        self.logger.warning(
            f"Anomaly detected on machine {machine_id}: {anomaly_type}={value}",
            extra={"extra_data": log_data}
        )

    def log_integration_sync(self, system: str, records_synced: int, status: str, **extra):
        """Log system integration"""
        log_data = {
            "event": "integration_sync",
            "system": system,
            "records_synced": records_synced,
            "status": status,
        }
        log_data.update(extra)
        
        level = logging.INFO if status == "success" else logging.ERROR
        self.logger.log(
            level,
            f"Integration sync with {system}: {status}",
            extra={"extra_data": log_data}
        )


# Glob instance
logger = setup_logging()
request_logger = RequestLogger(logger)
service_logger = ServiceLogger(logger)
