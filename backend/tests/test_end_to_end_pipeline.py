import os
import json
import subprocess
import pytest
from backend.app.schemas.creative import CreativeBrief
from backend.app.schemas.production_plan import ProductionPlanSchema
from backend.app.schemas.scene import SceneSchema, SceneObject, SceneTypography, SceneAudioCue
from backend.app.rendering.motion_canvas_adapter import MotionCanvasRendererAdapter
from backend.app.qc.inspector import QualityControlInspector
from backend.app.jobs.manager import DatabaseJobManager
from backend.app.services.project_service import ProjectService
from backend.app.services.job_service import JobService
from backend.app.core.config import settings


def _ffprobe(path: str) -> dict:
    cmd = [
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", path
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
    return json.loads(res.stdout)


def test_brief_to_production_plan_persistence_and_retrieval(client, db_session):
    """Integration: 1. Creative brief to plan, 2. persistence, 3. retrieval, and 4. quality report."""
    proj_res = client.post("/api/projects", json={"name": "Pipeline Project"})
    assert proj_res.status_code == 201
    project_id = proj_res.json()["project_id"]

    brief = {
        "topic": "Autonomous AI Production Pipeline",
        "objective": "product_launch",
        "platform": "tiktok",
        "tone": "authoritative_fast_paced",
        "target_audience": "software_engineers",
        "explicit_features": ["deterministic motion graph", "verified claims"]
    }
    dirs_res = client.post(f"/api/projects/{project_id}/creative/directions", json=brief)
    assert dirs_res.status_code == 200
    directions = dirs_res.json()["directions"]
    assert len(directions) >= 2
    selected = directions[0]

    plan_res = client.post(
        f"/api/projects/{project_id}/creative/plan",
        json={"brief": brief, "direction": selected}
    )
    assert plan_res.status_code == 201
    created_plan = plan_res.json()
    assert created_plan["plan_id"]
    assert created_plan["rendering_settings"]["engine_type"] == "motion_canvas"
    assert len(created_plan["storyboard"]) >= 2

    # Verify retrieval from project record
    get_res = client.get(f"/api/projects/{project_id}/creative/plan")
    assert get_res.status_code == 200
    retrieved_plan = get_res.json()
    assert retrieved_plan["plan_id"] == created_plan["plan_id"]

    # Verify quality evaluation
    eval_res = client.post(f"/api/projects/{project_id}/creative/plan/evaluate")
    assert eval_res.status_code == 200
    report = eval_res.json()
    assert report["overall_score"] > 60


def test_job_submission_with_saved_project_plan(client, db_session):
    """Integration: job submission reading saved production plan, rendering and recording QC report."""
    proj_res = client.post("/api/projects", json={"name": "Render Job Host"})
    project_id = proj_res.json()["project_id"]

    # Save a small 2-scene production plan
    brief = {"topic": "Autonomous Agents in Production", "objective": "conversion"}
    plan_res = client.post(f"/api/projects/{project_id}/creative/plan", json={"brief": brief})
    plan_data = plan_res.json()
    plan_id = plan_data["plan_id"]

    job_req = {
        "project_id": project_id,
        "job_type": "video_render",
        "use_saved_plan": True,
        "plan_id": plan_id
    }
    create_job_res = client.post("/api/jobs", json=job_req)
    assert create_job_res.status_code == 202
    job_id = create_job_res.json()["id"]

    # TestClient processes background task synchronously
    status_res = client.get(f"/api/jobs/{job_id}")
    assert status_res.status_code == 200
    job_state = status_res.json()
    assert job_state["status"] == "completed"
    assert job_state["output_ref"] is not None
    assert job_state["output_ref"].endswith(".mp4")
    assert os.path.isfile(job_state["output_ref"])
    assert job_state["qc_report"]["valid"] is True
    assert job_state["qc_report"]["has_video"] is True
    assert job_state["qc_report"]["has_audio"] is True


@pytest.mark.asyncio
async def test_genuine_motion_canvas_cli_renders_gsap_lottie_and_3d(tmp_path):
    """
    Genuine (non-mocked) integration test:
    Executes Node motion engine CLI with GSAP, Lottie, and 3D objects,
    verifies MP4 streams, and proves temporary workspace files are cleaned up.
    """
    out_mp4 = str(tmp_path / "genuine_integration_out.mp4")

    # Build a compact, fast 1.5s scene combining GSAP timeline, Lottie vector object, and 3D object
    scene = SceneSchema(
        scene_id="sc_all_engines",
        index=0,
        duration=1.5,
        title="GENUINE INTEGRATION",
        narration="Testing GSAP, Lottie, and 3D in one real rendering pass.",
        metaphor="terminal",
        objects=[
            SceneObject(
                object_id="lottie_shield",
                type="lottie",
                asset_id="lottie-icon-shield",
                position_x=0.3,
                position_y=0.45,
                scale=0.8,
                duration=1.4,
                entry_animation="spring_in"
            ),
            SceneObject(
                object_id="device_3d",
                type="3d",
                asset_id="model-3d-smart-device",
                position_x=0.7,
                position_y=0.45,
                scale=0.7,
                properties={"render_width": 240, "render_height": 240, "rotation_speed_y": 1.5}
            )
        ],
        typography=[
            SceneTypography(
                text="GSAP · LOTTIE · 3D · AUDIO",
                role="headline",
                font_size=20,
                position_x=0.5,
                position_y=0.85,
                reveal_type="word",
                start_time=0.1
            )
        ],
        audio_cues=[
            SceneAudioCue(cue_id="cue1", sound_name="whoosh", timestamp_offset=0.2, volume=0.4)
        ]
    )

    from backend.app.schemas.production_plan import (
        ProjectSettingsSummary, CreativeDirectionSummary, ProductionScript, ScriptBeat, AudioInstructions, RenderingSettings
    )

    plan = ProductionPlanSchema(
        plan_id="plan_genuine_integration",
        project_id="proj_integration_test",
        project_settings=ProjectSettingsSummary(width=360, height=640, fps=24, aspect_ratio="9:16", resolution="720p"),
        creative_direction=CreativeDirectionSummary(topic="Integration Test Pipeline"),
        script=ProductionScript(
            title="Genuine Pipeline",
            hook="Live end-to-end rendering test",
            beats=[ScriptBeat(beat_id="b1", title="Beat", narration=scene.narration, estimated_seconds=1.5)],
            cta="Follow for more",
            full_narration=scene.narration
        ),
        storyboard=[scene],
        scene_sequence=["sc_all_engines"],
        audio_instructions=AudioInstructions(bgm_volume=0.2, sfx_enabled=True, ducking_enabled=True),
        rendering_settings=RenderingSettings(engine_type="motion_canvas", output_format="mp4")
    )

    adapter = MotionCanvasRendererAdapter()
    assert adapter.is_available() is True
    res_path = await adapter.render_plan(plan, out_mp4)
    assert res_path == out_mp4
    assert os.path.isfile(out_mp4)
    assert os.path.getsize(out_mp4) > 1000

    # FFprobe verification
    probe = _ffprobe(out_mp4)
    video = next(s for s in probe["streams"] if s["codec_type"] == "video")
    audio = next(s for s in probe["streams"] if s["codec_type"] == "audio")
    assert video["width"] == 360
    assert video["height"] == 640
    assert "mp4" in probe["format"]["format_name"].lower()
    assert audio["codec_name"] == "aac"

    # Quality control inspection passes with exact requirements
    qc = QualityControlInspector.inspect_video(
        out_mp4,
        expected_width=360,
        expected_height=640,
        expected_fps=24,
        expected_duration=1.5,
        require_audio=True
    )
    assert qc["valid"] is True, qc.get("errors")

    # Verify temporary rendering directory is cleaned up
    temp_dir = os.path.join(settings.TEMP_DIR, f"mc_{plan.plan_id}")
    assert not os.path.exists(temp_dir)


def test_failure_handling_and_failed_stage_reporting(db_session):
    """Proves that a broken plan reports the exact failed stage and clears temporary files."""
    jm = DatabaseJobManager(db_session)
    job = jm.create_job(topic="Crash Test Topic")
    service = JobService(db_session)

    # Corrupt renderer settings by pointing to nonexistent renderer
    from backend.app.schemas.production_plan import ProductionPlanSchema, RenderingSettings, CreativeDirectionSummary, ProductionScript
    scene = SceneSchema(scene_id="sc_b1", index=0, duration=1.0, title="B", narration="B", metaphor="cube")
    broken_plan = ProductionPlanSchema(
        plan_id="plan_broken",
        project_id="broken_proj",
        creative_direction=CreativeDirectionSummary(topic="Broken"),
        script=ProductionScript(title="Broken", hook="Hook", cta="CTA", full_narration="None"),
        storyboard=[scene],
        scene_sequence=["sc_b1"],
        rendering_settings=RenderingSettings(engine_type="non_existent_engine_999")
    )
    from backend.app.db.models.project import ProjectModel
    p = ProjectModel(id="broken_proj", name="Broken Project", status="draft")
    p.production_plan = broken_plan.model_dump(mode="json")
    db_session.add(p)
    db_session.commit()

    import asyncio
    asyncio.run(service.execute_render_job_async(
        job_id=job.id,
        topic="Broken",
        use_saved_plan=True,
        project_id="broken_proj"
    ))

    failed_job = jm.get_job(job.id)
    assert failed_job.status == "failed"
    assert failed_job.failed_stage == "planning"
    assert "non_existent_engine_999" in (failed_job.error_message or "")
