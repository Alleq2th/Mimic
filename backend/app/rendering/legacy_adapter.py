import os
import logging
from typing import Optional, List, Callable, Dict, Any
from .base import RendererInterface
from ..schemas.scene import SceneSchema
from ..schemas.production_plan import ProductionPlanSchema
from ..core.errors import RenderingError

try:
    from backend.engine.pipeline import render_video_job
except ImportError:
    from engine.pipeline import render_video_job

logger = logging.getLogger("mimic.rendering.legacy")


class LegacyPillowFFmpegAdapter(RendererInterface):
    """Legacy Adapter preserving 100% of the existing high-speed Pillow + Edge-TTS + FFmpeg raw-frame pipeline."""

    @property
    def engine_name(self) -> str:
        return "legacy_pillow_ffmpeg"

    def is_available(self) -> bool:
        import shutil
        return bool(shutil.which("ffmpeg"))

    async def render_scene(
        self,
        scene: SceneSchema,
        plan: ProductionPlanSchema,
        output_path: str
    ) -> str:
        return await self.render_plan(plan, output_path)

    async def render_plan(
        self,
        plan: ProductionPlanSchema,
        output_path: str,
        progress_callback: Optional[Callable[[float, str], None]] = None
    ) -> str:
        output_dir = os.path.dirname(output_path) or "/app/outputs"
        scenes_data = [sc.model_dump() for sc in plan.storyboard]
        topic = plan.creative_direction.topic
        voice = plan.audio_instructions.voice_id
        
        mp4_path = await render_video_job(
            topic=topic,
            scenes=scenes_data,
            voice=voice,
            accent_hex=plan.storyboard[0].lighting.key_light if plan.storyboard else "#FFB800",
            output_dir=output_dir,
            progress_callback=progress_callback
        )
        return mp4_path

    async def assemble_video(
        self,
        scene_video_paths: List[str],
        audio_path: str,
        output_path: str
    ) -> str:
        from .ffmpeg_renderer import FFmpegRendererAdapter
        return await FFmpegRendererAdapter().assemble_video(scene_video_paths, audio_path, output_path)
