"""
Prompt understanding and scene-matched visuals/sound (local; no real API calls).

Covers the bug where the user's production prompt ("Create a 25-second cinematic
vertical brand film...") was read aloud as narration, and where every scene got
the same generic visuals and sound regardless of what it said.
"""
import json
import re

import httpx
import pytest

from backend.app.audio.events import ALIASES, build_audio_events
from backend.app.audio.library import KenneyAudioAdapter
from backend.app.creative.prompt_interpreter import PromptInterpreter, normalized_topic
from backend.app.creative.providers.deterministic import DeterministicCreativeProvider
from backend.app.creative.providers.grok_producer import GrokCreativeClient, GrokCreativeProvider
from backend.app.creative.themes import detect_theme
from backend.app.planning.claims import ClaimAuditor
from backend.app.rendering.plan_adapter import SUPPORTED_METAPHORS
from backend.app.schemas.creative import CreativeBrief, CreativeDirection
from backend.app.schemas.production_plan import ProductionPlanSchema

from .test_dual_ai_providers import mock_grok_api_response, sample_gemini_directions_payload, sample_gemini_plan_payload

GREG_PROMPT = (
    'Create a 25-second cinematic vertical brand film titled "GREG: BUILT DIFFERENT".\n\n'
    "FORMAT\n- 9:16 vertical, 25 seconds"
)
HOUSE_PROMPT = "make a thing about a house"
COFFEE_PROMPT = ('Make a 30 second video about my coffee shop Bean There. Warm golden-hour shots of latte art, '
                 'cozy music, female voice. VO: "Slow mornings start here."')
SCENES_PROMPT = ('Scene 1: a lonely runner at dawn, heavy bass hit\n'
                 'Scene 2: VO: "Nobody sees the 5am reps."\n'
                 'Scene 3: Text: BUILT DIFFERENT')
LEAK_WORDS = re.compile(r"\b(create|9\s*:\s*16|25-second|format|vertical|brand film)\b", re.IGNORECASE)


def _ui_brief(prompt: str, **kw) -> CreativeBrief:
    """The brief the web UI sends: topic is the first 100 characters of the prompt."""
    return CreativeBrief(topic=prompt[:100], prompt=prompt, **kw)


async def _plan(prompt: str, **kw) -> ProductionPlanSchema:
    provider = DeterministicCreativeProvider()
    brief = _ui_brief(prompt, **kw)
    directions = await provider.generate_directions(brief)
    direction = directions[0] if isinstance(directions, list) else directions.directions[0]
    return await provider.generate_production_plan(brief, direction)


def _spoken_and_shown(plan: ProductionPlanSchema):
    texts = [plan.script.full_narration, plan.script.hook, plan.script.title]
    for sc in plan.storyboard:
        texts += [sc.narration, sc.title, sc.badge or ""] + [t.text for t in sc.typography]
    return texts


# --- Interpreter ---------------------------------------------------------

def test_interpreter_separates_instructions_from_subject():
    i = PromptInterpreter.interpret(GREG_PROMPT[:100], GREG_PROMPT)
    assert i.subject == "Greg"
    assert i.title == "GREG: BUILT DIFFERENT"
    assert i.duration_seconds == 25.0 and i.aspect_ratio == "9:16"
    assert i.script_lines == []
    assert any("Create a 25-second" in t for t in i.instruction_text)


def test_interpreter_reads_script_visual_audio_and_voice_roles():
    i = PromptInterpreter.interpret(COFFEE_PROMPT[:100], COFFEE_PROMPT)
    assert i.subject == "my coffee shop Bean There"
    assert i.script_lines == ["Slow mornings start here."]
    assert any("latte art" in v for v in i.visual_directions)
    assert i.audio_directions == ["cozy music"]
    assert i.voice_gender == "female" and i.music_mood == "lo_fi"


def test_interpreter_reads_per_scene_breakdown():
    i = PromptInterpreter.interpret(SCENES_PROMPT[:100], SCENES_PROMPT)
    assert [s.index for s in i.scenes] == [1, 2, 3]
    assert i.scenes[0].visual == "a lonely runner at dawn" and i.scenes[0].sfx == "heavy bass hit"
    assert i.scenes[1].narration == "Nobody sees the 5am reps."
    assert i.scenes[2].on_screen_text == "BUILT DIFFERENT"


def test_vague_prompt_is_understood():
    i = PromptInterpreter.interpret(HOUSE_PROMPT, HOUSE_PROMPT)
    assert i.subject == "a house" and i.is_vague
    assert detect_theme(i.subject) == "home"


def test_normal_topics_are_left_alone():
    assert normalized_topic("Kubernetes Autoscaling", "Explain HPA for platform teams.") == "Kubernetes Autoscaling"
    assert normalized_topic(GREG_PROMPT[:100], GREG_PROMPT) == "Greg"


def test_echo_detection_ignores_normal_narration():
    i = PromptInterpreter.interpret(GREG_PROMPT[:100], GREG_PROMPT)
    assert PromptInterpreter.echoes_instructions("Create a 25-second cinematic vertical brand film titled Greg.", i)
    assert not PromptInterpreter.echoes_instructions("The city is still asleep. The work has already started.", i)


# --- Built-in story engine -------------------------------------------------

async def test_production_prompt_is_never_read_aloud():
    plan = await _plan(GREG_PROMPT)
    for text in _spoken_and_shown(plan):
        assert not LEAK_WORDS.search(text), text
    assert plan.provenance["generator"] == "prompt_story_engine"
    assert plan.provenance["external_model_called"] is False
    assert plan.creative_direction.topic == "Greg"
    assert round(sum(s.duration for s in plan.storyboard), 2) == 25.0
    assert "Built different" in plan.script.full_narration
    assert plan.quality_report.passed


async def test_simple_prompt_becomes_a_complete_story():
    plan = await _plan(HOUSE_PROMPT)
    assert plan.provenance["theme"] == "home"
    assert len(plan.storyboard) >= 4
    narrations = [s.narration for s in plan.storyboard]
    assert len(set(narrations)) == len(narrations)
    assert all("house" in s.visual_prompt for s in plan.storyboard)
    assert len({s.visual_prompt for s in plan.storyboard}) == len(plan.storyboard)
    assert plan.audio_instructions.music_mood == "documentary"
    assert plan.quality_report.passed


async def test_scene_visuals_and_sound_follow_each_beat():
    plan = await _plan(HOUSE_PROMPT)
    by_beat = {s.narrative_beat: s for s in plan.storyboard}
    reveal = by_beat["core_mechanism"]
    assert {c.sound_name for c in reveal.audio_cues} >= {"riser"}
    riser = next(c for c in reveal.audio_cues if c.sound_name == "riser")
    assert riser.timestamp_offset > 0.5  # builds into the reveal rather than firing at the cut
    assert by_beat["hook"].audio_cues[0].timestamp_offset < 0.2
    sounds = [tuple(c.sound_name for c in s.audio_cues) for s in plan.storyboard]
    assert len(set(sounds)) > 2  # not one repeated generic cue
    for sc in plan.storyboard:
        assert sc.sound_design == ", ".join(c.sound_name for c in sc.audio_cues)


async def test_every_story_cue_resolves_to_a_real_library_sound():
    library = KenneyAudioAdapter().init()
    for prompt in (GREG_PROMPT, HOUSE_PROMPT, COFFEE_PROMPT, SCENES_PROMPT):
        plan = await _plan(prompt)
        scenes = [{"duration": s.duration, "audio_cues": [c.model_dump() for c in s.audio_cues]} for s in plan.storyboard]
        result = build_audio_events(scenes, library)
        assert result.warnings == (), (prompt, result.warnings)
        assert len(result.events) == sum(len(s.audio_cues) for s in plan.storyboard)


def test_legacy_whoosh_snap_cue_is_no_longer_skipped():
    assert ALIASES["whoosh_snap"] == ALIASES["whoosh"]


async def test_non_tech_videos_get_no_server_icons():
    for prompt in (HOUSE_PROMPT, COFFEE_PROMPT):
        plan = await _plan(prompt)
        for sc in plan.storyboard:
            assert sc.metaphor in SUPPORTED_METAPHORS
            assert sc.metaphor not in {"server", "database", "code", "chains", "blockchain", "terminal", "cpu"}


async def test_user_script_lines_are_spoken_verbatim_with_honest_provenance():
    plan = await _plan(COFFEE_PROMPT)
    assert plan.storyboard[0].narration == "Slow mornings start here."
    claim = next(c for c in plan.storyboard[0].claims if c.claim_text == "Slow mornings start here.")
    assert claim.verification_status in ("user_supplied", "creative_license", "unverified")
    assert plan.audio_instructions.voice_id in ("en-US-AriaNeural", "en-US-JennyNeural")
    assert plan.audio_instructions.music_mood == "lo_fi"


async def test_user_scene_breakdown_drives_each_scene():
    plan = await _plan(SCENES_PROMPT)
    assert len(plan.storyboard) == 3
    s1, s2, s3 = plan.storyboard
    assert s1.visual_prompt.startswith("a lonely runner at dawn")
    assert s1.audio_cues[0].sound_name == "sub_boom"
    assert s2.narration == "Nobody sees the 5am reps."
    assert s3.title == "BUILT DIFFERENT"
    assert "lonely runner" not in s1.narration  # a picture description is not narration
    assert plan.quality_report.passed


async def test_user_script_counts_as_user_evidence():
    brief = _ui_brief(SCENES_PROMPT)
    found = ClaimAuditor.find_support("Nobody sees the 5am reps.", brief)
    assert found is not None and found.kind == "prompt"


async def test_factual_product_briefs_keep_the_evidence_engine():
    plan = await _plan("Ledgerly is a mobile payments app for freelancers.", explicit_features=["instant payouts"])
    assert plan.provenance.get("generator") != "prompt_story_engine"


async def test_story_plan_round_trips_and_legacy_scenes_still_load():
    plan = await _plan(HOUSE_PROMPT)
    again = ProductionPlanSchema(**json.loads(plan.model_dump_json()))
    assert again.storyboard[0].visual_prompt == plan.storyboard[0].visual_prompt
    legacy = json.loads(plan.model_dump_json())
    for sc in legacy["storyboard"]:
        sc.pop("visual_prompt"), sc.pop("sound_design")
    assert ProductionPlanSchema(**legacy).storyboard[0].visual_prompt is None


# --- Grok path ---------------------------------------------------------------

def _grok_client(handler) -> GrokCreativeClient:
    return GrokCreativeClient(api_key="xai_key", transport=httpx.MockTransport(handler), max_retries=0)


async def test_grok_receives_separated_request_and_leaks_are_cleaned():
    payload = sample_gemini_plan_payload()
    payload["storyboard"][0]["narration"] = "Create a 25-second cinematic vertical brand film titled GREG: BUILT DIFFERENT."
    payload["storyboard"][0]["metaphor"] = "split_path"
    for sc in payload["storyboard"]:
        sc.pop("sfx", None), sc.pop("visual_prompt", None), sc.pop("audio_cues", None)
    sent = {}

    def handler(request):
        sent["body"] = json.loads(request.content)
        return httpx.Response(200, json=mock_grok_api_response(payload))

    provider = GrokCreativeProvider(grok_client=_grok_client(handler))
    direction = CreativeDirection(**sample_gemini_directions_payload()["directions"][0])
    plan = await provider.generate_production_plan(_ui_brief(GREG_PROMPT), direction, project_id="proj_x")

    user_msg = " ".join(m["content"] for m in sent["body"]["messages"])
    assert "NOT narration" in user_msg and "Subject (what the video is ABOUT): Greg" in user_msg
    assert "visual_prompt" in user_msg and "sfx" in user_msg

    assert not LEAK_WORDS.search(plan.storyboard[0].narration)
    assert not LEAK_WORDS.search(plan.script.full_narration)
    assert plan.provenance["instruction_leaks_replaced"] == 1
    assert plan.provenance["external_model_called"] is True
    for sc in plan.storyboard:
        assert sc.metaphor in SUPPORTED_METAPHORS
        assert sc.visual_prompt and sc.audio_cues
    assert plan.audio_instructions.music_mood == "cinematic"
    assert plan.script.full_narration == " ".join(s.narration for s in plan.storyboard)


async def test_technical_ui_prompt_keeps_domain_engine_without_reading_instructions():
    prompt = "Make a 30 second video about our Kubernetes cluster autoscaling for DevOps teams."
    plan = await _plan(prompt)
    assert plan.provenance.get("generator") != "prompt_story_engine"
    for text in _spoken_and_shown(plan):
        assert not re.search(r"\bmake a 30 second video\b", text, re.IGNORECASE), text
    assert not plan.creative_direction.topic.lower().startswith("make a")


async def test_story_visuals_never_draw_fake_percentage_charts():
    from backend.app.creative.themes import TEXT_FREE_MOTIFS
    for prompt in (GREG_PROMPT, HOUSE_PROMPT, COFFEE_PROMPT, SCENES_PROMPT, "a trailer about my dog Max",
                   "Make a promo video for my agency Northwind Studio", "Make a video about my new phone app Pocketly"):
        plan = await _plan(prompt)
        assert {s.metaphor for s in plan.storyboard} <= TEXT_FREE_MOTIFS, prompt
