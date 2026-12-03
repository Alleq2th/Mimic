"""
xAI Grok Creative Producer for Mimic.

Lets Grok (default: grok-4.7) do the full creative job on its own:
creative directions, production plans and scene regeneration.

It reuses the exact same prompts, JSON parsing and schema validation as the
Gemini producer, so output quality rules stay identical. Only the transport
changes: requests go to xAI's /v1/chat/completions with JSON object output.

No silent model substitution: if the configured Grok model is unavailable,
a clear GrokModelNotFoundError is raised.
"""
import functools
import logging
import os
from typing import Any, Dict, List, Optional

import httpx

from .base import CreativeGenerationProvider
from .gemini_client import GeminiCreativeClient
from .grok_client import GrokReviewClient
from ..exceptions import (
    GeminiAPIError,
    GeminiAuthenticationError,
    GeminiModelNotFoundError,
    GeminiRateLimitError,
    GeminiResponseValidationError,
    GeminiTimeoutError,
    GrokAPIError,
    GrokAuthenticationError,
    GrokModelNotFoundError,
    GrokRateLimitError,
    GrokResponseValidationError,
    GrokTimeoutError,
)
from ..models_config import (
    DEFAULT_GROK_MODEL,
    DEFAULT_MAX_RETRIES,
    OBSOLETE_MODEL_IDS,
    get_default_grok_model,
)
from ...schemas.creative import CreativeBrief, CreativeDirection, SceneRegenerateRequest
from ...schemas.production_plan import ProductionPlanSchema
from ...schemas.scene import SceneSchema
from ...schemas.visual_dna import VisualDNAProfile

logger = logging.getLogger("mimic.creative.grok_producer")

# Full production plans are long JSON documents; reasoning models need more time.
GROK_PRODUCER_TIMEOUT_SECONDS = 180.0

_JSON_OBJECT_NOTE = (
    "\n\nRespond with ONE valid JSON object only. "
    "When the task asks for an array of creative directions, return it as "
    '{"directions": [ ... ]}.'
)


def _relabel(text: str) -> str:
    return (
        str(text)
        .replace("Google Gemini", "xAI Grok")
        .replace("GEMINI_API_KEY", "XAI_API_KEY")
        .replace("Gemini", "Grok")
    )


def _to_grok_error(exc: GeminiAPIError) -> GrokAPIError:
    """Translate errors raised by the shared Gemini validation code into Grok errors."""
    msg = _relabel(getattr(exc, "message", None) or str(exc))
    status = getattr(exc, "status_code", None)
    details = getattr(exc, "details", None)
    if isinstance(exc, GeminiTimeoutError):
        return GrokTimeoutError(msg)
    if isinstance(exc, GeminiAuthenticationError):
        return GrokAuthenticationError(msg, status_code=status, details=details)
    if isinstance(exc, GeminiRateLimitError):
        return GrokRateLimitError(msg, status_code=status, details=details)
    if isinstance(exc, GeminiModelNotFoundError):
        return GrokModelNotFoundError(msg, status_code=status, details=details)
    if isinstance(exc, GeminiResponseValidationError):
        return GrokResponseValidationError(msg, status_code=status, details=details)
    return GrokAPIError(msg, status_code=status, details=details)


def _grok_errors(func):
    @functools.wraps(func)
    async def wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except GeminiAPIError as exc:
            raise _to_grok_error(exc) from exc
    return wrapper


def _relabel_provenance(prov: Optional[Dict[str, Any]], model_id: str) -> Optional[Dict[str, Any]]:
    if not isinstance(prov, dict):
        return prov
    prov = dict(prov)
    for key in ("provider", "adapter", "actual_provider_used", "producer_provider"):
        if key in prov:
            prov[key] = GrokCreativeClient.provider_name
    prov["model"] = model_id
    if "producer_model" in prov:
        prov["producer_model"] = model_id
    if "notes" in prov:
        prov["notes"] = _relabel(prov["notes"])
    return prov


class GrokCreativeClient(GeminiCreativeClient):
    """Grok as Mimic's Primary Creative Producer (same prompts/validation as Gemini)."""

    provider_name = "xai_grok"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_id: Optional[str] = None,
        timeout: float = GROK_PRODUCER_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        http_client: Optional[httpx.AsyncClient] = None,
        transport: Optional[Any] = None,
    ):
        self.api_key = (api_key if api_key is not None else os.getenv("XAI_API_KEY", "")).strip().strip('"').strip("'").strip()
        chosen_model = (model_id or get_default_grok_model()).strip()
        if chosen_model in OBSOLETE_MODEL_IDS:
            raise GrokModelNotFoundError(
                f"Model '{chosen_model}' is obsolete and has been retired from xAI Grok. "
                f"Please use '{DEFAULT_GROK_MODEL}'. Silent substitution is disabled.",
                status_code=400,
                details={"requested_model": chosen_model, "is_obsolete": True, "provider": "xai"},
            )
        self.model_id = chosen_model
        self.timeout = timeout
        self.max_retries = max_retries
        if transport is not None and http_client is None:
            http_client = httpx.AsyncClient(transport=transport, timeout=timeout)
        self._http_client = http_client
        self.last_directions_provenance: Optional[Dict[str, Any]] = None
        # Shared xAI transport: auth, retries, JSON object mode, model checks.
        self._chat = GrokReviewClient(
            api_key=self.api_key,
            model_id=self.model_id,
            timeout=timeout,
            max_retries=max_retries,
            http_client=http_client,
        )

    # --- Transport overrides ---

    async def _post_generate_content(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.7,
        max_output_tokens: int = 8192,
    ) -> Any:
        if not self.api_key:
            raise GrokAuthenticationError("XAI_API_KEY is not configured.")
        system = _relabel(system_instruction or "You are Mimic's Primary Creative Producer.") + _JSON_OBJECT_NOTE
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ]
        return await self._chat._post_chat_completion(messages=messages, temperature=temperature)

    async def check_availability(self) -> Dict[str, Any]:
        return await self._chat.check_availability()

    async def verify_model_available(self) -> str:
        return await self._chat.verify_model_available()

    def _ensure_api_key(self):
        if not self.api_key or not self.api_key.strip():
            raise GrokAuthenticationError("XAI_API_KEY is not set or empty.")

    # --- Creative operations (shared logic, Grok labels) ---

    @_grok_errors
    async def generate_directions(
        self,
        brief: CreativeBrief,
        dna: Optional[VisualDNAProfile] = None,
    ) -> List[CreativeDirection]:
        directions = await super().generate_directions(brief=brief, dna=dna)
        self.last_directions_provenance = _relabel_provenance(self.last_directions_provenance, self.model_id)
        return directions

    @_grok_errors
    async def generate_production_plan(self, *args, **kwargs) -> ProductionPlanSchema:
        plan = await super().generate_production_plan(*args, **kwargs)
        plan.provenance = _relabel_provenance(plan.provenance, self.model_id) or plan.provenance
        return plan

    @_grok_errors
    async def regenerate_scene(self, *args, **kwargs) -> SceneSchema:
        return await super().regenerate_scene(*args, **kwargs)


class GrokCreativeProvider(CreativeGenerationProvider):
    """Grok-only creative provider: no Google Gemini key or calls required."""

    provider_name = "grok_creative_provider"

    def __init__(
        self,
        xai_api_key: Optional[str] = None,
        grok_model: Optional[str] = None,
        grok_client: Optional[GrokCreativeClient] = None,
    ):
        self.grok_client = grok_client or GrokCreativeClient(
            api_key=xai_api_key if xai_api_key is not None else os.getenv("XAI_API_KEY", ""),
            model_id=grok_model or get_default_grok_model(),
        )
        self.last_directions_provenance: Optional[Dict[str, Any]] = None
        self.last_scene_provenance: Optional[Dict[str, Any]] = None

    @property
    def grok(self) -> GrokCreativeClient:
        return self.grok_client

    def _base_provenance(self) -> Dict[str, Any]:
        return {
            "provider": self.provider_name,
            "actual_provider_used": "xai_grok",
            "producer_provider": "xai_grok",
            "producer_model": self.grok_client.model_id,
            "model": self.grok_client.model_id,
            "is_deterministic": False,
            "external_model_called": True,
            "fallback_occurred": False,
        }

    async def generate_directions(
        self,
        brief: CreativeBrief,
        dna: Optional[VisualDNAProfile] = None,
    ) -> List[CreativeDirection]:
        directions = await self.grok_client.generate_directions(brief, dna=dna)
        self.last_directions_provenance = {
            **self._base_provenance(),
            "mode": brief.creation_mode.value,
            "directions_count": len(directions),
            "notes": f"Generated using xAI Grok ({self.grok_client.model_id}).",
        }
        return directions

    async def generate_production_plan(
        self,
        brief: CreativeBrief,
        direction: CreativeDirection,
        dna: Optional[VisualDNAProfile] = None,
        project_id: Optional[str] = None,
    ) -> ProductionPlanSchema:
        plan = await self.grok_client.generate_production_plan(
            brief=brief,
            direction=direction,
            dna=dna,
            project_id=project_id,
        )
        plan.provenance = {
            **(plan.provenance or {}),
            **self._base_provenance(),
            "creation_mode": brief.creation_mode.value,
            "notes": f"Produced by xAI Grok ({self.grok_client.model_id}).",
        }
        return plan

    async def regenerate_scene(
        self,
        scene_id: str,
        plan: ProductionPlanSchema,
        request: SceneRegenerateRequest,
        brief: Optional[CreativeBrief] = None,
    ) -> SceneSchema:
        scene = await self.grok_client.regenerate_scene(
            scene_id=scene_id,
            plan=plan,
            request=request,
            brief=brief,
        )
        self.last_scene_provenance = {
            **self._base_provenance(),
            "notes": f"Scene regenerated using xAI Grok ({self.grok_client.model_id}).",
        }
        return scene
