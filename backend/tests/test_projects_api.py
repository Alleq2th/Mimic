def test_project_crud_lifecycle(client):
    # 1. Create project
    payload = {
        "name": "AI Automation Studio",
        "production_mode": "prompt_to_video",
        "aspect_ratio": "9:16",
        "resolution": "720p",
        "frame_rate": 30,
        "brand_config": {
            "primary_color": "#00F0FF",
            "accent_color": "#FFB800"
        }
    }
    create_res = client.post("/api/projects", json=payload)
    assert create_res.status_code == 201
    proj_data = create_res.json()
    project_id = proj_data["project_id"]
    assert proj_data["name"] == "AI Automation Studio"
    assert proj_data["brand_config"]["primary_color"] == "#00F0FF"

    # 2. Get project
    get_res = client.get(f"/api/projects/{project_id}")
    assert get_res.status_code == 200
    assert get_res.json()["project_id"] == project_id

    # 3. List projects
    list_res = client.get("/api/projects")
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 1

    # 4. Update project
    update_res = client.patch(f"/api/projects/{project_id}", json={"name": "Renamed AI Studio", "status": "planning"})
    assert update_res.status_code == 200
    assert update_res.json()["name"] == "Renamed AI Studio"
    assert update_res.json()["status"] == "planning"

    # 5. Delete project
    del_res = client.delete(f"/api/projects/{project_id}")
    assert del_res.status_code == 204

    # 6. Verify 404
    get_after_del = client.get(f"/api/projects/{project_id}")
    assert get_after_del.status_code == 404

def test_project_not_found(client):
    res = client.get("/api/projects/non-existent-uuid-1234")
    assert res.status_code == 404
    data = res.json()
    assert data["success"] is False
    assert "NOT_FOUND" in data["error"]["code"]


def test_invalid_project_payload(client):
    res = client.post("/api/projects", json={"name": ""})
    assert res.status_code == 422
