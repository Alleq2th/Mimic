import os
import json
import re
import pytest
from PIL import Image
from fastapi.testclient import TestClient

from backend.app.db.models.job import JobModel
from backend.app.db.models.project import ProjectModel
from backend.app.schemas.common import JobStatus, JobStage, JobType
from backend.app.storage.local import LocalStorageAdapter
from backend.app.jobs.manager import DatabaseJobManager
from backend.app.services.project_service import ProjectService
from backend.app.schemas.project import ProjectCreate
from backend.app.intelligence.visual_analyzer import VisualAnalyzer
from backend.app.schemas.visual_dna import SceneAnalysisSchema


def test_visual_dna_api_response_does_not_expose_absolute_paths(client, db_session, tmp_path, monkeypatch):
    """
    Proves that Visual DNA profile endpoint never exposes internal filesystem paths
    (such as '/app/outputs' or local disk paths) in API responses, even for legacy records.
    """
    manager = DatabaseJobManager(db_session)
    job = manager.create_job(job_type=JobType.dna_extraction.value, topic="Path Exposure Test")

    # Construct scenes: one with relative storage key, one legacy with absolute path
    relative_ref = f"frames/frame_{job.id}_00000.png"
    legacy_abs_ref = f"/app/outputs/frames/frame_{job.id}_00001.png"

    profile_dict = {
        "profile_id": "test_profile_id",
        "name": "Security Test Profile",
        "scenes": [
            {
                "scene_index": 0,
                "start_seconds": 0.0,
                "end_seconds": 2.0,
                "duration_seconds": 2.0,
                "keyframe_timestamp": 1.0,
                "keyframe_file": relative_ref,
                "keyframe_url": f"/api/analysis/jobs/{job.id}/keyframes/frame_{job.id}_00000.png"
            },
            {
                "scene_index": 1,
                "start_seconds": 2.0,
                "end_seconds": 4.0,
                "duration_seconds": 2.0,
                "keyframe_timestamp": 3.0,
                "keyframe_file": legacy_abs_ref,
                "keyframe_url": f"/api/analysis/jobs/{job.id}/keyframes/frame_{job.id}_00001.png"
            }
        ],
        "color_palette": {
            "primary": "#FFB800",
            "secondary": "#00F0FF",
            "accent": "#10B981",
            "background": "#080B10",
            "text": "#FFFFFF",
            "text_muted": "#94A3B8"
        }
    }

    manager.update_job_status(
        job.id,
        status=JobStatus.completed.value,
        stage=JobStage.completed.value,
        progress=100.0,
        output_ref=f"/app/outputs/dna/visual_dna_{job.id}.json",
        metadata_update={"visual_dna": profile_dict}
    )

    # 1. Test GET /api/analysis/jobs/{job_id}/dna
    res = client.get(f"/api/analysis/jobs/{job.id}/dna")
    assert res.status_code == 200
    data = res.json()

    # Verify no scene exposes an absolute filesystem path or /app/outputs
    for scene in data["scenes"]:
        kf_file = scene["keyframe_file"]
        assert not os.path.isabs(kf_file), f"Exposed absolute path in API: {kf_file}"
        assert not kf_file.startswith("/app/outputs"), f"Exposed /app/outputs in API: {kf_file}"
        assert not kf_file.startswith("/"), f"Exposed root path in API: {kf_file}"
        assert kf_file.startswith("frames/frame_"), f"Expected relative storage key format: {kf_file}"

    # 2. Test GET /api/analysis/jobs/{job_id} status endpoint
    status_res = client.get(f"/api/analysis/jobs/{job.id}")
    assert status_res.status_code == 200
    status_data = status_res.json()
    if status_data.get("output_ref"):
        assert not status_data["output_ref"].startswith("/app/outputs")
        assert not os.path.isabs(status_data["output_ref"])
        assert status_data["output_ref"] == f"dna/visual_dna_{job.id}.json"


def test_relative_keyframe_references_resolve_in_storage_and_analyzers(tmp_path, monkeypatch):
    """
    Proves that relative storage keys resolve correctly through the storage abstraction
    and downstream analyzers (e.g. VisualAnalyzer) can read the frames without errors.
    """
    storage = LocalStorageAdapter(base_dir=str(tmp_path / "storage"))
    monkeypatch.setattr("backend.app.intelligence.visual_analyzer.get_storage", lambda: storage)

    # Create dummy image and save via save_frame
    raw_img_path = tmp_path / "raw.png"
    Image.new("RGB", (64, 64), color=(255, 0, 0)).save(raw_img_path)

    job_id = "res-test-job"
    storage_key = storage.save_frame(job_id=job_id, frame_index=0, local_frame_path=str(raw_img_path))
    assert storage_key == f"frames/frame_{job_id}_00000.png"

    # Verify storage abstraction resolves key to accessible path
    resolved_path = storage.get_file_path(storage_key)
    assert resolved_path is not None
    assert os.path.exists(resolved_path)

    # Test VisualAnalyzer using scene with relative key
    scene = SceneAnalysisSchema(
        scene_index=0,
        start_seconds=0.0,
        end_seconds=1.0,
        duration_seconds=1.0,
        keyframe_timestamp=0.5,
        keyframe_file=storage_key,
        keyframe_url=f"/api/analysis/jobs/{job_id}/keyframes/frame_{job_id}_00000.png"
    )

    appearance, palette = VisualAnalyzer.analyze_scenes_visuals([scene])
    assert appearance.dominant_colors is not None
    assert palette.primary.startswith("#")


def test_keyframe_retrieval_and_path_traversal_prevention(client, db_session, tmp_path, monkeypatch):
    """
    Proves that keyframe retrieval endpoint works with relative keys and enforces
    strict filename validation, path traversal defense and job-scoping checks.
    """
    storage = LocalStorageAdapter(base_dir=str(tmp_path / "storage"))
    monkeypatch.setattr("backend.app.api.analysis.get_storage", lambda: storage, raising=False)
    monkeypatch.setattr("app.api.analysis.get_storage", lambda: storage, raising=False)

    manager = DatabaseJobManager(db_session)
    job = manager.create_job(job_type=JobType.dna_extraction.value, topic="Keyframe Retrieval Test")
    other_job = manager.create_job(job_type=JobType.dna_extraction.value, topic="Other Job")

    # Create and save valid keyframe
    frame_src = tmp_path / "frame.png"
    Image.new("RGB", (32, 32), color=(0, 255, 0)).save(frame_src)
    storage_key = storage.save_frame(job_id=job.id, frame_index=0, local_frame_path=str(frame_src))
    filename = os.path.basename(storage_key)

    manager.update_job_status(
        job.id,
        status=JobStatus.completed.value,
        stage=JobStage.completed.value,
        progress=100.0,
        metadata_update={"visual_dna": {"scenes": [{"keyframe_file": storage_key}]}}
    )

    # 1. Successful keyframe retrieval
    res = client.get(f"/api/analysis/jobs/{job.id}/keyframes/{filename}")
    assert res.status_code == 200
    assert res.headers["content-type"] == "image/png"
    assert len(res.content) > 0

    # 2. Filename validation prevents arbitrary file traversal or invalid formats (400 Bad Request)
    invalid_res1 = client.get(f"/api/analysis/jobs/{job.id}/keyframes/etc_passwd.png")
    assert invalid_res1.status_code == 400

    invalid_res2 = client.get(f"/api/analysis/jobs/{job.id}/keyframes/frame_malicious;eval.png")
    assert invalid_res2.status_code == 400

    invalid_res3 = client.get(f"/api/analysis/jobs/{job.id}/keyframes/not_a_frame.txt")
    assert invalid_res3.status_code == 400

    # 3. Cross-job keyframe access rejected with 404
    foreign_res = client.get(f"/api/analysis/jobs/{other_job.id}/keyframes/{filename}")
    assert foreign_res.status_code == 404


def test_project_ownership_and_cross_project_access_control(client, db_session, tmp_path, monkeypatch):
    """
    Proves that analysis endpoints validate project relational boundaries:
    - Reject uploads against non-existent projects with 404.
    - Reject cross-project access for job status, Visual DNA, and keyframes when project_id is provided with 403.
    """
    storage = LocalStorageAdapter(base_dir=str(tmp_path / "storage"))
    monkeypatch.setattr("backend.app.api.analysis.get_storage", lambda: storage, raising=False)
    monkeypatch.setattr("app.api.analysis.get_storage", lambda: storage, raising=False)

    proj_service = ProjectService(db_session)
    project_a = proj_service.create_project(ProjectCreate(name="Project Alpha"))
    project_b = proj_service.create_project(ProjectCreate(name="Project Beta"))

    # 1. Reject upload with non-existent project_id
    fake_video = tmp_path / "fake.mp4"
    fake_video.write_bytes(b"\x00\x00\x00\x18ftypmp42fake_mp4_content")
    with open(fake_video, "rb") as f:
        res_fake = client.post(
            "/api/analysis/upload",
            files={"file": ("fake.mp4", f, "video/mp4")},
            data={"project_id": "non-existent-project-uuid"}
        )
    assert res_fake.status_code == 404
    err_body = res_fake.json()
    err_msg = err_body.get("detail") or err_body.get("error", {}).get("message", "")
    assert "not found" in err_msg.lower()

    # 2. Setup job belonging to Project Alpha
    manager = DatabaseJobManager(db_session)
    job = manager.create_job(
        job_type=JobType.dna_extraction.value,
        project_id=project_a.project_id,
        topic="Project Scoped Analysis"
    )

    frame_src = tmp_path / "frame_alpha.png"
    Image.new("RGB", (16, 16), color=(0, 0, 255)).save(frame_src)
    storage_key = storage.save_frame(job_id=job.id, frame_index=0, local_frame_path=str(frame_src))
    filename = os.path.basename(storage_key)

    profile_data = {
        "profile_id": "dna_alpha",
        "name": "Alpha DNA",
        "scenes": [
            {
                "scene_index": 0,
                "start_seconds": 0.0,
                "end_seconds": 2.0,
                "duration_seconds": 2.0,
                "keyframe_timestamp": 1.0,
                "keyframe_file": storage_key,
                "keyframe_url": f"/api/analysis/jobs/{job.id}/keyframes/{filename}"
            }
        ],
        "color_palette": {
            "primary": "#FFB800",
            "secondary": "#00F0FF",
            "accent": "#10B981",
            "background": "#080B10",
            "text": "#FFFFFF",
            "text_muted": "#94A3B8"
        }
    }

    manager.update_job_status(
        job.id,
        status=JobStatus.completed.value,
        stage=JobStage.completed.value,
        progress=100.0,
        metadata_update={"visual_dna": profile_data}
    )

    # 3. Valid access with matching project_id succeeds
    status_ok = client.get(f"/api/analysis/jobs/{job.id}?project_id={project_a.project_id}")
    assert status_ok.status_code == 200

    dna_ok = client.get(f"/api/analysis/jobs/{job.id}/dna?project_id={project_a.project_id}")
    assert dna_ok.status_code == 200

    kf_ok = client.get(f"/api/analysis/jobs/{job.id}/keyframes/{filename}?project_id={project_a.project_id}")
    assert kf_ok.status_code == 200

    # 4. Cross-project access with mismatched project_id is rejected with 403 Forbidden
    status_cross = client.get(f"/api/analysis/jobs/{job.id}?project_id={project_b.project_id}")
    assert status_cross.status_code == 403
    assert "different project" in status_cross.json()["detail"].lower()

    dna_cross = client.get(f"/api/analysis/jobs/{job.id}/dna?project_id={project_b.project_id}")
    assert dna_cross.status_code == 403
    assert "different project" in dna_cross.json()["detail"].lower()

    kf_cross = client.get(f"/api/analysis/jobs/{job.id}/keyframes/{filename}?project_id={project_b.project_id}")
    assert kf_cross.status_code == 403
    assert "different project" in kf_cross.json()["detail"].lower()

    # 5. Queries with non-existent project_id return 404
    status_missing_proj = client.get(f"/api/analysis/jobs/{job.id}?project_id=unknown-proj")
    assert status_missing_proj.status_code == 404
