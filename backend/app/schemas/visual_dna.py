from typing import List, Dict, Optional
from pydantic import BaseModel, Field
from .version import CURRENT_SCHEMA_VERSION


class ColorPalette(BaseModel):
    primary: str = "#FFB800"
    secondary: str = "#00F0FF"
    accent: str = "#10B981"
    background: str = "#080B10"
    text: str = "#FFFFFF"
    text_muted: str = "#94A3B8"


class TypographyCharacteristics(BaseModel):
    font_family: str = "DejaVuSans, sans-serif"
    scale: float = 1.0
    weight_hierarchy: List[str] = ["bold", "black", "medium"]
    tracking: float = 0.0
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
    shake_intensity: float = 0.0
    focal_depth: str = "deep"


class AnimationCharacteristics(BaseModel):
    easing: str = "cubic_bezier(0.16, 1, 0.3, 1)"
    motion_speed: float = 1.2
    object_entry: str = "pop_and_settle"
    particle_density: float = 0.5


class Transitions(BaseModel):
    default_type: str = "hard_cut"
    duration_seconds: float = 0.2
    crossfade: bool = False
    cuts_on_beat: bool = True


class Composition(BaseModel):
    aspect_ratio: str = "9:16"
    safe_margins: float = 0.08
    focal_point: str = "center_upper_third"
    visual_density: str = "minimal_focused"


class AudioCharacteristics(BaseModel):
    voice_gender: str = "male"
    pacing_wpm: int = 155
    music_genre: str = "electronic_synth_lofi"
    sfx_density: str = "high_tactile"
    ducking_db: float = -14.0


class EditingRhythm(BaseModel):
    cuts_per_minute: int = 18
    sync_with_audio_beats: bool = True
    rhythm_curve: str = "accelerating"


class VisualDNAProfile(BaseModel):
    schema_version: str = CURRENT_SCHEMA_VERSION
    profile_id: str
    name: str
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
