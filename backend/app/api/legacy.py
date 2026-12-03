import os
import uuid
from typing import Dict, Any, List
from fastapi import APIRouter, Depends, BackgroundTasks, HTTPException, Response, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from ..db.session import get_db
from ..services.job_service import JobService
from ..schemas.job import LegacyGenerateRequest, LegacyPreviewVoiceRequest
from ..integrations.voice_provider import VoiceProvider, VOICES, DEFAULT_VOICE
from ..core.config import settings
from ..storage import get_storage
from ..jobs.worker import get_job_worker

router = APIRouter(tags=["Legacy Studio Compatibility"])

AVAILABLE_METAPHORS = [
    "network", "door", "ports", "shield", "firewall",
    "terminal", "target", "server", "packets", "coins", "chains",
]


@router.get("/api/voices")
def get_voices():
    return {"voices": VOICES}


@router.get("/api/metaphors")
def get_metaphors():
    return {"metaphors": AVAILABLE_METAPHORS}


@router.post("/api/preview-voice")
async def preview_voice(req: LegacyPreviewVoiceRequest):
    voice_prov = VoiceProvider()
    preview_file = os.path.join(settings.TEMP_DIR, f"preview_{uuid.uuid4().hex[:8]}.mp3")
    try:
        await voice_prov.generate_speech(
            text=req.text or "Welcome to Mimic Studio. Let us build viral motion graphics.",
            output_path=preview_file,
            voice=req.voice or DEFAULT_VOICE
        )
        with open(preview_file, "rb") as f:
            audio_bytes = f.read()
        return Response(content=audio_bytes, media_type="audio/mpeg")
    finally:
        if os.path.exists(preview_file):
            try:
                os.remove(preview_file)
            except Exception:
                pass


@router.post("/api/generate")
def legacy_generate(req: LegacyGenerateRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    service = JobService(db)
    scenes_dict = [s.model_dump() for s in req.scenes] if req.scenes else None
    job = service.create_render_job(
        topic=req.topic,
        scenes=scenes_dict,
        voice=req.voice,
        accent_color=req.accent_color
    )
    worker = get_job_worker()
    worker.enqueue_render_job(
        job_id=job.id,
        topic=req.topic,
        scenes=scenes_dict,
        voice=req.voice,
        accent_color=req.accent_color,
        background_tasks=background_tasks
    )
    return {
        "job_id": job.id,
        "status": "queued",
        "check_status_url": f"/api/jobs/{job.id}"
    }


@router.get("/download/{job_id}")
def legacy_download(job_id: str, db: Session = Depends(get_db)):
    from .jobs import download_job_output
    return download_job_output(job_id=job_id, db=db)
