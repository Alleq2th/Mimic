"""Browser regressions for restoring saved projects and continuing drafts."""
from __future__ import annotations

import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import pytest

playwright_api = pytest.importorskip("playwright.sync_api")
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
PROJECT_ID = "project-context-123"
PLAN_ID = "saved-plan-456"


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


@pytest.fixture

def app_url():
    handler = lambda *args, **kwargs: QuietHandler(*args, directory=str(ROOT), **kwargs)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/index.html"
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()


def project_record():
    return {
        "project_id": PROJECT_ID,
        "name": "Context Restoration Test",
        "production_mode": "prompt_to_video",
        "status": "planning",
        "aspect_ratio": "16:9",
        "resolution": "1080p",
        "frame_rate": 30,
        "creation_date": "2026-03-01T10:00:00Z",
        "updated_at": "2026-03-01T10:00:00Z",
    }


def saved_plan():
    return {
        "plan_id": PLAN_ID,
        "creation_mode": "prompt_to_video",
        "creative_brief": {
            "topic": "Context Restoration Test",
            "prompt": "A premium product launch video",
            "creation_mode": "prompt_to_video",
        },
        "selected_direction": {
            "direction_id": "direction-1",
            "title": "Sleek reveal",
            "concept": "A cinematic product reveal",
            "visual_style": "cinematic",
        },
        "creative_direction": {
            "direction_id": "direction-1",
            "topic": "Context Restoration Test",
            "concept": "A cinematic product reveal",
            "visual_style": "cinematic",
        },
        "target_duration_seconds": 47,
        "actual_duration_seconds": 47,
        "project_settings": {"aspect_ratio": "16:9", "resolution": "1080p", "fps": 30},
        "audio_instructions": {"voice_id": "saved-voice-id", "bgm_track": "saved-bgm-track"},
        "script": {"hook": "A new perspective", "cta": "Discover more"},
        "storyboard": [
            {
                "scene_id": "scene-1",
                "title": "Opening reveal",
                "narration": "Meet the new design.",
                "duration": 5,
                "visual_prompt": "A product emerging from shadow",
            }
        ],
    }


def _launch(page_url):
    pw = sync_playwright().start()
    browser = pw.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1365, "height": 900})
    page.on("dialog", lambda dialog: dialog.accept())
    page.goto(page_url, wait_until="load")
    return pw, browser, page


def _mock_common(page, *, has_plan: bool, calls: list):
    def handle(route):
        request = route.request
        parsed = urlparse(request.url)
        path = parsed.path
        method = request.method
        if path == "/health":
            return route.fulfill(status=200, json={"version": "test"})
        if path == "/api/projects" and method == "GET":
            return route.fulfill(status=200, json=[project_record()])
        if path == f"/api/projects/{PROJECT_ID}" and method == "GET":
            return route.fulfill(status=200, json=project_record())
        if path == f"/api/projects/{PROJECT_ID}/creative/plan" and method == "GET":
            if has_plan:
                return route.fulfill(status=200, json=saved_plan())
            return route.fulfill(status=404, json={"detail": "No saved plan"})
        if path == f"/api/projects/{PROJECT_ID}/creative/directions" and method == "POST":
            calls.append((method, path, request.post_data_json))
            return route.fulfill(status=200, json={"directions": [{
                "direction_id": "direction-1",
                "title": "Sleek reveal",
                "concept": "A cinematic product reveal",
                "visual_style": "cinematic",
                "archetype": "Product showcase",
                "tone": "Premium",
                "main_visual_approach": "Studio lighting",
            }]})
        if path == f"/api/projects/{PROJECT_ID}/creative/plan/scenes/scene-1/regenerate" and method == "POST":
            calls.append((method, path, request.post_data_json))
            return route.fulfill(status=200, json={"scene_id": "scene-1", "title": "Regenerated title", "narration": "Regenerated narration.", "metaphor": "light"})
        if path == f"/api/projects/{PROJECT_ID}/creative/plan" and method in ("POST", "PUT"):
            body = request.post_data_json
            calls.append((method, path, body))
            result = body if method == "PUT" else {
                **saved_plan(),
                "plan_id": "draft-plan-789",
                "storyboard": saved_plan()["storyboard"],
                "creative_brief": body.get("brief", {}),
            }
            return route.fulfill(status=200, json=result)
        if path == "/api/jobs" and method == "POST":
            calls.append((method, path, request.post_data_json))
            return route.fulfill(status=200, json={"id": "render-job-001", "status": "queued"})
        if path == "/api/jobs/render-job-001" and method == "GET":
            return route.fulfill(status=200, json={"id": "render-job-001", "status": "completed", "progress": 100, "download_url": "/output.mp4"})
        if path.startswith("/api/"):
            calls.append((method, path, request.post_data_json if method in ("POST", "PUT", "PATCH") else None))
            return route.fulfill(status=200, json=[])
        return route.continue_()

    page.route("**/api/**", handle)


def _open_projects(page):
    page.locator('#nav-btn-projects').click()
    page.locator('.btn-open-project').wait_for(state="visible")
    page.locator('.btn-open-project').click()


def test_saved_project_retains_context_for_regeneration_save_and_render(app_url):
    calls = []
    pw, browser, page = _launch(app_url)
    try:
        _mock_common(page, has_plan=True, calls=calls)
        _open_projects(page)
        page.locator("#project-reopen-banner").wait_for(state="visible")
        assert PLAN_ID in page.locator("#project-reopen-banner").inner_text()
        assert page.locator("#guide-opt-duration").input_value() == "47"
        assert page.locator("#guide-opt-voice").input_value() == "saved-voice-id"
        assert page.locator("#guide-opt-music").input_value() == "saved-bgm-track"

        page.locator(".btn-regen-scene").click()
        page.wait_for_function("document.querySelector('.scene-edit-title').value === 'Regenerated title'")
        page.locator(".scene-edit-title").fill("Edited saved title")
        page.locator(".scene-edit-narration").fill("Edited saved narration.")
        page.locator("#guide-footer-btn-next").click()

        page.wait_for_function("document.querySelector('#guide-job-status').textContent.toLowerCase() === 'completed'")
        regen = next(c for c in calls if c[1].endswith("/scenes/scene-1/regenerate"))
        save = next(c for c in calls if c[0] == "PUT" and c[1].endswith("/creative/plan"))
        job = next(c for c in calls if c[0] == "POST" and c[1] == "/api/jobs")
        assert regen[1] == f"/api/projects/{PROJECT_ID}/creative/plan/scenes/scene-1/regenerate"
        assert save[2]["plan_id"] == PLAN_ID
        assert save[2]["storyboard"][0]["title"] == "Edited saved title"
        assert save[2]["storyboard"][0]["narration"] == "Edited saved narration."
        assert job[2]["project_id"] == PROJECT_ID
        assert job[2]["plan_id"] == PLAN_ID
    finally:
        browser.close()
        pw.stop()


def test_unfinished_draft_continues_without_duplicate_project_creation(app_url):
    calls = []
    pw, browser, page = _launch(app_url)
    try:
        _mock_common(page, has_plan=False, calls=calls)
        _open_projects(page)
        page.locator("#project-draft-modal").wait_for(state="visible")
        page.locator("#draft-continue-creation-btn").click()
        page.locator(".direction-card-option").wait_for(state="visible")
        page.locator("#guide-footer-btn-next").click()
        page.locator("#guide-footer-btn-next").click()
        page.wait_for_function("document.querySelector('.scene-edit-title') !== null")
        page.locator("#guide-footer-btn-next").click()
        page.wait_for_function("document.querySelector('#guide-job-status').textContent.toLowerCase() === 'completed'")

        directions = next(c for c in calls if c[0] == "POST" and c[1].endswith("/creative/directions"))
        plan = next(c for c in calls if c[0] == "POST" and c[1].endswith("/creative/plan"))
        save = next(c for c in calls if c[0] == "PUT" and c[1].endswith("/creative/plan"))
        job = next(c for c in calls if c[0] == "POST" and c[1] == "/api/jobs")
        assert directions[1] == f"/api/projects/{PROJECT_ID}/creative/directions"
        assert directions[2]["aspect_ratio"] == "16:9"
        assert directions[2]["creation_mode"] == "prompt_to_video"
        assert plan[1] == f"/api/projects/{PROJECT_ID}/creative/plan"
        assert save[1] == f"/api/projects/{PROJECT_ID}/creative/plan"
        assert job[2]["project_id"] == PROJECT_ID
        assert job[2]["plan_id"] == "draft-plan-789"
        assert not any(c[0] == "POST" and c[1] == "/api/projects" for c in calls)
    finally:
        browser.close()
        pw.stop()
