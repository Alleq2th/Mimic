from abc import ABC, abstractmethod
from typing import List, Optional
from ...schemas.creative import CreativeBrief, CreativeDirection, SceneRegenerateRequest
from ...schemas.production_plan import ProductionPlanSchema
from ...schemas.scene import SceneSchema
from ...schemas.visual_dna import VisualDNAProfile


class CreativeGenerationProvider(ABC):
    """Abstract interface defining the creative generation capabilities of Mimic."""

    @abstractmethod
    async def generate_directions(
        self,
        brief: CreativeBrief,
        dna: Optional[VisualDNAProfile] = None
    ) -> List[CreativeDirection]:
        """Generates 2-3 genuinely distinct creative directions for the given brief."""
        pass

    @abstractmethod
    async def generate_production_plan(
        self,
        brief: CreativeBrief,
        direction: CreativeDirection,
        dna: Optional[VisualDNAProfile] = None,
        project_id: Optional[str] = None
    ) -> ProductionPlanSchema:
        """Generates a complete, detailed, renderer-independent video production plan."""
        pass

    @abstractmethod
    async def regenerate_scene(
        self,
        scene_id: str,
        plan: ProductionPlanSchema,
        request: SceneRegenerateRequest,
        brief: Optional[CreativeBrief] = None
    ) -> SceneSchema:
        """Selectively updates or regenerates a single scene while preserving the rest of the plan."""
        pass
