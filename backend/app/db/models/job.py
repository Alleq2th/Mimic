import json
from datetime import datetime
from typing import Optional, Dict, Any
from sqlalchemy import String, Float, Integer, Text, DateTime, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from ..base import Base, utc_now


class JobModel(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[Optional[str]] = mapped_column(String(64), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    
    job_type: Mapped[str] = mapped_column(String(64), default="video_render", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False, index=True)
    stage: Mapped[str] = mapped_column(String(64), default="queued", nullable=False)
    progress: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)
    
    output_ref: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    file_size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    
    _metadata: Mapped[Optional[str]] = mapped_column("metadata_json", Text, nullable=True)

    # Relationships
    project: Mapped[Optional["ProjectModel"]] = relationship("ProjectModel", back_populates="jobs")

    @property
    def metadata_dict(self) -> Dict[str, Any]:
        if not self._metadata:
            return {}
        try:
            return json.loads(self._metadata)
        except Exception:
            return {}

    @metadata_dict.setter
    def metadata_dict(self, val: Any) -> None:
        self._metadata = json.dumps(val) if val is not None else None


Index("ix_jobs_status_created_at", JobModel.status, JobModel.created_at)
