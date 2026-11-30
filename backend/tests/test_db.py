from backend.app.db.models.project import ProjectModel
from backend.app.db.models.job import JobModel


def test_project_and_job_persistence(db_session):
    # Create project
    proj = ProjectModel(
        id="proj-test-1",
        name="Test Cyber Project",
        production_mode="prompt_to_video",
        status="draft",
        aspect_ratio="9:16",
        resolution="720p",
        frame_rate=30
    )
    proj.brand_config = {"primary_color": "#FFB800", "font_family": "Inter"}
    db_session.add(proj)
    db_session.commit()

    # Create associated job
    job = JobModel(
        id="job-test-1",
        project_id=proj.id,
        job_type="video_render",
        status="queued",
        stage="planning",
        progress=0.0
    )
    job.metadata_dict = {"topic": "Ethical Hacking"}
    db_session.add(job)
    db_session.commit()

    # Query back
    fetched_proj = db_session.query(ProjectModel).filter(ProjectModel.id == "proj-test-1").first()
    assert fetched_proj is not None
    assert fetched_proj.name == "Test Cyber Project"
    assert fetched_proj.brand_config["primary_color"] == "#FFB800"
    assert len(fetched_proj.jobs) == 1
    assert fetched_proj.jobs[0].id == "job-test-1"
    assert fetched_proj.jobs[0].metadata_dict["topic"] == "Ethical Hacking"
