from datetime import datetime, timezone
from typing import Any, Optional
from fastapi import Request, status
from fastapi.responses import JSONResponse


class MimicError(Exception):
    """Base exception for Mimic domain errors."""
    def __init__(self, message: str, error_code: str = "INTERNAL_ERROR", status_code: int = 500, details: Optional[Any] = None):
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        self.details = details


class ConfigurationError(MimicError):
    def __init__(self, message: str, error_code: str = "CONFIGURATION_ERROR", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code=error_code,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            details=details
        )


class NotFoundError(MimicError):
    def __init__(self, message: str, resource: str = "Resource", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code=f"{resource.upper()}_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
            details=details
        )


class ValidationError(MimicError):
    def __init__(self, message: str, details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="VALIDATION_ERROR",
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", status.HTTP_422_UNPROCESSABLE_ENTITY),
            details=details
        )


class MediaValidationError(MimicError):
    def __init__(self, message: str, error_code: str = "INVALID_MEDIA_FILE", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code=error_code,
            status_code=status.HTTP_400_BAD_REQUEST,
            details=details
        )


class AnalysisError(MimicError):
    def __init__(self, message: str, error_code: str = "ANALYSIS_FAILED", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code=error_code,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            details=details
        )


class StorageError(MimicError):
    def __init__(self, message: str, error_code: str = "STORAGE_ERROR", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code=error_code,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            details=details
        )


class RenderingError(MimicError):
    def __init__(self, message: str, error_code: str = "RENDERING_ERROR", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code=error_code,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            details=details
        )


def create_error_response(status_code: int, message: str, error_code: str, details: Optional[Any] = None) -> JSONResponse:
    content = {
        "success": False,
        "status_code": status_code,
        "detail": message,
        "error": {
            "code": error_code,
            "message": message,
            "details": details,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    }
    return JSONResponse(status_code=status_code, content=content)


async def mimic_error_handler(request: Request, exc: MimicError) -> JSONResponse:
    return create_error_response(
        status_code=exc.status_code,
        message=exc.message,
        error_code=exc.error_code,
        details=exc.details
    )
