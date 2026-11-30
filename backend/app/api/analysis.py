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
    """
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
def get_analysis_job_status(job_id: str, db: Session = Depends(get_db)):
    """Check the real-time processing status and progress of a video analysis job."""
    service = JobService(db)
    job = service.job_manager.get_job(job_id)
    if not job:
        raise NotFoundError(f"Analysis job '{job_id}' not found", resource="Job")
    if job.job_type != JobType.dna_extraction.value:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    return job


@router.get("/jobs/{job_id}/dna", response_model=VisualDNAProfile)
def get_completed_visual_dna(job_id: str, db: Session = Depends(get_db)):
    """Retrieve the completed, structured Visual DNA profile produced by the video engine."""
    job = db.query(JobModel).filter(JobModel.id == job_id).first()
    if not job or job.job_type != JobType.dna_extraction.value:
        raise NotFoundError(f"Analysis job '{job_id}' not found", resource="Job")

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

    # 1. Try metadata dictionary
    meta = job.metadata_dict or {}
    dna_data = meta.get("visual_dna")
    if dna_data:
        try:
            return VisualDNAProfile.model_validate(dna_data)
        except Exception as e:
            logger.warning(f"Failed to validate visual_dna from metadata: {e}")

    # 2. Try storage output file
    if job.output_ref:
        storage = get_storage()
        file_path = storage.get_file_path(job.output_ref)
        if file_path and os.path.exists(file_path):
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return VisualDNAProfile.model_validate(data)
            except Exception as e:
                logger.error(f"Failed to read DNA file from storage: {e}")

    raise NotFoundError("Visual DNA profile output not found for this completed job", resource="VisualDNA")


@router.get("/jobs/{job_id}/keyframes/{filename}")
def get_keyframe_asset(job_id: str, filename: str, db: Session = Depends(get_db)):
    """Safely serves an extracted keyframe asset for a job with path traversal protection."""
    safe_name = os.path.basename(filename)
    if not re.match(r"^frame_[a-zA-Z0-9_\-]+\.png$", safe_name):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid keyframe filename format")
    job = db.query(JobModel).filter(JobModel.id == job_id).first()
    expected_prefix = f"frame_{job_id}_"
    profile = job.metadata_dict.get("visual_dna") if job and job.job_type == JobType.dna_extraction.value else None
    known_keyframes = {
        os.path.basename(scene.get("keyframe_file", ""))
        for scene in (profile or {}).get("scenes", [])
        if isinstance(scene, dict)
    }
    if (not job or job.job_type != JobType.dna_extraction.value or job.status != JobStatus.completed.value
            or not safe_name.startswith(expected_prefix) or safe_name not in known_keyframes):
        raise NotFoundError("Keyframe not found for this analysis job", resource="Keyframe")

    storage = get_storage()
    file_path = storage.get_file_path(f"frames/{safe_name}")
    if not file_path or not os.path.exists(file_path):
        raise NotFoundError(f"Keyframe '{safe_name}' not found", resource="Keyframe")

    return FileResponse(path=file_path, media_type="image/png", headers={"Cache-Control": "private, no-store"})
