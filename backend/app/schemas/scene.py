from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field
from .version import CURRENT_SCHEMA_VERSION


class SceneBackground(BaseModel):
    type: str = "solid"
    color_hex: str = "#080B10"
    gradient_to_hex: Optional[str] = None
    grid_overlay: bool = True


class SceneObject(BaseModel):
    object_id: str
    type: str = "metaphor"
    metaphor: Optional[str] = None
    position_x: float = 0.5
    position_y: float = 0.5
    scale: float = 1.0
    opacity: float = 1.0
    color_hex: Optional[str] = None
    properties: Dict[str, Any] = Field(default_factory=dict)


class SceneTypography(BaseModel):
    text: str
    role: str = "title"
    position_x: float = 0.5
    position_y: float = 0.2
    font_size: int = 24
    color_hex: str = "#FFFFFF"
    anchor: str = "center"
    start_time: float = 0.0
    end_time: Optional[float] = None


class SceneCamera(BaseModel):
    zoom: float = 1.0
    pan_x: float = 0.0
    pan_y: float = 0.0
    tilt: float = 0.0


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
    badge: Optional[str] = "CONCEPT"
    title: str
    narration: str
    keyphrase: Optional[str] = ""
    metaphor: Optional[str] = "network"
    background: SceneBackground = Field(default_factory=SceneBackground)
    objects: List[SceneObject] = Field(default_factory=list)
    typography: List[SceneTypography] = Field(default_factory=list)
    camera: SceneCamera = Field(default_factory=SceneCamera)
    lighting: SceneLighting = Field(default_factory=SceneLighting)
    animation: SceneAnimation = Field(default_factory=SceneAnimation)
    transitions: SceneTransition = Field(default_factory=SceneTransition)
    audio_cues: List[SceneAudioCue] = Field(default_factory=list)
