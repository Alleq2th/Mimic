import os
from ..core.config import settings
import uuid
import logging
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from ..db.models.job import JobModel
from ..schemas.job import JobResponse
from ..schemas.common import JobStatus, JobStage, JobType

logger = logging.getLogger("mimic.jobs")


class JobManagerInterface(ABC):
    """
    Abstract interface for job scheduling and tracking.
    Designed so background workers like Celery or Redis Queue can implement this interface without modifying API routes.
    """
    
    @abstractmethod
    def create_job(
        self,
        job_type: str,
        project_id: Optional[str] = None,
        topic: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> JobResponse:
        pass

    @abstractmethod
    def get_job(self, job_id: str) -> Optional[JobResponse]:
        pass

    @abstractmethod
    def update_job_status(
        self,
        job_id: str,
        status: Optional[str] = None,
        stage: Optional[str] = None,
        progress: Optional[float] = None,
        output_ref: Optional[str] = None,
        file_size_bytes: Optional[int] = None,
        error_message: Optional[str] = None,
        error_code: Optional[str] = None,
        metadata_update: Optional[Dict[str, Any]] = None
    ) -> Optional[JobResponse]:
        pass

    @abstractmethod
    def list_jobs(
        self,
        project_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[JobResponse]:
        pass

    @abstractmethod
    def recover_stale_or_interrupted_jobs(self) -> int:
        """Finds all jobs stuck in 'processing' or 'queued' state across server restarts and marks them failed."""
        pass


class DatabaseJobManager(JobManagerInterface):
    """Persistent Job Manager backed by SQLAlchemy."""

    def __init__(self, db: Session):
        self.db = db

    def _to_response(self, job: JobModel) -> JobResponse:
        meta = job.metadata_dict
        file_size_mb = None
        if job.file_size_bytes is not None:
            file_size_mb = round(job.file_size_bytes / (1024 * 1024), 2)
            
        return JobResponse(
            id=job.id,
            project_id=job.project_id,
            job_type=job.job_type,
            status=job.status,
            stage=job.stage,
            progress=job.progress,
            created_at=job.created_at,
            updated_at=job.updated_at,
            topic=meta.get("topic"),
            output_ref=job.output_ref,
            download_url=f"/api/jobs/{job.id}/download" if job.output_ref else None,
            file_size_mb=file_size_mb,
            error_message=job.error_message,
            error_code=job.error_code,
            status_message=meta.get("status_message"),
            failed_stage=meta.get("failed_stage"),
            qc_report=meta.get("qc")
        )

    def create_job(
        self,
        job_type: str = JobType.video_render.value,
        project_id: Optional[str] = None,
        topic: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> JobResponse:
        job_id = str(uuid.uuid4())
        meta = metadata or {}
        if topic:
            meta["topic"] = topic

        job = JobModel(
            id=job_id,
            project_id=project_id,
            job_type=job_type,
            status=JobStatus.queued.value,
            stage=JobStage.queued.value,
            progress=0.0
        )
        job.metadata_dict = meta

        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)
        logger.info(f"Created persistent job {job_id} (type: {job_type}, project: {project_id})")
        return self._to_response(job)

    def get_job(self, job_id: str) -> Optional[JobResponse]:
        job = self.db.query(JobModel).filter(JobModel.id == job_id).first()
        if not job:
            return None
        return self._to_response(job)

    def update_job_status(
        self,
        job_id: str,
        status: Optional[str] = None,
        stage: Optional[str] = None,
        progress: Optional[float] = None,
        output_ref: Optional[str] = None,
        file_size_bytes: Optional[int] = None,
        error_message: Optional[str] = None,
        error_code: Optional[str] = None,
        metadata_update: Optional[Dict[str, Any]] = None
    ) -> Optional[JobResponse]:
        job = self.db.query(JobModel).filter(JobModel.id == job_id).first()
        if not job:
            return None

        if status is not None:
            job.status = status
        if stage is not None:
            job.stage = stage
        if progress is not None:
            job.progress = max(0.0, min(100.0, round(progress, 1)))
        if output_ref is not None:
            job.output_ref = output_ref
        if file_size_bytes is not None:
            job.file_size_bytes = file_size_bytes
        if error_message is not None:
            job.error_message = error_message
        if error_code is not None:
            job.error_code = error_code
        if metadata_update:
            current_meta = job.metadata_dict
            current_meta.update(metadata_update)
            job.metadata_dict = current_meta

        job.updated_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(job)
        return self._to_response(job)

    def list_jobs(
        self,
        project_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[JobResponse]:
        q = self.db.query(JobModel)
        if project_id:
            q = q.filter(JobModel.project_id == project_id)
        if status:
            q = q.filter(JobModel.status == status)
        q = q.order_by(JobModel.created_at.desc()).offset(offset).limit(limit)
        return [self._to_response(j) for j in q.all()]

    def recover_stale_or_interrupted_jobs(self) -> int:
        """
        Recovers jobs left in 'processing' or 'queued' state across server restarts.
        Transitions them to 'failed' with error_code 'INTERRUPTED_BY_RESTART'.
        Returns count of recovered jobs.
        """
        interrupted = self.db.query(JobModel).filter(
            JobModel.status.in_([JobStatus.processing.value, JobStatus.queued.value])
        ).all()
        count = 0
        now = datetime.now(timezone.utc)
        for job in interrupted:
            job.status = JobStatus.failed.value
            job.stage = JobStage.failed.value
            job.error_code = "INTERRUPTED_BY_RESTART"
            job.error_message = "Job execution was interrupted by a server restart or deployment"
            job.updated_at = now
            count += 1
        if count > 0:
            self.db.commit()
            logger.warning(f"Recovered {count} interrupted jobs stuck in queued/processing state")
        return count
