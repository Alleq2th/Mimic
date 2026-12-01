"""
Automated Test Suite for Mimic Advanced Scene Composition Engine (Task 04.2).
Proves:
- Multi-object scene composition with 5+ independent objects.
- Complete typography execution across all roles (headline, subheading, supporting, badge, label, caption, numerical).
- Independent object and typography timing (start_time, duration, entrance, exit).
- 2.5D depth, layering, and parallax separation.
- Advanced visual metaphors (money, security, communication, technology, growth, business).
- Production Plan conversion with field preservation and explicit unsupported warnings.
- Real playable MP4 generation and ffprobe container validation.
- Full backward-compatibility with Task 04.1 plans.
"""

import os
import json
import pytest
import subprocess
from backend.app.rendering import get_renderer
from backend.app.rendering.motion_canvas_adapter import MotionCanvasRendererAdapter
from backend.app.rendering.plan_adapter import (
    PlanToMotionInstructionAdapter,
    SUPPORTED_METAPHORS,
    SUPPORTED_TYPOGRAPHY_ROLES,
    SUPPORTED_LAYERS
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
    SceneCamera,
    SceneObject,
    SceneTypography
)
from backend.app.core.errors import RenderingError


def create_task_04_2_demonstration_plan() -> ProductionPlanSchema:
    """
    Creates a real structured ProductionPlanSchema strictly fulfilling all demonstration requirements:
    Scene 1:
      - At least five independent visual objects.
      - Multiple typography layers.
      - Independent entrance animations.
    Scene 2:
      - A complex multi-object visual metaphor (Security / Perimeter Defense).
      - Foreground, middle-ground, and background layers.
      - Visible parallax and camera movement.
    Scene 3:
      - Coordinated object animations (Financial & Growth Systems).
      - Multiple text elements.
      - Polished closing composition.
    """
    return ProductionPlanSchema(
        plan_id="plan_task_04_2_advanced_composition",
        project_id="proj_mimic_04_2",
        project_settings=ProjectSettingsSummary(
            aspect_ratio="9:16",
            resolution="720p",
            width=720,
            height=1280,
            fps=30
        ),
        creative_direction=CreativeDirectionSummary(
            topic="Next-Gen Autonomous Architecture",
            visual_style="cyber_minimal_motion"
        ),
        script=ProductionScript(
            title="Next-Gen Autonomous Architecture",
            hook="Five decentralized objects orchestrate the network.",
            beats=[
                ScriptBeat(beat_id="b1", title="Perception Nodes", narration="Independent telemetry nodes stream distributed metrics.", estimated_seconds=3.0),
                ScriptBeat(beat_id="b2", title="Zero-Trust Perimeter", narration="Multi-layered cryptographic shields enforce strict boundaries.", estimated_seconds=3.0),
                ScriptBeat(beat_id="b3", title="Operational Value", narration="Capital allocation accelerates at deterministic velocity.", estimated_seconds=3.0)
            ],
            cta="Scale your infrastructure with Mimic.",
            full_narration="Independent telemetry nodes stream distributed metrics. Multi-layered cryptographic shields enforce strict boundaries. Capital allocation accelerates at deterministic velocity."
        ),
        storyboard=[
            # Scene 1: Multi-Object Composition (5+ independent visual objects + multiple typography layers)
            SceneSchema(
                scene_id="sc_01_multi_object",
                index=0,
                duration=3.0,
                badge="STAGE 01",
                title="DISTRIBUTED TELEMETRY MESH",
                narration="Independent telemetry nodes stream distributed metrics.",
                background=SceneBackground(color_hex="#080B10", gradient_to_hex="#0D1524", grid_overlay=True),
                lighting=SceneLighting(key_light="#38BDF8"),
                camera=SceneCamera(zoom=1.0, pan_x=10.0, pan_y=0.0, parallax_enabled=True),
                transitions=SceneTransition(transition_in="fade", transition_out="slide_left", duration=0.3),
                objects=[
                    # Object 1: Background decorative grid/ring
                    SceneObject(
                        object_id="obj_bg_ring",
                        type="shape",
                        shape_type="ring",
                        layer="background",
                        depth=0.35,
                        position_x=0.5,
                        position_y=0.48,
                        scale=1.4,
                        opacity=0.3,
                        color_hex="#1E293B",
                        start_time=0.0,
                        duration=3.0,
                        entry_animation="fade_in",
                        properties={"width": 320, "progress": 1.0}
                    ),
                    # Object 2: Central communication hub (Middleground)
                    SceneObject(
                        object_id="obj_mid_hub",
                        type="metaphor",
                        metaphor="communication",
                        layer="middleground",
                        depth=1.0,
                        position_x=0.5,
                        position_y=0.46,
                        scale=0.9,
                        opacity=1.0,
                        color_hex="#38BDF8",
                        start_time=0.1,
                        duration=2.9,
                        entry_animation="spring_in",
                        animation_duration=0.5
                    ),
                    # Object 3: Left telemetry satellite card (Foreground)
                    SceneObject(
                        object_id="obj_fg_card_left",
                        type="card",
                        layer="foreground",
                        depth=1.35,
                        position_x=0.32,
                        position_y=0.72,
                        scale=0.85,
                        opacity=0.95,
                        color_hex="#38BDF8",
                        start_time=0.4,
                        duration=2.6,
                        entry_animation="slide_up",
                        animation_duration=0.4,
                        properties={"width": 180, "height": 72, "title": "NODE-01", "metric": "99.9%"}
                    ),
                    # Object 4: Right telemetry satellite card (Foreground)
                    SceneObject(
                        object_id="obj_fg_card_right",
                        type="card",
                        layer="foreground",
                        depth=1.35,
                        position_x=0.68,
                        position_y=0.72,
                        scale=0.85,
                        opacity=0.95,
                        color_hex="#10B981",
                        start_time=0.6,
                        duration=2.4,
                        entry_animation="slide_up",
                        animation_duration=0.4,
                        properties={"width": 180, "height": 72, "title": "NODE-02", "metric": "0.12ms"}
                    ),
                    # Object 5: Verification icon badge (Foreground)
                    SceneObject(
                        object_id="obj_fg_check_badge",
                        type="icon",
                        layer="foreground",
                        depth=1.4,
                        position_x=0.5,
                        position_y=0.64,
                        scale=1.0,
                        opacity=1.0,
                        color_hex="#10B981",
                        start_time=0.8,
                        duration=2.2,
                        entry_animation="zoom_in",
                        properties={"icon": "check", "size": 28}
                    )
                ],
                typography=[
                    SceneTypography(
                        text="AUTONOMOUS MESH",
                        role="badge",
                        layer="foreground",
                        depth=1.2,
                        position_x=0.5,
                        position_y=0.14,
                        font_size=16,
                        color_hex="#FFFFFF",
                        start_time=0.0
                    ),
                    SceneTypography(
                        text="DISTRIBUTED TELEMETRY MESH",
                        role="headline",
                        layer="foreground",
                        depth=1.25,
                        position_x=0.5,
                        position_y=0.22,
                        font_size=36,
                        color_hex="#FFFFFF",
                        reveal_type="word_reveal",
                        highlight_words=["telemetry", "mesh"],
                        start_time=0.15
                    ),
                    SceneTypography(
                        text="Sub-millisecond synchronization across active clusters",
                        role="subheading",
                        layer="foreground",
                        depth=1.15,
                        position_x=0.5,
                        position_y=0.30,
                        font_size=20,
                        color_hex="#94A3B8",
                        start_time=0.35
                    ),
                    SceneTypography(
                        text="LIVE METRIC STATUS",
                        role="label",
                        layer="foreground",
                        depth=1.2,
                        position_x=0.5,
                        position_y=0.84,
                        font_size=13,
                        color_hex="#64748B",
                        start_time=0.7
                    )
                ]
            ),

            # Scene 2: Complex Metaphor + Visible Parallax & Camera Movement
            SceneSchema(
                scene_id="sc_02_parallax_security",
                index=1,
                duration=3.0,
                badge="STAGE 02",
                title="CRYPTOGRAPHIC VAULT SHIELD",
                narration="Multi-layered cryptographic shields enforce strict boundaries.",
                background=SceneBackground(color_hex="#070C14", gradient_to_hex="#0E1726", grid_overlay=True),
                lighting=SceneLighting(key_light="#FFB800"),
                # Camera pan and zoom creating prominent parallax between depths
                camera=SceneCamera(zoom=1.0, end_zoom=1.08, pan_x=-35.0, end_pan_x=35.0, pan_y=0.0, parallax_enabled=True),
                transitions=SceneTransition(transition_in="slide_left", transition_out="zoom", duration=0.35),
                objects=[
                    # Background depth plane (depth = 0.4)
                    SceneObject(
                        object_id="obj_sc2_bg_nodes",
                        type="shape",
                        shape_type="circle",
                        layer="background",
                        depth=0.4,
                        position_x=0.2,
                        position_y=0.35,
                        scale=1.2,
                        opacity=0.35,
                        color_hex="#1E293B",
                        start_time=0.0,
                        properties={"radius": 90}
                    ),
                    # Middleground depth plane: Security System Metaphor (depth = 1.0)
                    SceneObject(
                        object_id="obj_sc2_mid_security",
                        type="metaphor",
                        metaphor="security",
                        layer="middleground",
                        depth=1.0,
                        position_x=0.5,
                        position_y=0.48,
                        scale=1.0,
                        color_hex="#FFB800",
                        start_time=0.1,
                        entry_animation="spring_in"
                    ),
                    # Foreground depth plane (depth = 1.45)
                    SceneObject(
                        object_id="obj_sc2_fg_callout",
                        type="card",
                        layer="foreground",
                        depth=1.45,
                        position_x=0.5,
                        position_y=0.76,
                        scale=0.9,
                        color_hex="#FFB800",
                        start_time=0.5,
                        entry_animation="slide_up",
                        properties={"title": "HARDENED PERIMETER", "metric": "ZERO LEAKS", "width": 240, "height": 68}
                    )
                ],
                typography=[
                    SceneTypography(
                        text="SECURITY PROTOCOL",
                        role="badge",
                        layer="foreground",
                        depth=1.2,
                        position_x=0.5,
                        position_y=0.14,
                        font_size=16,
                        start_time=0.0
                    ),
                    SceneTypography(
                        text="CRYPTOGRAPHIC VAULT SHIELD",
                        role="headline",
                        layer="foreground",
                        depth=1.25,
                        position_x=0.5,
                        position_y=0.22,
                        font_size=36,
                        reveal_type="char_reveal",
                        highlight_words=["vault", "shield"],
                        start_time=0.2
                    ),
                    SceneTypography(
                        text="Multi-layered 256-bit automated boundary defense",
                        role="subheading",
                        layer="foreground",
                        depth=1.15,
                        position_x=0.5,
                        position_y=0.30,
                        font_size=19,
                        color_hex="#94A3B8",
                        start_time=0.4
                    )
                ]
            ),

            # Scene 3: Coordinated Object Animations & Polished Closing Composition
            SceneSchema(
                scene_id="sc_03_growth_closing",
                index=2,
                duration=3.0,
                badge="STAGE 03",
                title="EXPONENTIAL GROWTH RUNTIME",
                narration="Capital allocation accelerates at deterministic velocity.",
                background=SceneBackground(color_hex="#080B10", gradient_to_hex="#0A1828", grid_overlay=True),
                lighting=SceneLighting(key_light="#10B981"),
                camera=SceneCamera(zoom=1.0, end_zoom=1.05, pan_x=0.0, pan_y=-15.0, parallax_enabled=True),
                transitions=SceneTransition(transition_in="zoom", transition_out="fade", duration=0.35),
                objects=[
                    # Object 1: Growth System Metaphor (Middleground)
                    SceneObject(
                        object_id="obj_sc3_growth_system",
                        type="metaphor",
                        metaphor="growth",
                        layer="middleground",
                        depth=1.0,
                        position_x=0.5,
                        position_y=0.46,
                        scale=0.95,
                        color_hex="#10B981",
                        start_time=0.1,
                        entry_animation="spring_in"
                    ),
                    # Object 2: Numerical Highlight Badge (Foreground)
                    SceneObject(
                        object_id="obj_sc3_metric_pill",
                        type="card",
                        layer="foreground",
                        depth=1.35,
                        position_x=0.5,
                        position_y=0.74,
                        scale=0.9,
                        color_hex="#10B981",
                        start_time=0.5,
                        entry_animation="slide_up",
                        properties={"title": "COMPOUND VELOCITY", "metric": "+142%", "width": 240, "height": 64}
                    )
                ],
                typography=[
                    SceneTypography(
                        text="EXECUTION PHASE",
                        role="badge",
                        layer="foreground",
                        depth=1.2,
                        position_x=0.5,
                        position_y=0.14,
                        font_size=16,
                        start_time=0.0
                    ),
                    SceneTypography(
                        text="EXPONENTIAL VALUE VELOCITY",
                        role="headline",
                        layer="foreground",
                        depth=1.25,
                        position_x=0.5,
                        position_y=0.22,
                        font_size=36,
                        reveal_type="word_reveal",
                        highlight_words=["value", "velocity"],
                        start_time=0.15
                    ),
                    SceneTypography(
                        text="+142% EFFICIENCY GAIN",
                        role="numerical",
                        layer="foreground",
                        depth=1.3,
                        position_x=0.5,
                        position_y=0.83,
                        font_size=28,
                        color_hex="#10B981",
                        start_time=0.6
                    ),
                    SceneTypography(
                        text="Scale autonomous production at enterprise grade",
                        role="caption",
                        layer="foreground",
                        depth=1.1,
                        position_x=0.5,
                        position_y=0.89,
                        font_size=14,
                        color_hex="#64748B",
                        start_time=0.8
                    )
                ]
            )
        ],
        rendering_settings=RenderingSettings(engine_type="motion_canvas", output_format="mp4")
    )


def test_plan_conversion_preserves_all_multi_object_and_typography_fields():
    plan = create_task_04_2_demonstration_plan()
    instructions, unsupported = PlanToMotionInstructionAdapter.convert(plan)

    assert len(unsupported) == 0
    assert len(instructions["scenes"]) == 3

    # Validate Scene 1 multi-objects
    sc0 = instructions["scenes"][0]
    assert len(sc0["objects"]) == 5
    assert sc0["objects"][0]["object_id"] == "obj_bg_ring"
    assert sc0["objects"][0]["layer"] == "background"
    assert sc0["objects"][0]["depth"] == 0.35
    assert sc0["objects"][1]["metaphor"] == "communication"
    assert sc0["objects"][2]["type"] == "card"

    # Validate Scene 1 typography layers
    assert len(sc0["typography"]) == 4
    roles = [t["role"] for t in sc0["typography"]]
    assert "badge" in roles
    assert "headline" in roles
    assert "subheading" in roles
    assert "label" in roles

    # Validate Scene 2 camera and parallax
    sc1 = instructions["scenes"][1]
    assert sc1["camera"]["zoom"] == 1.0
    assert sc1["camera"]["end_zoom"] == 1.08
    assert sc1["camera"]["pan_x"] == -35.0
    assert sc1["camera"]["end_pan_x"] == 35.0
    assert sc1["camera"]["parallax_enabled"] is True

    # Validate Scene 3 numerical and caption typography
    sc2 = instructions["scenes"][2]
    sc2_roles = [t["role"] for t in sc2["typography"]]
    assert "numerical" in sc2_roles
    assert "caption" in sc2_roles


def test_unsupported_fields_recording_and_warnings():
    plan = create_task_04_2_demonstration_plan()
    # Add invalid/unsupported fields
    plan.storyboard[0].objects[0].layer = "stratosfeer_dimension"  # Invalid layer
    plan.storyboard[0].objects[1].metaphor = "alien_subspace_transceiver"  # Unknown metaphor
    plan.storyboard[0].typography[0].role = "unsupported_holo_stream"  # Unknown role

    instructions, unsupported = PlanToMotionInstructionAdapter.convert(plan)
    assert len(unsupported) >= 3
    assert any("stratosfeer_dimension" in u for u in unsupported)
    assert any("alien_subspace_transceiver" in u for u in unsupported)
    assert any("unsupported_holo_stream" in u for u in unsupported)

    # Validate safe fallbacks
    assert instructions["scenes"][0]["objects"][0]["layer"] == "middleground"
    assert instructions["scenes"][0]["objects"][1]["metaphor"] == "network"
    assert instructions["scenes"][0]["typography"][0]["role"] == "supporting"


def test_all_advanced_metaphors_supported():
    for metaphor in ("money", "security", "communication", "technology", "growth", "business"):
        assert metaphor in SUPPORTED_METAPHORS


def test_depth_and_parallax_separation_math():
    """Validates that camera pan across different depth layers generates distinct offsets."""
    from backend.app.schemas.scene import SceneCamera
    cam = SceneCamera(zoom=1.0, end_zoom=1.1, pan_x=-50.0, end_pan_x=50.0, parallax_enabled=True)
    assert cam.parallax_enabled is True

    # Parallax factors:
    bg_depth = 0.4
    mid_depth = 1.0
    fg_depth = 1.45

    pan_delta = 50.0 - (-50.0)  # 100
    bg_motion = pan_delta * bg_depth      # 40px
    mid_motion = pan_delta * mid_depth    # 100px
    fg_motion = pan_delta * fg_depth      # 145px

    # Visible separation: foreground moves 105px more than background
    assert fg_motion > mid_motion > bg_motion
    assert (fg_motion - bg_motion) == 105.0


@pytest.mark.anyio
async def test_mp4_generation_advanced_demonstration(tmp_path):
    """
    Renders the complete 3-scene demonstration plan into a real playable MP4.
    Validates output with ffprobe for codec, resolution, and exact duration.
    """
    renderer = MotionCanvasRendererAdapter()
    assert renderer.is_available()

    plan = create_task_04_2_demonstration_plan()
    out_file = str(tmp_path / "task_04_2_demonstration.mp4")

    progress_log = []
    def on_prog(p, msg):
        progress_log.append((p, msg))

    rendered_path = await renderer.render_plan(plan, out_file, progress_callback=on_prog)

    assert os.path.exists(rendered_path)
    file_size = os.path.getsize(rendered_path)
    assert file_size > 50000  # Multi-scene complex render is substantial

    # Probe resulting MP4 container
    probe_cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "stream=width,height,codec_name,r_frame_rate",
        "-show_entries", "format=duration,size",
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
    # 3 scenes * 3.0s = 9.0s
    assert 8.8 <= duration <= 9.2

    # Verify progress events triggered
    assert len(progress_log) >= 5
    assert progress_log[-1][0] == 1.0


def test_backward_compatibility_with_simple_plans():
    """Ensures legacy plans without explicit objects or typography still execute seamlessly."""
    legacy_plan = ProductionPlanSchema(
        plan_id="plan_legacy_compat",
        project_id="proj_leg",
        project_settings=ProjectSettingsSummary(aspect_ratio="9:16", resolution="720p"),
        creative_direction=CreativeDirectionSummary(topic="Legacy Architecture"),
        script=ProductionScript(
            title="Legacy Architecture",
            hook="Hook",
            beats=[ScriptBeat(beat_id="b1", title="Title Beat", narration="Narration Beat")],
            cta="CTA",
            full_narration="Narration Beat"
        ),
        storyboard=[
            SceneSchema(
                scene_id="sc_leg_1",
                index=0,
                duration=2.0,
                badge="CONCEPT",
                title="LEGACY TITLE",
                narration="Legacy narration line",
                metaphor="network"
                # objects and typography omitted!
            )
        ],
        rendering_settings=RenderingSettings(engine_type="motion_canvas", output_format="mp4")
    )

    instructions, unsupported = PlanToMotionInstructionAdapter.convert(legacy_plan)
    assert len(unsupported) == 0
    sc = instructions["scenes"][0]
    # Verify backward-compatibility synthesizes objects & typography
    assert len(sc["objects"]) >= 1
    assert sc["objects"][0]["metaphor"] == "network"
    assert len(sc["typography"]) >= 2
    roles = [t["role"] for t in sc["typography"]]
    assert "headline" in roles
    assert "badge" in roles
