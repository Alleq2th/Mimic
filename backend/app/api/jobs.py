import os
from typing import List, Optional
from fastapi import APIRouter, Depends, BackgroundTasks, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from ..db.session import get_db, SessionLocal
from ..services.job_service import JobService
from ..schemas.job import JobCreate, JobResponse, JobErrorResponse
from ..storage import get_storage
from ..core.errors import NotFoundError

router = APIRouter(prefix="/api/jobs", tags=["Jobs"])


async def _run_job_in_background(
    job_id: str,
    topic: str,
    scenes: Optional[list],
    voice: Optional[str],
    accent_color: Optional[str],
    elevenlabs_key: Optional[str]
):
    """Executes the render job with its own dedicated DB session."""
    db = SessionLocal()
    try:
        service = JobService(db)
        await service.execute_render_job_async(
            job_id=job_id,
            topic=topic,
            scenes=scenes,
            voice=voice,
            accent_color=accent_color,
            elevenlabs_key=elevenlabs_key
        )
    finally:
        db.close()


@router.post("", response_model=JobResponse, status_code=status.HTTP_202_ACCEPTED)
def create_job(req: JobCreate, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    service = JobService(db)
    topic = req.topic or "Autonomous Software Systems"
    job = service.create_render_job(
        topic=topic,
        project_id=req.project_id,
        scenes=req.scenes,
        voice=req.voice,
        accent_color=req.accent_color,
        elevenlabs_key=req.elevenlabs_key
    )
    background_tasks.add_task(
        _run_job_in_background,
        job.id,
        topic,
        req.scenes,
        req.voice,
        req.accent_color,
        req.elevenlabs_key
    )
    return job


@router.get("", response_model=List[JobResponse])
def list_jobs(project_id: Optional[str] = None, status: Optional[str] = None, limit: int = 50, offset: int = 0, db: Session = Depends(get_db)):
    service = JobService(db)
    return service.job_manager.list_jobs(project_id=project_id, status=status, limit=limit, offset=offset)


@router.get("/{job_id}", response_model=JobResponse)
def get_job_status(job_id: str, db: Session = Depends(get_db)):
    service = JobService(db)
    job = service.job_manager.get_job(job_id)
    if not job:
        raise NotFoundError(f"Job '{job_id}' not found", resource="Job")
    return job


@router.get("/{job_id}/download")
def download_job_output(job_id: str, db: Session = Depends(get_db)):
    service = JobService(db)
    job = service.job_manager.get_job(job_id)
    if not job:
        raise NotFoundError(f"Job '{job_id}' not found", resource="Job")
    if job.status != "completed" or not job.output_ref:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Job is not completed yet (current status: {job.status})"
        )

    storage = get_storage()
    file_path = storage.get_file_path(job.output_ref)
    if not file_path or not os.path.exists(file_path):
        raise NotFoundError("Rendered video file not found in storage", resource="Video")

    filename = os.path.basename(file_path)
    return FileResponse(
        path=file_path,
        media_type="video/mp4",
        filename=filename,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )


@router.get("/{job_id}/errors", response_model=JobErrorResponse)
def get_job_errors(job_id: str, db: Session = Depends(get_db)):
    service = JobService(db)
    job = service.job_manager.get_job(job_id)
    if not job:
        raise NotFoundError(f"Job '{job_id}' not found", resource="Job")
    if job.status != "failed":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Job has not failed")
    
    return JobErrorResponse(
        job_id=job.id,
        error_code=job.error_code or "UNKNOWN_ERROR",
        error_message=job.error_message or "Unknown failure occurred during processing",
        stage=job.stage,
        timestamp=job.updated_at
    )
