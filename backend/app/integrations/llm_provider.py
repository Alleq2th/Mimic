from typing import Optional
from .base import BaseProvider
from ..core.config import settings


class LLMProvider(BaseProvider):
    """Abstract interface contract for LLM creative script and metaphor generation."""

    @property
    def provider_name(self) -> str:
        return "llm_creative"

    def is_configured(self) -> bool:
        return bool(settings.AI_PROVIDER_API_KEY)

    async def expand_script(self, topic: str) -> Optional[str]:
        if not self.is_configured():
            return None
        return None
