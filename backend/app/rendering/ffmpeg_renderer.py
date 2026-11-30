import os
import shutil
import asyncio
import logging
from typing import Optional, List, Callable
from .base import RendererInterface
from ..schemas.scene import SceneSchema
from ..schemas.production_plan import ProductionPlanSchema
from ..core.errors import RenderingError

logger = logging.getLogger("mimic.rendering.ffmpeg")


class FFmpegRendererAdapter(RendererInterface):
    """Encoding, muxing, scaling and video assembly engine using FFmpeg."""

    @property
    def engine_name(self) -> str:
        return "ffmpeg"

    def is_available(self) -> bool:
        return bool(shutil.which("ffmpeg"))

    async def render_scene(
        self,
        scene: SceneSchema,
        plan: ProductionPlanSchema,
        output_path: str
    ) -> str:
        # Generates a visual test card / placeholder using pure FFmpeg filters if invoked
        if not self.is_available():
            raise RenderingError("FFmpeg binary not found.", "FFMPEG_NOT_FOUND")
            
        color = scene.background.color_hex.replace("#", "0x")
        duration = max(1.0, scene.duration)
        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", f"color=c={color}:s=720x1280:d={duration}:r=30",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            output_path
        ]
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RenderingError(f"FFmpeg render failed: {stderr.decode()}", "FFMPEG_FAILED")
        return output_path

    async def render_plan(
        self,
        plan: ProductionPlanSchema,
        output_path: str,
        progress_callback: Optional[Callable[[float, str], None]] = None
    ) -> str:
        raise RenderingError(
            message="Full plan rendering requires a scene engine or legacy adapter.",
            error_code="SCENE_ENGINE_REQUIRED"
        )

    async def assemble_video(
        self,
        scene_video_paths: List[str],
        audio_path: str,
        output_path: str
    ) -> str:
        if not self.is_available():
            raise RenderingError("FFmpeg binary not found.", "FFMPEG_NOT_FOUND")
            
        # Write concat list
        temp_dir = os.path.dirname(output_path)
        concat_file = os.path.join(temp_dir, "concat_list.txt")
        with open(concat_file, "w") as f:
            for p in scene_video_paths:
                f.write(f"file '{os.path.abspath(p)}'\n")

        cmd = [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0", "-i", concat_file,
            "-i", audio_path,
            "-c:v", "copy",
            "-c:a", "aac",
            "-shortest",
            output_path
        ]
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RenderingError(f"FFmpeg assembly failed: {stderr.decode()}", "FFMPEG_FAILED")
        return output_path
