"""A broken or rejected AI key must never stop a user from getting a video plan."""
from app.creative.director import CreativeDirector  # same module object the API uses
from app.creative.exceptions import CreativeAIError

BRIEF = {"topic": "How compound interest makes money grow", "creation_mode": "prompt_to_video",
         "target_duration_seconds": 20, "aspect_ratio": "9:16"}


def _project(client):
    return client.post("/api/projects", json={"name": "Fallback test"}).json()["project_id"]


def _boom(*a, **k):
    raise CreativeAIError("xAI Grok API error (400): Incorrect API key provided.")


def test_directions_and_plan_fall_back_when_ai_key_rejected(client, monkeypatch):
    async def fail(*a, **k):
        _boom()
    monkeypatch.setattr(CreativeDirector, "generate_creative_directions", fail)
    monkeypatch.setattr(CreativeDirector, "create_production_plan", fail)
    pid = _project(client)

    d = client.post(f"/api/projects/{pid}/creative/directions", json=BRIEF)
    assert d.status_code == 200
    assert d.headers["x-mimic-engine"] == "builtin"
    assert "key" in d.headers["x-mimic-fallback-reason"].lower()
    direction = d.json()["directions"][0]

    p = client.post(f"/api/projects/{pid}/creative/plan", json={"brief": BRIEF, "direction": direction})
    assert p.status_code == 201
    assert p.headers["x-mimic-engine"] == "builtin"
    assert p.json()["plan_id"]
    assert client.get(f"/api/projects/{pid}/creative/plan").json()["plan_id"] == p.json()["plan_id"]


def test_explicit_builtin_request_never_calls_ai(client, monkeypatch):
    async def must_not_run(*a, **k):
        raise AssertionError("AI must not be called when fallback=true")
    monkeypatch.setattr(CreativeDirector, "create_production_plan", must_not_run)
    pid = _project(client)
    p = client.post(f"/api/projects/{pid}/creative/plan?fallback=true", json={"brief": BRIEF})
    assert p.status_code == 201
    assert p.headers["x-mimic-engine"] == "builtin"
    assert "x-mimic-fallback-reason" not in p.headers
