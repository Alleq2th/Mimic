"""
Video Intelligence and Visual DNA API.

Security & Access Control Architecture Note:
Mimic currently operates in a single-tenant workspace architecture without an end-user
authentication or session management system (no user accounts, passwords, or bearer tokens).
Project ownership and access control in this module validate project relational integrity
(e.g., verifying project existence on upload, enforcing project scoping on job and asset
retrieval when project_id is provided, and preventing cross-project asset access).
These endpoints are NOT production multi-user secure. Multi-tenant production deployments
must place an authentication layer (e.g., OAuth2, OIDC, or API Gateway auth) in front
of these endpoints and bind projects/jobs to verified tenant identities before exposing
them to multiple untrusted users.
"""

import os
import re
import uuid
import json
import logging
import aiofiles
from typing import Optional
from fastapi import APIRouter, Depends, BackgroundTasks, UploadFile, File, Form, HTTPException, status
from fastapi.responses import FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from ..db.session import get_db
from ..services.job_service import JobService
from ..schemas.job import JobResponse
from ..schemas.visual_dna import VisualDNAProfile
from ..schemas.common import JobType, JobStatus
from ..db.models.job import JobModel
from ..db.models.project import ProjectModel
from ..core.config import settings
from ..core.errors import NotFoundError, MediaValidationError
from ..jobs.worker import get_job_worker
from ..storage import get_storage
from ..intelligence.media_validator import SUPPORTED_EXTENSIONS, MediaValidator

logger = logging.getLogger("mimic.api.analysis")

router = APIRouter(prefix="/api/analysis", tags=["Video Intelligence"])


@router.post("/upload", response_model=JobResponse, status_code=status.HTTP_202_ACCEPTED)
async def upload_reference_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    project_id: Optional[str] = Form(None),
    name: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """
    Upload a reference video for automated visual intelligence and Visual DNA profiling.
    Validates file container, writes safely to temporary storage, and enqueues background analysis.
    If project_id is provided, verifies that the target project exists before creating the job.
    """
    if project_id:
        target_project = db.query(ProjectModel).filter(ProjectModel.id == project_id).first()
        if not target_project:
            raise NotFoundError(f"Project '{project_id}' not found", resource="Project")

    raw_filename = file.filename or "reference_video.mp4"
    safe_basename = os.path.basename(raw_filename)
    ext = os.path.splitext(safe_basename)[1].lower()

    if ext not in SUPPORTED_EXTENSIONS:
        raise MediaValidationError(
            f"Unsupported container format '{ext}'. Supported formats: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
            error_code="UNSUPPORTED_FORMAT"
        )

    temp_dir = settings.TEMP_DIR
    os.makedirs(temp_dir, exist_ok=True)
    temp_filename = f"upload_{uuid.uuid4().hex}{ext}"
    temp_path = os.path.join(temp_dir, temp_filename)

    # Stream chunks and enforce upload size limits safely
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    total_written = 0

    try:
        async with aiofiles.open(temp_path, "wb") as out_file:
            while chunk := await file.read(1024 * 1024):  # 1MB chunks
                total_written += len(chunk)
                if total_written > max_bytes:
                    raise MediaValidationError(
                        f"File size exceeds maximum allowed upload limit of {settings.MAX_UPLOAD_SIZE_MB} MB",
                        error_code="FILE_TOO_LARGE"
                    )
                await out_file.write(chunk)
    except Exception as e:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass
        if isinstance(e, MediaValidationError):
            raise e
        raise MediaValidationError(f"Failed to receive upload: {str(e)}", error_code="UPLOAD_STREAM_FAILED") from e

    if total_written == 0:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise MediaValidationError("Uploaded file is empty (0 bytes)", error_code="EMPTY_FILE")

    try:
        # Validate the actual container before creating a persistent job record.
        await run_in_threadpool(MediaValidator.validate_and_probe, temp_path, safe_basename)
    except Exception:
        try:
            os.remove(temp_path)
        except OSError:
            pass
        raise

    service = JobService(db)
    try:
        job = service.create_analysis_job(
            original_filename=safe_basename,
            project_id=project_id,
            profile_name=name
        )
    except Exception:
        try:
            os.remove(temp_path)
        except OSError:
            pass
        raise

    worker = get_job_worker()
    try:
        worker.enqueue_analysis_job(
            job_id=job.id,
            video_path=temp_path,
            project_id=project_id,
            profile_name=name,
            original_filename=safe_basename,
            background_tasks=background_tasks
        )
    except Exception as exc:
        try:
            os.remove(temp_path)
        except OSError:
            pass
        service.job_manager.update_job_status(
            job.id, status=JobStatus.failed.value, stage="failed",
            error_code="ANALYSIS_ENQUEUE_FAILED", error_message="Analysis could not be queued"
        )
        logger.exception("Could not enqueue analysis job %s", job.id)
        raise HTTPException(status_code=503, detail="Analysis service is temporarily unavailable") from exc

    return job


@router.get("/jobs/{job_id}", response_model=JobResponse)
def get_analysis_job_status(
    job_id: str,
    project_id: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Check the real-time processing status and progress of a video analysis job.
    If project_id is supplied, verifies project existence and enforces that the job belongs to it.
    """
    service = JobService(db)
    job = service.job_manager.get_job(job_id)
    if not job:
        raise NotFoundError(f"Analysis job '{job_id}' not found", resource="Job")
    if job.job_type != JobType.dna_extraction.value:
        raise HTTPException(status_code=404, detail="Analysis job not found")

    if project_id is not None:
        target_project = db.query(ProjectModel).filter(ProjectModel.id == project_id).first()
        if not target_project:
            raise NotFoundError(f"Project '{project_id}' not found", resource="Project")
        if job.project_id != project_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied: analysis job '{job_id}' belongs to a different project"
            )

    # Ensure internal filesystem paths are never exposed in API responses
    if job.output_ref:
        sanitized = job.output_ref
        for prefix in ["/app/outputs/", (settings.STORAGE_LOCAL_DIR.rstrip("/") + "/")]:
            if sanitized.startswith(prefix):
                sanitized = sanitized[len(prefix):]
        if os.path.isabs(sanitized):
            for folder in ["videos/", "audio/", "frames/", "dna/"]:
                idx = sanitized.find(folder)
                if idx != -1:
                    sanitized = sanitized[idx:]
                    break
            else:
                sanitized = os.path.basename(sanitized)
        job = job.model_copy(update={"output_ref": sanitized})

    return job


@router.get("/jobs/{job_id}/dna", response_model=VisualDNAProfile)
def get_completed_visual_dna(
    job_id: str,
    project_id: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Retrieve the completed, structured Visual DNA profile produced by the video engine.
    If project_id is supplied, verifies project existence and enforces that the job belongs to it.
    Guarantees keyframe references use relative storage keys and never expose internal filesystem paths.
    """
    job = db.query(JobModel).filter(JobModel.id == job_id).first()
    if not job or job.job_type != JobType.dna_extraction.value:
        raise NotFoundError(f"Analysis job '{job_id}' not found", resource="Job")

    if project_id is not None:
        target_project = db.query(ProjectModel).filter(ProjectModel.id == project_id).first()
        if not target_project:
            raise NotFoundError(f"Project '{project_id}' not found", resource="Project")
        if job.project_id != project_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied: Visual DNA for job '{job_id}' belongs to a different project"
            )

    if job.status == JobStatus.failed.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Analysis job failed: {job.error_message or 'Unknown error'}"
        )

    if job.status != JobStatus.completed.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Analysis job is not completed yet (current status: {job.status}, stage: {job.stage})"
        )

    profile: Optional[VisualDNAProfile] = None

    # 1. Try metadata dictionary
    meta = job.metadata_dict or {}
    dna_data = meta.get("visual_dna")
    if dna_data:
        try:
            profile = VisualDNAProfile.model_validate(dna_data)
        except Exception as e:
            logger.warning(f"Failed to validate visual_dna from metadata: {e}")

    # 2. Try storage output file
    if not profile and job.output_ref:
        storage = get_storage()
        file_path = storage.get_file_path(job.output_ref)
        if file_path and os.path.exists(file_path):
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    profile = VisualDNAProfile.model_validate(data)
            except Exception as e:
                logger.error(f"Failed to read DNA file from storage: {e}")

    if not profile:
        raise NotFoundError("Visual DNA profile output not found for this completed job", resource="VisualDNA")

    # Defense in depth: Sanitize any keyframe_file references to relative storage keys
    for scene in profile.scenes:
        if scene.keyframe_file and (os.path.isabs(scene.keyframe_file) or "/app/outputs" in scene.keyframe_file):
            scene.keyframe_file = f"frames/{os.path.basename(scene.keyframe_file)}"

    return profile


@router.get("/jobs/{job_id}/keyframes/{filename}")
def get_keyframe_asset(
    job_id: str,
    filename: str,
    project_id: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Safely serves an extracted keyframe asset for a job with path traversal protection.
    If project_id is supplied, verifies project existence and enforces that the job belongs to it.
    """
    safe_name = os.path.basename(filename)
    if not re.match(r"^frame_[a-zA-Z0-9_\-]+\.png$", safe_name):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid keyframe filename format")
    job = db.query(JobModel).filter(JobModel.id == job_id).first()
    expected_prefix = f"frame_{job_id}_"
    profile = job.metadata_dict.get("visual_dna") if job and job.job_type == JobType.dna_extraction.value else None
    if not profile and job and job.output_ref:
        storage = get_storage()
        fp = storage.get_file_path(job.output_ref)
        if fp and os.path.exists(fp):
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    profile = json.load(f)
            except Exception:
                pass

    known_keyframes = {
        os.path.basename(scene.get("keyframe_file", ""))
        for scene in (profile or {}).get("scenes", [])
        if isinstance(scene, dict)
    }
    if (not job or job.job_type != JobType.dna_extraction.value or job.status != JobStatus.completed.value
            or not safe_name.startswith(expected_prefix) or safe_name not in known_keyframes):
        raise NotFoundError("Keyframe not found for this analysis job", resource="Keyframe")

    if project_id is not None:
        target_project = db.query(ProjectModel).filter(ProjectModel.id == project_id).first()
        if not target_project:
            raise NotFoundError(f"Project '{project_id}' not found", resource="Project")
        if job.project_id != project_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied: keyframe for job '{job_id}' belongs to a different project"
            )

    storage = get_storage()
    file_path = storage.get_file_path(f"frames/{safe_name}")
    if not file_path or not os.path.exists(file_path):
        raise NotFoundError(f"Keyframe '{safe_name}' not found", resource="Keyframe")

    return FileResponse(path=file_path, media_type="image/png", headers={"Cache-Control": "private, no-store"})
