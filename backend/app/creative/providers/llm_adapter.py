"""
Adapter for future external or local LLM creative providers.

Provenance rules (Task 03.2.1):
- ``external_model_called`` is True only after a real request to an external
  client has actually been initiated (the client method was invoked).
- Simulated failures never initiate a request, so they report
  ``external_model_called=False`` and ``failure_simulated=True``.
- With no configured client, generation is reported as deterministic with no
  external call and no fallback.
- ``actual_provider_used`` always names the provider that produced the output.

No external API endpoint is integrated in this repository. A real client can be
plugged in through ``ExternalCreativeModelClient``; nothing here simulates an
API call and reports it as real.
"""
import logging
from typing import Any, Dict, List, Optional, Protocol, runtime_checkable

from .base import CreativeGenerationProvider
from .deterministic import DeterministicCreativeProvider
from ...schemas.creative import CreativeBrief, CreativeDirection, SceneRegenerateRequest
from ...schemas.production_plan import ProductionPlanSchema
from ...schemas.scene import SceneSchema
from ...schemas.visual_dna import VisualDNAProfile

logger = logging.getLogger("mimic.creative.llm_adapter")

DETERMINISTIC_PROVIDER_NAME = "deterministic_creative_provider"
ADAPTER_NAME = "llm_creative_adapter"


class ExternalRequestNotInitiatedError(Exception):
    """
    Raised by an external client when it fails *before* sending a request
    (missing credentials, invalid configuration, request could not be built).
    """


@runtime_checkable
class ExternalCreativeModelClient(Protocol):
    """Interface a real external model client must implement."""

    provider_name: str

    async def generate_directions(self, brief: CreativeBrief, dna: Optional[VisualDNAProfile] = None) -> List[CreativeDirection]: ...

    async def generate_production_plan(
        self, brief: CreativeBrief, direction: CreativeDirection,
        dna: Optional[VisualDNAProfile] = None, project_id: Optional[str] = None,
    ) -> ProductionPlanSchema: ...

    async def regenerate_scene(
        self, scene_id: str, plan: ProductionPlanSchema, request: SceneRegenerateRequest,
        brief: Optional[CreativeBrief] = None,
    ) -> SceneSchema: ...


class LLMCreativeProvider(CreativeGenerationProvider):
    def __init__(
        self,
        fallback_provider: Optional[CreativeGenerationProvider] = None,
        simulate_external_failure: bool = False,
        external_client: Optional[ExternalCreativeModelClient] = None,
    ):
        self.fallback = fallback_provider or DeterministicCreativeProvider()
        self.external_client = external_client
        self.simulate_external_failure = simulate_external_failure
        self.last_directions_provenance: Dict[str, Any] = {}
        self.last_scene_provenance: Dict[str, Any] = {}

    @property
    def has_active_llm(self) -> bool:
        """True only when a real external client has been configured."""
        return self.external_client is not None

    @property
    def fallback_provider_name(self) -> str:
        if isinstance(self.fallback, DeterministicCreativeProvider):
            return DETERMINISTIC_PROVIDER_NAME
        return getattr(self.fallback, "provider_name", type(self.fallback).__name__)

    # ------------------------------------------------------------------
    # Core dispatch
    # ------------------------------------------------------------------
    async def _run(self, operation: str, fallback_call, external_call):
        """
        Returns (result, provenance). ``external_call`` is a zero-arg callable that
        returns the client coroutine; it is only invoked when a client exists and
        no failure is being simulated.
        """
        fallback_name = self.fallback_provider_name
        prov: Dict[str, Any] = {
            "adapter": ADAPTER_NAME,
            "operation": operation,
            "external_provider_configured": self.has_active_llm,
            "external_provider_name": getattr(self.external_client, "provider_name", None),
            "external_model_called": False,
            "failure_simulated": False,
            "fallback_occurred": False,
            "fallback_reason": None,
        }

        def fallback_prov(reason: str, notes: str) -> Dict[str, Any]:
            prov.update({
                "actual_provider_used": fallback_name,
                "is_deterministic": fallback_name == DETERMINISTIC_PROVIDER_NAME,
                "fallback_reason": reason,
                "notes": notes,
            })
            return prov

        if self.simulate_external_failure:
            logger.warning("Simulated external LLM failure (no request initiated). Engaging deterministic fallback.")
            prov["failure_simulated"] = True
            prov["fallback_occurred"] = True
            result = await fallback_call()
            return result, fallback_prov(
                "Simulated external provider failure (test mode); no external request was initiated",
                f"Output generated by {fallback_name} after a simulated failure without external model calls.",
            )

        if not self.has_active_llm:
            logger.info("No external LLM configured. Routing to %s.", fallback_name)
            result = await fallback_call()
            return result, fallback_prov(
                "No external LLM configured; routed directly to deterministic provider",
                f"Generated by {fallback_name} without external model calls.",
            )

        try:
            # From here on a real client method is invoked: the request is initiated.
            coro = external_call()
            prov["external_model_called"] = True
            result = await coro
            prov.update({
                "actual_provider_used": prov["external_provider_name"] or "external_llm",
                "is_deterministic": False,
                "notes": "Generated by the configured external model client.",
            })
            return result, prov
        except ExternalRequestNotInitiatedError as e:
            prov["external_model_called"] = False
            prov["fallback_occurred"] = True
            logger.warning("External client failed before a request was initiated (%s). Falling back.", e)
            result = await fallback_call()
            return result, fallback_prov(
                f"External provider failed before a request was initiated: {e}",
                f"Output generated by {fallback_name}; no external request was sent.",
            )
        except Exception as e:  # request initiated, then failed
            prov["fallback_occurred"] = True
            logger.warning("External model request failed (%s). Falling back.", e)
            result = await fallback_call()
            return result, fallback_prov(
                f"External model request failed: {e}",
                f"External request was initiated and failed; output generated by {fallback_name}.",
            )

    # ------------------------------------------------------------------
    # Provider interface
    # ------------------------------------------------------------------
    async def generate_directions(self, brief: CreativeBrief, dna: Optional[VisualDNAProfile] = None) -> List[CreativeDirection]:
        result, prov = await self._run(
            "generate_directions",
            lambda: self.fallback.generate_directions(brief, dna),
            lambda: self.external_client.generate_directions(brief, dna),
        )
        self.last_directions_provenance = prov
        return result

    async def generate_production_plan(
        self, brief: CreativeBrief, direction: CreativeDirection,
        dna: Optional[VisualDNAProfile] = None, project_id: Optional[str] = None,
    ) -> ProductionPlanSchema:
        plan, prov = await self._run(
            "generate_production_plan",
            lambda: self.fallback.generate_production_plan(brief, direction, dna, project_id),
            lambda: self.external_client.generate_production_plan(brief, direction, dna, project_id),
        )
        if prov.get("is_deterministic"):
            prov["provider"] = "deterministic_local_engine"
        plan.provenance = {**(plan.provenance or {}), **prov}
        return plan

    async def regenerate_scene(
        self, scene_id: str, plan: ProductionPlanSchema, request: SceneRegenerateRequest,
        brief: Optional[CreativeBrief] = None,
    ) -> SceneSchema:
        scene, prov = await self._run(
            "regenerate_scene",
            lambda: self.fallback.regenerate_scene(scene_id, plan, request, brief),
            lambda: self.external_client.regenerate_scene(scene_id, plan, request, brief),
        )
        self.last_scene_provenance = prov
        return scene
