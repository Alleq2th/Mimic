from fastapi import APIRouter
from .health import router as health_router
from .projects import router as projects_router
from .jobs import router as jobs_router
from .analysis import router as analysis_router
from .legacy import router as legacy_router
from .creative import router as creative_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(projects_router)
api_router.include_router(jobs_router)
api_router.include_router(analysis_router)
api_router.include_router(creative_router)
api_router.include_router(legacy_router)
