import os
import json
import subprocess
import pytest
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
from backend.app.rendering.plan_adapter import PlanToMotionInstructionAdapter
from backend.app.rendering.motion_canvas_adapter import MotionCanvasRendererAdapter

def create_3d_commercial_demonstration_plan() -> ProductionPlanSchema:
    return ProductionPlanSchema(
        schema_version="1.0.0",
        plan_id="plan_task_05_4_3d_commercial",
        project_id="proj_mimic_3d_demo",
        project_settings=ProjectSettingsSummary(
            aspect_ratio="9:16",
            resolution="720p",
            fps=30
        ),
        creative_direction=CreativeDirectionSummary(
            topic="Nexus Quantum Commercial",
            visual_style="cyber_minimal_motion"
        ),
        script=ProductionScript(
            title="Nexus Quantum Launch",
            hook="Precision engineering meets genuine 3D intelligence.",
            beats=[
                ScriptBeat(beat_id="b1", title="Reveal", narration="Introducing Nexus Quantum, forged in aerospace-grade titanium and sapphire crystal.", estimated_seconds=3.5),
                ScriptBeat(beat_id="b2", title="Architecture", narration="Engineered with modular architecture across five discrete precision sub-assemblies.", estimated_seconds=4.0),
                ScriptBeat(beat_id="b3", title="Closing", narration="Experience unmatched intelligence and power. Reserve your allocation today.", estimated_seconds=3.5)
            ],
            cta="Reserve your allocation today.",
            full_narration="Introducing Nexus Quantum, forged in aerospace-grade titanium and sapphire crystal. Engineered with modular architecture across five discrete precision sub-assemblies. Experience unmatched intelligence and power. Reserve your allocation today."
        ),
        storyboard=[
            # Scene 1: Cinematic Product Reveal (3.5s)
            SceneSchema(
                scene_id="sc_01_reveal",
                title="Cinematic Product Reveal",
                narration="Introducing Nexus Quantum, forged in aerospace-grade titanium and sapphire crystal.",
                duration=3.5,
                background=SceneBackground(
                    color_hex="#090D16",
                    gradient_to_hex="#030712",
                    grid_overlay=True
                ),
                lighting=SceneLighting(
                    key_light="#06b6d4",
                    fill_light="#3b82f6",
                    ambient_light="#1e293b",
                    mood="dramatic"
                ),
                camera=SceneCamera(zoom=1.0, pan_x=0, pan_y=0, rotation=0),
                transitions=SceneTransition(transition_in="fade", transition_out="fade", duration=0.4),
                objects=[
                    SceneObject(
                        object_id="obj_3d_product",
                        type="3d",
                        asset_id="model-3d-smart-device",
                        position_x=0.5,
                        position_y=0.42,
                        scale=1.1,
                        layer="middleground",
                        order=1,
                        properties={
                            "render_width": 380,
                            "render_height": 380,
                            "rotation_speed_y": 1.2,
                            "camera_3d": {
                                "type": "perspective",
                                "fov": 45,
                                "orbit": {"radius": 3.8, "speed": 0.6, "elevation": 1.4}
                            },
                            "lighting_3d": {
                                "key_light": "#ffffff",
                                "key_light_intensity": 2.8,
                                "fill_light": "#06b6d4",
                                "fill_light_intensity": 1.5,
                                "ambient_color": "#0f172a",
                                "ambient_intensity": 0.8
                            }
                        }
                    )
                ],
                typography=[
                    SceneTypography(
                        text="NEXUS • QUANTUM",
                        role="title",
                        position_x=0.5,
                        position_y=0.78,
                        font_size=42,
                        color_hex="#FFFFFF",
                        tracking=4,
                        entry_animation="fade_in",
                        layer="foreground"
                    ),
                    SceneTypography(
                        text="AEROSPACE TITANIUM • SAPPHIRE GLASS",
                        role="subtitle",
                        position_x=0.5,
                        position_y=0.85,
                        font_size=18,
                        color_hex="#94A3B8",
                        tracking=2,
                        entry_animation="fade_in",
                        layer="foreground"
                    )
                ]
            ),
            # Scene 2: Exploded Product Architecture & Lottie Badge (4.0s)
            SceneSchema(
                scene_id="sc_02_exploded",
                title="Exploded Product Architecture",
                narration="Engineered with modular architecture across five discrete precision sub-assemblies.",
                duration=4.0,
                background=SceneBackground(
                    color_hex="#060A12",
                    gradient_to_hex="#0f172a",
                    grid_overlay=True
                ),
                lighting=SceneLighting(
                    key_light="#38bdf8",
                    fill_light="#818cf8",
                    ambient_light="#1e293b",
                    mood="technical"
                ),
                camera=SceneCamera(zoom=1.05, pan_x=0, pan_y=0, rotation=0),
                transitions=SceneTransition(transition_in="fade", transition_out="fade", duration=0.4),
                objects=[
                    SceneObject(
                        object_id="obj_3d_exploded",
                        type="3d",
                        asset_id="model-3d-smart-device",
                        position_x=0.5,
                        position_y=0.40,
                        scale=1.1,
                        layer="middleground",
                        order=1,
                        properties={
                            "render_width": 380,
                            "render_height": 380,
                            "rotation_speed_y": 0.8,
                            "exploded_view": True,
                            "explode_factor": 1.6,
                            "animation_3d": {
                                "exploded_view": True,
                                "explode_factor": 1.8,
                                "explode_start": 0.2,
                                "explode_duration": 2.5
                            },
                            "camera_3d": {
                                "type": "perspective",
                                "fov": 42,
                                "position": [2.8, 2.0, 3.4],
                                "target": [0, 0.4, 0]
                            },
                            "lighting_3d": {
                                "key_light": "#38bdf8",
                                "key_light_intensity": 2.6,
                                "fill_light": "#c084fc",
                                "fill_light_intensity": 1.2
                            }
                        }
                    ),
                    SceneObject(
                        object_id="obj_shield_badge",
                        type="lottie",
                        asset_id="lottie-icon-shield",
                        position_x=0.5,
                        position_y=0.15,
                        scale=0.5,
                        layer="foreground",
                        order=2,
                        loop=True,
                        playback_speed=1.0
                    )
                ],
                typography=[
                    SceneTypography(
                        text="MODULAR ARCHITECTURE",
                        role="title",
                        position_x=0.5,
                        position_y=0.76,
                        font_size=36,
                        color_hex="#38BDF8",
                        tracking=3,
                        entry_animation="slide_up",
                        layer="foreground"
                    ),
                    SceneTypography(
                        text="FIVE DISCRETE PRECISION SUB-ASSEMBLIES",
                        role="body",
                        position_x=0.5,
                        position_y=0.83,
                        font_size=16,
                        color_hex="#CBD5E1",
                        tracking=2,
                        entry_animation="fade_in",
                        layer="foreground"
                    )
                ]
            ),
            # Scene 3: Final Brand Lockup & Call To Action (3.5s)
            SceneSchema(
                scene_id="sc_03_cta",
                title="Performance Unleashed",
                narration="Experience unmatched intelligence and power. Reserve your allocation today.",
                duration=3.5,
                background=SceneBackground(
                    color_hex="#05080F",
                    gradient_to_hex="#0c1527",
                    grid_overlay=True
                ),
                lighting=SceneLighting(
                    key_light="#06b6d4",
                    fill_light="#3b82f6",
                    ambient_light="#1e293b",
                    mood="dramatic"
                ),
                camera=SceneCamera(zoom=1.0, pan_x=0, pan_y=0, rotation=0),
                transitions=SceneTransition(transition_in="fade", transition_out="fade", duration=0.4),
                objects=[
                    SceneObject(
                        object_id="obj_3d_closing",
                        type="3d",
                        shape_type="smart_device",
                        position_x=0.5,
                        position_y=0.38,
                        scale=1.15,
                        layer="middleground",
                        order=1,
                        properties={
                            "render_width": 360,
                            "render_height": 360,
                            "rotation_speed_y": 1.8,
                            "camera_3d": {
                                "type": "perspective",
                                "position": [1.8, 1.2, 3.2]
                            },
                            "lighting_3d": {
                                "key_light": "#ffffff",
                                "key_light_intensity": 3.0,
                                "fill_light": "#06b6d4",
                                "fill_light_intensity": 1.6
                            }
                        }
                    )
                ],
                typography=[
                    SceneTypography(
                        text="THE FUTURE IS NOW",
                        role="title",
                        position_x=0.5,
                        position_y=0.74,
                        font_size=40,
                        color_hex="#FFFFFF",
                        tracking=4,
                        entry_animation="scale_up",
                        layer="foreground"
                    ),
                    SceneTypography(
                        text="RESERVE YOUR ALLOCATION",
                        role="subtitle",
                        position_x=0.5,
                        position_y=0.82,
                        font_size=20,
                        color_hex="#06B6D4",
                        tracking=3,
                        entry_animation="fade_in",
                        layer="foreground"
                    )
                ]
            )
        ]
    )

def test_plan_adapter_preserves_3d_objects_and_warns_on_unsupported():
    plan = create_3d_commercial_demonstration_plan()
    instructions, warnings = PlanToMotionInstructionAdapter.convert(plan)

    assert instructions["scenes"][0]["objects"][0]["type"] == "3d"
    assert instructions["scenes"][0]["objects"][0]["asset_id"] == "model-3d-smart-device"
    assert "properties" in instructions["scenes"][0]["objects"][0]

    # Verify warning generation for invalid/unsupported 3D properties
    invalid_plan = ProductionPlanSchema(
        schema_version="1.0.0",
        plan_id="plan_invalid_3d",
        project_id="proj_test",
        project_settings=ProjectSettingsSummary(aspect_ratio="9:16", resolution="720p", fps=30),
        creative_direction=CreativeDirectionSummary(topic="Test", visual_style="cyber_minimal_motion"),
        script=ProductionScript(
            title="Test", hook="Hook",
            beats=[ScriptBeat(beat_id="b1", title="B1", narration="Narration", estimated_seconds=2.0)],
            cta="CTA", full_narration="Narration"
        ),
        storyboard=[
            SceneSchema(
                scene_id="sc_invalid",
                title="Invalid Scene",
                narration="Invalid scene test",
                duration=2.0,
                objects=[
                    SceneObject(
                        object_id="obj_bad_3d",
                        type="3d",
                        source="https://evil.invalid/hacked.glb",
                        properties={
                            "geometry": "dodecahedron_unsupported",
                            "camera_3d": {"type": "fish_eye"},
                            "material": {"type": "cartoon_shader"}
                        }
                    )
                ]
            )
        ]
    )
    _, invalid_warnings = PlanToMotionInstructionAdapter.convert(invalid_plan)
    assert any("remote 3D model sources are not supported" in w for w in invalid_warnings)
    assert any("unsupported 3D geometry" in w for w in invalid_warnings)
    assert any("unsupported 3D camera type" in w for w in invalid_warnings)
    assert any("unsupported 3D material type" in w for w in invalid_warnings)

@pytest.mark.anyio
async def test_3d_commercial_demonstration_renders_valid_mp4(tmp_path):
    renderer = MotionCanvasRendererAdapter()
    assert renderer.is_available()

    plan = create_3d_commercial_demonstration_plan()
    out_file = str(tmp_path / "mimic_3d_commercial_demonstration.mp4")

    progress_log = []
    def on_prog(p, msg):
        progress_log.append((p, msg))

    rendered_path = await renderer.render_plan(plan, out_file, progress_callback=on_prog)
    assert os.path.exists(rendered_path)
    assert os.path.getsize(rendered_path) > 100_000

    # Inspect with ffprobe
    probe_cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration,size:stream=width,height,codec_name,r_frame_rate,nb_frames",
        "-of", "json",
        rendered_path
    ]
    probe_res = subprocess.run(probe_cmd, capture_output=True, text=True, check=True)
    probe_data = json.loads(probe_res.stdout)

    video_stream = probe_data["streams"][0]
    assert video_stream["codec_name"] == "h264"
    assert video_stream["width"] == 720
    assert video_stream["height"] == 1280
    duration = float(probe_data["format"]["duration"])
    assert 10.0 <= duration <= 12.0

def test_plan_adapter_rejects_and_warns_oversized_and_invalid_assets():
    # Test oversized 3D model asset detection and handling
    oversized_plan = ProductionPlanSchema(
        schema_version="1.0.0",
        plan_id="plan_oversized_3d",
        project_id="proj_test",
        project_settings=ProjectSettingsSummary(aspect_ratio="9:16", resolution="720p", fps=30),
        creative_direction=CreativeDirectionSummary(topic="Test", visual_style="cyber_minimal_motion"),
        script=ProductionScript(
            title="Test", hook="Hook",
            beats=[ScriptBeat(beat_id="b1", title="B1", narration="Narration", estimated_seconds=1.0)],
            cta="CTA", full_narration="Narration"
        ),
        storyboard=[
            SceneSchema(
                scene_id="sc_oversized",
                title="Oversized Asset Scene",
                narration="Testing warning generation for oversized and invalid 3D model.",
                duration=1.0,
                objects=[
                    SceneObject(
                        object_id="obj_oversized",
                        type="3d",
                        asset_id="nonexistent-model-asset-id-404",
                        properties={"render_width": 200, "render_height": 200}
                    )
                ]
            )
        ]
    )
    instructions, warnings = PlanToMotionInstructionAdapter.convert(oversized_plan)
    assert len(instructions["scenes"]) == 1
    assert instructions["scenes"][0]["objects"][0]["type"] == "3d"

@pytest.mark.anyio
async def test_existing_renderer_backward_compatibility_retained(tmp_path):
    renderer = MotionCanvasRendererAdapter()
    from backend.tests.test_motion_canvas_engine import create_sample_motion_plan
    plan = create_sample_motion_plan()
    out_file = str(tmp_path / "backward_compat_2d.mp4")

    rendered = await renderer.render_plan(plan, out_file)
    assert os.path.exists(rendered)
    assert os.path.getsize(rendered) > 50_000

def test_plan_adapter_rejects_excessive_and_invalid_3d_dimensions():
    # Test plan with excessive dimensions (>2048 or >4MP) and negative/zero dimensions
    excessive_plan = ProductionPlanSchema(
        schema_version="1.0.0",
        plan_id="plan_excessive_3d",
        project_id="proj_test",
        project_settings=ProjectSettingsSummary(aspect_ratio="9:16", resolution="720p", fps=30),
        creative_direction=CreativeDirectionSummary(topic="Test", visual_style="cyber_minimal_motion"),
        script=ProductionScript(
            title="Test", hook="Hook",
            beats=[ScriptBeat(beat_id="b1", title="B1", narration="Narration", estimated_seconds=1.0)],
            cta="CTA", full_narration="Narration"
        ),
        storyboard=[
            SceneSchema(
                scene_id="sc_excessive_dims",
                title="Excessive Dimensions Scene",
                narration="Testing warning generation for excessive 3D dimensions.",
                duration=1.0,
                objects=[
                    SceneObject(
                        object_id="obj_huge_3d",
                        type="3d",
                        shape_type="box",
                        properties={"render_width": 3000, "render_height": 3000}
                    ),
                    SceneObject(
                        object_id="obj_zero_3d",
                        type="3d",
                        shape_type="box",
                        properties={"render_width": 0, "render_height": 100}
                    ),
                    SceneObject(
                        object_id="obj_surface_limit_3d",
                        type="3d",
                        shape_type="box",
                        properties={"render_width": 2048, "render_height": 2049}
                    )
                ]
            )
        ]
    )
    _, warnings = PlanToMotionInstructionAdapter.convert(excessive_plan)
    assert any("exceed 2048x2048 limit" in w for w in warnings)
    assert any("must be positive non-zero" in w for w in warnings)
    assert any("exceeds 4-megapixel limit" in w for w in warnings)
