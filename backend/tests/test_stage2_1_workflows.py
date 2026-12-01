import time
import pytest
from fastapi.testclient import TestClient
from backend.main import app

DEMO_VIDEO_PATH = "backend/static/demos/task_05_1_audio_integration_demonstration.mp4"


def test_workflow_a_normal_prompt_to_video():
    """Workflow A: Normal prompt-to-video (Prompt -> Directions -> Plan -> Edit -> Save -> Render)."""
    with TestClient(app) as client:
        # 1. Project creation
        p_res = client.post("/api/projects", json={
            "name": "Workflow A Test",
            "production_mode": "prompt_to_video",
            "aspect_ratio": "9:16"
        })
        assert p_res.status_code == 201
        proj_id = p_res.json()["project_id"]

        # 2. Directions with creation_mode: prompt_to_video
        d_res = client.post(f"/api/projects/{proj_id}/creative/directions", json={
            "topic": "Zero Trust Security",
            "prompt": "Explaining Zero Trust network architecture to developers",
            "creation_mode": "prompt_to_video",
            "target_duration_seconds": 30,
            "aspect_ratio": "9:16"
        })
        assert d_res.status_code == 200
        directions = d_res.json().get("directions", [])
        assert len(directions) >= 1
        selected_dir = directions[0]

        # 3. Plan compilation with creation_mode
        plan_res = client.post(f"/api/projects/{proj_id}/creative/plan", json={
            "brief": {
                "topic": "Zero Trust Security",
                "prompt": "Explaining Zero Trust network architecture to developers",
                "creation_mode": "prompt_to_video",
                "target_duration_seconds": 30,
                "aspect_ratio": "9:16",
                "selected_direction_id": selected_dir["direction_id"]
            },
            "direction": selected_dir
        })
        assert plan_res.status_code == 201
        plan = plan_res.json()
        assert plan["creation_mode"] == "prompt_to_video"
        assert len(plan["storyboard"]) >= 3
        plan_id = plan["plan_id"]

        # 4. Edit storyboard
        original_title = plan["storyboard"][0]["title"]
        plan["storyboard"][0]["title"] = "Zero Trust Fundamentals [Edited]"
        plan["storyboard"][0]["narration"] = "Every connection request must be authenticated, authorized, and continuously validated."

        # 5. Save updated plan via PUT
        save_res = client.put(f"/api/projects/{proj_id}/creative/plan", json=plan)
        assert save_res.status_code == 200
        saved_plan = save_res.json()
        assert saved_plan["storyboard"][0]["title"] == "Zero Trust Fundamentals [Edited]"
        assert saved_plan["storyboard"][0]["title"] != original_title

        # 6. Render job using saved plan
        job_res = client.post("/api/jobs", json={
            "project_id": proj_id,
            "job_type": "video_render",
            "use_saved_plan": True,
            "plan_id": plan_id,
            "topic": "Zero Trust Security"
        })
        assert job_res.status_code == 202
        job_id = job_res.json()["id"]

        # 7. Poll until complete
        for _ in range(30):
            st_res = client.get(f"/api/jobs/{job_id}")
            assert st_res.status_code == 200
            st = st_res.json()
            if st["status"] in ("completed", "failed"):
                break
            time.sleep(1)

        assert st["status"] == "completed"
        assert st["download_url"] is not None


def test_workflow_b_reference_reconstruction():
    """Workflow B: Reference reconstruction (Upload -> Analysis -> Visual DNA -> Directions -> Plan -> Render)."""
    with TestClient(app) as client:
        # 1. Project creation with reference_reconstruction
        p_res = client.post("/api/projects", json={
            "name": "Workflow B DNA Test",
            "production_mode": "reference_reconstruction",
            "aspect_ratio": "9:16"
        })
        assert p_res.status_code == 201
        proj_id = p_res.json()["project_id"]

        # 2. Upload reference video
        with open(DEMO_VIDEO_PATH, "rb") as vf:
            up_res = client.post(
                "/api/analysis/upload",
                files={"file": ("reference.mp4", vf, "video/mp4")},
                data={"project_id": proj_id}
            )
        assert up_res.status_code == 202
        analysis_job_id = up_res.json()["id"]

        # 3. Poll analysis job for completion
        for _ in range(30):
            a_poll = client.get(f"/api/analysis/jobs/{analysis_job_id}", params={"project_id": proj_id})
            assert a_poll.status_code == 200
            a_data = a_poll.json()
            if a_data["status"] in ("completed", "failed"):
                break
            time.sleep(1)

        assert a_data["status"] == "completed"

        # 4. Fetch Visual DNA profile
        dna_res = client.get(f"/api/analysis/jobs/{analysis_job_id}/dna", params={"project_id": proj_id})
        assert dna_res.status_code == 200
        dna = dna_res.json()
        assert "color_palette" in dna
        assert "editing_rhythm" in dna

        # 5. Creative Directions with creation_mode: reference_reconstruction and reference_dna
        d_res = client.post(f"/api/projects/{proj_id}/creative/directions", json={
            "topic": "Microservice Distributed Tracing",
            "prompt": "Reconstruct pacing and visual language from reference video",
            "creation_mode": "reference_reconstruction",
            "reference_dna": dna,
            "aspect_ratio": "9:16"
        })
        assert d_res.status_code == 200
        directions = d_res.json().get("directions", [])
        assert len(directions) >= 1

        # 6. Plan creation with DNA profile
        plan_res = client.post(f"/api/projects/{proj_id}/creative/plan", json={
            "brief": {
                "topic": "Microservice Distributed Tracing",
                "creation_mode": "reference_reconstruction",
                "reference_dna": dna,
                "aspect_ratio": "9:16"
            },
            "direction": directions[0]
        })
        assert plan_res.status_code == 201
        plan = plan_res.json()
        assert plan["creation_mode"] == "reference_reconstruction"
        plan_id = plan["plan_id"]

        # 7. Render job
        job_res = client.post("/api/jobs", json={
            "project_id": proj_id,
            "job_type": "video_render",
            "use_saved_plan": True,
            "plan_id": plan_id,
            "topic": "Microservice Distributed Tracing"
        })
        assert job_res.status_code == 202
        job_id = job_res.json()["id"]

        for _ in range(30):
            st_res = client.get(f"/api/jobs/{job_id}")
            st = st_res.json()
            if st["status"] in ("completed", "failed"):
                break
            time.sleep(1)

        assert st["status"] == "completed"
        assert st["download_url"] is not None


def test_workflow_c_storyboard_editing_and_persistence():
    """Workflow C: Storyboard editing (Generate plan -> Change title/narration -> Save -> Render -> Verify saved values)."""
    with TestClient(app) as client:
        p_res = client.post("/api/projects", json={
            "name": "Workflow C Storyboard Edit",
            "production_mode": "prompt_to_video"
        })
        proj_id = p_res.json()["project_id"]

        # 1. Compile initial plan
        plan_res = client.post(f"/api/projects/{proj_id}/creative/plan", json={
            "brief": {
                "topic": "Kafka Event Streaming",
                "prompt": "Architectural breakdown of Apache Kafka partitions and brokers",
                "creation_mode": "prompt_to_video"
            }
        })
        assert plan_res.status_code == 201
        plan = plan_res.json()
        plan_id = plan["plan_id"]
        assert len(plan["storyboard"]) >= 2

        # 2. Edit multiple scenes
        edited_title_0 = "Kafka Partitions: The Core Unit of Parallelism"
        edited_narr_0 = "Instead of a single monolithic queue, Kafka splits topics into distributed append-only logs."
        edited_title_1 = "Consumer Groups & Offset Commitments"
        edited_narr_1 = "Independent consumers read their assigned partitions without stepping on each other."

        plan["storyboard"][0]["title"] = edited_title_0
        plan["storyboard"][0]["narration"] = edited_narr_0
        plan["storyboard"][1]["title"] = edited_title_1
        plan["storyboard"][1]["narration"] = edited_narr_1

        # 3. Persist edits via PUT
        put_res = client.put(f"/api/projects/{proj_id}/creative/plan", json=plan)
        assert put_res.status_code == 200

        # 4. Fetch saved plan independently to verify DB persistence
        fetch_res = client.get(f"/api/projects/{proj_id}/creative/plan")
        assert fetch_res.status_code == 200
        persisted = fetch_res.json()

        assert persisted["storyboard"][0]["title"] == edited_title_0
        assert persisted["storyboard"][0]["narration"] == edited_narr_0
        assert persisted["storyboard"][1]["title"] == edited_title_1
        assert persisted["storyboard"][1]["narration"] == edited_narr_1

        # 5. Render job with use_saved_plan=True
        job_res = client.post("/api/jobs", json={
            "project_id": proj_id,
            "job_type": "video_render",
            "use_saved_plan": True,
            "plan_id": plan_id
        })
        assert job_res.status_code == 202
        job_id = job_res.json()["id"]

        for _ in range(30):
            st = client.get(f"/api/jobs/{job_id}").json()
            if st["status"] in ("completed", "failed"):
                break
            time.sleep(1)

        assert st["status"] == "completed"
        # Verify the saved plan in the project still has our edited values
        final_check = client.get(f"/api/projects/{proj_id}/creative/plan").json()
        assert final_check["storyboard"][0]["title"] == edited_title_0
        assert final_check["storyboard"][0]["narration"] == edited_narr_0
