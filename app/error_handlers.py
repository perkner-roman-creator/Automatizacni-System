"""
Global error handling pro FastAPI aplikaci
Custom exception handlers pro strukturované chybové zprávy
"""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from datetime import datetime
import logging
from typing import Dict, Any, Optional


logger = logging.getLogger(__name__)


class APIException(Exception):
    """Base exception pro API"""
    
    def __init__(self, message: str, status_code: int = 500, error_code: Optional[str] = None, **details):
        self.message = message
        self.status_code = status_code
        self.error_code = error_code or "INTERNAL_ERROR"
        self.details = details
        super().__init__(self.message)


class ValidationException(APIException):
    """Validation error"""
    
    def __init__(self, message: str, field: Optional[str] = None, **details):
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="VALIDATION_ERROR",
            field=field,
            **details
        )


class NotFoundException(APIException):
    """Resource not found"""
    
    def __init__(self, resource: str, resource_id: Any = None, **details):
        message = f"{resource} not found"
        if resource_id:
            message += f" (ID: {resource_id})"
        super().__init__(
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="NOT_FOUND",
            resource=resource,
            resource_id=resource_id,
            **details
        )


class UnauthorizedException(APIException):
    """Unauthorized access"""
    
    def __init__(self, message: str = "Unauthorized", **details):
        super().__init__(
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="UNAUTHORIZED",
            **details
        )


class ForbiddenException(APIException):
    """Forbidden access"""
    
    def __init__(self, message: str = "Forbidden", **details):
        super().__init__(
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="FORBIDDEN",
            **details
        )


class ConflictException(APIException):
    """Resource conflict"""
    
    def __init__(self, message: str, **details):
        super().__init__(
            message=message,
            status_code=status.HTTP_409_CONFLICT,
            error_code="CONFLICT",
            **details
        )


class RateLimitException(APIException):
    """Rate limit exceeded"""
    
    def __init__(self, retry_after: int = 60, **details):
        super().__init__(
            message="Rate limit exceeded",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            error_code="RATE_LIMITED",
            retry_after=retry_after,
            **details
        )


def create_error_response(
    message: str,
    status_code: int,
    error_code: str,
    request_path: str,
    **details
) -> Dict[str, Any]:
    """Vytvoř standardní chybovou odpověď"""
    
    response = {
        "error": {
            "code": error_code,
            "message": message,
            "timestamp": datetime.utcnow().isoformat(),
            "path": request_path,
            "details": details if details else None
        }
    }
    
    return response


async def api_exception_handler(request: Request, exc: APIException):
    """Handler pro APIException"""
    
    # Log error
    logger.error(
        f"{exc.error_code}: {exc.message}",
        extra={
            "error_code": exc.error_code,
            "status_code": exc.status_code,
            "details": exc.details
        },
        exc_info=True if exc.status_code >= 500 else False
    )
    
    response = create_error_response(
        message=exc.message,
        status_code=exc.status_code,
        error_code=exc.error_code,
        request_path=str(request.url.path),
        **exc.details
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content=response
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handler pro validation errors"""
    
    errors = []
    for error in exc.errors():
        errors.append({
            "field": ".".join(str(x) for x in error["loc"][1:]),
            "type": error["type"],
            "message": error["msg"]
        })
    
    logger.warning(
        "Validation error",
        extra={
            "errors": errors,
            "path": str(request.url.path)
        }
    )
    
    response = create_error_response(
        message="Validation error",
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        error_code="VALIDATION_ERROR",
        request_path=str(request.url.path),
        validation_errors=errors
    )
    
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=response
    )


async def generic_exception_handler(request: Request, exc: Exception):
    """Handler pro neznámé chyby"""
    
    logger.error(
        f"Unhandled exception: {type(exc).__name__}",
        extra={
            "error_type": type(exc).__name__,
            "path": str(request.url.path)
        },
        exc_info=True
    )
    
    response = create_error_response(
        message="Internal server error",
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        error_code="INTERNAL_ERROR",
        request_path=str(request.url.path),
    )
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=response
    )


def setup_error_handlers(app: FastAPI):
    """Registruj error handlery do FastAPI aplikace"""
    
    # Zaregistruj exception handlers pomocí dekorátoru
    @app.exception_handler(APIException)
    async def handle_api_exception(request: Request, exc: APIException):
        return await api_exception_handler(request, exc)
    
    @app.exception_handler(RequestValidationError)
    async def handle_validation_exception(request: Request, exc: RequestValidationError):
        return await validation_exception_handler(request, exc)
    
    @app.exception_handler(Exception)
    async def handle_generic_exception(request: Request, exc: Exception):
        return await generic_exception_handler(request, exc)
