from .base import RendererInterface
from .motion_canvas_adapter import MotionCanvasRendererAdapter
from .ffmpeg_renderer import FFmpegRendererAdapter
from .legacy_adapter import LegacyPillowFFmpegAdapter
from ..core.errors import RenderingError

# Engines that actually render. "motion_canvas" is the main Node/Skia motion engine
# (backend/motion_engine); "legacy_pillow_ffmpeg" is the older Python frame renderer.
_RENDERERS = {
    "motion_canvas": MotionCanvasRendererAdapter,
    "ffmpeg": FFmpegRendererAdapter,
    "legacy_pillow_ffmpeg": LegacyPillowFFmpegAdapter,
}


def get_renderer(engine_type: str = "motion_canvas") -> RendererInterface:
    cls = _RENDERERS.get(engine_type)
    if cls is None:
        raise RenderingError(
            f"Requested rendering engine '{engine_type}' is not registered or supported.",
            "UNSUPPORTED_ENGINE",
        )
    return cls()
