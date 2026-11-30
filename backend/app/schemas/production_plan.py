from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field
from .version import CURRENT_SCHEMA_VERSION
from .scene import SceneSchema


class ProjectSettingsSummary(BaseModel):
    aspect_ratio: str = "9:16"
    resolution: str = "720p"
    width: int = 720
    height: int = 1280
    fps: int = 30


class CreativeDirectionSummary(BaseModel):
    topic: str
    target_audience: str = "general_tech"
    tone: str = "authoritative_fast_paced"
    hook_strategy: str = "counter_intuitive"
    visual_style: str = "cyber_minimal_motion"


class ScriptBeat(BaseModel):
    beat_id: str
    title: str
    narration: str
    estimated_seconds: float = 8.0


class ProductionScript(BaseModel):
    title: str
    hook: str
    beats: List[ScriptBeat] = Field(default_factory=list)
    cta: str
    full_narration: str


class AssetReference(BaseModel):
    asset_id: str
    type: str = "audio"
    name: str
    url_or_path: str


class AudioInstructions(BaseModel):
    voice_id: str = "en-US-ChristopherNeural"
    voice_provider: str = "edge"
    bgm_track: str = "procedural_lofi_synth"
    bgm_volume: float = 0.18
    sfx_enabled: bool = True
    ducking_db: float = -14.0


class RenderingSettings(BaseModel):
    engine_type: str = "legacy_pillow_ffmpeg"
    codec: str = "libx264"
    audio_codec: str = "aac"
    crf: int = 22
    preset: str = "fast"
    output_format: str = "mp4"


class ProductionPlanSchema(BaseModel):
    schema_version: str = CURRENT_SCHEMA_VERSION
    plan_id: str
    project_id: str
    project_settings: ProjectSettingsSummary = Field(default_factory=ProjectSettingsSummary)
    creative_direction: CreativeDirectionSummary
    script: ProductionScript
    storyboard: List[SceneSchema] = Field(default_factory=list)
    scene_sequence: List[str] = Field(default_factory=list)
    asset_references: List[AssetReference] = Field(default_factory=list)
    audio_instructions: AudioInstructions = Field(default_factory=AudioInstructions)
    rendering_settings: RenderingSettings = Field(default_factory=RenderingSettings)
