"""
Dual AI Creative Provider for Mimic.

Orchestrates Google Gemini as the Primary Creative Producer and xAI Grok as the
Independent Creative Reviewer.

Roles:
- Gemini (gemini-4-hydrogen): Understanding briefs, creating 3 distinct directions,
  writing original scripts, building scene-by-scene storyboards, generating structured
  production plans, and executing natural-language scene regenerations.
- Grok (grok-4.7): Independent review, detecting repetitive scenes, checking narration
  to visual alignment, critiquing progression, and proposing validated scene improvements.
"""
import logging
import os
from typing import Any, Dict, List, Optional

from .base import CreativeGenerationProvider
from .gemini_client import GeminiCreativeClient
from .grok_client import GrokReviewClient, GrokReviewReport, apply_review_recommendations
from ...schemas.creative import CreativeBrief, CreativeDirection, SceneRegenerateRequest
from ...schemas.production_plan import ProductionPlanSchema
from ...schemas.scene import SceneSchema
from ...schemas.visual_dna import VisualDNAProfile
from ..models_config import get_default_gemini_model, get_default_grok_model

logger = logging.getLogger("mimic.creative.dual_ai")


class DualAICreativeProvider(CreativeGenerationProvider):
    """
    Dual AI Creative Provider pairing Google Gemini (producer) and xAI Grok (reviewer).
    Enforces strict provenance, cost control, schema compliance, and transparent error reporting.
    """

    provider_name = "dual_ai_creative_provider"

    @property
    def gemini(self) -> GeminiCreativeClient:
        return self.gemini_client

    @property
    def grok(self) -> Optional[GrokReviewClient]:
        return self.grok_client

    def __init__(
        self,
        gemini_api_key: Optional[str] = None,
        xai_api_key: Optional[str] = None,
        gemini_model: Optional[str] = None,
        grok_model: Optional[str] = None,
        gemini_client: Optional[GeminiCreativeClient] = None,
        grok_client: Optional[GrokReviewClient] = None,
        enable_grok_review: bool = True,
    ):
        gem_key = gemini_api_key or os.getenv("GEMINI_API_KEY", "")
        grok_key = xai_api_key or os.getenv("XAI_API_KEY", "")

        self.gemini_client = gemini_client or GeminiCreativeClient(
            api_key=gem_key,
            model_id=gemini_model or get_default_gemini_model(),
        )
        self.grok_client = grok_client or GrokReviewClient(
            api_key=grok_key,
            model_id=grok_model or get_default_grok_model(),
        )
        self.enable_grok_review = enable_grok_review
        self.last_directions_provenance: Optional[Dict[str, Any]] = None
        self.last_scene_provenance: Optional[Dict[str, Any]] = None

    # --- 1. Creative Directions (Gemini) ---

    async def generate_directions(
        self,
        brief: CreativeBrief,
        dna: Optional[VisualDNAProfile] = None,
    ) -> List[CreativeDirection]:
        """
        Generates 3 genuinely distinct creative directions using Gemini.
        Cost control: Grok review is reserved for the production plan stage.
        """
        directions = await self.gemini_client.generate_directions(brief, dna=dna)

        self.last_directions_provenance = {
            "provider": self.provider_name,
            "actual_provider_used": "gemini",
            "producer_provider": "gemini",
            "producer_model": self.gemini_client.model_id,
            "model": self.gemini_client.model_id,
            "is_deterministic": False,
            "external_model_called": True,
            "fallback_occurred": False,
            "mode": brief.creation_mode.value,
            "directions_count": len(directions),
            "notes": f"Generated using Google Gemini ({self.gemini_client.model_id}) with distinct narrative archetypes.",
        }

        return directions

    # --- 2. Production Plan (Gemini Producer + Grok Reviewer) ---

    async def generate_production_plan(
        self,
        brief: CreativeBrief,
        direction: CreativeDirection,
        dna: Optional[VisualDNAProfile] = None,
        project_id: Optional[str] = None,
    ) -> ProductionPlanSchema:
        """
        Generates a complete production plan using Gemini, then conducts an independent
        quality-control review using Grok and incorporates validated recommendations.
        """
        # Step 1: Gemini produces the initial production plan
        plan = await self.gemini_client.generate_production_plan(
            brief=brief,
            direction=direction,
            dna=dna,
            project_id=project_id,
        )

        plan.provenance = {
            "provider": self.provider_name,
            "actual_provider_used": "gemini",
            "producer_provider": "gemini",
            "producer_model": self.gemini_client.model_id,
            "model": self.gemini_client.model_id,
            "is_deterministic": False,
            "external_model_called": True,
            "fallback_occurred": False,
            "creation_mode": brief.creation_mode.value,
            "notes": f"Produced by Google Gemini ({self.gemini_client.model_id}) with independent xAI Grok review.",
        }

        # Step 2: Independent Grok review at quality-control stage
        if self.enable_grok_review and self.grok_client and self.grok_client.api_key:
            try:
                review_report = await self.grok_client.review_production_plan(plan, brief=brief)
                plan = apply_review_recommendations(plan, review_report, brief=brief)
            except Exception as e:
                logger.warning("Independent Grok review failed: %s", e)
                # Report review failure honestly; do not claim it succeeded
                plan.provenance["reviewer_provider"] = "xai_grok"
                plan.provenance["reviewer_model"] = self.grok_client.model_id
                plan.provenance["review_completed"] = False
                plan.provenance["review_error"] = str(e)
                plan.provenance["grok_review"] = {
                    "reviewer_provider": "xai",
                    "reviewer_model": self.grok_client.model_id,
                    "review_completed": False,
                    "error": str(e),
                    "notes": f"Independent review by Grok was not completed: {e}",
                }
        else:
            reason = "XAI_API_KEY not configured" if not (self.grok_client and self.grok_client.api_key) else "Grok review disabled"
            plan.provenance["grok_review"] = {
                "reviewer_provider": "xai",
                "reviewer_model": getattr(self.grok_client, "model_id", "grok-4.7"),
                "review_completed": False,
                "error": reason,
                "notes": f"Independent review was not performed: {reason}.",
            }

        return plan

    # --- 3. Scene Regeneration (Gemini) ---

    async def regenerate_scene(
        self,
        scene_id: str,
        plan: ProductionPlanSchema,
        request: SceneRegenerateRequest,
        brief: Optional[CreativeBrief] = None,
    ) -> SceneSchema:
        """
        Regenerates an individual scene using Gemini based on natural-language instructions.
        Cost control: avoids unnecessary repeated Grok reviewer calls on single scene edits.
        """
        updated_scene = await self.gemini_client.regenerate_scene(
            scene_id=scene_id,
            plan=plan,
            request=request,
            brief=brief,
        )

        self.last_scene_provenance = {
            "provider": self.provider_name,
            "actual_provider_used": "gemini",
            "model": self.gemini_client.model_id,
            "is_deterministic": False,
            "external_model_called": True,
            "fallback_occurred": False,
            "notes": f"Scene regenerated using Google Gemini ({self.gemini_client.model_id}).",
        }

        return updated_scene
