"""
Grok-only creative producer tests (mocked; no real API calls or credits).
"""
import json

import httpx
import pytest

from backend.app.creative.exceptions import (
    GrokAPIError,
    GrokAuthenticationError,
    GrokModelNotFoundError,
    GrokResponseValidationError,
)
from backend.app.creative.models_config import (
    DEFAULT_GROK_MODEL,
    GROK_BASE_URL,
    clear_model_verification_cache,
)
from backend.app.creative.providers.deterministic import DeterministicCreativeProvider
from backend.app.creative.providers.dual_ai import DualAICreativeProvider
from backend.app.creative.providers.factory import get_creative_provider, reset_creative_provider
from backend.app.creative.providers.grok_producer import GrokCreativeClient, GrokCreativeProvider
from backend.app.schemas.creative import CreativeDirection, SceneRegenerateRequest

from .test_dual_ai_providers import (
    mock_grok_api_response,
    sample_brief,
    sample_gemini_directions_payload,
    sample_gemini_plan_payload,
)


@pytest.fixture(autouse=True)
def clean_state(monkeypatch):
    for var in ("MIMIC_CREATIVE_PROVIDER", "XAI_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    reset_creative_provider()
    clear_model_verification_cache()
    yield
    reset_creative_provider()
    clear_model_verification_cache()


def _grok_client(handler, **kw) -> GrokCreativeClient:
    return GrokCreativeClient(api_key="xai_key", transport=httpx.MockTransport(handler), max_retries=0, **kw)


# --- Factory routing ---

def test_factory_prefers_grok_when_xai_key_set(monkeypatch):
    monkeypatch.setenv("XAI_API_KEY", "xai_key")
    monkeypatch.setenv("GEMINI_API_KEY", "gem_key")
    provider = get_creative_provider(force_refresh=True)
    assert isinstance(provider, GrokCreativeProvider)
    assert provider.grok.model_id == DEFAULT_GROK_MODEL


def test_factory_grok_only_without_gemini_key(monkeypatch):
    monkeypatch.setenv("XAI_API_KEY", "xai_key")
    assert isinstance(get_creative_provider(force_refresh=True), GrokCreativeProvider)


def test_factory_explicit_dual_choice(monkeypatch):
    monkeypatch.setenv("XAI_API_KEY", "xai_key")
    monkeypatch.setenv("GEMINI_API_KEY", "gem_key")
    monkeypatch.setenv("MIMIC_CREATIVE_PROVIDER", "dual")
    assert isinstance(get_creative_provider(force_refresh=True), DualAICreativeProvider)


def test_factory_explicit_deterministic_choice(monkeypatch):
    monkeypatch.setenv("XAI_API_KEY", "xai_key")
    monkeypatch.setenv("MIMIC_CREATIVE_PROVIDER", "deterministic")
    assert isinstance(get_creative_provider(force_refresh=True), DeterministicCreativeProvider)


def test_factory_gemini_only_still_uses_dual(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gem_key")
    assert isinstance(get_creative_provider(force_refresh=True), DualAICreativeProvider)


# --- Directions ---

@pytest.mark.asyncio
async def test_grok_generates_directions_via_chat_completions():
    seen = {}

    def handler(request: httpx.Request):
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=mock_grok_api_response(sample_gemini_directions_payload()))

    provider = GrokCreativeProvider(grok_client=_grok_client(handler))
    directions = await provider.generate_directions(sample_brief())

    assert len(directions) >= 2
    assert seen["url"] == f"{GROK_BASE_URL}/chat/completions"
    assert seen["auth"] == "Bearer xai_key"
    assert seen["body"]["model"] == DEFAULT_GROK_MODEL
    assert seen["body"]["response_format"] == {"type": "json_object"}
    system = seen["body"]["messages"][0]["content"]
    assert '{"directions"' in system
    assert "Gemini" not in system
    prov = provider.last_directions_provenance
    assert prov["actual_provider_used"] == "xai_grok"
    assert prov["model"] == DEFAULT_GROK_MODEL
    assert prov["fallback_occurred"] is False


@pytest.mark.asyncio
async def test_grok_bad_directions_raise_grok_error_not_gemini():
    def handler(request):
        return httpx.Response(200, json=mock_grok_api_response({"directions": []}))

    with pytest.raises(GrokResponseValidationError) as ei:
        await _grok_client(handler).generate_directions(sample_brief())
    assert "Gemini" not in str(ei.value)


@pytest.mark.asyncio
async def test_grok_missing_key_is_clear():
    client = GrokCreativeClient(api_key="", transport=httpx.MockTransport(lambda r: httpx.Response(200)))
    with pytest.raises(GrokAuthenticationError):
        await client.generate_directions(sample_brief())


@pytest.mark.asyncio
async def test_grok_server_error_surfaces_after_retries_without_substitution():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        assert json.loads(request.content)["model"] == DEFAULT_GROK_MODEL
        return httpx.Response(503, text="busy")

    with pytest.raises(GrokAPIError):
        await _grok_client(handler).generate_directions(sample_brief())
    assert calls["n"] == 1  # max_retries=0


@pytest.mark.asyncio
async def test_grok_client_400_is_not_retried():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(400, text="bad request")

    client = GrokCreativeClient(api_key="xai_key", transport=httpx.MockTransport(handler), max_retries=2)
    with pytest.raises(GrokAPIError):
        await client.generate_directions(sample_brief())
    assert calls["n"] == 1


def test_grok_producer_rejects_obsolete_model():
    with pytest.raises(GrokModelNotFoundError):
        GrokCreativeClient(api_key="xai_key", model_id="grok-beta")


# --- Plan + scene regeneration ---

@pytest.mark.asyncio
async def test_grok_plan_and_scene_regeneration():
    def plan_handler(request):
        return httpx.Response(200, json=mock_grok_api_response(sample_gemini_plan_payload()))

    provider = GrokCreativeProvider(grok_client=_grok_client(plan_handler))
    direction = CreativeDirection(**sample_gemini_directions_payload()["directions"][0])
    plan = await provider.generate_production_plan(sample_brief(), direction, project_id="proj_g")

    assert plan.project_id == "proj_g"
    assert len(plan.storyboard) == 3
    assert plan.provenance["actual_provider_used"] == "xai_grok"
    assert plan.provenance["model"] == DEFAULT_GROK_MODEL
    assert "Gemini" not in plan.provenance.get("notes", "")

    regen_payload = {
        "title": "The Decoupled Core",
        "narration": "Why are single builds still holding back distributed teams?",
        "camera_zoom": 1.4,
        "camera_easing": "ease_in_out",
        "transition_type": "zoom_in",
    }

    def regen_handler(request):
        return httpx.Response(200, json=mock_grok_api_response(regen_payload))

    regen_provider = GrokCreativeProvider(grok_client=_grok_client(regen_handler))
    scene = await regen_provider.regenerate_scene(
        scene_id="sc_01",
        plan=plan,
        request=SceneRegenerateRequest(instructions="Make camera push in dramatically."),
    )
    assert scene.scene_id == "sc_01"
    assert scene.camera.zoom == 1.4
    assert regen_provider.last_scene_provenance["actual_provider_used"] == "xai_grok"
