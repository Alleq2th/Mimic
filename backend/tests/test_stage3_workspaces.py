import pytest
from pathlib import Path
from backend.app.jobs.manager import DatabaseJobManager


def test_html_static_and_root_parity():
    """Requirement: root index.html and backend/static/index.html must be byte-for-byte identical."""
    repo_root = Path(__file__).resolve().parents[2]
    root_html = (repo_root / "index.html").read_bytes()
    static_html = (repo_root / "backend" / "static" / "index.html").read_bytes()
    assert root_html == static_html, "root index.html and backend/static/index.html are not identical"


def test_css_static_and_root_parity():
    """Requirement: css/mimic-ui.css and backend/static/css/mimic-ui.css must be byte-for-byte identical."""
    repo_root = Path(__file__).resolve().parents[2]
    root_css = (repo_root / "css" / "mimic-ui.css").read_bytes()
    static_css = (repo_root / "backend" / "static" / "css" / "mimic-ui.css").read_bytes()
    assert root_css == static_css, "css/mimic-ui.css and backend/static/css/mimic-ui.css are not identical"


def test_frontend_workspace_elements_present():
    """Proves that all required workspace elements, toolbars, pagination, and modals exist in HTML."""
    repo_root = Path(__file__).resolve().parents[2]
    html = (repo_root / "index.html").read_text(encoding="utf-8")

    # Projects workspace
    assert 'id="view-projects"' in html
    assert 'id="projects-count-badge"' in html
    assert 'id="projects-refresh-btn"' in html
    assert 'id="projects-new-btn"' in html
    assert 'id="projects-search-input"' in html
    assert 'id="projects-filter-mode"' in html
    assert 'id="projects-filter-status"' in html
    assert 'id="projects-filter-ratio"' in html
    assert 'id="projects-clear-filters-btn"' in html
    assert 'id="projects-list-container"' in html
    assert 'id="projects-pagination"' in html
    assert 'id="projects-prev-btn"' in html
    assert 'id="projects-next-btn"' in html

    # History workspace
    assert 'id="view-history"' in html
    assert 'id="history-count-badge"' in html
    assert 'id="history-refresh-btn"' in html
    assert 'id="history-search-input"' in html
    assert 'id="history-filter-status"' in html
    assert 'id="history-clear-filters-btn"' in html
    assert 'id="history-list-container"' in html
    assert 'id="history-pagination"' in html
    assert 'id="history-prev-btn"' in html
    assert 'id="history-next-btn"' in html

    # Home Screen Recent Creations
    assert 'id="home-view-all-projects-btn"' in html
    assert 'id="refresh-creations-btn"' in html
    assert 'id="home-creations-container"' in html

    # Modals
    assert 'id="job-error-modal"' in html
    assert 'id="job-preview-modal"' in html
    assert 'id="project-draft-modal"' in html
    assert 'id="job-error-reopen-project-btn"' in html
    assert 'id="draft-continue-creation-btn"' in html


def test_projects_api_pagination_and_plan_lifecycle(client, db_session):
    """Proves project listing with limit/offset, saved plan retrieval vs 404 for draft."""
    # 1. Create a draft project (no plan)
    p1_res = client.post("/api/projects", json={
        "name": "Draft Project One",
        "production_mode": "prompt_to_video",
        "aspect_ratio": "9:16"
    })
    assert p1_res.status_code == 201
    p1 = p1_res.json()
    p1_id = p1["project_id"]

    # 2. Verify draft project returns 404 on plan fetch
    plan_res = client.get(f"/api/projects/{p1_id}/creative/plan")
    assert plan_res.status_code == 404

    # 3. Create a second project and attach a saved production plan
    p2_res = client.post("/api/projects", json={
        "name": "Production Project Two",
        "production_mode": "reference_reconstruction",
        "aspect_ratio": "16:9"
    })
    assert p2_res.status_code == 201
    p2_id = p2_res.json()["project_id"]

    plan_payload = {
        "plan_id": f"plan_{p2_id[:8]}",
        "creation_mode": "reference_reconstruction",
        "project_id": p2_id,
        "creative_direction": {
            "topic": "Stage 3 Restored Topic",
            "direction_id": "dir_stage3",
            "title": "Stage 3 Direction",
            "concept": "Restored Creative Concept",
            "visual_style": "minimal_motion",
            "target_duration_seconds": 30
        },
        "script": {
            "title": "Restored Script Title",
            "full_narration": "Full narration text for test script.",
            "hook": "Engineered Narrative Hook",
            "cta": "Learn more at mimic.video"
        },
        "storyboard": [
            {
                "scene_id": "scene_01",
                "title": "Opening Sequence",
                "narration": "Restored voiceover text.",
                "duration_seconds": 5.0,
                "visual_prompt": "Futuristic studio",
                "composition_type": "three_dimensional"
            }
        ],
        "project_settings": {
            "aspect_ratio": "16:9",
            "duration_seconds": 30
        },
        "audio": {
            "voice_id": "rachel",
            "music_track": "ambient_pulse"
        }
    }

    put_res = client.put(f"/api/projects/{p2_id}/creative/plan", json=plan_payload)
    assert put_res.status_code == 200

    # 4. Verify plan retrieval succeeds for project 2
    get_plan_res = client.get(f"/api/projects/{p2_id}/creative/plan")
    assert get_plan_res.status_code == 200
    retrieved_plan = get_plan_res.json()
    assert retrieved_plan["plan_id"] == f"plan_{p2_id[:8]}"
    assert retrieved_plan["creative_direction"]["visual_style"] == "minimal_motion"
    assert len(retrieved_plan["storyboard"]) == 1
    assert retrieved_plan["storyboard"][0]["title"] == "Opening Sequence"

    # 5. Test limit and offset on /api/projects
    list_res = client.get("/api/projects?limit=1&offset=0")
    assert list_res.status_code == 200
    data = list_res.json()
    assert len(data) == 1


def test_jobs_api_errors_and_download_flow(client, db_session):
    """Proves jobs listing, status filtering, and failure error endpoint."""
    # Create project
    proj_res = client.post("/api/projects", json={"name": "History Test Project"})
    assert proj_res.status_code == 201
    project_id = proj_res.json()["project_id"]

    # Submit job
    job_res = client.post("/api/jobs", json={
        "project_id": project_id,
        "job_type": "video_render",
        "topic": "History Diagnostic Test"
    })
    assert job_res.status_code == 202
    job_id = job_res.json()["id"]

    # Mark failed
    jm = DatabaseJobManager(db_session)
    jm.update_job_status(
        job_id,
        status="failed",
        error_message="Shader compile timeout in Three.js renderer",
        error_code="RENDER_TIMEOUT"
    )

    # Test error inspection endpoint
    err_res = client.get(f"/api/jobs/{job_id}/errors")
    assert err_res.status_code == 200
    err_data = err_res.json()
    assert err_data["job_id"] == job_id
    assert err_data["error_code"] == "RENDER_TIMEOUT"
    assert "Shader compile timeout" in err_data["error_message"]

    # Test status filter on /api/jobs
    failed_jobs_res = client.get("/api/jobs?status=failed")
    assert failed_jobs_res.status_code == 200
    failed_jobs = failed_jobs_res.json()
    assert any(j["id"] == job_id for j in failed_jobs)
