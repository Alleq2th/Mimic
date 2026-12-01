"""
Mimic Stage 4.1 Functional Scene Editor & Creative Controls Regression Tests.

Verifies:
1. Scene title, narration, and duration changes persist into ProductionPlanSchema via PUT.
2. Supported visual and motion changes reach the renderer instruction structure (PlanToMotionInstructionAdapter).
3. Regeneration uses the user's actual instructions and updates the targeted scene.
4. Regenerating one scene preserves other scenes and their manual edits.
5. Reopening a project restores all edited scene values.
6. Rendering uses the updated saved plan.
7. Invalid values (malformed types, invalid durations) are rejected with clear errors.
8. Root index.html and backend/static/index.html maintain byte-for-byte parity.
9. Browser-level verification with Playwright testing UI controls, expand/collapse, dirty state, chips, and save.
"""

import json
import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.app.schemas.creative import CreativeBrief, CreativeDirection
from backend.app.schemas.production_plan import ProductionPlanSchema
from backend.app.schemas.scene import SceneSchema
from backend.app.rendering.plan_adapter import PlanToMotionInstructionAdapter


def test_html_and_css_parity():
    """Requirement 8: Root and backend/static/ copies of HTML and CSS must remain byte-for-byte identical."""
    root_html = open("index.html", encoding="utf-8").read()
    static_html = open("backend/static/index.html", encoding="utf-8").read()
    assert root_html == static_html, "index.html and backend/static/index.html must be byte-for-byte identical"

    root_css = open("css/mimic-ui.css", encoding="utf-8").read()
    static_css = open("backend/static/css/mimic-ui.css", encoding="utf-8").read()
    assert root_css == static_css, "css/mimic-ui.css and backend/static/css/mimic-ui.css must be byte-for-byte identical"


def test_scene_edits_persistence_and_renderer_mapping():
    """
    Requirements 1, 2, 5 & 6:
    - Edit scene title, narration, duration, metaphor, background color, camera, transitions, typography, and object.
    - Persist to PUT /api/projects/{project_id}/creative/plan.
    - Fetch back via GET /api/projects/{project_id}/creative/plan and verify all fields preserved (Reopening test).
    - Verify that supported visual and motion changes reach PlanToMotionInstructionAdapter for rendering.
    """
    with TestClient(app) as client:
        # 1. Create a project
        p_res = client.post("/api/projects", json={"name": "Stage 4.1 Persistence Test"})
        assert p_res.status_code in (200, 201)
        p_data = p_res.json()
        project_id = p_data["project_id"]

        # 2. Generate initial plan
        brief = {
            "topic": "Cloud Security Platform",
            "target_duration_seconds": 15,
            "aspect_ratio": "9:16",
            "creation_mode": "prompt_to_video"
        }
        plan_res = client.post(f"/api/projects/{project_id}/creative/plan", json={"brief": brief})
        assert plan_res.status_code in (200, 201)
        plan = plan_res.json()
        assert len(plan["storyboard"]) >= 2

        # 3. Apply detailed scene edits
        scene0 = plan["storyboard"][0]
        scene0["title"] = "Zero Trust Shield Activated"
        scene0["narration"] = "Protect every perimeter with autonomous AI defense."
        scene0["duration"] = 6.5
        scene0["metaphor"] = "shield"
        scene0["style_instructions"] = "Hyper-detailed glowing violet barrier with isometric depth"
        scene0["background"] = {
            "type": "solid",
            "color_hex": "#120A2A",
            "grid_overlay": False
        }
        scene0["camera"] = {
            "zoom": 1.15,
            "end_zoom": 1.4,
            "pan_x": 0.1,
            "pan_y": -0.05,
            "easing": "power2.inOut",
            "parallax_enabled": True
        }
        scene0["transitions"] = {
            "transition_in": "zoom",
            "transition_out": "slide_left",
            "duration": 0.45
        }
        scene0["objects"] = [{
            "object_id": "obj_shield_1",
            "type": "metaphor",
            "shape_type": "metaphor",
            "metaphor": "shield",
            "scale": 1.35,
            "color_hex": "#7657FF",
            "entry_animation": "spring_in"
        }]
        scene0["typography"] = [{
            "text": "Zero Trust Shield Activated",
            "role": "headline",
            "font_size": 42,
            "color_hex": "#E0E7FF",
            "weight": "bold",
            "alignment": "center",
            "reveal_type": "char_reveal"
        }]

        # Update timing and save
        scene0["start_time"] = 0.0
        scene0["end_time"] = 6.5
        plan["storyboard"][1]["start_time"] = 6.5
        plan["storyboard"][1]["end_time"] = 6.5 + plan["storyboard"][1]["duration"]
        plan["actual_duration_seconds"] = 6.5 + plan["storyboard"][1]["duration"]

        save_res = client.put(f"/api/projects/{project_id}/creative/plan", json=plan)
        assert save_res.status_code == 200
        saved = save_res.json()

        # 4. Fetch back and verify exact persistence
        get_res = client.get(f"/api/projects/{project_id}/creative/plan")
        assert get_res.status_code == 200
        fetched = get_res.json()

        f_sc0 = fetched["storyboard"][0]
        assert f_sc0["title"] == "Zero Trust Shield Activated"
        assert f_sc0["narration"] == "Protect every perimeter with autonomous AI defense."
        assert f_sc0["duration"] == 6.5
        assert f_sc0["metaphor"] == "shield"
        assert f_sc0["style_instructions"] == "Hyper-detailed glowing violet barrier with isometric depth"
        assert f_sc0["background"]["color_hex"] == "#120A2A"
        assert f_sc0["background"]["grid_overlay"] is False
        assert f_sc0["camera"]["zoom"] == 1.15
        assert f_sc0["camera"]["end_zoom"] == 1.4
        assert f_sc0["camera"]["easing"] == "power2.inOut"
        assert f_sc0["transitions"]["transition_in"] == "zoom"
        assert f_sc0["transitions"]["transition_out"] == "slide_left"
        assert f_sc0["objects"][0]["metaphor"] == "shield"
        assert f_sc0["objects"][0]["scale"] == 1.35
        assert f_sc0["objects"][0]["color_hex"] == "#7657FF"
        assert f_sc0["typography"][0]["font_size"] == 42
        assert f_sc0["typography"][0]["color_hex"] == "#E0E7FF"

        # 5. Requirement 2: Trace changes to renderer adapter
        plan_obj = ProductionPlanSchema(**fetched)
        adapter = PlanToMotionInstructionAdapter()
        instructions, unsupported = adapter.convert(plan_obj)

        assert "scenes" in instructions
        instr_sc0 = instructions["scenes"][0]
        assert instr_sc0["duration"] == 6.5
        assert instr_sc0["background"]["color_hex"] == "#120A2A"
        assert instr_sc0["background"]["grid_overlay"] is False
        assert instr_sc0["camera"]["zoom"] == 1.15
        assert instr_sc0["camera"]["end_zoom"] == 1.4
        assert instr_sc0["camera"]["easing"] == "power2.inOut"
        assert instr_sc0["transitions"]["transition_in"] == "zoom"
        assert instr_sc0["transitions"]["transition_out"] == "slide_left"
        assert instr_sc0["objects"][0]["metaphor"] == "shield"
        assert instr_sc0["objects"][0]["scale"] == 1.35
        assert instr_sc0["objects"][0]["color_hex"] == "#7657FF"
        assert instr_sc0["typography"][0]["font_size"] == 42
        assert instr_sc0["typography"][0]["color_hex"] == "#E0E7FF"


def test_regeneration_uses_user_instructions_and_preserves_other_scenes():
    """
    Requirements 3 & 4:
    - Send specific user instructions to scene regeneration endpoint.
    - Confirm target scene is regenerated with instruction reflected.
    - Confirm other scenes remain intact and retain their prior edits.
    """
    with TestClient(app) as client:
        # 1. Project and plan
        p_res = client.post("/api/projects", json={"name": "Regen Test Project"})
        project_id = p_res.json()["project_id"]

        plan_res = client.post(f"/api/projects/{project_id}/creative/plan", json={
            "brief": {"topic": "Fintech App", "target_duration_seconds": 15, "creation_mode": "prompt_to_video"}
        })
        plan = plan_res.json()

        # Pre-edit Scene 1 (index 1) to ensure it stays untouched
        plan["storyboard"][1]["title"] = "Untouched Scene Two Header"
        plan["storyboard"][1]["narration"] = "This narration must never be modified by scene zero regeneration."
        save_res = client.put(f"/api/projects/{project_id}/creative/plan", json=plan)
        assert save_res.status_code == 200

        target_scene_id = plan["storyboard"][0]["scene_id"]
        custom_instruction = "Make this scene more cinematic with a rotating security shield and dramatic hook"

        # 2. Regenerate target scene with specific instructions
        regen_res = client.post(
            f"/api/projects/{project_id}/creative/plan/scenes/{target_scene_id}/regenerate",
            json={
                "instructions": custom_instruction,
                "metaphor_override": "shield"
            }
        )
        assert regen_res.status_code == 200
        regen_scene = regen_res.json()

        # Verify custom instruction applied
        assert regen_scene["scene_id"] == target_scene_id
        assert regen_scene["metaphor"] == "shield"
        assert custom_instruction in regen_scene["narration"]

        # 3. Requirement 4: Verify full plan on server still has untouched scene 1
        get_plan = client.get(f"/api/projects/{project_id}/creative/plan").json()
        assert get_plan["storyboard"][0]["scene_id"] == target_scene_id
        assert get_plan["storyboard"][0]["metaphor"] == "shield"
        assert get_plan["storyboard"][1]["title"] == "Untouched Scene Two Header"
        assert get_plan["storyboard"][1]["narration"] == "This narration must never be modified by scene zero regeneration."


def test_invalid_plan_validation():
    """
    Requirement 7:
    - Attempting to submit non-dict, non-list, or invalid types to plan endpoint is rejected with 422.
    """
    with TestClient(app) as client:
        p_res = client.post("/api/projects", json={"name": "Validation Test"})
        project_id = p_res.json()["project_id"]

        # 1. Non-list storyboard
        res1 = client.put(f"/api/projects/{project_id}/creative/plan", json={"storyboard": "invalid_string"})
        assert res1.status_code == 422

        # 2. Non-numeric duration
        plan_res = client.post(f"/api/projects/{project_id}/creative/plan", json={
            "brief": {"topic": "Validation", "target_duration_seconds": 10}
        })
        plan = plan_res.json()
        plan["storyboard"][0]["duration"] = "not_a_valid_number"
        res2 = client.put(f"/api/projects/{project_id}/creative/plan", json=plan)
        assert res2.status_code == 422


@pytest.mark.anyio
async def test_browser_scene_editor_flow():
    """
    Requirements 4, 5, 6 & UI Controls:
    Exercises browser-level scene editing:
    - Open project from projects workspace into Step 3.
    - Expand all / Collapse all scene drawers.
    - Edit title, narration, duration, background color, camera, transitions.
    - Dirty state badge and card indicator.
    - Save plan via toolbar button.
    - Chip selection populates instruction field.
    - Regenerate scene updates target card.
    """
    from playwright.async_api import async_playwright

    plan_mock = {
        "plan_id": "plan_stage4_1_test",
        "project_id": "proj_stage4_1_test",
        "target_duration_seconds": 12.0,
        "actual_duration_seconds": 12.0,
        "creation_mode": "prompt_to_video",
        "script": {
            "hook": "Stop losing sleep over server outages.",
            "cta": "Deploy Mimic cloud monitoring today."
        },
        "storyboard": [
            {
                "scene_id": "sc_01",
                "index": 0,
                "title": "Initial Outage Alert",
                "narration": "Servers crash without warning.",
                "duration": 6.0,
                "start_time": 0.0,
                "end_time": 6.0,
                "metaphor": "server",
                "narrative_beat": "hook",
                "background": {"type": "solid", "color_hex": "#080B10", "grid_overlay": True},
                "camera": {"zoom": 1.0, "end_zoom": 1.1, "pan_x": 0.0, "pan_y": 0.0, "easing": "power2.inOut"},
                "transitions": {"transition_in": "fade", "transition_out": "fade", "duration": 0.3},
                "objects": [{"object_id": "obj_1", "type": "metaphor", "shape_type": "metaphor", "metaphor": "server", "scale": 1.0, "color_hex": "#7657FF"}],
                "typography": [{"text": "Initial Outage Alert", "role": "headline", "font_size": 36, "color_hex": "#FFFFFF", "weight": "bold", "alignment": "center"}]
            },
            {
                "scene_id": "sc_02",
                "index": 1,
                "title": "Instant Autonomous Recovery",
                "narration": "Mimic heals your cluster instantly.",
                "duration": 6.0,
                "start_time": 6.0,
                "end_time": 12.0,
                "metaphor": "shield",
                "narrative_beat": "call_to_action",
                "background": {"type": "solid", "color_hex": "#080B10", "grid_overlay": True},
                "camera": {"zoom": 1.0, "end_zoom": 1.1, "pan_x": 0.0, "pan_y": 0.0, "easing": "power2.inOut"},
                "transitions": {"transition_in": "fade", "transition_out": "fade", "duration": 0.3},
                "objects": [{"object_id": "obj_2", "type": "metaphor", "shape_type": "metaphor", "metaphor": "shield", "scale": 1.0, "color_hex": "#7657FF"}],
                "typography": [{"text": "Instant Autonomous Recovery", "role": "headline", "font_size": 36, "color_hex": "#FFFFFF", "weight": "bold", "alignment": "center"}]
            }
        ]
    }

    project_mock = {
        "project_id": "proj_stage4_1_test",
        "name": "Cloud SRE Monitor",
        "status": "planning",
        "aspect_ratio": "9:16",
        "resolution": "720p",
        "frame_rate": 30,
        "production_mode": "prompt_to_video",
        "creation_date": "2026-12-01T10:00:00Z"
    }

    persisted_plan = None
    regen_instructions_sent = None

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1280, "height": 900})

        # Mock API routes
        async def handle_route(route):
            nonlocal persisted_plan, regen_instructions_sent
            url = route.request.url
            method = route.request.method

            if url.endswith("/api/projects/proj_stage4_1_test") and method == "GET":
                await route.fulfill(status=200, content_type="application/json", body=json.dumps(project_mock))
            elif url.endswith("/api/projects/proj_stage4_1_test/creative/plan") and method == "GET":
                plan_to_return = persisted_plan or plan_mock
                await route.fulfill(status=200, content_type="application/json", body=json.dumps(plan_to_return))
            elif url.endswith("/api/projects/proj_stage4_1_test/creative/plan") and method == "PUT":
                post_data = json.loads(route.request.post_data)
                persisted_plan = post_data
                await route.fulfill(status=200, content_type="application/json", body=json.dumps(post_data))
            elif "/creative/plan/scenes/sc_01/regenerate" in url and method == "POST":
                post_data = json.loads(route.request.post_data)
                regen_instructions_sent = post_data.get("instructions")
                updated_sc0 = dict(plan_mock["storyboard"][0])
                updated_sc0["title"] = "AI Sentinel Activated"
                updated_sc0["narration"] = f"Regenerated: {regen_instructions_sent}"
                updated_sc0["metaphor"] = "terminal"
                await route.fulfill(status=200, content_type="application/json", body=json.dumps(updated_sc0))
            elif "/api/projects" in url and method == "GET":
                await route.fulfill(status=200, content_type="application/json", body=json.dumps([project_mock]))
            else:
                await route.fulfill(status=200, content_type="application/json", body=json.dumps({}))

        await page.route("**/api/**", handle_route)

        import os
        index_path = f"file://{os.path.abspath('index.html')}"
        await page.goto(index_path, wait_until="load")

        # 1. Navigate to projects and click Open Project
        await page.click("#nav-btn-projects")
        await page.wait_for_selector(".btn-open-project")
        await page.click(".btn-open-project")

        # Wait for the storyboard editor cards to render
        await page.wait_for_selector(".scene-editor-card")

        # 2. Verify 2 scene cards rendered
        cards = await page.query_selector_all(".scene-editor-card")
        assert len(cards) == 2

        # 3. Test Expand All button
        await page.click("#btn-expand-all-scenes")
        drawers = await page.query_selector_all(".scene-editor-drawer")
        for d in drawers:
            is_visible = await d.is_visible()
            assert is_visible, "Scene drawer should be visible after Expand All"

        # 4. Edit Scene 1 values: title, narration, duration
        title_inp = await cards[0].query_selector(".scene-edit-title")
        await title_inp.fill("Cyber Sentinel Online")

        narr_inp = await cards[0].query_selector(".scene-edit-narration")
        await narr_inp.fill("Continuous automated surveillance across all services.")

        dur_inp = await cards[0].query_selector(".scene-edit-duration")
        await dur_inp.fill("7.5")
        await dur_inp.dispatch_event("input")
        await dur_inp.dispatch_event("change")

        # Verify dirty indicator appears
        dirty_pill = await cards[0].query_selector(".scene-unsaved-pill")
        assert await dirty_pill.is_visible()
        badge_text = await page.text_content("#storyboard-unsaved-badge")
        assert "unsaved" in badge_text.lower()

        # 5. Click chip to populate regeneration prompt
        chip = await cards[0].query_selector(".scene-chip[data-prompt*='cinematic']")
        await chip.click()
        regen_inp = await cards[0].query_selector(".scene-regen-instruction")
        val = await regen_inp.input_value()
        assert "cinematic" in val.lower()

        # 6. Test Save Plan Changes button
        await page.click("#btn-save-storyboard-plan")
        await page.wait_for_timeout(300)

        assert persisted_plan is not None
        assert persisted_plan["storyboard"][0]["title"] == "Cyber Sentinel Online"
        assert persisted_plan["storyboard"][0]["narration"] == "Continuous automated surveillance across all services."
        assert persisted_plan["storyboard"][0]["duration"] == 7.5

        # 7. Test Scene Regeneration
        regen_btn = await cards[0].query_selector(".btn-regen-scene")
        await regen_btn.click()
        await page.wait_for_timeout(400)

        assert regen_instructions_sent is not None
        assert "cinematic" in regen_instructions_sent.lower()
        new_title = await title_inp.input_value()
        assert new_title == "AI Sentinel Activated"

        await browser.close()
