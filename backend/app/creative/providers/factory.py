from typing import Optional
from .base import CreativeGenerationProvider
from .deterministic import DeterministicCreativeProvider
from .llm_adapter import LLMCreativeProvider

_default_provider: Optional[CreativeGenerationProvider] = None


def get_creative_provider(use_llm_adapter: bool = False) -> CreativeGenerationProvider:
    """Returns the configured creative generation provider with safe deterministic fallback."""
    global _default_provider
    if _default_provider is None:
        if use_llm_adapter:
            _default_provider = LLMCreativeProvider()
        else:
            _default_provider = DeterministicCreativeProvider()
    return _default_provider
