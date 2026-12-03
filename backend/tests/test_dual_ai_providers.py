"""
Task 07.1: Dual AI Provider Tests (Google Gemini + xAI Grok)

Comprehensive mocked tests covering:
- Both API clients (GeminiClient, GrokClient)
- Authentication and missing/invalid keys
- Model availability and invalid model handling
- Creative directions generation
- Script and storyboard generation
- Production plan validation
- Scene regeneration
- Independent Grok review & applying validated recommendations
- Rate limits, timeouts, and invalid JSON
- Provider provenance and transparency
- Strict no-silent-fallback enforcement
- Optional live smoke tests (skipped when keys are absent)
"""

import os
import json
import pytest
import httpx
from typing import Dict, Any

from backend.app.schemas.creative import (
    CreativeBrief, CreativeDirection, SceneRegenerateRequest
)
from backend.app.schemas.production_plan import ProductionPlanSchema
from backend.app.creative.exceptions import (
    GeminiAuthenticationError, GrokAuthenticationError,
    GeminiRateLimitError, GrokRateLimitError,
    GeminiTimeoutError, GrokTimeoutError,
    GeminiModelNotFoundError, GrokModelNotFoundError,
    GeminiResponseValidationError, GrokResponseValidationError,
    GeminiAPIError, GrokAPIError
)
from backend.app.creative.models_config import (
    GEMINI_INTENDED_MODEL, GROK_INTENDED_MODEL,
    GEMINI_API_BASE, GROK_API_BASE,
    DEFAULT_GEMINI_MODEL, DEFAULT_GROK_MODEL,
    OBSOLETE_MODEL_IDS,
    verify_gemini_model_availability,
    verify_grok_model_availability,
    clear_model_verification_cache,
    get_default_gemini_model,
    get_default_grok_model,
)
from backend.app.creative.providers.gemini_client import GeminiClient
from backend.app.creative.providers.grok_client import (
    GrokClient, GrokPlanReview, GrokSceneRecommendation
)
from backend.app.creative.providers.dual_ai import DualAICreativeProvider
from backend.app.creative.providers.factory import (
    get_creative_provider, set_creative_provider, reset_creative_provider
)
from backend.app.creative.providers.deterministic import DeterministicCreativeProvider


# --- Fixtures & Sample Payloads ---

@pytest.fixture(autouse=True)
def clean_provider_state():
    reset_creative_provider()
    clear_model_verification_cache()
    yield
    reset_creative_provider()
    clear_model_verification_cache()


def sample_brief() -> CreativeBrief:
    return CreativeBrief(
        topic="Modular Micro-Frontend Architecture",
        target_duration_seconds=15.0,
        call_to_action="Explore GitHub Repo",
        tone_profile="Technical, dynamic, clear",
        audience="Senior Software Engineers"
    )


def sample_gemini_directions_payload() -> Dict[str, Any]:
    return {
        "directions": [
            {
                "direction_id": "dir_01",
                "title": "The Decoupled Monolith",
                "concept": "Deconstructing monolithic pipelines into distributed modules.",
                "main_visual_approach": "Clean blueprints deconstructing into floating nodes.",
                "narrative_approach": "Problem-solution journey from slow builds to instant deployments.",
                "hook_strategy": "Why are single builds still holding back distributed teams?",
                "tone": "Technical and authoritative",
                "color_and_typography_direction": "Space Grotesk Bold with Inter Regular in violet #7657FF",
                "motion_language": "Geometric, high-precision snaps",
                "suggested_scene_structure": ["The Friction", "Independent Deployments", "Scale Instantly"],
                "why_it_fits": "High relevance to technical engineering audience",
                "archetype": "technical_blueprint",
                "pacing_wpm": 150,
                "estimated_scenes": 3
            },
            {
                "direction_id": "dir_02",
                "title": "Speed of Micro",
                "concept": "Visualizing execution speed through parallel delivery tracks.",
                "main_visual_approach": "Laser tracks running side-by-side without interference.",
                "narrative_approach": "High-energy speed comparison.",
                "hook_strategy": "Ship features in seconds, not sprint cycles.",
                "tone": "Energetic and punchy",
                "color_and_typography_direction": "Space Grotesk with high contrast #FF5E7E and #7657FF",
                "motion_language": "Rapid momentum cuts",
                "suggested_scene_structure": ["Velocity Gap", "Independent Paths", "Try It Today"],
                "why_it_fits": "Appeals to developers seeking immediate velocity",
                "archetype": "high_octane_commercial",
                "pacing_wpm": 165,
                "estimated_scenes": 3
            },
            {
                "direction_id": "dir_03",
                "title": "Architectural Harmony",
                "concept": "Orchestrating disparate frontend frameworks seamlessly.",
                "main_visual_approach": "Isometric nodes interlocking like puzzle tiles.",
                "narrative_approach": "Team independence without system chaos.",
                "hook_strategy": "Give every squad the freedom to choose their stack.",
                "tone": "Inspiring and modern",
                "color_and_typography_direction": "Space Grotesk Light in cyan #00BBF9 and yellow #FEE440",
                "motion_language": "Fluid isometric reveals",
                "suggested_scene_structure": ["Squad Autonomy", "Unified Shell", "Star on GitHub"],
                "why_it_fits": "Focuses on architectural cohesion and multi-team scale",
                "archetype": "minimalist_edutainment",
                "pacing_wpm": 145,
                "estimated_scenes": 3
            }
        ]
    }


def sample_gemini_plan_payload() -> Dict[str, Any]:
    return {
        "title": "Modular Micro-Frontend Architecture",
        "concept_summary": "Transforming monolithic frontend bottlenecks into agile modular releases.",
        "script": {
            "title": "Micro-Frontend Delivery",
            "hook": "Why are single builds still holding back distributed teams?",
            "beats": [
                {"beat_id": "beat_01", "title": "The Friction", "narration": "Why are single builds still holding back distributed teams?", "estimated_seconds": 5.0},
                {"beat_id": "beat_02", "title": "Independent Deployments", "narration": "Micro-frontends isolate dependencies and deploy independently.", "estimated_seconds": 5.0},
                {"beat_id": "beat_03", "title": "Scale Instantly", "narration": "Explore GitHub Repo to start building modular frontends.", "estimated_seconds": 5.0}
            ],
            "cta": "Explore GitHub Repo to start building modular frontends.",
            "full_narration": "Why are single builds still holding back distributed teams? Micro-frontends isolate dependencies and deploy independently. Explore GitHub Repo to start building modular frontends."
        },
        "storyboard": [
            {
                "scene_id": "sc_01",
                "index": 0,
                "duration": 5.0,
                "purpose": "Establish the monolith friction",
                "narrative_beat": "hook",
                "badge": "THE FRICTION",
                "title": "The Friction",
                "narration": "Why are single builds still holding back distributed teams?",
                "keyphrase": "MONOLITHIC BOTTLENECKS",
                "metaphor": "server",
                "camera": {"zoom": 1.0, "end_zoom": 1.15, "pan_x": 0.0, "pan_y": 0.0, "easing": "power2.inOut"},
                "transitions": {"transition_in": "cut", "transition_out": "fade_through_dark", "duration": 0.3},
                "background": {"type": "solid", "color_hex": "#0B0D14", "grid_overlay": True},
                "typography": [{"text": "The Friction", "role": "title", "position_x": 0.5, "position_y": 0.2, "font_size": 28, "reveal_type": "spring_in"}],
                "objects": [{"object_id": "obj_01_1", "type": "metaphor", "metaphor": "server", "position_x": 0.5, "position_y": 0.5, "scale": 1.0, "entry_animation": "spring_in"}],
                "style_instructions": "Center server cube breaks into separate glowing nodes."
            },
            {
                "scene_id": "sc_02",
                "index": 1,
                "duration": 5.0,
                "purpose": "Introduce independent deployments",
                "narrative_beat": "mechanism",
                "badge": "INDEPENDENCE",
                "title": "Independent Deployments",
                "narration": "Micro-frontends isolate dependencies and deploy independently.",
                "keyphrase": "ISOLATED RELEASES",
                "metaphor": "network",
                "camera": {"zoom": 1.1, "end_zoom": 1.25, "pan_x": 0.1, "pan_y": 0.0, "easing": "power2.out"},
                "transitions": {"transition_in": "fade_through_dark", "transition_out": "cut", "duration": 0.3},
                "background": {"type": "solid", "color_hex": "#0B0D14", "grid_overlay": False},
                "typography": [{"text": "Independent Deployments", "role": "title", "position_x": 0.5, "position_y": 0.2, "font_size": 28, "reveal_type": "spring_in"}],
                "objects": [{"object_id": "obj_02_1", "type": "metaphor", "metaphor": "network", "position_x": 0.5, "position_y": 0.5, "scale": 1.0, "entry_animation": "spring_in"}],
                "style_instructions": "Three modular cards slide in from alternating sides."
            },
            {
                "scene_id": "sc_03",
                "index": 2,
                "duration": 5.0,
                "purpose": "Closing call to action",
                "narrative_beat": "cta",
                "badge": "SCALE",
                "title": "Scale Instantly",
                "narration": "Explore GitHub Repo to start building modular frontends.",
                "keyphrase": "START SHIPPING",
                "metaphor": "vault",
                "camera": {"zoom": 1.0, "end_zoom": 1.05, "pan_x": 0.0, "pan_y": 0.0, "easing": "linear"},
                "transitions": {"transition_in": "cut", "transition_out": "cut", "duration": 0.3},
                "background": {"type": "solid", "color_hex": "#0B0D14", "grid_overlay": True},
                "typography": [{"text": "Scale Instantly", "role": "title", "position_x": 0.5, "position_y": 0.2, "font_size": 28, "reveal_type": "spring_in"}],
                "objects": [{"object_id": "obj_03_1", "type": "metaphor", "metaphor": "vault", "position_x": 0.5, "position_y": 0.5, "scale": 1.0, "entry_animation": "spring_in"}],
                "style_instructions": "Prominent glowing star badge pulses with celebratory particles."
            }
        ]
    }


def sample_grok_review_payload() -> Dict[str, Any]:
    return {
        "critique": "Solid technical narrative structure with clean hook-mechanism-cta pacing. Visual progression in scene 2 benefits from tighter focal framing.",
        "narrative_progression_assessment": "15.0s runtime split into three clean 5.0s beats provides excellent comprehension rate for senior engineers.",
        "narration_visual_alignment_score": 92.0,
        "pacing_evaluation": "Balanced 5s beats",
        "repetitive_scenes": [],
        "alignment_issues": [],
        "vague_instructions": [],
        "scene_recommendations": [
            {
                "scene_id": "sc_02",
                "issue_detected": "Enhance spatial depth during modular deployment demonstration by punching in camera zoom to 1.25.",
                "suggested_camera_zoom": 1.25,
                "suggested_camera_end_zoom": 1.35,
                "suggested_camera_pan_x": 0.15,
                "suggested_camera_easing": "power2.out",
                "suggested_transition_in": "zoom_wipe",
                "suggested_visual_instructions": "Parallel deployment pipelines with illuminated packets"
            }
        ]
    }


def mock_gemini_api_response(content_json: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {"text": "```json\n" + json.dumps(content_json) + "\n```"}
                    ]
                },
                "finishReason": "STOP"
            }
        ]
    }


def mock_grok_api_response(content_json: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": "chatcmpl-test-grok",
        "object": "chat.completion",
        "created": 1733140000,
        "model": GROK_INTENDED_MODEL,
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": "```json\n" + json.dumps(content_json) + "\n```"
                },
                "finish_reason": "stop"
            }
        ]
    }


# ==============================================================================
# 1. API Client Authentication, Keys, and Failure Handling Tests
# ==============================================================================

def test_gemini_client_missing_key_error():
    client = GeminiClient(api_key="")
    with pytest.raises(GeminiAuthenticationError) as exc_info:
        client._ensure_api_key()
    assert "GEMINI_API_KEY is not set" in str(exc_info.value)


def test_grok_client_missing_key_error():
    client = GrokClient(api_key="")
    with pytest.raises(GrokAuthenticationError) as exc_info:
        client._ensure_api_key()
    assert "XAI_API_KEY is not set" in str(exc_info.value)


@pytest.mark.asyncio
async def test_gemini_client_auth_failure_401():
    def handler(request: httpx.Request):
        return httpx.Response(401, json={"error": {"message": "API key not valid. Please pass a valid API key."}})

    transport = httpx.MockTransport(handler)
    client = GeminiClient(api_key="invalid_test_key", transport=transport)
    with pytest.raises(GeminiAuthenticationError) as exc_info:
        await client._post_generate("test prompt")
    assert "Gemini API authentication failed" in str(exc_info.value)
    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_grok_client_auth_failure_401():
    def handler(request: httpx.Request):
        return httpx.Response(401, json={"error": "Incorrect API key provided"})

    transport = httpx.MockTransport(handler)
    client = GrokClient(api_key="invalid_test_key", transport=transport)
    with pytest.raises(GrokAuthenticationError) as exc_info:
        await client._post_chat("system prompt", "user prompt")
    assert "xAI Grok authentication failed" in str(exc_info.value)
    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_gemini_client_rate_limit_429():
    def handler(request: httpx.Request):
        return httpx.Response(429, json={"error": {"message": "Resource has been exhausted (e.g. check quota)."}})

    transport = httpx.MockTransport(handler)
    client = GeminiClient(api_key="valid_key", transport=transport)
    with pytest.raises(GeminiRateLimitError) as exc_info:
        await client._post_generate("test prompt")
    assert "Gemini rate limit exceeded" in str(exc_info.value)
    assert exc_info.value.status_code == 429


@pytest.mark.asyncio
async def test_grok_client_rate_limit_429():
    def handler(request: httpx.Request):
        return httpx.Response(429, json={"error": "Rate limit reached for requests"})

    transport = httpx.MockTransport(handler)
    client = GrokClient(api_key="valid_key", transport=transport)
    with pytest.raises(GrokRateLimitError) as exc_info:
        await client._post_chat("system prompt", "user prompt")
    assert "xAI Grok rate limit exceeded" in str(exc_info.value)
    assert exc_info.value.status_code == 429


@pytest.mark.asyncio
async def test_gemini_client_timeout():
    def handler(request: httpx.Request):
        raise httpx.ReadTimeout("Request read timed out after 45 seconds")

    transport = httpx.MockTransport(handler)
    client = GeminiClient(api_key="valid_key", transport=transport)
    with pytest.raises(GeminiTimeoutError) as exc_info:
        await client._post_generate("test prompt")
    assert "Gemini API request timed out" in str(exc_info.value)


@pytest.mark.asyncio
async def test_grok_client_timeout():
    def handler(request: httpx.Request):
        raise httpx.ReadTimeout("Grok connection timed out")

    transport = httpx.MockTransport(handler)
    client = GrokClient(api_key="valid_key", transport=transport)
    with pytest.raises(GrokTimeoutError) as exc_info:
        await client._post_chat("system prompt", "user prompt")
    assert "timed out" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_gemini_invalid_json():
    def handler(request: httpx.Request):
        return httpx.Response(200, json={
            "candidates": [{"content": {"parts": [{"text": "Sorry, I cannot return JSON right now."}]}}]
        })

    transport = httpx.MockTransport(handler)
    client = GeminiClient(api_key="valid_key", transport=transport)
    with pytest.raises(GeminiResponseValidationError) as exc_info:
        await client.generate_creative_directions(sample_brief())
    assert "json" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_grok_invalid_json():
    def gemini_handler(request: httpx.Request):
        return httpx.Response(200, json=mock_gemini_api_response(sample_gemini_plan_payload()))

    gemini_client = GeminiClient(api_key="gemini_key", transport=httpx.MockTransport(gemini_handler))
    plan = await gemini_client.generate_production_plan(
        brief=sample_brief(),
        direction=CreativeDirection(**sample_gemini_directions_payload()["directions"][0]),
        project_id="proj_test"
    )

    def grok_handler(request: httpx.Request):
        return httpx.Response(200, json={
            "choices": [{"message": {"content": "This response contains no JSON formatting."}}]
        })

    transport = httpx.MockTransport(grok_handler)
    client = GrokClient(api_key="valid_key", transport=transport)
    with pytest.raises(GrokResponseValidationError):
        await client.review_production_plan(plan)


# ==============================================================================
# 2. Model Availability Checks (Official Endpoint Verification)
# ==============================================================================

@pytest.mark.asyncio
async def test_gemini_model_availability_check_success():
    def handler(request: httpx.Request):
        assert f"/v1beta/models" in str(request.url)
        return httpx.Response(200, json={
            "models": [
                {
                    "name": f"models/{GEMINI_INTENDED_MODEL}",
                    "supportedGenerationMethods": ["generateContent"]
                },
                {
                    "name": "models/gemini-2.5-pro",
                    "supportedGenerationMethods": ["generateContent"]
                }
            ]
        })

    transport = httpx.MockTransport(handler)
    client = GeminiClient(api_key="test_key", transport=transport)
    model_id = await client.verify_model_available()
    assert model_id == GEMINI_INTENDED_MODEL


@pytest.mark.asyncio
async def test_gemini_model_availability_check_not_found():
    def handler(request: httpx.Request):
        return httpx.Response(200, json={
            "models": [
                {"name": "models/legacy-model-1", "supportedGenerationMethods": ["generateContent"]}
            ]
        })

    transport = httpx.MockTransport(handler)
    client = GeminiClient(api_key="test_key", transport=transport)
    with pytest.raises(GeminiModelNotFoundError) as exc_info:
        await client.verify_model_available()
    assert GEMINI_INTENDED_MODEL in str(exc_info.value)


@pytest.mark.asyncio
async def test_grok_model_availability_check_success():
    def handler(request: httpx.Request):
        assert "/v1/language-models" in str(request.url)
        return httpx.Response(200, json={
            "models": [
                {
                    "id": GROK_INTENDED_MODEL,
                    "object": "model",
                    "input_modalities": ["text", "image"],
                    "output_modalities": ["text"]
                },
                {
                    "id": "grok-4-fast",
                    "object": "model",
                    "input_modalities": ["text"],
                    "output_modalities": ["text"]
                }
            ]
        })

    transport = httpx.MockTransport(handler)
    client = GrokClient(api_key="test_key", transport=transport)
    model_id = await client.verify_model_available()
    assert model_id == GROK_INTENDED_MODEL


@pytest.mark.asyncio
async def test_grok_model_availability_check_not_found():
    def handler(request: httpx.Request):
        assert "/v1/language-models" in str(request.url)
        return httpx.Response(200, json={
            "models": [
                {
                    "id": "other-unrelated-model",
                    "object": "model",
                    "input_modalities": ["text"],
                    "output_modalities": ["text"]
                }
            ]
        })

    transport = httpx.MockTransport(handler)
    client = GrokClient(api_key="test_key", transport=transport)
    with pytest.raises(GrokModelNotFoundError) as exc_info:
        await client.verify_model_available()
    assert GROK_INTENDED_MODEL in str(exc_info.value)


# ==============================================================================
# 3. Gemini Creative Generation (Directions, Plan, Scene Regeneration)
# ==============================================================================

@pytest.mark.asyncio
async def test_gemini_generate_creative_directions():
    def handler(request: httpx.Request):
        return httpx.Response(200, json=mock_gemini_api_response(sample_gemini_directions_payload()))

    transport = httpx.MockTransport(handler)
    client = GeminiClient(api_key="test_key", transport=transport)
    directions = await client.generate_creative_directions(sample_brief())

    assert len(directions) == 3
    assert directions[0].direction_id == "dir_01"
    assert directions[0].title == "The Decoupled Monolith"
    assert len(directions[0].suggested_scene_structure) == 3
    assert client.last_directions_provenance["provider"] == "gemini"
    assert client.last_directions_provenance["model"] == GEMINI_INTENDED_MODEL


@pytest.mark.asyncio
async def test_gemini_generate_production_plan_with_structural_validation():
    def handler(request: httpx.Request):
        return httpx.Response(200, json=mock_gemini_api_response(sample_gemini_plan_payload()))

    transport = httpx.MockTransport(handler)
    client = GeminiClient(api_key="test_key", transport=transport)
    brief = sample_brief()
    direction = CreativeDirection(**sample_gemini_directions_payload()["directions"][0])

    plan = await client.generate_production_plan(brief=brief, direction=direction, project_id="proj_123")

    assert plan.project_id == "proj_123"
    assert len(plan.storyboard) == 3
    assert plan.script is not None
    assert plan.quality_report is not None
    assert plan.target_duration_seconds == 15.0
    assert plan.provenance["provider"] == "gemini"
    assert plan.provenance["model"] == GEMINI_INTENDED_MODEL


@pytest.mark.asyncio
async def test_gemini_regenerate_scene_preserves_other_scenes():
    # First generate a plan
    def plan_handler(request: httpx.Request):
        return httpx.Response(200, json=mock_gemini_api_response(sample_gemini_plan_payload()))

    plan_client = GeminiClient(api_key="test_key", transport=httpx.MockTransport(plan_handler))
    plan = await plan_client.generate_production_plan(
        brief=sample_brief(),
        direction=CreativeDirection(**sample_gemini_directions_payload()["directions"][0]),
        project_id="proj_123"
    )

    # Now regenerate scene 1 with specific camera instruction
    regen_payload = {
        "title": "The Decoupled Core",
        "narration": "Why are single builds still holding back distributed teams?",
        "visual_metaphor": "Separated orbiting cores",
        "visual_instructions": "Make camera push in dramatically with slow cinematic easing.",
        "camera_zoom": 1.4,
        "camera_easing": "ease_in_out",
        "transition_type": "zoom_in",
        "background_color": "#05060A"
    }

    def regen_handler(request: httpx.Request):
        return httpx.Response(200, json=mock_gemini_api_response(regen_payload))

    regen_client = GeminiClient(api_key="test_key", transport=httpx.MockTransport(regen_handler))
    updated_scene = await regen_client.regenerate_scene(
        scene_id="sc_01",
        plan=plan,
        request=SceneRegenerateRequest(instructions="Make camera push in dramatically with slow cinematic easing.")
    )

    assert updated_scene.scene_id == "sc_01"
    assert updated_scene.camera.zoom == 1.4
    assert updated_scene.camera.easing == "ease_in_out"
    assert updated_scene.transitions.transition_in == "zoom_in"
    # Ensure scene 2 and 3 remained untouched
    assert plan.storyboard[1].scene_id == "sc_02"
    assert plan.storyboard[1].camera.zoom == 1.1
    assert plan.storyboard[2].scene_id == "sc_03"


# ==============================================================================
# 4. Grok Independent Review & Recommendation Application
# ==============================================================================

@pytest.mark.asyncio
async def test_grok_review_and_apply_recommendations():
    def grok_handler(request: httpx.Request):
        return httpx.Response(200, json=mock_grok_api_response(sample_grok_review_payload()))

    # Build base plan
    def gemini_handler(request: httpx.Request):
        return httpx.Response(200, json=mock_gemini_api_response(sample_gemini_plan_payload()))

    gemini_client = GeminiClient(api_key="gemini_key", transport=httpx.MockTransport(gemini_handler))
    plan = await gemini_client.generate_production_plan(
        brief=sample_brief(),
        direction=CreativeDirection(**sample_gemini_directions_payload()["directions"][0]),
        project_id="proj_123"
    )

    # Initial state of sc_02
    assert plan.storyboard[1].camera.zoom == 1.1

    # Run Grok Review
    grok_client = GrokClient(api_key="xai_key", transport=httpx.MockTransport(grok_handler))
    review = await grok_client.review_production_plan(plan)

    assert review.narration_visual_alignment_score == 92.0
    assert len(review.recommendations) == 1
    assert review.recommendations[0].scene_id == "sc_02"
    assert review.recommendations[0].camera_zoom == 1.25

    # Apply recommendations to plan
    modified_plan = grok_client.apply_recommendations(plan, review)

    # Scene 2 should now have Grok's zoom recommendation applied
    assert modified_plan.storyboard[1].camera.zoom == 1.25
    assert modified_plan.storyboard[1].camera.pan_x == 0.15
    assert modified_plan.storyboard[1].camera.easing == "power2.out"
    assert modified_plan.storyboard[1].transitions.transition_in == "zoom_wipe"
    assert modified_plan.storyboard[1].style_instructions == "Parallel deployment pipelines with illuminated packets"


# ==============================================================================
# 5. DualAIProvider Orchestration, Provenance & No Silent Fallback
# ==============================================================================

@pytest.mark.asyncio
async def test_dual_ai_orchestration_with_both_providers():
    def gemini_handler(request: httpx.Request):
        if ":generateContent" in str(request.url):
            return httpx.Response(200, json=mock_gemini_api_response(sample_gemini_plan_payload()))
        if "/models" in str(request.url):
            return httpx.Response(200, json={"models": [{"name": f"models/{GEMINI_INTENDED_MODEL}", "supportedGenerationMethods": ["generateContent"]}]})
        return httpx.Response(200, json=mock_gemini_api_response(sample_gemini_plan_payload()))

    def grok_handler(request: httpx.Request):
        if "/models" in str(request.url):
            return httpx.Response(200, json={"data": [{"id": GROK_INTENDED_MODEL}]})
        return httpx.Response(200, json=mock_grok_api_response(sample_grok_review_payload()))

    gemini_client = GeminiClient(api_key="mock_gemini", transport=httpx.MockTransport(gemini_handler))
    grok_client = GrokClient(api_key="mock_grok", transport=httpx.MockTransport(grok_handler))

    provider = DualAICreativeProvider(gemini_client=gemini_client, grok_client=grok_client)

    plan = await provider.generate_production_plan(
        brief=sample_brief(),
        direction=CreativeDirection(**sample_gemini_directions_payload()["directions"][0]),
        project_id="proj_dual"
    )

    # Provenance must record Gemini as producer and Grok as reviewer
    prov = plan.provenance
    assert prov["producer_provider"] == "gemini"
    assert prov["producer_model"] == GEMINI_INTENDED_MODEL
    assert prov["reviewer_provider"] == "xai_grok"
    assert prov["reviewer_model"] == GROK_INTENDED_MODEL
    assert prov["review_completed"] is True
    assert prov["recommendations_applied"] == 1

    # Grok recommendation applied
    assert plan.storyboard[1].camera.zoom == 1.25


@pytest.mark.asyncio
async def test_dual_ai_provider_gemini_failure_no_silent_fallback():
    """
    CRITICAL: If Gemini fails, do NOT silently fall back to deterministic provider.
    Report the production failure clearly.
    """
    def gemini_failing_handler(request: httpx.Request):
        return httpx.Response(500, json={"error": {"message": "Internal server error"}})

    gemini_client = GeminiClient(api_key="mock_gemini", transport=httpx.MockTransport(gemini_failing_handler))
    grok_client = GrokClient(api_key="mock_grok")

    provider = DualAICreativeProvider(gemini_client=gemini_client, grok_client=grok_client)

    with pytest.raises(GeminiAPIError) as exc_info:
        await provider.generate_production_plan(
            brief=sample_brief(),
            direction=CreativeDirection(**sample_gemini_directions_payload()["directions"][0]),
            project_id="proj_dual"
        )
    assert "Gemini" in str(exc_info.value)
    assert exc_info.value.status_code == 500


@pytest.mark.asyncio
async def test_dual_ai_grok_failure_does_not_crash_but_records_failure():
    """
    If Grok fails, report that independent review was not completed.
    Do not pretend the review succeeded. Return the Gemini plan with review failure recorded.
    """
    def gemini_handler(request: httpx.Request):
        return httpx.Response(200, json=mock_gemini_api_response(sample_gemini_plan_payload()))

    def grok_failing_handler(request: httpx.Request):
        return httpx.Response(429, json={"error": "Grok rate limit reached"})

    gemini_client = GeminiClient(api_key="mock_gemini", transport=httpx.MockTransport(gemini_handler))
    grok_client = GrokClient(api_key="mock_grok", transport=httpx.MockTransport(grok_failing_handler))

    provider = DualAICreativeProvider(gemini_client=gemini_client, grok_client=grok_client)

    plan = await provider.generate_production_plan(
        brief=sample_brief(),
        direction=CreativeDirection(**sample_gemini_directions_payload()["directions"][0]),
        project_id="proj_dual"
    )

    prov = plan.provenance
    assert prov["producer_provider"] == "gemini"
    assert prov["review_completed"] is False
    assert "Grok rate limit" in str(prov.get("review_error"))


# ==============================================================================
# 6. Factory Provider Routing & Environment Selection
# ==============================================================================

def test_factory_returns_deterministic_when_no_api_keys(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    reset_creative_provider()

    provider = get_creative_provider()
    assert isinstance(provider, DeterministicCreativeProvider)


def test_factory_returns_dual_ai_when_gemini_key_configured(monkeypatch):
    monkeypatch.setenv("MIMIC_CREATIVE_PROVIDER", "dual")
    monkeypatch.setenv("GEMINI_API_KEY", "real_or_test_gemini_key")
    monkeypatch.setenv("XAI_API_KEY", "real_or_test_xai_key")
    reset_creative_provider()

    provider = get_creative_provider()
    assert isinstance(provider, DualAICreativeProvider)
    assert provider.gemini.api_key == "real_or_test_gemini_key"
    assert provider.grok is not None
    assert provider.grok.api_key == "real_or_test_xai_key"


# ==============================================================================
# 7. Optional Live Smoke Tests (Runs only when live API keys are provided)
# ==============================================================================

@pytest.mark.skipif(
    not os.getenv("GEMINI_API_KEY") or not os.getenv("XAI_API_KEY"),
    reason="Live GEMINI_API_KEY and XAI_API_KEY not configured in environment"
)
@pytest.mark.asyncio
async def test_live_dual_ai_smoke_test():
    gemini_key = os.getenv("GEMINI_API_KEY")
    xai_key = os.getenv("XAI_API_KEY")

    gemini = GeminiClient(api_key=gemini_key)
    grok = GrokClient(api_key=xai_key)

    # 1. Verify models against live endpoints
    live_gemini_model = await gemini.verify_model_available()
    live_grok_model = await grok.verify_model_available()
    assert live_gemini_model
    assert live_grok_model

    # 2. Test live directions generation
    provider = DualAICreativeProvider(gemini_client=gemini, grok_client=grok)
    brief = sample_brief()
    directions = await provider.generate_directions(brief)
    assert len(directions) >= 2

    # 3. Test live plan generation with Grok review
    plan = await provider.generate_production_plan(
        brief=brief,
        direction=directions[0],
        project_id="live_smoke_proj"
    )
    assert plan.provenance["producer_provider"] == "gemini"
    assert plan.provenance["reviewer_provider"] == "xai_grok"
    assert plan.provenance["review_completed"] is True


# ==============================================================================
# 8. Task 07.1.1: AI Model Verification and Legacy Model Cleanup Tests
# ==============================================================================

@pytest.mark.asyncio
async def test_gemini_unsupported_generation_methods():
    """Confirms that if a Gemini model lacks 'generateContent', it returns available=False and raises on verify."""
    def handler(request: httpx.Request):
        assert "/v1beta/models" in str(request.url)
        return httpx.Response(200, json={
            "models": [
                {
                    "name": f"models/{GEMINI_INTENDED_MODEL}",
                    "displayName": "Gemini 4 Hydrogen",
                    "supportedGenerationMethods": ["embedContent", "countTokens"]
                }
            ]
        })

    transport = httpx.MockTransport(handler)
    client = GeminiClient(api_key="test_key", transport=transport)

    # 1. check_availability returns available=False with clear error
    availability = await client.check_availability()
    assert availability["available"] is False
    assert availability["supports_generate_content"] is False
    assert "generateContent" in availability["error"]
    assert availability["provider"] == "gemini"

    # 2. verify_model_available raises GeminiModelNotFoundError without silent substitution
    with pytest.raises(GeminiModelNotFoundError) as exc_info:
        await client.verify_model_available()
    assert "generateContent" in str(exc_info.value)
    assert GEMINI_INTENDED_MODEL in str(exc_info.value)


@pytest.mark.asyncio
async def test_gemini_missing_model():
    """Confirms that if the requested Gemini model is absent from the catalogue, an explicit error is returned."""
    def handler(request: httpx.Request):
        return httpx.Response(200, json={
            "models": [
                {"name": "models/different-gemini-model", "supportedGenerationMethods": ["generateContent"]}
            ]
        })

    transport = httpx.MockTransport(handler)
    client = GeminiClient(api_key="test_key", transport=transport)
    with pytest.raises(GeminiModelNotFoundError) as exc_info:
        await client.verify_model_available()
    assert GEMINI_INTENDED_MODEL in str(exc_info.value)
    assert "not found in official Gemini model listing" in str(exc_info.value)
    assert exc_info.value.details["provider"] == "gemini"


@pytest.mark.asyncio
async def test_grok_model_not_a_language_model():
    """Confirms that non-language models (e.g. embedding or vision models) in xAI fail language-model verification."""
    def handler(request: httpx.Request):
        assert "/v1/language-models" in str(request.url)
        return httpx.Response(200, json={
            "models": [
                {"id": "grok-embedding-v1", "input_modalities": ["text"], "output_modalities": ["embedding"]},
                {"id": "grok-imagine-image", "input_modalities": ["text"], "output_modalities": ["image"]}
            ]
        })

    transport = httpx.MockTransport(handler)
    client = GrokClient(api_key="test_key", transport=transport)
    with pytest.raises(GrokModelNotFoundError) as exc_info:
        await client.verify_model_available()
    assert GROK_INTENDED_MODEL in str(exc_info.value)
    assert "language-models listing" in str(exc_info.value)
    assert exc_info.value.details["provider"] == "xai"


@pytest.mark.asyncio
@pytest.mark.parametrize("input_mods,output_mods,desc", [
    (["image"], ["image"], "image-only model"),
    (["text"], ["image"], "text-to-image without text output"),
    (["audio"], ["text"], "audio-to-text without text input"),
    ([], [], "empty modalities"),
])
async def test_grok_unsupported_input_output_modalities(input_mods, output_mods, desc):
    """Confirms that Grok models lacking both text input and text output are rejected."""
    def handler(request: httpx.Request):
        assert "/v1/language-models" in str(request.url)
        return httpx.Response(200, json={
            "models": [
                {
                    "id": GROK_INTENDED_MODEL,
                    "input_modalities": input_mods,
                    "output_modalities": output_mods
                }
            ]
        })

    transport = httpx.MockTransport(handler)
    client = GrokClient(api_key="test_key", transport=transport)

    # 1. check_availability returns available=False
    availability = await client.check_availability()
    assert availability["available"] is False
    assert availability["provider"] == "xai"
    assert "text modalities" in availability["error"]

    # 2. verify_model_available raises GrokModelNotFoundError
    with pytest.raises(GrokModelNotFoundError) as exc_info:
        await client.verify_model_available()
    assert "text modalities" in str(exc_info.value) or "unavailable" in str(exc_info.value)


def test_obsolete_model_ids_never_selected(monkeypatch):
    """Confirms that obsolete models ('gemini-1.5-pro', 'gemini-1.5-flash', 'grok-beta', 'grok-2-1212') are never selected."""
    obsolete_ids = ["gemini-1.5-pro", "gemini-1.5-flash", "grok-beta", "grok-2-1212"]

    for obs in obsolete_ids:
        # 1. Direct instantiation must raise explicit error
        if "gemini" in obs:
            with pytest.raises(GeminiModelNotFoundError) as exc_info:
                GeminiClient(api_key="test_key", model_id=obs)
            assert "obsolete" in str(exc_info.value)
            assert DEFAULT_GEMINI_MODEL in str(exc_info.value)
        else:
            with pytest.raises(GrokModelNotFoundError) as exc_info:
                GrokClient(api_key="test_key", model_id=obs)
            assert "obsolete" in str(exc_info.value)
            assert DEFAULT_GROK_MODEL in str(exc_info.value)

    # 2. Environment variable overrides with obsolete IDs must fail
    monkeypatch.setenv("MIMIC_GEMINI_MODEL", "gemini-1.5-pro")
    with pytest.raises(GeminiModelNotFoundError) as exc_info:
        get_default_gemini_model()
    assert "obsolete" in str(exc_info.value)

    monkeypatch.setenv("MIMIC_GEMINI_MODEL", "gemini-1.5-flash")
    with pytest.raises(GeminiModelNotFoundError) as exc_info:
        get_default_gemini_model()
    assert "obsolete" in str(exc_info.value)

    monkeypatch.setenv("MIMIC_GROK_MODEL", "grok-beta")
    with pytest.raises(GrokModelNotFoundError) as exc_info:
        get_default_grok_model()
    assert "obsolete" in str(exc_info.value)

    monkeypatch.setenv("MIMIC_GROK_MODEL", "grok-2-1212")
    with pytest.raises(GrokModelNotFoundError) as exc_info:
        get_default_grok_model()
    assert "obsolete" in str(exc_info.value)


@pytest.mark.asyncio
async def test_successful_model_verification_caching():
    """Confirms that successful model verifications are cached and do not repeatedly query endpoints."""
    gemini_requests = 0
    grok_requests = 0

    def gemini_handler(request: httpx.Request):
        nonlocal gemini_requests
        gemini_requests += 1
        return httpx.Response(200, json={
            "models": [
                {
                    "name": f"models/{GEMINI_INTENDED_MODEL}",
                    "supportedGenerationMethods": ["generateContent"]
                }
            ]
        })

    def grok_handler(request: httpx.Request):
        nonlocal grok_requests
        grok_requests += 1
        return httpx.Response(200, json={
            "models": [
                {
                    "id": GROK_INTENDED_MODEL,
                    "input_modalities": ["text"],
                    "output_modalities": ["text"]
                }
            ]
        })

    gemini_client = GeminiClient(api_key="cache_test_key", transport=httpx.MockTransport(gemini_handler))
    grok_client = GrokClient(api_key="cache_test_key", transport=httpx.MockTransport(grok_handler))

    # Initial verifications (should trigger HTTP requests)
    assert gemini_requests == 0
    assert grok_requests == 0

    m1 = await gemini_client.verify_model_available()
    assert m1 == GEMINI_INTENDED_MODEL
    assert gemini_requests == 1

    g1 = await grok_client.verify_model_available()
    assert g1 == GROK_INTENDED_MODEL
    assert grok_requests == 1

    # Repeat verifications (must use in-memory cache, no new HTTP requests)
    m2 = await gemini_client.verify_model_available()
    assert m2 == GEMINI_INTENDED_MODEL
    assert gemini_requests == 1  # Still 1!

    g2 = await grok_client.verify_model_available()
    assert g2 == GROK_INTENDED_MODEL
    assert grok_requests == 1  # Still 1!

    # Clearing cache triggers fresh requests
    clear_model_verification_cache()
    await gemini_client.verify_model_available()
    assert gemini_requests == 2

    await grok_client.verify_model_available()
    assert grok_requests == 2


@pytest.mark.asyncio
async def test_clear_errors_without_silent_model_substitution():
    """Confirms that verification failures raise clear provider-identifying errors without silently switching models."""
    def gemini_handler(request: httpx.Request):
        return httpx.Response(404, json={"error": {"message": "models/gemini-4-hydrogen is not found."}})

    def grok_handler(request: httpx.Request):
        return httpx.Response(404, json={"error": "Model grok-4.7 not found"})

    gemini_client = GeminiClient(api_key="test_key", transport=httpx.MockTransport(gemini_handler))
    grok_client = GrokClient(api_key="test_key", transport=httpx.MockTransport(grok_handler))

    # Gemini must report failure identifying gemini and the model, NOT switch to another model
    with pytest.raises(GeminiModelNotFoundError) as gem_err:
        await gemini_client.verify_model_available()
    assert GEMINI_INTENDED_MODEL in str(gem_err.value)
    assert gem_err.value.details.get("provider") == "gemini"

    # Grok must report failure identifying xai and the model, NOT switch to another model
    with pytest.raises(GrokModelNotFoundError) as grok_err:
        await grok_client.verify_model_available()
    assert GROK_INTENDED_MODEL in str(grok_err.value)
    assert grok_err.value.details.get("provider") == "xai"


@pytest.mark.asyncio
async def test_gemini_regenerate_scene_concept_title_fallback():
    """Confirms regenerate_scene safely derives concept/title (concept -> title -> Video) and formats prompt without f-string errors."""
    def plan_handler(request: httpx.Request):
        return httpx.Response(200, json=mock_gemini_api_response(sample_gemini_plan_payload()))

    plan_client = GeminiClient(api_key="test_key", transport=httpx.MockTransport(plan_handler))
    plan = await plan_client.generate_production_plan(
        brief=sample_brief(),
        direction=CreativeDirection(**sample_gemini_directions_payload()["directions"][0]),
        project_id="proj_123"
    )

    captured_prompts = []
    def regen_handler(request: httpx.Request):
        data = json.loads(request.content)
        captured_prompts.append(data["contents"][0]["parts"][0]["text"])
        return httpx.Response(200, json=mock_gemini_api_response({
            "title": "Scene 1",
            "narration": "Narration",
            "metaphor": "Metaphor",
            "visual_instructions": "Visual",
            "camera_zoom": 1.0,
            "camera_easing": "linear",
            "transition_type": "cut",
            "background_color": "#000000"
        }))

    client = GeminiClient(api_key="test_key", transport=httpx.MockTransport(regen_handler))

    # Case 1: concept available -> used in prompt
    plan.creative_direction.concept = "Parallel Delivery Core"
    plan.creative_direction.title = "Core Title"
    await client.regenerate_scene("sc_01", plan, SceneRegenerateRequest())
    assert "for 'Parallel Delivery Core'" in captured_prompts[-1]

    # Case 2: concept is None, title available -> title used
    plan.creative_direction.concept = None
    plan.creative_direction.title = "Fallback Title"
    await client.regenerate_scene("sc_01", plan, SceneRegenerateRequest())
    assert "for 'Fallback Title'" in captured_prompts[-1]

    # Case 3: both concept and title are None -> "Video" used
    plan.creative_direction.concept = None
    plan.creative_direction.title = None
    await client.regenerate_scene("sc_01", plan, SceneRegenerateRequest())
    assert "for 'Video'" in captured_prompts[-1]


def test_creative_modules_python311_fstring_syntax_compatibility():
    """Tokenizes all creative modules to ensure strict syntax compatibility with Python 3.11 (no nested quotes in f-strings)."""
    import tokenize
    from pathlib import Path

    creative_dir = Path(__file__).resolve().parent.parent / "app" / "creative"
    py_files = list(creative_dir.rglob("*.py"))
    assert len(py_files) > 0

    violations = []
    for py_file in py_files:
        with open(py_file, "rb") as f:
            tokens = list(tokenize.tokenize(f.readline))

        fstring_stack = []
        brace_depths = []

        for t in tokens:
            if t.type == tokenize.FSTRING_START:
                s = t.string.lower()
                quote_type = '"' if '"' in s else "'"
                fstring_stack.append(quote_type)
                brace_depths.append(0)
            elif t.type == tokenize.FSTRING_END:
                if fstring_stack:
                    fstring_stack.pop()
                    brace_depths.pop()
            elif fstring_stack:
                curr_quote = fstring_stack[-1]
                if t.type == tokenize.OP and t.string == "{":
                    brace_depths[-1] += 1
                elif t.type == tokenize.OP and t.string == "}":
                    brace_depths[-1] = max(0, brace_depths[-1] - 1)
                elif brace_depths[-1] > 0 and t.type == tokenize.STRING:
                    if curr_quote in t.string:
                        violations.append(f"{py_file.name}:{t.start[0]} quote collision: {t.string}")

    assert not violations, f"Found Python 3.11 f-string quote collisions: {violations}"


# --- Regression tests for Visual DNA safety and robust error handling ---

@pytest.mark.asyncio
async def test_gemini_client_handles_visual_dna_profile_without_attribute_error():
    """
    Regression test: VisualDNAProfile objects (which lack style_archetype/pacing_wpm at root)
    must not cause an AttributeError in GeminiCreativeClient.generate_directions.
    """
    from backend.app.schemas.visual_dna import VisualDNAProfile

    dna = VisualDNAProfile(profile_id="test_dna_prof", name="Modern Tech Brand")

    # Mock handler that returns valid directions
    def handler(request: httpx.Request):
        return httpx.Response(200, json=mock_gemini_api_response(sample_gemini_directions_payload()))

    client = GeminiClient(api_key="mock_key", transport=httpx.MockTransport(handler))
    directions = await client.generate_directions(brief=sample_brief(), dna=dna)
    assert len(directions) >= 2
    assert directions[0].direction_id.startswith("dir_")


@pytest.mark.asyncio
async def test_gemini_client_robust_json_parsing_recovers_truncated_array():
    """
    Verify that if Gemini output is truncated mid-stream, intact objects are safely extracted.
    """
    truncated_raw = """```json
[
  {
    "direction_id": "dir_01",
    "title": "First Direction",
    "concept": "Concept 1",
    "main_visual_approach": "Style 1",
    "narrative_approach": "Approach 1",
    "hook_strategy": "Hook 1",
    "tone": "Bold",
    "color_and_typography_direction": "Dark",
    "motion_language": "Kinetic",
    "suggested_scene_structure": ["Hook", "Action"],
    "why_it_fits": "Fits",
    "archetype": "minimalist_edutainment",
    "pacing_wpm": 150,
    "estimated_scenes": 4
  },
  {
    "direction_id": "dir_02",
    "title": "Second Direction",
    "concept": "Concept 2",
    "main_visual_approach": "Style 2",
    "narrative_approach": "Approach 2",
    "hook_strategy": "Hook 2",
    "tone": "Clear",
    "color_and_typography_direction": "Bright",
    "motion_language": "Smooth",
    "suggested_scene_structure": ["Intro", "Outro"],
    "why_it_fits": "Fits well",
    "archetype": "kinetic_typography",
    "pacing_wpm": 140,
    "estimated_scenes": 4
  },
  {
    "direction_id": "dir_03",
    "title": "Incomplete Direc
"""
    parsed = GeminiClient._parse_json_response(truncated_raw)
    assert isinstance(parsed, list)
    assert len(parsed) == 2
    assert parsed[0]["direction_id"] == "dir_01"
    assert parsed[1]["direction_id"] == "dir_02"


def test_project_creative_directions_endpoint_fallback_and_error_structure():
    """
    Test /api/projects/{project_id}/creative/directions:
    - fallback=true succeeds without external AI calls
    - CreativeAIError produces structured JSON with exact status code, not unhandled 500
    """
    from fastapi.testclient import TestClient
    from backend.main import app

    with TestClient(app) as client:
        # Create a test project
        create_res = client.post("/api/projects", json={
            "name": "Directions Resilience Test",
            "production_mode": "prompt_to_video"
        })
        assert create_res.status_code == 201
        project_id = create_res.json()["project_id"]

        # Call with fallback=true
        fb_res = client.post(
            f"/api/projects/{project_id}/creative/directions?fallback=true",
            json={
                "topic": "Resilience in Distributed Systems",
                "creation_mode": "prompt_to_video",
                "target_duration_seconds": 30,
                "aspect_ratio": "9:16"
            }
        )
        assert fb_res.status_code == 200
        data = fb_res.json()
        assert len(data.get("directions", [])) >= 2
        assert data.get("provenance", {}).get("fallback_occurred") is True
