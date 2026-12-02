"""
Central model configuration and verification for Google Gemini and xAI Grok.

Default intended models:
- Gemini: gemini-4-hydrogen (Google DeepMind, Nov 2026: fast agentic execution, 1M context, JSON schema support)
- Grok: grok-4.7 (xAI, Sept 2026: flagship reasoning and review, 500k context, JSON object support)

Does not require additional model environment variables: defaults are pre-configured internally.
"""
import logging
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
import httpx

from .exceptions import (
    GeminiAuthenticationError,
    GeminiModelNotFoundError,
    GeminiRateLimitError,
    GeminiAPIError,
    GrokAuthenticationError,
    GrokModelNotFoundError,
    GrokRateLimitError,
    GrokAPIError,
)

logger = logging.getLogger("mimic.creative.models_config")

# Internal default models (Task 07.1)
DEFAULT_GEMINI_MODEL = "gemini-4-hydrogen"
DEFAULT_GROK_MODEL = "grok-4.7"

# Documented stable fallback alternatives
STABLE_GEMINI_MODELS = [
    "gemini-4-hydrogen",
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemini-1.5-pro",
    "gemini-1.5-flash",
]

STABLE_GROK_MODELS = [
    "grok-4.7",
    "grok-4-fast",
    "grok-beta",
    "grok-2-1212",
]

# API Endpoints
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
GROK_BASE_URL = "https://api.x.ai/v1"

# Network Defaults
DEFAULT_TIMEOUT_SECONDS = 60.0
DEFAULT_MAX_RETRIES = 2
DEFAULT_BACKOFF_FACTOR = 1.0


@dataclass
class ModelSpec:
    model_id: str
    provider: str
    display_name: str
    supported_operations: List[str] = field(default_factory=list)
    context_window: int = 500_000
    supports_structured_json: bool = True
    is_default: bool = False


KNOWN_MODELS: Dict[str, ModelSpec] = {
    "gemini-4-hydrogen": ModelSpec(
        model_id="gemini-4-hydrogen",
        provider="gemini",
        display_name="Gemini 4 Hydrogen",
        supported_operations=["generate_directions", "generate_production_plan", "regenerate_scene"],
        context_window=1_048_576,
        supports_structured_json=True,
        is_default=True,
    ),
    "gemini-2.5-flash": ModelSpec(
        model_id="gemini-2.5-flash",
        provider="gemini",
        display_name="Gemini 2.5 Flash",
        supported_operations=["generate_directions", "generate_production_plan", "regenerate_scene"],
        context_window=1_000_000,
        supports_structured_json=True,
        is_default=False,
    ),
    "grok-4.7": ModelSpec(
        model_id="grok-4.7",
        provider="xai",
        display_name="Grok 4.7",
        supported_operations=["review_production_plan", "review_creative_directions"],
        context_window=524_288,
        supports_structured_json=True,
        is_default=True,
    ),
    "grok-4-fast": ModelSpec(
        model_id="grok-4-fast",
        provider="xai",
        display_name="Grok 4 Fast",
        supported_operations=["review_production_plan", "review_creative_directions"],
        context_window=200_000,
        supports_structured_json=True,
        is_default=False,
    ),
}


def get_default_gemini_model() -> str:
    """Returns the internally configured Gemini model ID (optional env override supported)."""
    return os.getenv("MIMIC_GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL


def get_default_grok_model() -> str:
    """Returns the internally configured Grok model ID (optional env override supported)."""
    return os.getenv("MIMIC_GROK_MODEL", DEFAULT_GROK_MODEL).strip() or DEFAULT_GROK_MODEL


# --- Model Verification Functions ---

async def verify_gemini_model_availability(
    api_key: str,
    target_model: Optional[str] = None,
    client: Optional[httpx.AsyncClient] = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> Dict[str, Any]:
    """
    Verifies model availability against Google's official Gemini Developer API model listing.
    Endpoint: GET https://generativelanguage.googleapis.com/v1beta/models
    """
    if not api_key or not api_key.strip():
        raise GeminiAuthenticationError("GEMINI_API_KEY is not configured or empty.")

    clean_key = api_key.strip()
    model_name = (target_model or get_default_gemini_model()).strip()
    target_clean = model_name.replace("models/", "")

    url = f"{GEMINI_BASE_URL}/models"
    headers = {"x-goog-api-key": clean_key}

    own_client = False
    if client is None:
        client = httpx.AsyncClient(timeout=timeout)
        own_client = True

    try:
        response = await client.get(url, headers=headers)
        if response.status_code in (401, 403):
            raise GeminiAuthenticationError(
                f"Google Gemini authentication failed: {response.text}",
                status_code=response.status_code,
            )
        if response.status_code == 429:
            raise GeminiRateLimitError(
                "Google Gemini rate limit exceeded during model verification.",
                status_code=429,
            )
        if response.status_code != 200:
            raise GeminiAPIError(
                f"Failed to query Gemini models listing: {response.text}",
                status_code=response.status_code,
            )

        data = response.json()
        raw_models = data.get("models", [])
        available_ids = [m.get("name", "").replace("models/", "") for m in raw_models]

        # Check if requested model exists
        matching_model = next(
            (m for m in raw_models if m.get("name", "").replace("models/", "") == target_clean),
            None,
        )

        if matching_model:
            methods = matching_model.get("supportedGenerationMethods", [])
            supports_generate = "generateContent" in methods
            return {
                "available": True,
                "verified_model_id": target_clean,
                "display_name": matching_model.get("displayName", target_clean),
                "supported_generation_methods": methods,
                "supports_generate_content": supports_generate,
                "all_available_models": available_ids,
            }

        # Model not found in listing
        raise GeminiModelNotFoundError(
            f"Model '{target_clean}' was not found in official Gemini model listing. "
            f"Available models: {available_ids[:10]}",
            status_code=404,
            details={"requested_model": target_clean, "available_models": available_ids},
        )

    except (GeminiAuthenticationError, GeminiRateLimitError, GeminiModelNotFoundError, GeminiAPIError):
        raise
    except Exception as e:
        raise GeminiAPIError(f"Network or connection error verifying Gemini model: {e}") from e
    finally:
        if own_client:
            await client.aclose()


async def verify_grok_model_availability(
    api_key: str,
    target_model: Optional[str] = None,
    client: Optional[httpx.AsyncClient] = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> Dict[str, Any]:
    """
    Verifies model availability against xAI's official /v1/models endpoint.
    Endpoint: GET https://api.x.ai/v1/models
    """
    if not api_key or not api_key.strip():
        raise GrokAuthenticationError("XAI_API_KEY is not configured or empty.")

    clean_key = api_key.strip()
    model_name = (target_model or get_default_grok_model()).strip()

    url = f"{GROK_BASE_URL}/models"
    headers = {"Authorization": f"Bearer {clean_key}"}

    own_client = False
    if client is None:
        client = httpx.AsyncClient(timeout=timeout)
        own_client = True

    try:
        response = await client.get(url, headers=headers)
        if response.status_code in (401, 403):
            raise GrokAuthenticationError(
                f"xAI Grok authentication failed: {response.text}",
                status_code=response.status_code,
            )
        if response.status_code == 429:
            raise GrokRateLimitError(
                "xAI Grok rate limit exceeded during model verification.",
                status_code=429,
            )
        if response.status_code != 200:
            raise GrokAPIError(
                f"Failed to query xAI models listing: {response.text}",
                status_code=response.status_code,
            )

        data = response.json()
        raw_models = data.get("data", [])
        available_ids = [m.get("id") for m in raw_models if isinstance(m, dict) and "id" in m]

        if model_name in available_ids:
            return {
                "available": True,
                "verified_model_id": model_name,
                "all_available_models": available_ids,
            }

        raise GrokModelNotFoundError(
            f"Model '{model_name}' was not found in official xAI model listing. "
            f"Available models: {available_ids}",
            status_code=404,
            details={"requested_model": model_name, "available_models": available_ids},
        )

    except (GrokAuthenticationError, GrokRateLimitError, GrokModelNotFoundError, GrokAPIError):
        raise
    except Exception as e:
        raise GrokAPIError(f"Network or connection error verifying Grok model: {e}") from e
    finally:
        if own_client:
            await client.aclose()

GEMINI_INTENDED_MODEL = DEFAULT_GEMINI_MODEL
GROK_INTENDED_MODEL = DEFAULT_GROK_MODEL
GEMINI_API_BASE = GEMINI_BASE_URL
GROK_API_BASE = GROK_BASE_URL
