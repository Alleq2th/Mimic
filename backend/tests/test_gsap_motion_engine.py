"""Task 05.2 integration coverage for the deterministic Node/Canvas GSAP engine."""

import subprocess
from pathlib import Path

from backend.app.rendering.plan_adapter import PlanToMotionInstructionAdapter
from backend.app.schemas.production_plan import (
    CreativeDirectionSummary,
    ProductionPlanSchema,
    ProductionScript,
    ProjectSettingsSummary,
    RenderingSettings,
    ScriptBeat,
)
from backend.app.schemas.scene import SceneCamera, SceneObject, SceneSchema, SceneTypography


ROOT = Path(__file__).resolve().parents[1]
MOTION_ENGINE = ROOT / "motion_engine"


def test_node_gsap_motion_suite():
    result = subprocess.run(
        ["npm", "test"], cwd=MOTION_ENGINE, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False
    )
    assert result.returncode == 0, f"Node GSAP tests failed:\n{result.stdout}\n{result.stderr}"
    assert "# pass 8" in result.stdout
    assert "# fail 0" in result.stdout


def test_production_plan_adapter_preserves_gsap_scene_camera_and_stagger_fields():
    scene = SceneSchema(
        scene_id="gsap-adapter-scene", duration=3.0, title="Adapter", narration="Adapter test",
        animation={"stagger": 0.18},
        camera=SceneCamera(
            zoom=1, end_zoom=1.2, easing="power3.inOut",
            animations={"zoom": {"from": 1, "to": 1.2, "duration": 2, "ease": "power3.inOut"}}
        ),
        objects=[SceneObject(
            object_id="gsap-card", type="shape", shape_type="rect", order=1, end_scale=1.4,
            animations={"position": {"from": [0.1, 0.5], "to": [0.9, 0.5], "duration": 2, "ease": "expo.out"},
                        "timeline": [{"at": 0.4, "duration": 0.5, "to": {"rotation": 12}}]}
        )],
        typography=[SceneTypography(
            text="MOTION", order=1,
            animations={"opacity": {"from": 0, "to": 1, "duration": 0.5}}
        )]
    )
    plan = ProductionPlanSchema(
        plan_id="gsap-adapter-plan", project_id="gsap-adapter-project",
        project_settings=ProjectSettingsSummary(aspect_ratio="9:16", resolution="720p"),
        creative_direction=CreativeDirectionSummary(topic="GSAP adapter"),
        script=ProductionScript(
            title="Adapter", hook="Hook", beats=[ScriptBeat(beat_id="beat-1", title="Beat", narration="Test")],
            cta="Done", full_narration="Test"
        ),
        storyboard=[scene], rendering_settings=RenderingSettings(engine_type="motion_canvas", output_format="mp4")
    )
    instructions, _ = PlanToMotionInstructionAdapter.convert(plan)
    converted = instructions["scenes"][0]
    assert converted["animation"]["stagger"] == 0.18
    assert converted["camera"]["easing"] == "power3.inOut"
    assert converted["camera"]["animations"]["zoom"]["to"] == 1.2
    assert converted["objects"][0]["animations"]["timeline"][0]["to"]["rotation"] == 12
    assert converted["objects"][0]["end_scale"] == 1.4
    assert converted["typography"][0]["animations"]["opacity"]["from"] == 0
