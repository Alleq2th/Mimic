"""
Regression tests for Mimic Stage 2.1.1: Enforce Project Persistence.

Proves:
1. Failed project creation prevents subsequent upload, plan generation and job submission.
2. Backend strictly rejects reference video upload with non-existent project_id.
3. Backend strictly rejects creative directions with non-existent project_id.
4. Backend strictly rejects plan generation and persistence with non-existent project_id.
5. Backend strictly rejects job submission with use_saved_plan=True if project_id is missing or non-existent.
6. Storyboard persistence is required before rendering job submission can succeed.
7. Frontend code enforces state reset, checks project creation status, prevents stateless fallback,
   and requires valid project ID before upload, directions, plan, save, and job submission.
"""

import os
import re
import pytest
from fastapi.testclient import TestClient
from backend.main import app

DEMO_VIDEO_PATH = "backend/static/demos/task_05_1_audio_integration_demonstration.mp4"


def _extract_error_message(res) -> str:
    """Helper to extract error message from standard detail or Mimic error envelope."""
    data = res.json()
    if isinstance(data, dict):
        if "detail" in data and isinstance(data["detail"], str):
            return data["detail"]
        if "error" in data and isinstance(data["error"], dict):
            return data["error"].get("message", "")
    return str(data)


def test_failed_project_creation_blocks_backend_pipeline():
    """
    Regression test: When project creation fails or yields no valid project,
    subsequent upload, directions, plan creation, plan save, and job submission
    are strictly rejected by the backend.
    """
    with TestClient(app) as client:
        invalid_proj_id = "proj_non_existent_deadbeef"

        # 1. Reference video upload MUST fail when project does not exist
        if os.path.exists(DEMO_VIDEO_PATH):
            with open(DEMO_VIDEO_PATH, "rb") as vf:
                up_res = client.post(
                    "/api/analysis/upload",
                    files={"file": ("test.mp4", vf, "video/mp4")},
                    data={"project_id": invalid_proj_id}
                )
            assert up_res.status_code == 404, f"Upload should return 404 for non-existent project, got {up_res.status_code}"
            err_msg = _extract_error_message(up_res).lower()
            assert "not found" in err_msg

        # 2. Project-scoped creative directions MUST fail when project does not exist
        dir_res = client.post(
            f"/api/projects/{invalid_proj_id}/creative/directions",
            json={
                "topic": "Blockchain Systems",
                "creation_mode": "prompt_to_video"
            }
        )
        assert dir_res.status_code == 404, f"Directions should return 404 for non-existent project, got {dir_res.status_code}"

        # 3. Production plan creation MUST fail when project does not exist
        plan_res = client.post(
            f"/api/projects/{invalid_proj_id}/creative/plan",
            json={
                "brief": {
                    "topic": "Blockchain Systems",
                    "creation_mode": "prompt_to_video"
                }
            }
        )
        assert plan_res.status_code == 404, f"Plan creation should return 404 for non-existent project, got {plan_res.status_code}"

        # 4. Plan update/persistence MUST fail when project does not exist (even with valid schema)
        # First generate a valid plan from a real project to test schema validation on non-existent project
        temp_p = client.post("/api/projects", json={"name": "Temp", "production_mode": "prompt_to_video"}).json()
        temp_plan = client.post(
            f"/api/projects/{temp_p['project_id']}/creative/plan",
            json={"brief": {"topic": "Schema Test", "creation_mode": "prompt_to_video"}}
        ).json()

        put_res = client.put(
            f"/api/projects/{invalid_proj_id}/creative/plan",
            json=temp_plan
        )
        assert put_res.status_code == 404, f"Plan update should return 404 for non-existent project, got {put_res.status_code}"

        # 5. Job submission with use_saved_plan=True MUST fail without valid project_id
        # 5a. Missing project_id
        job_no_proj = client.post("/api/jobs", json={
            "job_type": "video_render",
            "use_saved_plan": True,
            "plan_id": temp_plan["plan_id"]
        })
        assert job_no_proj.status_code == 422, "Job creation with use_saved_plan=True and no project_id must return 422"
        assert "project_id is required" in _extract_error_message(job_no_proj).lower()

        # 5b. Invalid / non-existent project_id
        job_invalid_proj = client.post("/api/jobs", json={
            "project_id": invalid_proj_id,
            "job_type": "video_render",
            "use_saved_plan": True,
            "plan_id": temp_plan["plan_id"]
        })
        assert job_invalid_proj.status_code == 404, "Job creation with non-existent project_id must return 404"


def test_saved_project_workflow_requires_successful_plan_persistence():
    """
    Proves that job submission with use_saved_plan=True strictly requires
    an existing saved plan in the project matching the submitted plan_id.
    """
    with TestClient(app) as client:
        # Create valid project
        p_res = client.post("/api/projects", json={
            "name": "Persistence Validation Project",
            "production_mode": "prompt_to_video"
        })
        assert p_res.status_code == 201
        proj_id = p_res.json()["project_id"]

        # Attempt to render with use_saved_plan=True BEFORE any plan has been saved
        job_res = client.post("/api/jobs", json={
            "project_id": proj_id,
            "job_type": "video_render",
            "use_saved_plan": True,
            "plan_id": "plan_unpersisted_123"
        })
        # Project has no saved plan yet -> must fail (404)
        assert job_res.status_code == 404
        assert "no production plan" in _extract_error_message(job_res).lower()

        # Compile and save plan
        plan_res = client.post(f"/api/projects/{proj_id}/creative/plan", json={
            "brief": {
                "topic": "Microservices Reliability",
                "creation_mode": "prompt_to_video"
            }
        })
        assert plan_res.status_code == 201
        real_plan_id = plan_res.json()["plan_id"]

        # Attempt job submission with a mismatched plan_id -> must fail (409)
        job_mismatched = client.post("/api/jobs", json={
            "project_id": proj_id,
            "job_type": "video_render",
            "use_saved_plan": True,
            "plan_id": "plan_different_id_999"
        })
        assert job_mismatched.status_code == 409
        assert "not the currently saved project plan" in _extract_error_message(job_mismatched)

        # Job submission with the real persisted plan_id -> succeeds (202)
        job_ok = client.post("/api/jobs", json={
            "project_id": proj_id,
            "job_type": "video_render",
            "use_saved_plan": True,
            "plan_id": real_plan_id
        })
        assert job_ok.status_code == 202


def test_frontend_project_persistence_contracts():
    """
    Regression test verifying frontend contracts in index.html:
    1. currentProjectId is reset at start of session and modal opening.
    2. POST /api/projects response is checked and stops workflow on error.
    3. No fallback to stateless /api/creative/directions or /api/creative/plan.
    4. Valid project ID required before reference upload, directions, plan compilation,
       storyboard persistence, and job submission.
    5. Plan persistence is strictly verified before proceeding to render.
    6. Root index.html and backend/static/index.html maintain byte-for-byte parity.
    """
    root_html = open("index.html", encoding="utf-8").read()
    static_html = open("backend/static/index.html", encoding="utf-8").read()

    # Parity check
    assert root_html == static_html, "root index.html and backend/static/index.html must be identical"

    # 1. State reset
    assert "function openGuidedModal() {" in root_html
    assert "currentProjectId = null;" in root_html
    assert "startGuidedCreationFlow(promptText)" in root_html

    # Check reset in startGuidedCreationFlow
    flow_idx = root_html.find("async function startGuidedCreationFlow(promptText) {")
    assert flow_idx != -1
    flow_chunk = root_html[flow_idx:flow_idx + 5000]
    assert "currentProjectId = null;" in flow_chunk
    assert "currentPlan = null;" in flow_chunk

    # 2. Check HTTP response from POST /api/projects and early return on failure
    assert "if (!pRes.ok) {" in flow_chunk
    assert "Project Initialization Failed" in flow_chunk
    assert "btn-retry-project" in flow_chunk
    assert "return; // Stop workflow immediately!" in flow_chunk

    # 3. No stateless fallbacks
    assert "const directionsUrl = currentProjectId" not in root_html
    assert "const planUrl = currentProjectId" not in root_html
    assert ": `${apiBase}/api/creative/directions`" not in root_html
    assert ": `${apiBase}/api/creative/plan`" not in root_html

    # 4. Project ID required checks
    assert "Cannot upload reference video without a valid project ID" in root_html
    assert "Valid project ID is required for reference video analysis" in root_html
    assert ("Valid project ID required for project-scoped creative directions" in root_html or
            "Valid project ID required before requesting creative directions" in root_html or
            "Cannot request creative directions without a valid project ID" in root_html)
    assert "Valid project ID is required for production plan creation" in root_html
    assert "Valid project ID is required for storyboard persistence" in root_html
    assert "Valid project ID is required for job submission" in root_html

    # 5. Plan persistence strictly checked before step 4 / job submit
    s3_idx = root_html.find("} else if (currentStep === 3) {")
    assert s3_idx != -1
    s3_chunk = root_html[s3_idx:s3_idx + 4000]
    # Check that saveRes.ok is verified and plan_id is checked
    assert "const saveRes = await fetch(`${apiBase}/api/projects/${currentProjectId}/creative/plan`" in s3_chunk
    assert "if (!saveRes.ok) {" in s3_chunk
    assert "goToStep(4);" in s3_chunk
    assert "await submitJobAndPoll();" in s3_chunk
    # Ensure goToStep(4) occurs AFTER the saveRes check
    assert s3_chunk.find("if (!saveRes.ok)") < s3_chunk.find("goToStep(4);")
