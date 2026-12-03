from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field, field_validator
from .version import CURRENT_SCHEMA_VERSION
from .claims import ClaimMetadata, coerce_legacy_claims


class SceneBackground(BaseModel):
    type: str = "solid"
    color_hex: str = "#080B10"
    gradient_to_hex: Optional[str] = None
    grid_overlay: bool = True


class SceneObject(BaseModel):
    object_id: str
    type: str = "metaphor"  # metaphor, shape, card, icon, badge, container, lottie, 3d, model_3d
    asset_id: Optional[str] = None  # local manifest ID for Lottie objects
    source: Optional[str] = None  # local assets/lottie path; remote URLs are rejected
    playback_speed: float = Field(default=1.0, gt=0.0, le=8.0)
    loop: bool = False
    segment: Optional[List[float]] = None  # inclusive [start_frame, end_frame]
    metaphor: Optional[str] = None
    shape_type: Optional[str] = None  # rect, circle, polygon, card, ring, arrow, line, icon
    position_x: float = 0.5
    position_y: float = 0.5
    scale: float = 1.0
    rotation: float = 0.0  # degrees
    opacity: float = 1.0
    depth: float = 1.0  # parallax plane factor: 0.3-0.5 background, 1.0 middleground, 1.2-1.5 foreground
    layer: str = "middleground"  # background, middleground, foreground, overlay
    order: int = 0  # z-index within layer
    start_time: float = 0.0  # seconds offset from scene start
    duration: Optional[float] = None  # visibility duration (None = remainder of scene)
    end_time: Optional[float] = None  # explicit end timestamp (None = remainder of scene)
    ignore_camera: bool = False  # if True, remains fixed and ignores camera movement
    entry_animation: Optional[str] = "fade_in"  # spring_in, fade_in, zoom_in, slide_up, slide_down, slide_left, slide_right, none
    exit_animation: Optional[str] = "none"  # fade_out, zoom_out, slide_down, none
    animation_duration: float = 0.4
    color_hex: Optional[str] = None
    stroke_color_hex: Optional[str] = None
    stroke_width: float = 1.0
    group_id: Optional[str] = None
    animations: Optional[Dict[str, Any]] = None
    animation_tracks: Optional[Dict[str, Any]] = None
    end_position_x: Optional[float] = None
    end_position_y: Optional[float] = None
    end_scale: Optional[float] = None
    end_rotation: Optional[float] = None
    end_opacity: Optional[float] = None
    properties: Dict[str, Any] = Field(default_factory=dict)


class SceneTypography(BaseModel):
    text: str
    role: str = "title"  # headline/title, subheading/subtitle, supporting/body, label, caption, badge, callout/numerical
    position_x: float = 0.5
    position_y: float = 0.2
    font_size: int = 24
    color_hex: str = "#FFFFFF"
    anchor: str = "center"  # center, left, right
    weight: str = "bold"  # bold, normal, light, 800
    alignment: str = "center"  # left, center, right
    tracking: float = 0.0  # letter-spacing modifier
    line_spacing: float = 1.25  # line-height multiplier
    reveal_type: str = "auto"  # auto, none, word, char, scale_tracking, fade, spring_in
    entry_animation: Optional[str] = None
    exit_animation: Optional[str] = None
    animation_duration: float = 0.4
    depth: float = 1.15
    layer: str = "foreground"
    order: int = 0
    scale: float = 1.0
    opacity: float = 1.0
    rotation: float = 0.0
    max_width: Optional[float] = None
    highlight_words: List[str] = Field(default_factory=list)
    start_time: float = 0.0
    duration: Optional[float] = None
    end_time: Optional[float] = None
    ignore_camera: bool = False
    animations: Optional[Dict[str, Any]] = None
    animation_tracks: Optional[Dict[str, Any]] = None
    end_position_x: Optional[float] = None
    end_position_y: Optional[float] = None
    end_scale: Optional[float] = None
    end_rotation: Optional[float] = None
    end_opacity: Optional[float] = None


class SceneCamera(BaseModel):
    zoom: float = 1.0
    pan_x: float = 0.0
    pan_y: float = 0.0
    tilt: float = 0.0
    end_zoom: Optional[float] = None
    end_pan_x: Optional[float] = None
    end_pan_y: Optional[float] = None
    parallax_enabled: bool = True
    easing: str = "power2.inOut"
    animations: Optional[Dict[str, Any]] = None


class SceneLighting(BaseModel):
    style: str = "dark_studio"
    ambient_color: str = "#141E28"
    intensity: float = 0.8
    key_light: str = "#FFB800"


class SceneAnimation(BaseModel):
    entry_type: str = "spring_in"
    exit_type: str = "fade_out"
    loop_type: str = "pulse"
    duration: float = 0.5
    stagger: float = Field(default=0.0, ge=0.0, le=5.0, description="GSAP delay between ordered object and typography reveals")


class SceneTransition(BaseModel):
    transition_in: str = "cut"
    transition_out: str = "cut"
    duration: float = 0.2


class SceneAudioCue(BaseModel):
    cue_id: str
    type: str = "sfx"
    timestamp_offset: float = 0.0
    sound_name: str = "blip"
    volume: float = 0.5


class SceneSchema(BaseModel):
    schema_version: str = CURRENT_SCHEMA_VERSION
    scene_id: str
    index: int = 0
    duration: float = 6.0
    start_time: float = Field(default=0.0, description="Start timestamp in seconds from video beginning")
    end_time: Optional[float] = Field(default=None, description="End timestamp in seconds from video beginning")
    purpose: Optional[str] = Field(default=None, description="Strategic objective of this individual scene")
    narrative_beat: Optional[str] = Field(default="core_concept", description="Narrative beat (hook, problem, mechanism, proof, cta)")
    badge: Optional[str] = "CONCEPT"
    title: str
    narration: str
    keyphrase: Optional[str] = ""
    metaphor: Optional[str] = "network"
    metaphor_detail: Optional[Any] = Field(default=None, description="Detailed visual metaphor semantics and object properties")
    background: SceneBackground = Field(default_factory=SceneBackground)
    objects: List[SceneObject] = Field(default_factory=list)
    typography: List[SceneTypography] = Field(default_factory=list)
    camera: SceneCamera = Field(default_factory=SceneCamera)
    lighting: SceneLighting = Field(default_factory=SceneLighting)
    animation: SceneAnimation = Field(default_factory=SceneAnimation)
    transitions: SceneTransition = Field(default_factory=SceneTransition)
    audio_cues: List[SceneAudioCue] = Field(default_factory=list)
    visual_prompt: Optional[str] = Field(default=None, description="What this scene shows, as an image-generation-ready description tied to its narration")
    sound_design: Optional[str] = Field(default=None, description="Sound effects chosen for this scene's beat")
    music_instructions: Optional[Any] = Field(default=None, description="Scene-specific musical direction or ducking parameters")
    required_assets: List[str] = Field(default_factory=list, description="IDs or URLs of required external media assets")
    visual_references: List[str] = Field(default_factory=list, description="Descriptive visual reference notes or style prompts")
    style_instructions: Optional[str] = Field(default=None, description="Specific rendering and layout instructions for future renderers")
    claims: List[ClaimMetadata] = Field(default_factory=list, description="Traceable factual claim provenance for this scene")

    @field_validator("claims", mode="before")
    @classmethod
    def _legacy_claims(cls, v):
        return coerce_legacy_claims(v)
