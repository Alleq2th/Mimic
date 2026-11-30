import shutil
import logging
from typing import Optional, List, Callable
from .base import RendererInterface
from ..schemas.scene import SceneSchema
from ..schemas.production_plan import ProductionPlanSchema
from ..core.errors import RenderingError

logger = logging.getLogger("mimic.rendering.remotion")


class RemotionRendererAdapter(RendererInterface):
    """Integration boundary for Remotion React-based motion graphics rendering.
    Prepared for future headless Chrome/Node.js Remotion bundle execution."""

    @property
    def engine_name(self) -> str:
        return "remotion"

    def is_available(self) -> bool:
        return bool(shutil.which("node") and shutil.which("npx"))

    async def render_scene(
        self,
        scene: SceneSchema,
        plan: ProductionPlanSchema,
        output_path: str
    ) -> str:
        if not self.is_available():
            raise RenderingError(
                message="Remotion requires Node.js and npx runtime in environment.",
                error_code="REMOTION_RUNTIME_UNAVAILABLE"
            )
        raise RenderingError(
            message="Remotion scene renderer is in foundation interface mode.",
            error_code="REMOTION_NOT_IMPLEMENTED"
        )

    async def render_plan(
        self,
        plan: ProductionPlanSchema,
        output_path: str,
        progress_callback: Optional[Callable[[float, str], None]] = None
    ) -> str:
        if not self.is_available():
            raise RenderingError(
                message="Remotion requires Node.js and npx runtime in environment.",
                error_code="REMOTION_RUNTIME_UNAVAILABLE"
            )
        raise RenderingError(
            message="Remotion plan renderer is in foundation interface mode.",
            error_code="REMOTION_NOT_IMPLEMENTED"
        )

    async def assemble_video(
        self,
        scene_video_paths: List[str],
        audio_path: str,
        output_path: str
    ) -> str:
        raise RenderingError(
            message="Remotion video assembly handled via FFmpeg.",
            error_code="REMOTION_ASSEMBLY_DELEGATED"
        )
