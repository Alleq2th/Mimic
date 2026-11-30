from datetime import datetime, timezone
from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field, ConfigDict
from .version import CURRENT_SCHEMA_VERSION, VISUAL_DNA_SCHEMA_VERSION


# ---------------------------------------------------------
# Core Visual DNA Building Blocks (Preserving Compatibility)
# ---------------------------------------------------------

class ColorPalette(BaseModel):
    primary: str = "#FFB800"
    secondary: str = "#00F0FF"
    accent: str = "#10B981"
    background: str = "#080B10"
    text: Optional[str] = "#FFFFFF"
    text_muted: Optional[str] = "#94A3B8"


class TypographyCharacteristics(BaseModel):
    font_family: str = "DejaVuSans, sans-serif"
    scale: Optional[float] = 1.0
    weight_hierarchy: List[str] = Field(default_factory=lambda: ["bold", "black", "medium"])
    tracking: Optional[float] = 0.0
    title_case: str = "uppercase"


class SceneStructure(BaseModel):
    hook_type: str = "bold_statement"
    problem_beat: str = "misconception"
    solution_beat: str = "step_by_step"
    climax_beat: str = "key_revelation"
    cta_beat: str = "follow_prompt"


class SceneDurations(BaseModel):
    target_total_seconds: float = 60.0
    min_scene_duration: float = 3.5
    max_scene_duration: float = 14.0
    average_scene_duration: float = 8.5


class CameraMovement(BaseModel):
    panning_style: str = "static_with_micro_zooms"
    zoom_behavior: str = "punch_in_on_beat"
    shake_intensity: Optional[float] = 0.0
    focal_depth: str = "unknown"


class AnimationCharacteristics(BaseModel):
    easing: str = "unknown"
    motion_speed: Optional[float] = 0.0
    object_entry: str = "unknown"
    particle_density: Optional[float] = None


class Transitions(BaseModel):
    default_type: str = "unknown"
    duration_seconds: Optional[float] = None
    crossfade: Optional[bool] = None
    cuts_on_beat: Optional[bool] = None
    scene_change_boundaries_count: Optional[int] = None
    likely_hard_cuts_count: Optional[int] = None


class Composition(BaseModel):
    aspect_ratio: str = "9:16"
    safe_margins: Optional[float] = 0.08
    focal_point: str = "center_upper_third"
    visual_density: str = "minimal_focused"


class AudioCharacteristics(BaseModel):
    # These are intentionally unknown until actual speech/music separation exists.
    voice_gender: Optional[str] = None
    pacing_wpm: Optional[int] = None
    music_genre: Optional[str] = None
    sfx_density: Optional[str] = None
    ducking_db: Optional[float] = None


class EditingRhythm(BaseModel):
    cuts_per_minute: int = 0
    sync_with_audio_beats: Optional[bool] = None
    rhythm_curve: str = "unknown"


# ---------------------------------------------------------
# Extended Video Analysis Schemas
# ---------------------------------------------------------

class VideoMetadataSchema(BaseModel):
    filename: str
    file_size_bytes: int
    duration_seconds: float
    width: int
    height: int
    aspect_ratio: str
    fps: float
    video_codec: str
    bitrate_kbps: Optional[int] = None
    total_frames_estimate: int
    has_audio: bool
    audio_codec: Optional[str] = None
    audio_channels: Optional[int] = None
    audio_sample_rate: Optional[int] = None
    audio_duration_seconds: Optional[float] = None


class ColorOccurrence(BaseModel):
    hex: str
    rgb: List[int]
    percentage: float
    luminance: float


class VisualAppearanceSchema(BaseModel):
    dominant_colors: List[ColorOccurrence] = Field(default_factory=list)
    primary_hex: str = "#FFB800"
    secondary_hex: str = "#00F0FF"
    accent_hex: str = "#10B981"
    background_hex: str = "#080B10"
    brightness_mean: float = 0.5
    contrast_std: float = 0.2
    saturation_mean: float = 0.5
    lighting_style: str = "balanced"
    visual_consistency_score: Optional[float] = None
    color_temperature: str = "neutral"
    density_classification: str = "minimal_focused"


class SceneAnalysisSchema(BaseModel):
    scene_index: int
    start_seconds: float
    end_seconds: float
    duration_seconds: float
    keyframe_timestamp: float
    keyframe_file: Optional[str] = None
    keyframe_url: Optional[str] = None
    dominant_hex: str = "#FFB800"
    background_hex: str = "#080B10"
    brightness: float = 0.5
    contrast: float = 0.2
    motion_intensity: Optional[float] = None
    motion_type: str = "unknown"
    transition_in: str = "scene_change_boundary"
    transition_confidence: Optional[float] = None
    detected_text: List[str] = Field(default_factory=list)
    focal_quadrant: str = "center"


class MotionAnalysisSchema(BaseModel):
    average_motion_intensity: Optional[float] = None
    peak_motion_intensity: Optional[float] = None
    dominant_direction: str = "unknown"
    camera_movement_detected: Optional[bool] = None
    camera_movement_type: str = "unknown"
    camera_movement_confidence: float = 0.0
    subject_motion_intensity: Optional[float] = None
    motion_continuity_score: Optional[float] = None
    static_scenes_ratio: Optional[float] = None
    method_used: str = "unknown"


class TypographyRegion(BaseModel):
    text: str
    confidence: float
    bbox_normalized: Dict[str, float]  # x, y, width, height
    position_role: str = "center"
    estimated_size: str = "medium"
    contrast_ratio: Optional[float] = None


class TypographyObservationsSchema(BaseModel):
    ocr_engine_available: bool = False
    text_detected: bool = False
    regions: List[TypographyRegion] = Field(default_factory=list)
    prominent_texts: List[str] = Field(default_factory=list)
    estimated_primary_position: str = "unknown"
    hierarchy_detected: List[str] = Field(default_factory=list)
    notes: str = ""


class AudioAnalysisSchema(BaseModel):
    has_audio: bool = False
    duration_seconds: Optional[float] = None
    mean_volume_db: Optional[float] = None
    max_volume_db: Optional[float] = None
    dynamic_range_db: Optional[float] = None
    silence_ratio: Optional[float] = None
    active_audio_ratio: Optional[float] = None
    silence_intervals: List[Dict[str, float]] = Field(default_factory=list)
    loudness_classification: str = "unknown"
    speech_transcription_available: bool = False
    speech_transcript: Optional[str] = None
    estimated_pacing_wpm: Optional[int] = None
    volume_spikes_count: Optional[int] = None
    notes: str = ""


# ---------------------------------------------------------
# Comprehensive Visual DNA Profile
# ---------------------------------------------------------

class VisualDNAProfile(BaseModel):
    schema_version: str = VISUAL_DNA_SCHEMA_VERSION
    profile_id: str
    name: str
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    # Core parameters required by Planner / Creative Director
    color_palette: ColorPalette = Field(default_factory=ColorPalette)
    typography_characteristics: TypographyCharacteristics = Field(default_factory=TypographyCharacteristics)
    scene_structure: SceneStructure = Field(default_factory=SceneStructure)
    scene_durations: SceneDurations = Field(default_factory=SceneDurations)
    camera_movement: CameraMovement = Field(default_factory=CameraMovement)
    animation_characteristics: AnimationCharacteristics = Field(default_factory=AnimationCharacteristics)
    transitions: Transitions = Field(default_factory=Transitions)
    composition: Composition = Field(default_factory=Composition)
    audio_characteristics: AudioCharacteristics = Field(default_factory=AudioCharacteristics)
    editing_rhythm: EditingRhythm = Field(default_factory=EditingRhythm)

    # Detailed empirical analysis data
    source_metadata: Optional[VideoMetadataSchema] = None
    scenes: List[SceneAnalysisSchema] = Field(default_factory=list)
    visual_appearance: Optional[VisualAppearanceSchema] = None
    motion_analysis: Optional[MotionAnalysisSchema] = None
    typography_observations: Optional[TypographyObservationsSchema] = None
    audio_analysis: Optional[AudioAnalysisSchema] = None

    # Confidence, diagnostics and warnings
    confidence_scores: Dict[str, float] = Field(default_factory=dict)
    analysis_methods: List[str] = Field(default_factory=list)
    # Values are measured, heuristic, unavailable, or not_applicable.
    observation_provenance: Dict[str, str] = Field(default_factory=dict)
    warnings: List[str] = Field(default_factory=list)
    unsupported_capabilities: List[str] = Field(default_factory=list)
