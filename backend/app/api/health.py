import shutil
import logging
from typing import Dict, Any
from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import text
from ..core.config import settings
from ..db.session import get_db
from ..storage import get_storage
from ..integrations.voice_provider import VOICES

router = APIRouter(tags=["Health & Readiness"])
logger = logging.getLogger("mimic.health")


@router.get("/health")
@router.get("/api/health")
def health_check() -> Dict[str, Any]:
    """Lightweight health check for Render and external load balancers."""
    return {
        "status": "online",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "ffmpeg": bool(shutil.which("ffmpeg")),
        "voices_count": len(VOICES)
    }


@router.get("/api/ready")
def readiness_check(db: Session = Depends(get_db)) -> JSONResponse:
    """
    In-depth readiness probe verifying database connectivity, storage writability, and system binaries.
    Returns HTTP 503 if any critical dependency is unavailable.
    Sanitizes all error messages to never leak connection strings or internal paths.
    """
    checks = {
        "database": False,
        "storage": False,
        "ffmpeg": bool(shutil.which("ffmpeg")),
        "ffprobe": bool(shutil.which("ffprobe"))
    }

    # 1. Database check
    try:
        db.execute(text("SELECT 1"))
        checks["database"] = True
    except Exception as e:
        logger.error(f"Readiness probe failed database check: {e}")
        checks["database_error"] = "Database connection failed"

    # 2. Storage check
    try:
        storage = get_storage()
        test_key = "healthcheck_probe.txt"
        storage.save_file(b"mimic-ready", test_key)
        checks["storage"] = storage.file_exists(test_key)
        storage.delete_file(test_key)
    except Exception as e:
        logger.error(f"Readiness probe failed storage check: {e}")
        checks["storage_error"] = "Storage filesystem is not writable"

    all_ready = checks["database"] and checks["storage"] and checks["ffmpeg"]
    http_status = status.HTTP_200_OK if all_ready else status.HTTP_503_SERVICE_UNAVAILABLE

    return JSONResponse(
        status_code=http_status,
        content={
            "ready": all_ready,
            "status_code": http_status,
            "checks": checks
        }
    )
