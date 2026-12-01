from .base import RendererInterface
from .motion_canvas_adapter import MotionCanvasRendererAdapter
from .remotion_adapter import RemotionRendererAdapter
from .blender_adapter import BlenderRendererAdapter
from .ffmpeg_renderer import FFmpegRendererAdapter
from .legacy_adapter import LegacyPillowFFmpegAdapter
from ..core.errors import RenderingError


def get_renderer(engine_type: str = "motion_canvas") -> RendererInterface:
    if engine_type == "motion_canvas":
        return MotionCanvasRendererAdapter()
    elif engine_type == "remotion":
        return RemotionRendererAdapter()
    elif engine_type == "blender":
        return BlenderRendererAdapter()
    elif engine_type == "ffmpeg":
        return FFmpegRendererAdapter()
    elif engine_type == "legacy_pillow_ffmpeg":
        return LegacyPillowFFmpegAdapter()
    raise RenderingError(f"Requested rendering engine '{engine_type}' is not registered or supported.", "UNSUPPORTED_ENGINE")
