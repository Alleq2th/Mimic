import pytest
from backend.app.rendering import (
    get_renderer,
    MotionCanvasRendererAdapter,
    FFmpegRendererAdapter,
    LegacyPillowFFmpegAdapter,
)
from backend.app.core.errors import RenderingError


def test_renderer_registry():
    assert isinstance(get_renderer("motion_canvas"), MotionCanvasRendererAdapter)
    assert isinstance(get_renderer("legacy_pillow_ffmpeg"), LegacyPillowFFmpegAdapter)
    assert isinstance(get_renderer("ffmpeg"), FFmpegRendererAdapter)


@pytest.mark.parametrize("engine", ["remotion", "blender", "nope"])
def test_unknown_engines_are_rejected(engine):
    with pytest.raises(RenderingError):
        get_renderer(engine)
