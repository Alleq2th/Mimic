import json
from datetime import datetime
from typing import Optional, List, Dict, Any
from sqlalchemy import String, Integer, Text, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from ..base import Base, utc_now


class ProjectModel(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)
    
    production_mode: Mapped[str] = mapped_column(String(64), default="prompt_to_video", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    aspect_ratio: Mapped[str] = mapped_column(String(16), default="9:16", nullable=False)
    resolution: Mapped[str] = mapped_column(String(16), default="720p", nullable=False)
    frame_rate: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    
    # JSON-serialized fields for modular document flexibility
    _brand_config: Mapped[Optional[str]] = mapped_column("brand_config", Text, nullable=True)
    _visual_dna: Mapped[Optional[str]] = mapped_column("visual_dna", Text, nullable=True)
    _production_plan: Mapped[Optional[str]] = mapped_column("production_plan", Text, nullable=True)

    # Relationships
    jobs: Mapped[List["JobModel"]] = relationship("JobModel", back_populates="project", cascade="all, delete-orphan")

    @property
    def brand_config(self) -> Dict[str, Any]:
        if not self._brand_config:
            return {}
        try:
            return json.loads(self._brand_config)
        except Exception:
            return {}

    @brand_config.setter
    def brand_config(self, value: Any) -> None:
        self._brand_config = json.dumps(value) if value is not None else None

    @property
    def visual_dna(self) -> Dict[str, Any]:
        if not self._visual_dna:
            return {}
        try:
            return json.loads(self._visual_dna)
        except Exception:
            return {}

    @visual_dna.setter
    def visual_dna(self, value: Any) -> None:
        self._visual_dna = json.dumps(value, default=str) if value is not None else None

    @property
    def production_plan(self) -> Dict[str, Any]:
        if not self._production_plan:
            return {}
        try:
            return json.loads(self._production_plan)
        except Exception:
            return {}

    @production_plan.setter
    def production_plan(self, value: Any) -> None:
        self._production_plan = json.dumps(value) if value is not None else None
