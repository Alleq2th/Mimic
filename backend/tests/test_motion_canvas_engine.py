"""
Automated Test Suite for Mimic 2D Motion Graphics Engine (Task 04.1).
Tests Production Plan conversion, scene timing, animation instructions,
aspect ratios, framerates, MP4 generation, validation, and storage integration.
"""

import os
import json
import pytest
import subprocess
from backend.app.rendering import get_renderer
from backend.app.rendering.motion_canvas_adapter import MotionCanvasRendererAdapter
from backend.app.rendering.plan_adapter import (
    PlanToMotionInstructionAdapter,
    SUPPORTED_ASPECT_RATIOS,
    SUPPORTED_FPS
)
from backend.app.schemas.production_plan import (
    ProductionPlanSchema,
    ProjectSettingsSummary,
    CreativeDirectionSummary,
    ProductionScript,
    ScriptBeat,
    AudioInstructions,
    RenderingSettings
)
from backend.app.schemas.scene import (
    SceneSchema,
    SceneBackground,
    SceneLighting,
    SceneAnimation,
    SceneTransition,
    SceneObject
)
from backend.app.planning.planner import ProductionPlanner
from backend.app.core.errors import RenderingError
from backend.app.storage.local import LocalStorageAdapter


def create_sample_motion_plan(aspect_ratio="9:16", resolution="720p", fps=30) -> ProductionPlanSchema:
    """Creates a realistic multi-scene Production Plan."""
    return ProductionPlanSchema(
        plan_id="plan_test_motion_01",
        project_id="proj_test_01",
        project_settings=ProjectSettingsSummary(
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            fps=fps
        ),
        creative_direction=CreativeDirectionSummary(
            topic="Autonomous AI Agents",
            visual_style="cyber_minimal_motion"
        ),
        script=ProductionScript(
            title="Autonomous AI Agents",
            hook="Software is no longer just code.",
            beats=[
                ScriptBeat(beat_id="b1", title="Perception", narration="Agents perceive environment in realtime.", estimated_seconds=2.0),
                ScriptBeat(beat_id="b2", title="Decision Matrix", narration="Neural networks calculate optimal paths.", estimated_seconds=2.0),
                ScriptBeat(beat_id="b3", title="Execution", narration="Deterministic actions execute across systems.", estimated_seconds=2.0)
            ],
            cta="Deploy your first agent today.",
            full_narration="Software is no longer just code. Agents perceive environment in realtime. Neural networks calculate optimal paths. Deterministic actions execute across systems. Deploy your first agent today."
        ),
        storyboard=[
            SceneSchema(
                scene_id="sc_01",
                index=0,
                duration=2.0,
                badge="PERCEPTION",
                title="SENSING THE ENVIRONMENT",
                narration="Agents perceive environment in realtime.",
                keyphrase="Continuous Telemetry Stream",
                metaphor="radar",
                background=SceneBackground(color_hex="#080B10", gradient_to_hex="#0D1522", grid_overlay=True),
                lighting=SceneLighting(key_light="#38BDF8"),
                animation=SceneAnimation(entry_type="spring_in", duration=0.4),
                transitions=SceneTransition(transition_in="fade", transition_out="slide_left", duration=0.3)
            ),
            SceneSchema(
                scene_id="sc_02",
                index=1,
                duration=2.0,
                badge="REASONING",
                title="AUTONOMOUS DECISION MESH",
                narration="Neural networks calculate optimal paths.",
                keyphrase="Vectorized Policy Evaluation",
                metaphor="network",
                background=SceneBackground(color_hex="#070C14", gradient_to_hex="#0B1626", grid_overlay=True),
                lighting=SceneLighting(key_light="#FFB800"),
                animation=SceneAnimation(entry_type="char_reveal", duration=0.4),
                transitions=SceneTransition(transition_in="slide_left", transition_out="zoom", duration=0.3)
            ),
            SceneSchema(
                scene_id="sc_03",
                index=2,
                duration=2.0,
                badge="EXECUTION",
                title="SECURE ACTION PIPELINE",
                narration="Deterministic actions execute across systems.",
                keyphrase="Zero-Trust Cluster Provenance",
                metaphor="terminal",
                background=SceneBackground(color_hex="#080B10", gradient_to_hex="#0F1A2E", grid_overlay=True),
                lighting=SceneLighting(key_light="#10B981"),
                animation=SceneAnimation(entry_type="word_reveal", duration=0.4),
                transitions=SceneTransition(transition_in="zoom", transition_out="fade", duration=0.3)
            )
        ],
        rendering_settings=RenderingSettings(engine_type="motion_canvas", output_format="mp4")
    )


def test_renderer_registry_motion_canvas():
    renderer = get_renderer("motion_canvas")
    assert isinstance(renderer, MotionCanvasRendererAdapter)
    assert renderer.engine_name == "motion_canvas"
    assert renderer.is_available() is True


def test_production_plan_conversion():
    plan = create_sample_motion_plan()
    instructions, unsupported = PlanToMotionInstructionAdapter.convert(plan)

    assert instructions["plan_id"] == "plan_test_motion_01"
    assert instructions["width"] == 720
    assert instructions["height"] == 1280
    assert instructions["fps"] == 30
    assert len(instructions["scenes"]) == 3
    assert len(unsupported) == 0

    sc0 = instructions["scenes"][0]
    assert sc0["scene_id"] == "sc_01"
    assert sc0["duration"] == 2.0
    assert sc0["badge"] == "PERCEPTION"
    assert sc0["title"] == "SENSING THE ENVIRONMENT"
    assert sc0["metaphor"] == "radar"
    assert sc0["lighting"]["key_light"] == "#38BDF8"
    assert sc0["animation"]["entry_type"] == "spring_in"
    assert sc0["transitions"]["transition_in"] == "fade"


def test_aspect_ratio_and_resolution_support():
    # 9:16 portrait
    w_916_720, h_916_720 = PlanToMotionInstructionAdapter.resolve_dimensions("9:16", "720p")
    assert (w_916_720, h_916_720) == (720, 1280)

    w_916_1080, h_916_1080 = PlanToMotionInstructionAdapter.resolve_dimensions("9:16", "1080p")
    assert (w_916_1080, h_916_1080) == (1080, 1920)

    # 16:9 landscape
    w_169_720, h_169_720 = PlanToMotionInstructionAdapter.resolve_dimensions("16:9", "720p")
    assert (w_169_720, h_169_720) == (1280, 720)

    w_169_1080, h_169_1080 = PlanToMotionInstructionAdapter.resolve_dimensions("16:9", "1080p")
    assert (w_169_1080, h_169_1080) == (1920, 1080)


def test_framerate_resolution():
    assert PlanToMotionInstructionAdapter.resolve_fps(24) == 24
    assert PlanToMotionInstructionAdapter.resolve_fps(30) == 30
    # Unsupported defaults safely to 30
    assert PlanToMotionInstructionAdapter.resolve_fps(60) == 30
    assert PlanToMotionInstructionAdapter.resolve_fps(0) == 30


def test_unsupported_fields_reporting():
    plan = create_sample_motion_plan()
    # Introduce unsupported aspect ratio and unknown metaphor
    plan.project_settings.aspect_ratio = "4:3"
    plan.storyboard[0].metaphor = "quantum_flux_capacitor"

    instructions, unsupported = PlanToMotionInstructionAdapter.convert(plan)
    assert any("aspect_ratio '4:3' defaulted to 9:16" in u for u in unsupported)
    assert any("quantum_flux_capacitor" in u for u in unsupported)
    assert instructions["scenes"][0]["metaphor"] == "network"


def test_empty_storyboard_raises_error():
    plan = create_sample_motion_plan()
    plan.storyboard = []
    with pytest.raises(RenderingError) as exc_info:
        PlanToMotionInstructionAdapter.convert(plan)
    assert exc_info.value.error_code == "EMPTY_STORYBOARD"


@pytest.mark.anyio
async def test_mp4_generation_and_validation(tmp_path):
    renderer = MotionCanvasRendererAdapter()
    assert renderer.is_available()

    plan = create_sample_motion_plan()
    out_file = str(tmp_path / "test_motion_output.mp4")

    progress_events = []
    def on_progress(p: float, msg: str):
        progress_events.append((p, msg))

    rendered_path = await renderer.render_plan(plan, out_file, progress_callback=on_progress)

    assert os.path.exists(rendered_path)
    assert os.path.getsize(rendered_path) > 10000
    assert len(progress_events) > 0

    # Probe resulting MP4 container
    probe_cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "stream=width,height,codec_name,r_frame_rate",
        "-show_entries", "format=duration",
        "-of", "json",
        rendered_path
    ]
    res = subprocess.run(probe_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    probe_data = json.loads(res.stdout.decode())

    video_stream = probe_data["streams"][0]
    assert video_stream["codec_name"] == "h264"
    assert video_stream["width"] == 720
    assert video_stream["height"] == 1280
    assert video_stream["r_frame_rate"] == "30/1"

    duration = float(probe_data["format"]["duration"])
    # 3 scenes * 2.0s = 6.0s
    assert 5.8 <= duration <= 6.2


@pytest.mark.anyio
async def test_single_scene_rendering(tmp_path):
    renderer = MotionCanvasRendererAdapter()
    plan = create_sample_motion_plan()
    single_scene = plan.storyboard[0]
    out_file = str(tmp_path / "scene_01.mp4")

    rendered_path = await renderer.render_scene(single_scene, plan, out_file)
    assert os.path.exists(rendered_path)
    assert os.path.getsize(rendered_path) > 5000

    probe_cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "json",
        rendered_path
    ]
    res = subprocess.run(probe_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    probe_data = json.loads(res.stdout.decode())
    duration = float(probe_data["format"]["duration"])
    assert 1.8 <= duration <= 2.2


@pytest.mark.anyio
async def test_storage_integration(tmp_path):
    renderer = MotionCanvasRendererAdapter()
    plan = create_sample_motion_plan()
    out_file = str(tmp_path / "raw_render.mp4")
    rendered_path = await renderer.render_plan(plan, out_file)

    storage = LocalStorageAdapter(base_dir=str(tmp_path / "storage"))
    stored_ref = storage.save_video(job_id="job_storage_test", local_video_path=rendered_path)

    assert "videos/video_job_storage_test" in stored_ref
    assert os.path.exists(stored_ref)
    assert os.path.getsize(stored_ref) == os.path.getsize(rendered_path)
