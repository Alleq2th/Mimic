import os
from typing import Optional
from .base import CreativeGenerationProvider
from .deterministic import DeterministicCreativeProvider
from .llm_adapter import LLMCreativeProvider
from .dual_ai import DualAICreativeProvider
from .grok_producer import GrokCreativeProvider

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
    3. MIMIC_CREATIVE_PROVIDER, when set explicitly:
       - 'deterministic' -> built-in engine (no external calls)
       - 'grok' / 'xai'  -> xAI Grok does all creative work (needs XAI_API_KEY)
       - 'dual' / 'gemini' -> Gemini producer + Grok reviewer (needs GEMINI_API_KEY)
    4. Otherwise, automatic:
       - XAI_API_KEY set -> Grok-only creative provider
       - else GEMINI_API_KEY set -> Dual AI (Gemini + Grok)
       - else deterministic built-in engine.
    """
    global _default_provider
    if _default_provider is not None and not force_refresh:
        return _default_provider

    choice = os.getenv("MIMIC_CREATIVE_PROVIDER", "").strip().lower()
    has_xai = bool(os.getenv("XAI_API_KEY", "").strip())
    has_gemini = bool(os.getenv("GEMINI_API_KEY", "").strip())

    if use_llm_adapter:
        _default_provider = LLMCreativeProvider()
    elif choice == "deterministic":
        _default_provider = DeterministicCreativeProvider()
    elif choice in ("grok", "xai"):
        # Explicit choice: honour it. A missing key surfaces as a clear Grok auth error.
        _default_provider = GrokCreativeProvider()
    elif choice in ("dual", "gemini") and has_gemini:
        _default_provider = DualAICreativeProvider()
    elif has_xai:
        _default_provider = GrokCreativeProvider()
    elif has_gemini:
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
