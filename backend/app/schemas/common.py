from enum import Enum


class ProductionMode(str, Enum):
    prompt_to_video = "prompt_to_video"
    reference_reconstruction = "reference_reconstruction"
    manual_storyboard = "manual_storyboard"


class ProjectStatus(str, Enum):
    draft = "draft"
    planning = "planning"
    rendering = "rendering"
    completed = "completed"
    failed = "failed"


class AspectRatio(str, Enum):
    ratio_9_16 = "9:16"
    ratio_16_9 = "16:9"
    ratio_1_1 = "1:1"
    ratio_4_5 = "4:5"


class Resolution(str, Enum):
    res_720p = "720p"
    res_1080p = "1080p"
    res_4k = "4k"


class FrameRate(int, Enum):
    fps_24 = 24
    fps_30 = 30
    fps_60 = 60


class JobStatus(str, Enum):
    queued = "queued"
    processing = "processing"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class JobType(str, Enum):
    video_render = "video_render"
    dna_extraction = "dna_extraction"
    script_generation = "script_generation"
    voice_preview = "voice_preview"
    scene_render = "scene_render"


class JobStage(str, Enum):
    queued = "queued"
    planning = "planning"
    rendering = "rendering"
    audio_processing = "audio_processing"
    voice_generation = "voice_generation"
    motion_generation = "motion_generation"
    audio_mixing = "audio_mixing"
    encoding = "encoding"
    quality_control = "quality_control"
    video_validation = "video_validation"
    scene_detection = "scene_detection"
    visual_analysis = "visual_analysis"
    motion_analysis = "motion_analysis"
    transitions_analysis = "transitions_analysis"
    typography_analysis = "typography_analysis"
    audio_analysis = "audio_analysis"
    completed = "completed"
    failed = "failed"
