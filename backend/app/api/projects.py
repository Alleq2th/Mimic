from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from ..db.session import get_db
from ..services.project_service import ProjectService
from ..schemas.project import ProjectCreate, ProjectUpdate, ProjectResponse

router = APIRouter(prefix="/api/projects", tags=["Projects"])


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(data: ProjectCreate, db: Session = Depends(get_db)):
    service = ProjectService(db)
    return service.create_project(data)


@router.get("", response_model=List[ProjectResponse])
def list_projects(limit: int = 50, offset: int = 0, db: Session = Depends(get_db)):
    service = ProjectService(db)
    return service.list_projects(limit=limit, offset=offset)


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(project_id: str, db: Session = Depends(get_db)):
    service = ProjectService(db)
    return service.get_project(project_id)


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(project_id: str, data: ProjectUpdate, db: Session = Depends(get_db)):
    service = ProjectService(db)
    return service.update_project(project_id, data)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: str, db: Session = Depends(get_db)):
    service = ProjectService(db)
    service.delete_project(project_id)
    return None
