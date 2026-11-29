import os
import uuid
import asyncio
from typing import List, Dict, Any, Optional
from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from engine.tts import VOICES, DEFAULT_VOICE
from engine.director import METAPHOR_MAP
from engine.pipeline import render_video_job

app = FastAPI(
    title="Mimic Video Engine API",
    description="High-performance server-side video rendering engine for motion graphics and educational shorts.",
    version="2.0.0"
)

# Enable full CORS for frontend access (GitHub Pages, localhost, Render)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

OUTPUT_DIR = os.getenv("OUTPUT_DIR", "/app/outputs")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# In-memory job store
jobs: Dict[str, Dict[str, Any]] = {}

class SceneItem(BaseModel):
    id: Optional[int] = None
    badge: Optional[str] = "CONCEPT"
    title: str
    narration: str
    metaphor: Optional[str] = "terminal"
    keyphrase: Optional[str] = ""

class GenerateRequest(BaseModel):
    topic: str
    scenes: Optional[List[SceneItem]] = None
    voice: Optional[str] = DEFAULT_VOICE
    accent_color: Optional[str] = "#00F0FF"

@app.get("/")
@app.get("/health")
def health_check():
    return {
        "status": "online",
        "service": "Mimic Video Engine",
        "version": "2.0.0",
        "ffmpeg": True,
        "voices_count": len(VOICES)
    }

@app.get("/api/voices")
def get_voices():
    return {"voices": VOICES}

@app.get("/api/metaphors")
def get_metaphors():
    return {"metaphors": list(METAPHOR_MAP.keys())}

async def run_render_task(job_id: str, request_data: GenerateRequest):
    def update_progress(prog: float, msg: str):
        if job_id in jobs:
            jobs[job_id]["progress"] = round(prog * 100, 1)
            jobs[job_id]["status_message"] = msg

    try:
        jobs[job_id]["status"] = "processing"
        scenes_dict = [s.model_dump() for s in request_data.scenes] if request_data.scenes else None
        
        mp4_path = await render_video_job(
            topic=request_data.topic,
            scenes=scenes_dict,
            voice=request_data.voice or DEFAULT_VOICE,
            accent_hex=request_data.accent_color or "#00F0FF",
            output_dir=OUTPUT_DIR,
            progress_callback=update_progress
        )
        jobs[job_id]["status"] = "completed"
        jobs[job_id]["video_path"] = mp4_path
        jobs[job_id]["video_filename"] = os.path.basename(mp4_path)
        jobs[job_id]["download_url"] = f"/api/jobs/{job_id}/download"
    except Exception as e:
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["error"] = str(e)

@app.post("/api/generate")
async def create_video_job(req: GenerateRequest, background_tasks: BackgroundTasks):
    job_id = str(uuid.uuid4())
    jobs[job_id] = {
        "id": job_id,
        "status": "queued",
        "progress": 0.0,
        "status_message": "Job queued for rendering...",
        "topic": req.topic,
        "video_path": None,
        "download_url": None,
        "error": None
    }
    background_tasks.add_task(run_render_task, job_id, req)
    return {"job_id": job_id, "status": "queued", "check_status_url": f"/api/jobs/{job_id}"}

@app.get("/api/jobs/{job_id}")
def get_job_status(job_id: str):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    job = jobs[job_id]
    return {
        "id": job["id"],
        "status": job["status"],
        "progress": job["progress"],
        "status_message": job["status_message"],
        "download_url": job["download_url"],
        "error": job["error"]
    }

@app.get("/api/jobs/{job_id}/download")
def download_video(job_id: str):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    job = jobs[job_id]
    if job["status"] != "completed" or not job["video_path"] or not os.path.exists(job["video_path"]):
        raise HTTPException(status_code=400, detail="Video is not ready or failed")
    
    return FileResponse(
        path=job["video_path"],
        media_type="video/mp4",
        filename=job.get("video_filename", "mimic_render.mp4")
    )
