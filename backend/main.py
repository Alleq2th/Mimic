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
from app.db.session import init_db
from app.api.router import api_router

# Setup structured logging
logger = setup_logging(
    log_level=settings.LOG_LEVEL,
    sensitive_secrets={settings.SECRET_KEY, settings.ELEVENLABS_API_KEY, settings.STORAGE_SECRET_KEY}
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup sequence
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION} ({settings.ENVIRONMENT})")
    settings.validate_startup()
    init_db()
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

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Error handlers
app.add_exception_handler(MimicError, mimic_error_handler)

# Mount modular API router
app.include_router(api_router)

# Mount static frontend assets
static_path = os.path.abspath(settings.STATIC_DIR)
# Fallback to local static directory if running outside Docker container
if not os.path.exists(static_path):
    local_static = os.path.join(CURRENT_DIR, "static")
    if os.path.exists(local_static):
        static_path = local_static

if os.path.exists(static_path):
    app.mount("/", StaticFiles(directory=static_path, html=True), name="static")
    logger.info(f"Mounted static frontend from {static_path}")
else:
    logger.warning(f"Static directory not found at {static_path}")

# Compatibility exports for legacy scripts
OUTPUT_DIR = settings.STORAGE_LOCAL_DIR
STATIC_DIR = static_path
