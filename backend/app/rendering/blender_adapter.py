import shutil
import logging
from typing import Optional, List, Callable
from .base import RendererInterface
from ..schemas.scene import SceneSchema
from ..schemas.production_plan import ProductionPlanSchema
from ..core.errors import RenderingError

logger = logging.getLogger("mimic.rendering.blender")


class BlenderRendererAdapter(RendererInterface):
    """Integration boundary for Blender 3D programmatic rendering (Cycles/EEVEE)."""

    @property
    def engine_name(self) -> str:
        return "blender"

    def is_available(self) -> bool:
        return bool(shutil.which("blender"))

    async def render_scene(
        self,
        scene: SceneSchema,
        plan: ProductionPlanSchema,
        output_path: str
    ) -> str:
        if not self.is_available():
            raise RenderingError(
                message="Blender executable not found in system path.",
                error_code="BLENDER_NOT_FOUND"
            )
        raise RenderingError(
            message="Blender 3D renderer boundary prepared for future tasks.",
            error_code="BLENDER_NOT_IMPLEMENTED"
        )

    async def render_plan(
        self,
        plan: ProductionPlanSchema,
        output_path: str,
        progress_callback: Optional[Callable[[float, str], None]] = None
    ) -> str:
        if not self.is_available():
            raise RenderingError(
                message="Blender executable not found in system path.",
                error_code="BLENDER_NOT_FOUND"
            )
        raise RenderingError(
            message="Blender plan renderer boundary prepared for future tasks.",
            error_code="BLENDER_NOT_IMPLEMENTED"
        )

    async def assemble_video(
        self,
        scene_video_paths: List[str],
        audio_path: str,
        output_path: str
    ) -> str:
        raise RenderingError(
            message="Blender assembly delegated to FFmpeg pipeline.",
            error_code="BLENDER_ASSEMBLY_DELEGATED"
        )
