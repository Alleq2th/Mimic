import uuid
import logging
from typing import List, Optional
from sqlalchemy.orm import Session
from ..db.models.project import ProjectModel
from ..schemas.project import ProjectCreate, ProjectUpdate, ProjectResponse, BrandConfig
from ..schemas.production_plan import ProductionPlanSchema
from ..intelligence.visual_dna import VisualDNAService
from ..core.errors import NotFoundError

logger = logging.getLogger("mimic.services.project")


class ProjectService:
    def __init__(self, db: Session):
        self.db = db

    def _to_response(self, project: ProjectModel) -> ProjectResponse:
        brand = project.brand_config
        brand_obj = BrandConfig(**brand) if brand else BrandConfig()
        return ProjectResponse(
            project_id=project.id,
            name=project.name,
            creation_date=project.created_at,
            updated_at=project.updated_at,
            production_mode=project.production_mode,
            status=project.status,
            aspect_ratio=project.aspect_ratio,
            resolution=project.resolution,
            frame_rate=project.frame_rate,
            brand_config=brand_obj
        )

    def get_project_model(self, project_id: str) -> ProjectModel:
        model = self.db.query(ProjectModel).filter(ProjectModel.id == project_id).first()
        if not model:
            raise NotFoundError(f"Project '{project_id}' not found", resource="Project")
        return model

    def create_project(self, data: ProjectCreate) -> ProjectResponse:
        project_id = str(uuid.uuid4())
        brand_dict = data.brand_config.model_dump() if data.brand_config else BrandConfig().model_dump()
        dna = VisualDNAService.infer_dna_from_brand(brand_dict)

        model = ProjectModel(
            id=project_id,
            name=data.name,
            production_mode=data.production_mode.value,
            status="draft",
            aspect_ratio=data.aspect_ratio.value,
            resolution=data.resolution.value,
            frame_rate=data.frame_rate.value,
        )
        model.brand_config = brand_dict
        model.visual_dna = dna.model_dump()

        self.db.add(model)
        self.db.commit()
        self.db.refresh(model)
        logger.info(f"Created project {project_id} - '{data.name}'")
        return self._to_response(model)

    def get_project(self, project_id: str) -> ProjectResponse:
        model = self.get_project_model(project_id)
        return self._to_response(model)

    def list_projects(self, limit: int = 50, offset: int = 0) -> List[ProjectResponse]:
        models = self.db.query(ProjectModel).order_by(ProjectModel.created_at.desc()).offset(offset).limit(limit).all()
        return [self._to_response(m) for m in models]

    def update_project(self, project_id: str, data: ProjectUpdate) -> ProjectResponse:
        model = self.get_project_model(project_id)

        if data.name is not None:
            model.name = data.name
        if data.status is not None:
            model.status = data.status.value
        if data.aspect_ratio is not None:
            model.aspect_ratio = data.aspect_ratio.value
        if data.resolution is not None:
            model.resolution = data.resolution.value
        if data.frame_rate is not None:
            model.frame_rate = data.frame_rate.value
        if data.brand_config is not None:
            model.brand_config = data.brand_config.model_dump()

        self.db.commit()
        self.db.refresh(model)
        logger.info(f"Updated project {project_id}")
        return self._to_response(model)

    def delete_project(self, project_id: str) -> bool:
        model = self.get_project_model(project_id)
        self.db.delete(model)
        self.db.commit()
        logger.info(f"Deleted project {project_id}")
        return True

    def save_production_plan(self, project_id: str, plan: ProductionPlanSchema) -> ProductionPlanSchema:
        model = self.get_project_model(project_id)
        model.production_plan = plan.model_dump(mode="json")
        model.status = "planning"
        self.db.commit()
        self.db.refresh(model)
        logger.info(f"Persisted production plan {plan.plan_id} for project {project_id}")
        return plan

    def get_production_plan(self, project_id: str) -> ProductionPlanSchema:
        model = self.get_project_model(project_id)
        raw_plan = model.production_plan
        if not raw_plan:
            raise NotFoundError(f"No production plan found for project '{project_id}'", resource="ProductionPlan")
        return ProductionPlanSchema(**raw_plan)
