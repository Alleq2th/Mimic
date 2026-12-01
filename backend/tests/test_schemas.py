import pytest
from pydantic import ValidationError
from backend.app.schemas.project import ProjectCreate, BrandConfig
from backend.app.schemas.visual_dna import VisualDNAProfile
from backend.app.schemas.scene import SceneSchema
from backend.app.schemas.production_plan import ProductionPlanSchema
from backend.app.intelligence.visual_dna import VisualDNAService
from backend.app.planning.planner import ProductionPlanner


def test_project_schema_validation():
    # Valid
    p = ProjectCreate(name="Valid Project", brand_config=BrandConfig(primary_color="#10B981"))
    assert p.name == "Valid Project"
    assert p.aspect_ratio.value == "9:16"

    # Invalid empty name
    with pytest.raises(ValidationError):
        ProjectCreate(name="")


def test_visual_dna_and_production_plan_schemas():
    dna = VisualDNAService.create_default_profile(name="Test DNA")
    assert dna.schema_version == "2.0.0"
    assert dna.color_palette.primary == "#FFB800"

    plan = ProductionPlanner.compile_plan(
        project_id="proj-abc",
        topic="Modern Web Architecture",
        dna_profile=dna
    )
    assert plan.schema_version == "1.0.0"
    assert len(plan.storyboard) == 5
    assert plan.project_settings.width == 720
    assert plan.project_settings.height == 1280
    assert plan.rendering_settings.engine_type in ("motion_canvas", "legacy_pillow_ffmpeg")

from backend.app.schemas.job import JobCreate, JobResponse, LegacyGenerateRequest, LegacyPreviewVoiceRequest


def test_api_schemas_reject_provider_credentials():
    """Proves that schemas reject any attempt to pass credentials in request bodies."""
    with pytest.raises(ValidationError):
        JobCreate(topic="Test", elevenlabs_key="insecure-key-in-body")  # type: ignore

    with pytest.raises(ValidationError):
        LegacyGenerateRequest(topic="Test", elevenlabs_key="insecure-key-in-body")  # type: ignore

    with pytest.raises(ValidationError):
        LegacyPreviewVoiceRequest(text="Hello", elevenlabs_key="insecure-key-in-body")  # type: ignore


def test_job_response_never_exposes_credentials():
    """Proves response models do not define or expose API keys or secrets."""
    field_names = set(JobResponse.model_fields.keys())
    assert "elevenlabs_key" not in field_names
    assert "api_key" not in field_names
    assert "secret_key" not in field_names
