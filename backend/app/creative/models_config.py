"""
Central model configuration and verification for Google Gemini and xAI Grok.

Default intended models:
- Gemini: gemini-4-hydrogen (Google DeepMind, Nov 2026: fast agentic execution, 1M context, JSON schema support)
- Grok: grok-4.7 (xAI, Sept 2026: flagship reasoning and review, 500k context, JSON object support)

Does not require additional model environment variables: defaults are pre-configured internally.
Strictly prohibits obsolete model IDs and silent model substitution.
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

# Internal default models (Task 07.1 / 07.1.1)
DEFAULT_GEMINI_MODEL = "gemini-4-hydrogen"
DEFAULT_GROK_MODEL = "grok-4.7"

# Explicit set of retired/legacy models that must never be selected or substituted
OBSOLETE_MODEL_IDS = {
    "gemini-1.5-pro",
    "gemini-1.5-flash",
    "grok-beta",
    "grok-2-1212",
}

# Supported stable defaults (legacy/retired IDs removed)
STABLE_GEMINI_MODELS = [
    DEFAULT_GEMINI_MODEL,
]

STABLE_GROK_MODELS = [
    DEFAULT_GROK_MODEL,
]

# API Endpoints
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
GROK_BASE_URL = "https://api.x.ai/v1"

# Network Defaults
DEFAULT_TIMEOUT_SECONDS = 60.0
DEFAULT_MAX_RETRIES = 2
DEFAULT_BACKOFF_FACTOR = 1.0

# In-memory cache for successful model verifications
_MODEL_VERIFICATION_CACHE: Dict[str, Dict[str, Any]] = {}


def clear_model_verification_cache() -> None:
    """Clears the in-memory cache of verified models."""
    _MODEL_VERIFICATION_CACHE.clear()


def get_model_verification_cache() -> Dict[str, Dict[str, Any]]:
    """Returns a copy of the current model verification cache."""
    return dict(_MODEL_VERIFICATION_CACHE)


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
    "grok-4.7": ModelSpec(
        model_id="grok-4.7",
        provider="xai",
        display_name="Grok 4.7",
        supported_operations=["review_production_plan", "review_creative_directions"],
        context_window=524_288,
        supports_structured_json=True,
        is_default=True,
    ),
}


def get_default_gemini_model() -> str:
    """Returns the internally configured Gemini model ID (optional env override supported)."""
    model = os.getenv("MIMIC_GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    if model in OBSOLETE_MODEL_IDS:
        raise GeminiModelNotFoundError(
            f"Configured Gemini model '{model}' is an obsolete/retired model ID and cannot be used. "
            f"Default intended model is '{DEFAULT_GEMINI_MODEL}'.",
            status_code=400,
            details={"requested_model": model, "is_obsolete": True, "provider": "gemini"},
        )
    return model


def get_default_grok_model() -> str:
    """Returns the internally configured Grok model ID (optional env override supported)."""
    model = os.getenv("MIMIC_GROK_MODEL", DEFAULT_GROK_MODEL).strip() or DEFAULT_GROK_MODEL
    if model in OBSOLETE_MODEL_IDS:
        raise GrokModelNotFoundError(
            f"Configured Grok model '{model}' is an obsolete/retired model ID and cannot be used. "
            f"Default intended model is '{DEFAULT_GROK_MODEL}'.",
            status_code=400,
            details={"requested_model": model, "is_obsolete": True, "provider": "xai"},
        )
    return model


# --- Model Verification Functions ---

async def verify_gemini_model_availability(
    api_key: str,
    target_model: Optional[str] = None,
    client: Optional[httpx.AsyncClient] = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    use_cache: bool = True,
) -> Dict[str, Any]:
    """
    Verifies model availability against Google's official Gemini Developer API model listing.
    Endpoint: GET https://generativelanguage.googleapis.com/v1beta/models

    Verification requirements:
    1. Confirm the exact model ID exists in the catalogue.
    2. Confirm 'generateContent' is listed in 'supportedGenerationMethods'.
    3. Return unavailable (available=False) if the model exists but lacks generateContent.
    4. Reject obsolete model IDs and cache successful verifications.
    """
    if not api_key or not api_key.strip():
        raise GeminiAuthenticationError("GEMINI_API_KEY is not configured or empty.")

    clean_key = api_key.strip()
    model_name = (target_model or get_default_gemini_model()).strip()
    target_clean = model_name.replace("models/", "")

    if target_clean in OBSOLETE_MODEL_IDS:
        raise GeminiModelNotFoundError(
            f"Model '{target_clean}' is obsolete and has been retired from Google Gemini. "
            f"Intended default is '{DEFAULT_GEMINI_MODEL}'. Silent substitution is disabled.",
            status_code=400,
            details={"requested_model": target_clean, "is_obsolete": True, "provider": "gemini"},
        )

    cache_key = f"gemini:{clean_key[-8:]}:{target_clean}"
    if use_cache and cache_key in _MODEL_VERIFICATION_CACHE:
        return _MODEL_VERIFICATION_CACHE[cache_key]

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
        if response.status_code == 404:
            raise GeminiModelNotFoundError(
                f"Model '{target_clean}' or Gemini models endpoint was not found: {response.text}",
                status_code=404,
                details={"requested_model": target_clean, "provider": "gemini", "error": response.text},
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
            if not supports_generate:
                return {
                    "available": False,
                    "verified_model_id": target_clean,
                    "display_name": matching_model.get("displayName", target_clean),
                    "supported_generation_methods": methods,
                    "supports_generate_content": False,
                    "all_available_models": available_ids,
                    "error": (
                        f"Model '{target_clean}' exists in Gemini catalogue but does not support required "
                        f"generation method 'generateContent'. Supported methods: {methods}"
                    ),
                    "provider": "gemini",
                }

            result = {
                "available": True,
                "verified_model_id": target_clean,
                "display_name": matching_model.get("displayName", target_clean),
                "supported_generation_methods": methods,
                "supports_generate_content": True,
                "all_available_models": available_ids,
                "provider": "gemini",
            }
            if use_cache:
                _MODEL_VERIFICATION_CACHE[cache_key] = result
            return result

        # Model not found in listing
        raise GeminiModelNotFoundError(
            f"Model '{target_clean}' was not found in official Gemini model listing. "
            f"Available models: {available_ids[:10]}",
            status_code=404,
            details={"requested_model": target_clean, "available_models": available_ids, "provider": "gemini"},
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
    use_cache: bool = True,
) -> Dict[str, Any]:
    """
    Verifies model availability against xAI's official /v1/language-models endpoint.
    Endpoint: GET https://api.x.ai/v1/language-models

    Verification requirements:
    1. Confirm the model exists in the /v1/language-models listing.
    2. Confirm the model supports text input ('text' in input_modalities) and
       text output ('text' in output_modalities).
    3. Return unavailable (available=False) if the model exists but lacks text input/output.
    4. Reject obsolete model IDs and cache successful verifications.
    """
    if not api_key or not api_key.strip():
        raise GrokAuthenticationError("XAI_API_KEY is not configured or empty.")

    clean_key = api_key.strip()
    model_name = (target_model or get_default_grok_model()).strip()

    if model_name in OBSOLETE_MODEL_IDS:
        raise GrokModelNotFoundError(
            f"Model '{model_name}' is obsolete and has been retired from xAI Grok. "
            f"Intended default is '{DEFAULT_GROK_MODEL}'. Silent substitution is disabled.",
            status_code=400,
            details={"requested_model": model_name, "is_obsolete": True, "provider": "xai"},
        )

    cache_key = f"grok:{clean_key[-8:]}:{model_name}"
    if use_cache and cache_key in _MODEL_VERIFICATION_CACHE:
        return _MODEL_VERIFICATION_CACHE[cache_key]

    url = f"{GROK_BASE_URL}/language-models"
    headers = {
        "Authorization": f"Bearer {clean_key}",
        "Accept": "application/json",
    }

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
        if response.status_code == 404:
            raise GrokModelNotFoundError(
                f"Model '{model_name}' or xAI language-models endpoint was not found: {response.text}",
                status_code=404,
                details={"requested_model": model_name, "provider": "xai", "error": response.text},
            )
        if response.status_code != 200:
            raise GrokAPIError(
                f"Failed to query xAI language models listing: {response.text}",
                status_code=response.status_code,
            )

        data = response.json()
        raw_models = data.get("models") or data.get("data") or []
        available_ids = [m.get("id") for m in raw_models if isinstance(m, dict) and "id" in m]

        matching_model = next(
            (m for m in raw_models if isinstance(m, dict) and m.get("id") == model_name),
            None,
        )

        if matching_model:
            input_modalities = matching_model.get("input_modalities", [])
            output_modalities = matching_model.get("output_modalities", [])
            supports_text_input = "text" in input_modalities
            supports_text_output = "text" in output_modalities

            if not (supports_text_input and supports_text_output):
                return {
                    "available": False,
                    "verified_model_id": model_name,
                    "input_modalities": input_modalities,
                    "output_modalities": output_modalities,
                    "supports_text_input": supports_text_input,
                    "supports_text_output": supports_text_output,
                    "all_available_models": available_ids,
                    "error": (
                        f"Model '{model_name}' exists in xAI language-models but does not support required "
                        f"text modalities (input: {input_modalities}, output: {output_modalities})."
                    ),
                    "provider": "xai",
                }

            result = {
                "available": True,
                "verified_model_id": model_name,
                "input_modalities": input_modalities,
                "output_modalities": output_modalities,
                "supports_text_input": True,
                "supports_text_output": True,
                "all_available_models": available_ids,
                "provider": "xai",
            }
            if use_cache:
                _MODEL_VERIFICATION_CACHE[cache_key] = result
            return result

        raise GrokModelNotFoundError(
            f"Model '{model_name}' was not found in official xAI language-models listing. "
            f"Available models: {available_ids}",
            status_code=404,
            details={"requested_model": model_name, "available_models": available_ids, "provider": "xai"},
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
