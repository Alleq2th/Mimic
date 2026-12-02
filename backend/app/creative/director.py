from typing import List, Dict, Any, Optional
from .metaphor_engine import MetaphorEngine, METAPHOR_TAXONOMY
from .providers.factory import get_creative_provider
from ..schemas.creative import (
    CreativeBrief, CreativeDirection, CreativeDirectionsResponse,
    PlanQualityScore, SceneRegenerateRequest, VisualMetaphorDetail
)
from ..schemas.production_plan import ProductionPlanSchema
from ..schemas.scene import SceneSchema
from ..schemas.visual_dna import VisualDNAProfile
from ..planning.validator import CreativePlanValidator

# Preserved for 100% legacy backwards compatibility
METAPHOR_MAP = {
    "door": ["door", "entry", "open", "pass", "entrance", "access", "login", "auth", "gateway"],
    "shield": ["firewall", "protect", "defense", "secure", "shield", "safe", "guard", "crypto"],
    "server": ["server", "cloud", "host", "datacenter", "backend", "system", "infrastructure"],
    "packets": ["packet", "data", "send", "receive", "traffic", "network", "stream", "flow"],
    "terminal": ["hack", "code", "command", "script", "terminal", "console", "dev", "python"],
    "target": ["scan", "target", "port", "find", "recon", "detect", "audit", "identify"],
    "coins": ["money", "cost", "revenue", "grow", "profit", "value", "scale", "business"],
    "chains": ["blockchain", "chain", "link", "connect", "integrate", "pipeline", "distributed"]
}


class CreativeDirector:
    """
    AI Creative Director for Mimic.
    Transforms user briefs and reference visual DNA into structured, renderer-independent video production plans.
    Maintains 100% backward compatibility with legacy beat-sheet and keyword metaphor routines.
    """

    # --- Legacy Backwards Compatibility Methods ---
    @staticmethod
    def detect_metaphor(text: str) -> str:
        """Legacy keyword detector preserved for backwards compatibility with existing pipelines."""
        text_lower = text.lower()
        for meta, keywords in METAPHOR_MAP.items():
            if any(kw in text_lower for kw in keywords):
                return meta
        # Leverage expanded taxonomy if legacy didn't match
        return MetaphorEngine.get_legacy_metaphor_keyword(text)

    @staticmethod
    def generate_beat_sheet(topic: str) -> List[Dict[str, Any]]:
        """Legacy 5-beat viral educational narrative generator preserved for backwards compatibility."""
        return [
            {
                "id": 1,
                "badge": "DAY 1 FROM ZERO",
                "title": f"Mastering {topic}",
                "narration": f"Here is how you master {topic} starting from zero with zero fluff.",
                "metaphor": "terminal",
                "keyphrase": "FOUNDATION ZERO"
            },
            {
                "id": 2,
                "badge": "THE CORE ENGINE",
                "title": "How it actually works",
                "narration": "Every system relies on structured protocols. When you knock on the door, it either admits or denies you.",
                "metaphor": "door",
                "keyphrase": "REQUEST FLOW"
            },
            {
                "id": 3,
                "badge": "COMMON PITFALL",
                "title": "The Big Misconception",
                "narration": "Most beginners build blind defenses instead of inspecting where the real traffic actually flows.",
                "metaphor": "shield",
                "keyphrase": "INSPECT PACKETS"
            },
            {
                "id": 4,
                "badge": "EXECUTION PLAYBOOK",
                "title": "The Step-by-Step Rule",
                "narration": "Run automated checks first. Identify your active ports, log the anomalies, and automate your alerts.",
                "metaphor": "target",
                "keyphrase": "SCAN & MONITOR"
            },
            {
                "id": 5,
                "badge": "NEXT ACTION",
                "title": "Level Up Tomorrow",
                "narration": "Tap follow for Day 2 where we take this architecture and deploy it live.",
                "metaphor": "server",
                "keyphrase": "FOLLOW FOR DAY 2"
            }
        ]

    # --- Task 03 AI Creative Director Capabilities ---

    @classmethod
    async def generate_creative_directions(
        cls,
        brief: CreativeBrief,
        dna: Optional[VisualDNAProfile] = None
    ) -> CreativeDirectionsResponse:
        """Generates 2-3 meaningfully distinct creative directions tailored to the brief and mode."""
        provider = get_creative_provider()
        directions = await provider.generate_directions(brief, dna=dna)
        recommended_id = directions[0].direction_id if directions else "dir_minimalist_edutainment_vector"

        provenance = {
            "provider": "deterministic_creative_provider",
            "actual_provider_used": "deterministic_creative_provider",
            "is_deterministic": True,
            "external_model_called": False,
            "fallback_occurred": False,
            "mode": brief.creation_mode.value,
            "directions_count": len(directions),
            "notes": "Generated deterministically using brief-aware taxonomy without external model calls."
        }
        # An adapter reports what actually executed; never assume an external call.
        adapter_prov = getattr(provider, "last_directions_provenance", None)
        if adapter_prov:
            provenance.update(adapter_prov)
            provenance["provider"] = adapter_prov.get("adapter") or adapter_prov.get("provider", provenance["provider"])

        return CreativeDirectionsResponse(
            brief_topic=brief.topic,
            creation_mode=brief.creation_mode.value,
            directions=directions,
            recommended_direction_id=recommended_id,
            provenance=provenance
        )

    @classmethod
    async def create_production_plan(
        cls,
        brief: CreativeBrief,
        direction: Optional[CreativeDirection] = None,
        dna: Optional[VisualDNAProfile] = None,
        project_id: Optional[str] = None
    ) -> ProductionPlanSchema:
        """
        Creates a complete, validated video production plan.
        If direction is not provided, generates directions and uses the recommended first direction.
        """
        provider = get_creative_provider()

        if not direction:
            directions = await provider.generate_directions(brief, dna=dna)
            direction = directions[0]

        plan = await provider.generate_production_plan(
            brief=brief,
            direction=direction,
            dna=dna,
            project_id=project_id
        )

        return plan

    @classmethod
    async def regenerate_individual_scene(
        cls,
        scene_id: str,
        plan: ProductionPlanSchema,
        request: SceneRegenerateRequest,
        brief: Optional[CreativeBrief] = None
    ) -> SceneSchema:
        """Regenerates a single scene within an existing plan while preserving overall plan cohesion."""
        provider = get_creative_provider()
        updated_scene = await provider.regenerate_scene(
            scene_id=scene_id,
            plan=plan,
            request=request,
            brief=brief
        )
        return updated_scene

    @classmethod
    def evaluate_plan(
        cls,
        plan: ProductionPlanSchema,
        brief: Optional[CreativeBrief] = None
    ) -> PlanQualityScore:
        """Evaluates quality, hook strength, metaphor quality, timing, and brand consistency."""
        return CreativePlanValidator.evaluate_quality(plan, brief=brief)

    @classmethod
    def select_visual_metaphor(
        cls,
        text: str,
        topic: Optional[str] = None,
        narrative_beat: Optional[str] = None,
        previously_used_objects: Optional[List[str]] = None
    ) -> VisualMetaphorDetail:
        """Selects a concrete, explainable physical visual metaphor for a concept."""
        return MetaphorEngine.select_metaphor(
            text=text,
            topic=topic,
            narrative_beat=narrative_beat,
            previously_used_objects=previously_used_objects
        )
