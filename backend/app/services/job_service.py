import os
import json
import logging
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from ..jobs.manager import DatabaseJobManager
from ..schemas.job import JobResponse
from ..schemas.production_plan import ProductionPlanSchema
from ..schemas.common import JobStatus, JobStage, JobType
from ..planning.planner import ProductionPlanner
from ..services.project_service import ProjectService
from ..rendering import get_renderer
from ..storage import get_storage
from ..qc.inspector import QualityControlInspector
from ..intelligence.visual_dna import VisualDNAService
from ..db.models.project import ProjectModel
from ..core.config import settings

logger = logging.getLogger("mimic.service.job")


class JobService:
    def __init__(self, db: Session):
        self.db = db
        self.job_manager = DatabaseJobManager(db)
        self.storage = get_storage()

    def create_render_job(
        self,
        topic: str,
        project_id: Optional[str] = None,
        scenes: Optional[List[Dict[str, Any]]] = None,
        voice: Optional[str] = None,
        accent_color: Optional[str] = None,
        use_saved_plan: bool = False,
        plan_id: Optional[str] = None
    ) -> JobResponse:
        clean_voice = voice or "en-US-ChristopherNeural"
        clean_accent = accent_color or "#FFB800"

        metadata = {
            "topic": topic,
            "voice": clean_voice,
            "accent_color": clean_accent,
            "scenes_count": len(scenes) if scenes else 5,
            "use_saved_plan": use_saved_plan,
            "plan_id": plan_id
        }

        job = self.job_manager.create_job(
            job_type=JobType.video_render.value,
            project_id=project_id,
            topic=topic,
            metadata=metadata
        )
        return job

    def create_analysis_job(
        self,
        original_filename: str,
        project_id: Optional[str] = None,
        profile_name: Optional[str] = None
    ) -> JobResponse:
        display_name = profile_name or f"Analysis of {original_filename}"
        metadata = {
            "original_filename": original_filename,
            "profile_name": display_name,
            "source_type": "reference_video"
        }

        job = self.job_manager.create_job(
            job_type=JobType.dna_extraction.value,
            project_id=project_id,
            topic=f"Extract DNA: {display_name}",
            metadata=metadata
        )
        return job

    async def execute_analysis_job_async(
        self,
        job_id: str,
        video_path: str,
        project_id: Optional[str] = None,
        profile_name: Optional[str] = None,
        original_filename: Optional[str] = None
    ) -> None:
        """Executes reference video intelligence analysis and persists Visual DNA profile."""
        logger.info(f"Starting video intelligence analysis job {job_id} for file '{original_filename}'")

        self.job_manager.update_job_status(
            job_id,
            status=JobStatus.processing.value,
            stage=JobStage.video_validation.value,
            progress=5.0
        )

        def on_progress(p: float, stage: str, msg: str):
            self.job_manager.update_job_status(
                job_id,
                stage=stage,
                progress=p * 100.0,
                metadata_update={"status_message": msg}
            )

        try:
            profile = VisualDNAService.analyze_reference_video(
                video_path=video_path,
                job_id=job_id,
                profile_name=profile_name,
                original_filename=original_filename,
                progress_callback=on_progress
            )

            profile_dict = profile.model_dump(mode="json")
            profile_bytes = json.dumps(profile_dict, indent=2).encode("utf-8")

            stored_ref = self.storage.save_file(
                content=profile_bytes,
                destination_key=f"dna/visual_dna_{job_id}.json",
                content_type="application/json"
            )

            # Associate with project if specified
            if project_id:
                try:
                    project = self.db.query(ProjectModel).filter(ProjectModel.id == project_id).first()
                    if project:
                        project.visual_dna = profile_dict
                        self.db.commit()
                        logger.info(f"Updated Project {project_id} visual_dna with extracted profile")
                except Exception as db_err:
                    logger.warning(f"Could not associate visual DNA with project {project_id}: {db_err}")

            file_size = os.path.getsize(video_path) if os.path.exists(video_path) else 0

            self.job_manager.update_job_status(
                job_id,
                status=JobStatus.completed.value,
                stage=JobStage.completed.value,
                progress=100.0,
                output_ref=stored_ref,
                file_size_bytes=file_size,
                metadata_update={
                    "visual_dna": profile_dict,
                    "scenes_count": len(profile.scenes),
                    "confidence_scores": profile.confidence_scores,
                    "status_message": "Visual DNA extraction completed successfully"
                }
            )
            logger.info(f"Analysis job {job_id} completed successfully")

        except Exception as e:
            logger.error(f"Analysis job {job_id} failed: {e}", exc_info=True)
            self.job_manager.update_job_status(
                job_id,
                status=JobStatus.failed.value,
                stage=JobStage.failed.value,
                error_message=str(e),
                error_code="ANALYSIS_JOB_FAILED",
                metadata_update={"status_message": f"Failed: {str(e)}"}
            )
        finally:
            # Clean up temporary uploaded video file
            if video_path and os.path.exists(video_path):
                try:
                    os.remove(video_path)
                    logger.info(f"Cleaned up temporary upload file: {video_path}")
                except Exception as clean_err:
                    logger.warning(f"Failed to remove temp file {video_path}: {clean_err}")

    async def execute_render_job_async(
        self,
        job_id: str,
        topic: str,
        scenes: Optional[List[Dict[str, Any]]] = None,
        voice: str = "en-US-ChristopherNeural",
        accent_color: str = "#FFB800",
        use_saved_plan: bool = False,
        project_id: Optional[str] = None,
        plan_id: Optional[str] = None
    ) -> None:
        """Render a saved Creative Director plan or a backward-compatible legacy request."""
        logger.info("Starting production job %s for topic '%s'", job_id, topic)
        current_stage = JobStage.planning.value
        out_file: Optional[str] = None
        self.job_manager.update_job_status(
            job_id,
            status=JobStatus.processing.value,
            stage=current_stage,
            progress=2.0,
            metadata_update={"status_message": "Preparing production plan", "failed_stage": None}
        )

        def on_progress(progress: float, message: str):
            nonlocal current_stage
            normalized = (message or "").lower()
            if "voice" in normalized or "narrat" in normalized:
                current_stage = JobStage.voice_generation.value
            elif "audio" in normalized or "music" in normalized or "mix" in normalized or "sound" in normalized:
                current_stage = JobStage.audio_processing.value
            elif "encoding" in normalized or progress >= 0.92:
                current_stage = JobStage.encoding.value
            else:
                current_stage = JobStage.rendering.value
            self.job_manager.update_job_status(
                job_id,
                stage=current_stage,
                progress=max(3.0, min(94.0, progress * 100.0)),
                metadata_update={"status_message": message}
            )

        try:
            if use_saved_plan:
                current_stage = JobStage.planning.value
                if not project_id:
                    raise ValueError("A project_id is required to render a saved production plan")
                plan = ProjectService(self.db).get_production_plan(project_id)
                if plan_id and plan.plan_id != plan_id:
                    raise ValueError("The saved production plan changed before this job started")
                topic = plan.creative_direction.topic
            else:
                plan = ProductionPlanner.compile_plan(
                    project_id=project_id or job_id,
                    topic=topic,
                    scenes_input=scenes,
                    voice_id=voice,
                    accent_color=accent_color
                )

            # Test jobs still use the real Motion Canvas/FFmpeg path, with a small canvas.
            if settings.ENVIRONMENT == "test":
                plan.project_settings.width = 360
                plan.project_settings.height = 640
                plan.project_settings.fps = 24
                plan.project_settings.resolution = "720p"

            self.job_manager.update_job_status(
                job_id,
                stage=JobStage.planning.value,
                progress=5.0,
                metadata_update={
                    "status_message": "Production plan loaded and validated",
                    "plan_id": plan.plan_id,
                    "engine": plan.rendering_settings.engine_type if plan.rendering_settings else None
                }
            )

            engine_type = (plan.rendering_settings.engine_type or "motion_canvas") if plan.rendering_settings else "motion_canvas"
            renderer = get_renderer(engine_type)
            if not renderer.is_available():
                raise RuntimeError(f"Required renderer '{engine_type}' is unavailable; no legacy renderer fallback was attempted")

            os.makedirs(settings.STORAGE_LOCAL_DIR, exist_ok=True)
            out_file = os.path.join(settings.STORAGE_LOCAL_DIR, f"render_{job_id}.mp4")
            current_stage = JobStage.rendering.value
            self.job_manager.update_job_status(
                job_id,
                stage=current_stage,
                progress=8.0,
                metadata_update={"status_message": f"Rendering with {engine_type}"}
            )
            rendered_mp4 = await renderer.render_plan(plan=plan, output_path=out_file, progress_callback=on_progress)

            current_stage = JobStage.quality_control.value
            self.job_manager.update_job_status(
                job_id,
                stage=current_stage,
                progress=96.0,
                metadata_update={"status_message": "Verifying MP4 streams, dimensions, frame rate, duration and audio"}
            )
            expected_duration = sum(max(0.5, float(scene.duration)) for scene in plan.storyboard)
            require_audio = bool(
                any(scene.narration.strip() for scene in plan.storyboard)
                or plan.audio_instructions.bgm_volume > 0
                or plan.audio_instructions.sfx_enabled
            )
            qc = QualityControlInspector.inspect_video(
                rendered_mp4,
                expected_width=plan.project_settings.width,
                expected_height=plan.project_settings.height,
                expected_fps=plan.project_settings.fps,
                expected_duration=expected_duration,
                require_audio=require_audio
            )
            if not qc.get("valid"):
                errors = qc.get("errors") or [qc.get("error", "invalid output")]
                raise RuntimeError("Quality control rejected rendered output: " + "; ".join(str(error) for error in errors))

            file_size = os.path.getsize(rendered_mp4)
            stored_ref = self.storage.save_video(job_id=job_id, local_video_path=rendered_mp4)
            self.job_manager.update_job_status(
                job_id,
                status=JobStatus.completed.value,
                stage=JobStage.completed.value,
                progress=100.0,
                output_ref=stored_ref,
                file_size_bytes=file_size,
                metadata_update={
                    "qc": qc,
                    "status_message": "Production completed and passed quality control",
                    "failed_stage": None
                }
            )
            logger.info("Production job %s completed (%s bytes)", job_id, file_size)
        except Exception as exc:
            error_code = getattr(exc, "error_code", "RENDER_JOB_FAILED")
            logger.error("Production job %s failed during %s: %s", job_id, current_stage, exc, exc_info=True)
            self.job_manager.update_job_status(
                job_id,
                status=JobStatus.failed.value,
                stage=JobStage.failed.value,
                error_message=str(exc),
                error_code=error_code,
                metadata_update={
                    "status_message": f"Failed during {current_stage}: {exc}",
                    "failed_stage": current_stage
                }
            )
        finally:
            if out_file and os.path.exists(out_file):
                try:
                    os.remove(out_file)
                except OSError as cleanup_error:
                    logger.warning("Could not remove temporary render output %s: %s", out_file, cleanup_error)
