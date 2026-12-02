import os
from typing import Optional
from .base import CreativeGenerationProvider
from .deterministic import DeterministicCreativeProvider
from .llm_adapter import LLMCreativeProvider
from .dual_ai import DualAICreativeProvider

_default_provider: Optional[CreativeGenerationProvider] = None


def get_creative_provider(
    use_llm_adapter: bool = False,
    force_refresh: bool = False,
) -> CreativeGenerationProvider:
    """
    Returns the configured creative generation provider.

    Precedence:
    1. An explicitly set active provider (via set_creative_provider) unless force_refresh is True.
    2. Legacy LLM adapter if use_llm_adapter is True.
    3. Dual AI Creative Provider (Gemini + Grok) if GEMINI_API_KEY is configured in the environment
       and MIMIC_CREATIVE_PROVIDER is not explicitly 'deterministic'.
    4. Deterministic Creative Provider (zero external keys required).
    """
    global _default_provider
    if _default_provider is not None and not force_refresh:
        return _default_provider

    if use_llm_adapter:
        _default_provider = LLMCreativeProvider()
    elif os.getenv("GEMINI_API_KEY", "").strip() and os.getenv("MIMIC_CREATIVE_PROVIDER", "").lower() != "deterministic":
        _default_provider = DualAICreativeProvider()
    else:
        _default_provider = DeterministicCreativeProvider()

    return _default_provider


def set_creative_provider(provider: Optional[CreativeGenerationProvider]) -> None:
    """Explicitly sets or overrides the active creative generation provider."""
    global _default_provider
    _default_provider = provider


def reset_creative_provider() -> None:
    """Resets the singleton creative generation provider so it will be re-evaluated on next access."""
    global _default_provider
    _default_provider = None
