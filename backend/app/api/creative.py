from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.orm import Session
from ..db.session import get_db
from ..services.project_service import ProjectService
from ..creative.director import CreativeDirector
from ..schemas.creative import (
    CreativeBrief, CreativeDirection, CreativeDirectionsResponse,
    PlanQualityScore, SceneRegenerateRequest
)
from ..schemas.production_plan import ProductionPlanSchema
from ..schemas.scene import SceneSchema
from ..schemas.visual_dna import VisualDNAProfile
from ..schemas.project import BrandConfig
from ..core.errors import NotFoundError, ValidationError

router = APIRouter(tags=["Creative Director"])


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
    except Exception as e:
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
    except Exception as e:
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
    db: Session = Depends(get_db)
):
    """
    Generates creative directions informed by project configuration and stored Visual DNA.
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
        except Exception:
            pass

    return await CreativeDirector.generate_creative_directions(brief=brief, dna=dna)


@router.post("/api/projects/{project_id}/creative/plan", response_model=ProductionPlanSchema, status_code=status.HTTP_201_CREATED)
async def create_and_save_project_plan(
    project_id: str,
    brief: CreativeBrief,
    direction: Optional[CreativeDirection] = None,
    db: Session = Depends(get_db)
):
    """
    Generates a full production plan and persists it directly into the project's database record.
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
        except Exception:
            pass

    plan = await CreativeDirector.create_production_plan(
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

    updated_scene = await CreativeDirector.regenerate_individual_scene(
        scene_id=scene_id,
        plan=plan,
        request=req,
        brief=plan.creative_brief
    )

    # Persist updated plan
    project_service.save_production_plan(project_id, plan)
    return updated_scene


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
