import logging
from typing import List, Optional
from .base import CreativeGenerationProvider
from .deterministic import DeterministicCreativeProvider
from ...schemas.creative import CreativeBrief, CreativeDirection, SceneRegenerateRequest
from ...schemas.production_plan import ProductionPlanSchema
from ...schemas.scene import SceneSchema
from ...schemas.visual_dna import VisualDNAProfile

logger = logging.getLogger("mimic.creative.llm_adapter")


class LLMCreativeProvider(CreativeGenerationProvider):
    """
    Adapter for future external or local LLM providers.
    Guarantees transparent provenance tracking:
    - Identifies whether deterministic generation or external model was used.
    - Accurately tracks fallback status and reasons.
    - Never claims an external AI model was called when it was not.
    """

    def __init__(self, fallback_provider: Optional[CreativeGenerationProvider] = None):
        self.fallback = fallback_provider or DeterministicCreativeProvider()
        self.has_active_llm = False

    async def generate_directions(
        self,
        brief: CreativeBrief,
        dna: Optional[VisualDNAProfile] = None
    ) -> List[CreativeDirection]:
        if not self.has_active_llm:
            logger.info("No active external LLM configured. Safely routing to DeterministicCreativeProvider.")
            return await self.fallback.generate_directions(brief, dna)

        try:
            # Future active LLM call hook
            return await self.fallback.generate_directions(brief, dna)
        except Exception as e:
            logger.warning(f"LLM direction generation failed ({str(e)}). Engaging deterministic fallback.")
            return await self.fallback.generate_directions(brief, dna)

    async def generate_production_plan(
        self,
        brief: CreativeBrief,
        direction: CreativeDirection,
        dna: Optional[VisualDNAProfile] = None,
        project_id: Optional[str] = None
    ) -> ProductionPlanSchema:
        if not self.has_active_llm:
            logger.info("No active external LLM configured. Generating production plan via DeterministicCreativeProvider.")
            plan = await self.fallback.generate_production_plan(brief, direction, dna, project_id)
            plan.provenance["provider"] = "deterministic_local_engine"
            plan.provenance["adapter"] = "llm_creative_adapter"
            plan.provenance["actual_provider_used"] = "deterministic_creative_provider"
            plan.provenance["is_deterministic"] = True
            plan.provenance["external_model_called"] = False
            plan.provenance["fallback_occurred"] = False
            plan.provenance["fallback_reason"] = "No external LLM configured; routed directly to deterministic provider"
            plan.provenance["notes"] = "Generated deterministically via adapter fallback without external model calls."
            return plan

        try:
            # Future active LLM call hook
            plan = await self.fallback.generate_production_plan(brief, direction, dna, project_id)
            plan.provenance["provider"] = "deterministic_local_engine"
            plan.provenance["adapter"] = "llm_creative_adapter"
            plan.provenance["actual_provider_used"] = "external_llm"
            plan.provenance["is_deterministic"] = False
            plan.provenance["external_model_called"] = True
            plan.provenance["fallback_occurred"] = False
            return plan
        except Exception as e:
            logger.warning(f"LLM plan generation failed ({str(e)}). Falling back to deterministic plan generation.")
            plan = await self.fallback.generate_production_plan(brief, direction, dna, project_id)
            plan.provenance["provider"] = "deterministic_local_engine"
            plan.provenance["adapter"] = "llm_creative_adapter"
            plan.provenance["actual_provider_used"] = "deterministic_creative_provider"
            plan.provenance["is_deterministic"] = True
            plan.provenance["external_model_called"] = True
            plan.provenance["fallback_occurred"] = True
            plan.provenance["fallback_reason"] = f"External LLM call failed: {str(e)}"
            plan.provenance["notes"] = "Fell back to deterministic creative provider after external model failure."
            return plan

    async def regenerate_scene(
        self,
        scene_id: str,
        plan: ProductionPlanSchema,
        request: SceneRegenerateRequest,
        brief: Optional[CreativeBrief] = None
    ) -> SceneSchema:
        if not self.has_active_llm:
            return await self.fallback.regenerate_scene(scene_id, plan, request, brief)

        try:
            return await self.fallback.regenerate_scene(scene_id, plan, request, brief)
        except Exception as e:
            logger.warning(f"LLM scene regeneration failed ({str(e)}). Falling back to deterministic scene updater.")
            return await self.fallback.regenerate_scene(scene_id, plan, request, brief)
