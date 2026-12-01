from typing import List, Dict, Optional, Any, Literal
from pydantic import BaseModel, Field, field_validator
from .version import CURRENT_SCHEMA_VERSION
from .scene import SceneSchema
from .claims import ClaimMetadata, coerce_legacy_claims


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
    direction_id: Optional[str] = None
    title: Optional[str] = None
    concept: Optional[str] = None
    why_it_fits: Optional[str] = None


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
    bgm_volume: float = Field(default=0.18, ge=0.0, le=1.0)
    music_mood: Literal["cinematic", "technology", "documentary", "corporate", "suspense", "lo_fi"] = "lo_fi"
    music_fade_in_seconds: float = Field(default=0.5, ge=0.0, le=10.0)
    music_fade_out_seconds: float = Field(default=0.7, ge=0.0, le=10.0)
    sfx_enabled: bool = True
    voiceover_ducking_enabled: bool = True
    ducking_db: float = Field(default=-14.0, ge=-30.0, le=0.0)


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
    
    # Extended fields for Creative Director Task 03
    creative_brief: Optional[Any] = Field(default=None, description="Original structured creative brief")
    selected_direction: Optional[Any] = Field(default=None, description="Detailed selected creative direction")
    creation_mode: str = Field(default="prompt_to_video", description="Mode A: prompt_to_video, Mode B: reference_reconstruction")
    quality_report: Optional[Any] = Field(default=None, description="Quality validation and score report")
    version: int = Field(default=1, ge=1, description="Plan revision number for version control")
    target_duration_seconds: float = Field(default=30.0, description="Requested target duration in seconds")
    actual_duration_seconds: float = Field(default=30.0, description="Actual sum of all scene durations")
    provenance: Dict[str, Any] = Field(
        default_factory=lambda: {"provider": "deterministic_fallback", "engine": "mimic_creative_director_v3"},
        description="Metadata documenting which provider and engine generated this plan"
    )
    claims: List[ClaimMetadata] = Field(default_factory=list, description="Aggregated factual claim provenance across all scenes")

    @field_validator("claims", mode="before")
    @classmethod
    def _legacy_claims(cls, v):
        return coerce_legacy_claims(v)
