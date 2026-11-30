import os
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

# Add backend directory to sys.path if not present
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

from app.core.config import settings
from app.core.logging import setup_logging
from app.core.errors import MimicError, mimic_error_handler
from app.db.session import init_db, SessionLocal
from app.jobs.manager import DatabaseJobManager
from app.api.router import api_router

# Setup structured logging with secret redaction
logger = setup_logging(
    log_level=settings.LOG_LEVEL,
    sensitive_secrets={settings.SECRET_KEY, settings.ELEVENLABS_API_KEY, settings.STORAGE_SECRET_KEY}
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup sequence
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION} (Environment: {settings.ENVIRONMENT})")
    
    # 1. Validate environment configuration
    settings.validate_startup()
    
    # 2. Initialize database schema
    init_db()

    # 3. Recover stale or interrupted jobs from previous server run/restart
    try:
        db = SessionLocal()
        try:
            job_mgr = DatabaseJobManager(db)
            recovered = job_mgr.recover_stale_or_interrupted_jobs()
            if recovered > 0:
                logger.warning(f"Startup sweep: Recovered {recovered} orphaned jobs left in queued/processing state")
        finally:
            db.close()
    except Exception as e:
        logger.error(f"Failed to execute startup job recovery sweep: {e}")

    sanitized = settings.get_sanitized_config()
    logger.info(f"Runtime configuration loaded: DB={sanitized['DATABASE_URL']}, Storage={sanitized['STORAGE_PROVIDER']}")
    
    yield
    
    # Shutdown sequence
    logger.info(f"Shutting down {settings.APP_NAME}")


app = FastAPI(
    title=settings.APP_NAME,
    description="Production-grade AI video creation and reconstruction platform.",
    version=settings.APP_VERSION,
    lifespan=lifespan
)

# CORS configuration: avoid wildcard origins with credentials enabled
cors_origins = settings.CORS_ORIGINS
allow_creds = False if cors_origins == ["*"] else True

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=allow_creds,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Error handlers
app.add_exception_handler(MimicError, mimic_error_handler)

# Mount modular API router
app.include_router(api_router)

# Mount static frontend assets
static_path = os.path.abspath(settings.STATIC_DIR)
if not os.path.exists(static_path):
    local_static = os.path.join(CURRENT_DIR, "static")
    if os.path.exists(local_static):
        static_path = local_static

if os.path.exists(static_path):
    app.mount("/", StaticFiles(directory=static_path, html=True), name="static")
    logger.info(f"Mounted static frontend from {static_path}")
else:
    logger.warning(f"Static directory not found at {static_path}")
