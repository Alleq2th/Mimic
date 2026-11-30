from typing import Optional
from .base import BaseProvider
from ..core.config import settings


class VideoProvider(BaseProvider):
    """Abstract interface contract for third-party AI video diffusion models (e.g. Runway, Luma, Kling, Sora)."""

    @property
    def provider_name(self) -> str:
        return "ai_video_diffusion"

    def is_configured(self) -> bool:
        return bool(settings.VIDEO_PROVIDER_API_KEY)

    async def generate_scene_clip(self, prompt: str, output_path: str, duration_sec: float = 4.0) -> Optional[str]:
        if not self.is_configured():
            return None
        # Future provider implementation
        return None
