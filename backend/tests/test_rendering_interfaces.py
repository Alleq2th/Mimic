import asyncio
import pytest
from backend.app.rendering import (
    get_renderer,
    RemotionRendererAdapter,
    BlenderRendererAdapter,
    FFmpegRendererAdapter,
    LegacyPillowFFmpegAdapter
)
from backend.app.core.errors import RenderingError
from backend.app.schemas.scene import SceneSchema
from backend.app.schemas.production_plan import ProductionPlanSchema
from backend.app.planning.planner import ProductionPlanner


def test_renderer_registry():
    r_legacy = get_renderer("legacy_pillow_ffmpeg")
    assert isinstance(r_legacy, LegacyPillowFFmpegAdapter)

    r_remotion = get_renderer("remotion")
    assert isinstance(r_remotion, RemotionRendererAdapter)

    r_blender = get_renderer("blender")
    assert isinstance(r_blender, BlenderRendererAdapter)

    r_ffmpeg = get_renderer("ffmpeg")
    assert isinstance(r_ffmpeg, FFmpegRendererAdapter)


def test_remotion_boundary_interface():
    adapter = RemotionRendererAdapter()
    plan = ProductionPlanner.compile_plan("p1", "Test Topic")
    with pytest.raises(RenderingError):
        asyncio.run(adapter.render_plan(plan, "/tmp/out.mp4"))
