import logging
from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any

logger = logging.getLogger("mimic.jobs.worker")


class JobWorkerInterface(ABC):
    """
    Abstract worker interface separating job submission from HTTP request handling.
    Allows transparent transition from in-process background tasks to external distributed queues (Celery/Redis).
    """

    @abstractmethod
    def enqueue_render_job(
        self,
        job_id: str,
        topic: str,
        scenes: Optional[List[Dict[str, Any]]] = None,
        voice: Optional[str] = None,
        accent_color: Optional[str] = None,
        background_tasks: Optional[Any] = None,
        use_saved_plan: bool = False,
        project_id: Optional[str] = None,
        plan_id: Optional[str] = None
    ) -> None:
        pass

    @abstractmethod
    def enqueue_analysis_job(
        self,
        job_id: str,
        video_path: str,
        project_id: Optional[str] = None,
        profile_name: Optional[str] = None,
        original_filename: Optional[str] = None,
        background_tasks: Optional[Any] = None
    ) -> None:
        pass


class InProcessBackgroundWorker(JobWorkerInterface):
    """
    In-process worker using FastAPI BackgroundTasks.
    LIMITATION: Executes in the same process/container. If the container restarts or crashes,
    in-flight jobs are interrupted and will be marked as failed upon next boot.
    """

    def enqueue_render_job(
        self,
        job_id: str,
        topic: str,
        scenes: Optional[List[Dict[str, Any]]] = None,
        voice: Optional[str] = None,
        accent_color: Optional[str] = None,
        background_tasks: Optional[Any] = None,
        use_saved_plan: bool = False,
        project_id: Optional[str] = None,
        plan_id: Optional[str] = None
    ) -> None:
        if background_tasks is None:
            raise ValueError("BackgroundTasks instance required for InProcessBackgroundWorker")

        async def _run():
            from ..db.session import get_db
            from ..services.job_service import JobService
            db = next(get_db())
            try:
                service = JobService(db)
                await service.execute_render_job_async(
                    job_id=job_id,
                    topic=topic,
                    scenes=scenes,
                    voice=voice,
                    accent_color=accent_color,
                    use_saved_plan=use_saved_plan,
                    project_id=project_id,
                    plan_id=plan_id
                )
            finally:
                db.close()

        background_tasks.add_task(_run)
        logger.info(f"Enqueued render job {job_id} to in-process background worker")

    def enqueue_analysis_job(
        self,
        job_id: str,
        video_path: str,
        project_id: Optional[str] = None,
        profile_name: Optional[str] = None,
        original_filename: Optional[str] = None,
        background_tasks: Optional[Any] = None
    ) -> None:
        if background_tasks is None:
            raise ValueError("BackgroundTasks instance required for InProcessBackgroundWorker")

        async def _run():
            from ..db.session import get_db
            from ..services.job_service import JobService
            db = next(get_db())
            try:
                service = JobService(db)
                await service.execute_analysis_job_async(
                    job_id=job_id,
                    video_path=video_path,
                    project_id=project_id,
                    profile_name=profile_name,
                    original_filename=original_filename
                )
            finally:
                db.close()

        background_tasks.add_task(_run)
        logger.info(f"Enqueued video analysis job {job_id} to in-process background worker")


class CeleryJobWorker(JobWorkerInterface):
    """
    Distributed worker implementation placeholder for Celery + Redis / RabbitMQ.
    When configured with a broker URL, jobs are pushed to a persistent distributed queue.
    """

    def enqueue_render_job(
        self,
        job_id: str,
        topic: str,
        scenes: Optional[List[Dict[str, Any]]] = None,
        voice: Optional[str] = None,
        accent_color: Optional[str] = None,
        background_tasks: Optional[Any] = None,
        use_saved_plan: bool = False,
        project_id: Optional[str] = None,
        plan_id: Optional[str] = None
    ) -> None:
        raise NotImplementedError(
            "Celery distributed worker is not yet configured. "
            "Use InProcessBackgroundWorker or configure REDIS_URL/CELERY_BROKER_URL."
        )

    def enqueue_analysis_job(
        self,
        job_id: str,
        video_path: str,
        project_id: Optional[str] = None,
        profile_name: Optional[str] = None,
        original_filename: Optional[str] = None,
        background_tasks: Optional[Any] = None
    ) -> None:
        raise NotImplementedError(
            "Celery distributed worker is not yet configured. "
            "Use InProcessBackgroundWorker or configure REDIS_URL/CELERY_BROKER_URL."
        )


def get_job_worker() -> JobWorkerInterface:
    """Returns the configured job worker instance."""
    return InProcessBackgroundWorker()
