from backend.app.jobs.manager import DatabaseJobManager


def test_jobs_api_flow(client, db_session):
    # Create project first
    proj_res = client.post("/api/projects", json={"name": "Job Host Project"})
    assert proj_res.status_code == 201
    project_id = proj_res.json()["project_id"]

    # Submit job
    job_req = {
        "project_id": project_id,
        "job_type": "video_render",
        "topic": "Neural Network Fundamentals"
    }
    create_job_res = client.post("/api/jobs", json=job_req)
    assert create_job_res.status_code == 202
    job_data = create_job_res.json()
    job_id = job_data["id"]
    assert job_data["project_id"] == project_id

    # Get job status
    status_res = client.get(f"/api/jobs/{job_id}")
    assert status_res.status_code == 200
    res_data = status_res.json()
    assert res_data["id"] == job_id
    assert res_data["status"] in ["queued", "processing", "completed"]

    # List jobs
    list_res = client.get(f"/api/jobs?project_id={project_id}")
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    # Test error reporting endpoint for failed job
    jm = DatabaseJobManager(db_session)
    jm.update_job_status(job_id, status="failed", error_message="Simulated encoding crash", error_code="CRASH_TEST")
    
    err_res = client.get(f"/api/jobs/{job_id}/errors")
    assert err_res.status_code == 200
    err_data = err_res.json()
    assert err_data["error_code"] == "CRASH_TEST"
    assert err_data["error_message"] == "Simulated encoding crash"

def test_job_not_found(client):
    res = client.get("/api/jobs/non-existent-job-9999")
    assert res.status_code == 404
    assert res.json()["success"] is False


def test_job_invalid_creation(client):
    # Invalid job_type
    res = client.post("/api/jobs", json={"job_type": "invalid_magic_type"})
    assert res.status_code == 422
