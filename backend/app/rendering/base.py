from abc import ABC, abstractmethod
from typing import Optional, List, Callable
from ..schemas.scene import SceneSchema
from ..schemas.production_plan import ProductionPlanSchema


class RendererInterface(ABC):
    """Abstract rendering engine interface.
    Allows Remotion, Blender, pure FFmpeg or legacy renderers to render individual scenes or full plans."""

    @property
    @abstractmethod
    def engine_name(self) -> str:
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Checks if the required system binaries/dependencies (e.g. ffmpeg, node, blender) are present."""
        pass

    @abstractmethod
    async def render_scene(
        self,
        scene: SceneSchema,
        plan: ProductionPlanSchema,
        output_path: str
    ) -> str:
        """Renders an individual scene to a video file."""
        pass

    @abstractmethod
    async def render_plan(
        self,
        plan: ProductionPlanSchema,
        output_path: str,
        progress_callback: Optional[Callable[[float, str], None]] = None
    ) -> str:
        """Renders a complete production plan to a master video."""
        pass

    @abstractmethod
    async def assemble_video(
        self,
        scene_video_paths: List[str],
        audio_path: str,
        output_path: str
    ) -> str:
        """Stitches rendered scenes together with master audio."""
        pass
