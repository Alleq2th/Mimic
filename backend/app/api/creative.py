import logging
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, status, HTTPException, Response
from sqlalchemy.orm import Session
from ..db.session import get_db
from ..services.project_service import ProjectService
from ..creative.director import CreativeDirector
from ..creative.exceptions import CreativeAIError
from ..schemas.creative import (
    CreativeBrief, CreativeDirection, CreativeDirectionsResponse,
    PlanQualityScore, SceneRegenerateRequest
)
from ..schemas.production_plan import ProductionPlanSchema
from ..schemas.scene import SceneSchema
from ..schemas.visual_dna import VisualDNAProfile
from ..schemas.project import BrandConfig
from ..core.errors import NotFoundError, ValidationError

logger = logging.getLogger("mimic.api.creative")

router = APIRouter(tags=["Creative Director"])


def _friendly_ai_reason(exc: Exception) -> str:
    """One plain sentence explaining why the external AI was skipped."""
    text = str(exc).lower()
    if "api key" in text or "auth" in text or "401" in text or "403" in text or "not configured" in text:
        return "The AI key on the server was rejected, so Mimic used its built-in engine."
    if "503" in text or "high demand" in text or "overload" in text or "429" in text or "rate" in text:
        return "The AI service is busy right now, so Mimic used its built-in engine."
    return "The AI service failed, so Mimic used its built-in engine."


def _mark_builtin(response: Response, exc: Optional[Exception]) -> None:
    response.headers["X-Mimic-Engine"] = "builtin"
    if exc is not None:
        response.headers["X-Mimic-Fallback-Reason"] = _friendly_ai_reason(exc)


# --- Standalone Creative Endpoints (Stateless) ---

@router.post("/api/creative/directions", response_model=CreativeDirectionsResponse)
async def generate_directions(brief: CreativeBrief):
    """
    Generates 2-3 genuinely distinct creative directions for a given brief.
    Supports Mode A (original commercial/prompt-to-video) and Mode B (reference video reconstruction).
    """
    try:
        dna = brief.reference_dna
        return await CreativeDirector.generate_creative_directions(brief=brief, dna=dna)
    except CreativeAIError:
        raise
    except Exception as e:
        logger.exception("Unexpected error in generate_directions: %s", e)
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.post("/api/creative/plan", response_model=ProductionPlanSchema, status_code=status.HTTP_201_CREATED)
async def generate_plan(
    brief: CreativeBrief,
    direction: Optional[CreativeDirection] = None
):
    """
    Compiles an exhaustive, validated, renderer-independent video production plan
    based on the brief and chosen creative direction.
    """
    try:
        dna = brief.reference_dna
        return await CreativeDirector.create_production_plan(
            brief=brief,
            direction=direction,
            dna=dna
        )
    except CreativeAIError:
        raise
    except Exception as e:
        logger.exception("Unexpected error in generate_plan: %s", e)
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.post("/api/creative/evaluate", response_model=PlanQualityScore)
def evaluate_plan(
    plan: ProductionPlanSchema,
    brief: Optional[CreativeBrief] = None
):
    """
    Evaluates quality across 8 dimensions (narrative coherence, hook strength,
    progression, visual relevance, metaphor quality, brand consistency, timing, CTA).
    """
    return CreativeDirector.evaluate_plan(plan=plan, brief=brief)


# --- Project-Scoped Creative Endpoints (Persistent) ---

@router.post("/api/projects/{project_id}/creative/directions", response_model=CreativeDirectionsResponse)
async def generate_project_directions(
    project_id: str,
    brief: CreativeBrief,
    response: Response,
    fallback: bool = False,
    db: Session = Depends(get_db)
):
    """
    Generates creative directions informed by project configuration and stored Visual DNA.
    Supports fallback=true for instant local deterministic generation if external AI is experiencing high demand.
    """
    project_service = ProjectService(db)
    project = project_service.get_project_model(project_id)

    # Automatically inherit project's brand identity if not explicitly overridden
    if not brief.brand_identity and project.brand_config:
        brief.brand_identity = BrandConfig(**project.brand_config)

    # Automatically inherit project's Visual DNA for Mode B
    dna = brief.reference_dna
    if not dna and project.visual_dna:
        try:
            dna = VisualDNAProfile(**project.visual_dna)
        except Exception as e:
            logger.warning("Failed to parse project visual_dna for %s: %s", project_id, e)

    ai_error: Optional[Exception] = None
    if not fallback:
        try:
            result = await CreativeDirector.generate_creative_directions(brief=brief, dna=dna)
            response.headers["X-Mimic-Engine"] = "ai"
            return result
        except Exception as e:
            # Never dead-end the user: any AI failure drops to the built-in engine.
            logger.warning("AI directions failed for project %s, using built-in engine: %s", project_id, e)
            ai_error = e

    from ..creative.providers.deterministic import DeterministicCreativeProvider
    _mark_builtin(response, ai_error)
    directions = await DeterministicCreativeProvider().generate_directions(brief=brief, dna=dna)
    recommended_id = directions[0].direction_id if directions else None
    provenance = {
        "provider": "deterministic_creative_provider",
        "actual_provider_used": "deterministic_creative_provider",
        "is_deterministic": True,
        "external_model_called": False,
        "fallback_occurred": True,
        "mode": brief.creation_mode.value,
        "directions_count": len(directions),
        "notes": _friendly_ai_reason(ai_error) if ai_error else "Generated with the built-in engine on request."
    }
    return CreativeDirectionsResponse(
        brief_topic=brief.topic,
        creation_mode=brief.creation_mode.value,
        directions=directions,
        recommended_direction_id=recommended_id,
        provenance=provenance
    )


@router.post("/api/projects/{project_id}/creative/plan", response_model=ProductionPlanSchema, status_code=status.HTTP_201_CREATED)
async def create_and_save_project_plan(
    project_id: str,
    brief: CreativeBrief,
    response: Response,
    direction: Optional[CreativeDirection] = None,
    fallback: bool = False,
    db: Session = Depends(get_db)
):
    """
    Generates a full production plan and persists it directly into the project's database record.
    Supports fallback=true for instant local deterministic generation if external AI is experiencing high demand.
    """
    project_service = ProjectService(db)
    project = project_service.get_project_model(project_id)

    # Inherit project brand and Visual DNA
    if not brief.brand_identity and project.brand_config:
        brief.brand_identity = BrandConfig(**project.brand_config)

    dna = brief.reference_dna
    if not dna and project.visual_dna:
        try:
            dna = VisualDNAProfile(**project.visual_dna)
        except Exception as e:
            logger.warning("Failed to parse project visual_dna for %s: %s", project_id, e)

    ai_error: Optional[Exception] = None
    if not fallback:
        try:
            plan = await CreativeDirector.create_production_plan(
                brief=brief,
                direction=direction,
                dna=dna,
                project_id=project_id
            )
            project_service.save_production_plan(project_id, plan)
            response.headers["X-Mimic-Engine"] = "ai"
            return plan
        except Exception as e:
            logger.warning("AI plan failed for project %s, using built-in engine: %s", project_id, e)
            ai_error = e

    from ..creative.providers.deterministic import DeterministicCreativeProvider
    _mark_builtin(response, ai_error)
    det_provider = DeterministicCreativeProvider()
    if not direction:
        directions = await det_provider.generate_directions(brief=brief, dna=dna)
        direction = directions[0]
    plan = await det_provider.generate_production_plan(
        brief=brief,
        direction=direction,
        dna=dna,
        project_id=project_id
    )
    project_service.save_production_plan(project_id, plan)
    return plan


@router.get("/api/projects/{project_id}/creative/plan", response_model=ProductionPlanSchema)
def get_project_plan(
    project_id: str,
    db: Session = Depends(get_db)
):
    """
    Retrieves the saved production plan associated with a project.
    """
    project_service = ProjectService(db)
    return project_service.get_production_plan(project_id)


@router.put("/api/projects/{project_id}/creative/plan", response_model=ProductionPlanSchema)
def update_project_plan(
    project_id: str,
    plan: ProductionPlanSchema,
    db: Session = Depends(get_db)
):
    """
    Updates the saved production plan for a project after client modifications.
    """
    project_service = ProjectService(db)
    return project_service.save_production_plan(project_id, plan)


@router.post("/api/projects/{project_id}/creative/plan/scenes/{scene_id}/regenerate", response_model=SceneSchema)
async def regenerate_project_scene(
    project_id: str,
    scene_id: str,
    req: SceneRegenerateRequest,
    db: Session = Depends(get_db)
):
    """
    Selectively updates or regenerates an individual scene in a saved production plan.
    """
    project_service = ProjectService(db)
    plan = project_service.get_production_plan(project_id)

    try:
        updated_scene = await CreativeDirector.regenerate_individual_scene(
            scene_id=scene_id,
            plan=plan,
            request=req,
            brief=plan.creative_brief
        )
        project_service.save_production_plan(project_id, plan)
        return updated_scene
    except CreativeAIError:
        raise
    except Exception as e:
        logger.exception("Unexpected error regenerating scene %s for project %s: %s", scene_id, project_id, e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to regenerate scene: {str(e)}"
        )


@router.post("/api/projects/{project_id}/creative/plan/evaluate", response_model=PlanQualityScore)
def evaluate_project_plan(
    project_id: str,
    db: Session = Depends(get_db)
):
    """
    Evaluates quality metrics for the project's current saved production plan.
    """
    project_service = ProjectService(db)
    plan = project_service.get_production_plan(project_id)
    return CreativeDirector.evaluate_plan(plan=plan, brief=plan.creative_brief)
