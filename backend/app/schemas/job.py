from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, ConfigDict, Field
from .common import JobType, JobStatus, JobStage
from .version import CURRENT_SCHEMA_VERSION


class JobCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: Optional[str] = None
    job_type: JobType = JobType.video_render
    topic: Optional[str] = None
    scenes: Optional[List[Dict[str, Any]]] = None
    voice: Optional[str] = "en-US-ChristopherNeural"
    accent_color: Optional[str] = "#FFB800"
    metadata: Optional[Dict[str, Any]] = None
    use_saved_plan: bool = False
    plan_id: Optional[str] = None


class JobResponse(BaseModel):
    id: str
    project_id: Optional[str] = None
    job_type: str
    status: str
    stage: str
    progress: float
    created_at: datetime
    updated_at: datetime
    topic: Optional[str] = None
    output_ref: Optional[str] = None
    download_url: Optional[str] = None
    file_size_mb: Optional[float] = None
    error_message: Optional[str] = None
    error_code: Optional[str] = None
    status_message: Optional[str] = None
    failed_stage: Optional[str] = None
    qc_report: Optional[Dict[str, Any]] = None
    schema_version: str = CURRENT_SCHEMA_VERSION


class JobErrorResponse(BaseModel):
    job_id: str
    error_code: str
    error_message: str
    stage: str
    timestamp: datetime


# Legacy Request Models (preserving full backward compatibility with index.html while forbidding client credentials)
class LegacySceneItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Optional[int] = None
    badge: Optional[str] = "CONCEPT"
    title: str
    narration: str
    metaphor: Optional[str] = "network"
    keyphrase: Optional[str] = ""


class LegacyGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: str
    scenes: Optional[List[LegacySceneItem]] = None
    voice: Optional[str] = "en-US-ChristopherNeural"
    accent_color: Optional[str] = "#FFB800"


class LegacyPreviewVoiceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str
    voice: Optional[str] = "en-US-ChristopherNeural"
