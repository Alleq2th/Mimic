from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field
from .version import CURRENT_SCHEMA_VERSION
from .common import ProductionMode, ProjectStatus, AspectRatio, Resolution, FrameRate


class BrandConfig(BaseModel):
    primary_color: str = Field(default="#FFB800", description="Primary brand accent color hex")
    accent_color: str = Field(default="#00F0FF", description="Secondary tech accent color hex")
    background_color: str = Field(default="#080B10", description="Background canvas color hex")
    logo_url: Optional[str] = Field(default=None, description="URL or asset path for brand logo")
    font_family: str = Field(default="DejaVuSans, sans-serif", description="Font family name")
    typography_preset: str = Field(default="bold_editorial", description="Editorial style preset")


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    production_mode: ProductionMode = ProductionMode.prompt_to_video
    aspect_ratio: AspectRatio = AspectRatio.ratio_9_16
    resolution: Resolution = Resolution.res_720p
    frame_rate: FrameRate = FrameRate.fps_30
    brand_config: Optional[BrandConfig] = None
    topic: Optional[str] = Field(default=None, max_length=500)


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    status: Optional[ProjectStatus] = None
    aspect_ratio: Optional[AspectRatio] = None
    resolution: Optional[Resolution] = None
    frame_rate: Optional[FrameRate] = None
    brand_config: Optional[BrandConfig] = None


class ProjectResponse(BaseModel):
    project_id: str
    name: str
    creation_date: datetime
    updated_at: datetime
    production_mode: ProductionMode
    status: ProjectStatus
    aspect_ratio: AspectRatio
    resolution: Resolution
    frame_rate: FrameRate
    brand_config: BrandConfig
    schema_version: str = CURRENT_SCHEMA_VERSION
