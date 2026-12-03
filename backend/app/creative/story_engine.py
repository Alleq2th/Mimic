"""
Prompt-driven story engine (no external calls).

Turns a user prompt, even a five-word one, into a scene-by-scene plan where every
scene's narration, on-screen text, visual description, metaphor object, colours and
sound effects come from the same beat of the same story. Production instructions in
the prompt steer the plan and are never spoken.
"""
from __future__ import annotations

import re
import uuid
from typing import Dict, List, Optional, Tuple

from ..schemas.creative import CreativeBrief, CreativeDirection, VisualMetaphorDetail
from ..schemas.production_plan import (
    ProductionPlanSchema, ProjectSettingsSummary, CreativeDirectionSummary,
    ProductionScript, ScriptBeat, AudioInstructions, RenderingSettings,
)
from ..schemas.scene import (
    SceneSchema, SceneBackground, SceneObject, SceneTypography, SceneCamera,
    SceneLighting, SceneAnimation, SceneTransition, SceneAudioCue,
)
from ..planning.claims import ClaimAuditor
from ..planning.validator import CreativePlanValidator
from .prompt_interpreter import PromptInterpreter, PromptInterpretation, is_instruction_like_topic
from .themes import THEMES, MOTIFS, TEXT_FREE_MOTIFS, detect_theme, pick, subject_reference, visual_reference

DEFAULT_CTA = "Follow for Part 2"

BEAT_LAYOUTS = {
    3: ["hook", "reveal", "close"],
    4: ["hook", "detail", "reveal", "close"],
    5: ["hook", "detail", "emotion", "reveal", "close"],
    6: ["hook", "detail", "emotion", "emotion", "reveal", "close"],
}
BEAT_ROLE = {"hook": "hook", "detail": "problem_statement", "emotion": "proof_point",
             "reveal": "core_mechanism", "close": "call_to_action"}
CAMERA = {
    "hook": ("slow push-in", 1.08, "spring_in"),
    "detail": ("macro close-up, gentle drift", 1.12, "fade_slide_up"),
    "emotion": ("handheld medium shot", 1.03, "fade_slide_up"),
    "reveal": ("low-angle hero shot, slow rise", 1.15, "spring_in"),
    "close": ("slow pull-back", 1.0, "fade_slide_up"),
}
SFX_VOLUME = {"sub_boom": 0.55, "riser": 0.45, "whoosh": 0.4, "heartbeat": 0.45, "shimmer": 0.35,
              "click": 0.3, "digital": 0.35, "mechanical": 0.4, "metal": 0.45, "tick": 0.3, "laser": 0.35}

EDGE_VOICES = {
    ("male", None): "en-US-ChristopherNeural", ("male", "american"): "en-US-GuyNeural",
    ("male", "british"): "en-GB-RyanNeural", ("female", None): "en-US-AriaNeural",
    ("female", "american"): "en-US-JennyNeural", ("female", "british"): "en-GB-SoniaNeural",
}


SPECIALIZED_DOMAINS = {"billing_fintech_saas", "database_storage_systems", "devops_infrastructure_cloud",
                       "security_auth_privacy", "ai_ml_automation", "finance_investing_trading",
                       "hardware_electronics_physical"}


def should_use_story_engine(brief: CreativeBrief, interp: PromptInterpretation, theme: str,
                            domain: Optional[str] = None) -> bool:
    """Creative prompts go through the story engine; factual product/explainer briefs keep the domain engine."""
    if not (brief.prompt or "").strip():
        return False
    if getattr(brief, "explicit_features", None):
        return False
    if interp.scenes or interp.script_lines:
        return True
    if domain in SPECIALIZED_DOMAINS and theme in ("tech", "generic", "business"):
        return False  # the evidence-aware domain engine knows these subjects better
    if is_instruction_like_topic(brief.topic, brief.prompt):
        return True
    obj = (brief.objective or "").lower()
    if any(w in obj for w in ("explain", "educat", "tutorial")) and theme in ("tech", "generic"):
        return False
    return theme not in ("tech", "generic") or interp.is_directive


def choose_voice(interp: PromptInterpretation, theme_voice: str) -> str:
    gender = interp.voice_gender or theme_voice
    return EDGE_VOICES.get((gender, interp.voice_accent)) or EDGE_VOICES[(gender, None)]


def _words(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9']+", text or ""))


def _fit(lines: List[str], budget: int) -> str:
    out: List[str] = []
    for ln in lines:
        if not ln:
            continue
        if out and _words(" ".join(out + [ln])) > budget:
            break
        out.append(ln)
    return " ".join(out)


class StoryEngine:

    @classmethod
    def build(cls, brief: CreativeBrief, direction: CreativeDirection, interp: PromptInterpretation,
              theme_name: str, project_id: Optional[str] = None) -> ProductionPlanSchema:
        theme = THEMES[theme_name]
        seed = f"{interp.subject}|{brief.prompt}"
        subject_ref = subject_reference(interp.subject)
        visual_ref = visual_reference(interp.subject)
        title_text = (interp.title or subject_ref).upper()[:42]
        if interp.subject_from_scenes and not interp.title:
            title_text = (interp.on_screen_text[-1] if interp.on_screen_text else theme["text"]["emotion"]).upper()[:42]

        target = float(brief.target_duration_seconds or 30.0)
        if interp.duration_seconds and abs(target - 30.0) < 0.01 and 6 <= interp.duration_seconds <= 180:
            target = float(interp.duration_seconds)  # prompt duration wins over the untouched default

        # Scene count: user's own scene breakdown wins; otherwise by duration.
        if interp.scenes:
            count = max(3, min(8, len(interp.scenes)))
        else:
            count = 3 if target <= 16 else 4 if target <= 25 else 5 if target <= 40 else 6
        layout = BEAT_LAYOUTS.get(count) or (["hook"] + ["detail", "emotion"] * 3)[: count - 2] + ["reveal", "close"]
        layout = layout[:count]
        base = round(target / count, 2)
        durations = [base] * count
        durations[-1] = round(durations[-1] + round(target - sum(durations), 2), 2)

        wps = (direction.pacing_wpm or 150) / 60.0
        bg, primary, accent = theme["palette"]
        if brief.brand_identity:
            primary = brief.brand_identity.primary_color or primary
            accent = brief.brand_identity.accent_color or accent
            bg = brief.brand_identity.background_color or bg

        style = ", ".join(interp.style_words) or theme["style"]
        cta_early = interp.cta or ((brief.call_to_action or "").strip() if (brief.call_to_action or "").strip() != DEFAULT_CTA else "")
        if interp.scenes and not interp.duration_seconds and abs(target - 30.0) < 0.01:
            target = float(max(12, min(30, 5 * len(interp.scenes))))
        # Record what was actually requested: the clean subject (not a prompt fragment),
        # the prompt's stated duration, and no placeholder call-to-action.
        updates = {"target_duration_seconds": target, "call_to_action": cta_early or None}
        if is_instruction_like_topic(brief.topic, brief.prompt) and interp.subject:
            updates["topic"] = interp.subject
        brief = brief.model_copy(update=updates)
        user_visual = "; ".join(interp.visual_directions)
        user_lines = list(interp.script_lines)
        cta = interp.cta or ((brief.call_to_action or "").strip() if (brief.call_to_action or "").strip() != DEFAULT_CTA else "")

        scenes: List[SceneSchema] = []
        beats: List[ScriptBeat] = []
        narr_parts: List[str] = []
        used_objects: List[str] = []
        t = 0.0
        on_screen_queue = list(interp.on_screen_text)
        specs: List[dict] = []

        for i, beat in enumerate(layout):
            dur = durations[i]
            budget = max(6, int(dur * wps))
            sd = interp.scenes[i] if i < len(interp.scenes) else None
            repeat_salt = f"{beat}{i}"

            # --- narration: user's words first, otherwise the theme's line for this beat ---
            origin = "generated_positioning"
            if sd and sd.narration:
                narration, origin = sd.narration, "user_script"
            elif user_lines and not interp.scenes:
                take = max(1, round(len(user_lines) / (count - i))) if i < count - 1 else len(user_lines)
                narration, origin = " ".join(user_lines[:take]), "user_script"
                user_lines = user_lines[take:]
            elif beat == "close" and cta:
                narration, origin = _fit([cta.rstrip(".!") + ".", pick(theme["lines"]["close"], seed, repeat_salt).replace("{S}", subject_ref)], budget), "cta"
            elif beat == "reveal" and interp.title and re.search(r"[:|\-–—]", interp.title):
                head, tail = [x.strip() for x in re.split(r"[:|\-–—]", interp.title, maxsplit=1)]
                narration = f"{head.title() if head.isupper() else head}. {tail.capitalize() if tail.isupper() else tail}."
            else:
                options = [o.replace("{S}", subject_ref) for o in theme["lines"][beat]
                           if not (interp.subject_from_scenes and "{S}" in o)] or ["Look closer."]
                first = pick(options, seed, repeat_salt)
                second = next((o for o in options if o != first), "")
                narration = first if beat == "reveal" else _fit([first, second], int(budget * 1.5))
            narration = re.sub(r"\s+", " ", narration).strip()
            if PromptInterpreter.echoes_instructions(narration, interp, brief.prompt):
                narration = pick([o.replace("{S}", subject_ref) for o in theme["lines"][beat]], seed, repeat_salt)

            # --- on-screen text ---
            if sd and sd.on_screen_text:
                headline = sd.on_screen_text
            elif beat == "reveal":
                headline = title_text
            elif beat == "close" and cta:
                headline = cta.upper()[:32]
            elif on_screen_queue and beat != "hook":
                headline = on_screen_queue.pop(0)
            else:
                headline = theme["text"][beat].replace("{T}", title_text)
            badge = {"hook": ("THE STORY" if interp.subject_from_scenes else subject_ref.upper())[:24], "reveal": "INTRODUCING" if theme_name in ("tech", "business", "fashion") else "PRESENTING",
                     "close": ("THE STORY" if interp.subject_from_scenes else subject_ref.upper()[:24]), "detail": "THE DETAILS", "emotion": "THE FEELING"}.get(beat, "STORY")

            # --- visual: user's scene direction > user's overall direction > theme moment ---
            moment = theme["visuals"][beat].replace("{V}", visual_ref)
            if sd and sd.visual:
                moment = sd.visual
            shot, zoom, entry = CAMERA[beat]
            visual_prompt = f"{moment}. {shot}. {style}"
            if user_visual and not (sd and sd.visual):
                visual_prompt += f". {user_visual}"
            visual_prompt = re.sub(r"\s+", " ", visual_prompt).strip()

            specs.append(dict(beat=beat, narration=narration, origin=origin, headline=headline, badge=badge,
                              moment=moment, shot=shot, zoom=zoom, entry=entry, visual_prompt=visual_prompt, sd=sd))

        # Time each scene to its spoken line (voice is one continuous track), scaled to the target length.
        need = [max(2.2, _words(sp["narration"]) / wps + (1.6 if sp["beat"] in ("reveal", "close") else 0.9)) for sp in specs]
        scale = target / sum(need)
        durations = [round(n * scale, 2) for n in need]
        if len(durations) > 1 and durations[0] > 7.5:  # keep the hook short; viewers decide fast
            extra = durations[0] - 7.5
            durations[0] = 7.5
            rest = sum(durations[1:])
            durations[1:] = [round(d + extra * d / rest, 2) for d in durations[1:]]
        durations[-1] = round(durations[-1] + round(target - sum(durations), 2), 2)

        for i, sp in enumerate(specs):
            dur = durations[i]
            beat, narration, origin, headline, badge = sp["beat"], sp["narration"], sp["origin"], sp["headline"], sp["badge"]
            moment, shot, zoom, entry, visual_prompt, sd = sp["moment"], sp["shot"], sp["zoom"], sp["entry"], sp["visual_prompt"], sp["sd"]
            motifs = MOTIFS.get(theme_name) or MOTIFS["generic"]
            legacy, obj_desc, concept = motifs[i % len(motifs)]
            metaphor = VisualMetaphorDetail(
                concept=concept, visual_object=obj_desc,
                rationale=f"Abstract motion motif for the {beat} beat; the scene's picture is described in visual_prompt.",
                suggested_animation=f"{entry} with {shot}", confidence=0.8,
            )
            used_objects.append(obj_desc)

            # --- sound: user's scene sound > user's requested SFX > theme's beat palette ---
            sfx_names = list(theme["sfx"][beat])
            if sd and sd.sfx:
                from .prompt_interpreter import SFX_WORDS
                wanted = [n for n, ws in SFX_WORDS if any(re.search(r"\b" + re.escape(w) + r"\b", sd.sfx.lower()) for w in ws)]
                sfx_names = wanted or sfx_names
            elif interp.sfx_requests and beat in ("hook", "reveal"):
                sfx_names = [interp.sfx_requests[0]] + [n for n in sfx_names if n != interp.sfx_requests[0]][:1]
            cues: List[SceneAudioCue] = []
            for k, name in enumerate(sfx_names[:2]):
                offset = 0.05 if k == 0 else (max(0.2, dur - 1.6) if name == "riser" else min(dur * 0.45, 1.2))
                if name == "riser" and k == 0:
                    offset = max(0.05, dur - 1.8)
                cues.append(SceneAudioCue(cue_id=f"cue_{i + 1}_{k + 1}_{name}", type="sfx",
                                          timestamp_offset=round(offset, 2), sound_name=name,
                                          volume=SFX_VOLUME.get(name, 0.4)))

            color = primary if i % 2 == 0 else accent
            typography = [
                SceneTypography(text=headline, role="title", position_x=0.5, position_y=0.2,
                                font_size=30 if beat in ("hook", "reveal") else 24, color_hex="#FFFFFF",
                                anchor="center", start_time=0.0, end_time=dur),
                SceneTypography(text=badge, role="subtitle", position_x=0.5, position_y=0.12,
                                font_size=16, color_hex=primary, anchor="center", start_time=0.0, end_time=dur),
            ]
            claims = [ClaimAuditor.metaphor_claim(metaphor.visual_object, metaphor.concept)]
            claims.extend(ClaimAuditor.classify_text(narration, brief, origin=origin, location="narration",
                                                     is_cta=(origin == "cta")))
            claims.extend(ClaimAuditor.claims_for_typography([(x.role, x.text) for x in typography], brief))

            scenes.append(SceneSchema(
                scene_id=f"sc_{i + 1:02d}", index=i, duration=dur,
                start_time=round(t, 2), end_time=round(t + dur, 2),
                purpose=f"{beat.title()} beat of the story about {interp.subject}",
                narrative_beat=BEAT_ROLE[beat], badge=badge, title=headline, narration=narration,
                keyphrase=headline.split()[0] if headline.split() else "",
                metaphor=legacy, metaphor_detail=metaphor,
                background=SceneBackground(type="gradient", color_hex=bg, gradient_to_hex=_blend(bg, color, 0.22),
                                           grid_overlay=False),
                objects=[SceneObject(
                    object_id=f"obj_metaphor_{i + 1:02d}", type="metaphor", metaphor=legacy,
                    position_x=0.5, position_y=0.55, scale=1.1 if beat == "reveal" else 1.0, opacity=1.0,
                    color_hex=color,
                    properties={"detailed_object": metaphor.visual_object, "concept": metaphor.concept,
                                "rationale": metaphor.rationale, "animation_note": metaphor.suggested_animation},
                )],
                typography=typography,
                camera=SceneCamera(zoom=zoom, pan_x=0.0, pan_y=0.0, tilt=0.0),
                lighting=SceneLighting(style="cinematic_rim", ambient_color=bg, intensity=0.9, key_light=primary),
                animation=SceneAnimation(entry_type=entry, exit_type="fade_out", loop_type="pulse", duration=0.45),
                transitions=SceneTransition(transition_in="cut" if i == 0 else "wipe", transition_out="cut", duration=0.25),
                audio_cues=cues,
                style_instructions=f"{shot}; {style}",
                visual_prompt=visual_prompt,
                sound_design=", ".join(c.sound_name for c in cues),
                claims=claims,
            ))
            beats.append(ScriptBeat(beat_id=f"beat_{i + 1:02d}", title=headline, narration=narration, estimated_seconds=dur))
            narr_parts.append(narration)
            t += dur

        width, height = {"16:9": (1280, 720), "1:1": (1080, 1080), "4:5": (1080, 1350)}.get(brief.aspect_ratio.value, (720, 1280))
        music_mood = interp.music_mood or theme["music"]
        plan = ProductionPlanSchema(
            plan_id=f"plan_{uuid.uuid4().hex[:10]}",
            project_id=project_id or f"proj_{uuid.uuid4().hex[:8]}",
            claims=[c for sc in scenes for c in sc.claims],
            project_settings=ProjectSettingsSummary(aspect_ratio=brief.aspect_ratio.value, resolution="720p",
                                                    width=width, height=height, fps=30),
            creative_direction=CreativeDirectionSummary(
                topic=interp.subject or brief.topic, target_audience=brief.target_audience, tone=brief.tone,
                hook_strategy=direction.hook_strategy, visual_style=style, direction_id=direction.direction_id,
                title=direction.title, concept=direction.concept, why_it_fits=direction.why_it_fits,
            ),
            script=ProductionScript(title=interp.title or interp.subject or brief.topic, hook=scenes[0].narration,
                                    beats=beats, cta=cta or scenes[-1].narration, full_narration=" ".join(narr_parts)),
            storyboard=scenes,
            scene_sequence=[s.scene_id for s in scenes],
            asset_references=brief.asset_references,
            audio_instructions=AudioInstructions(
                voice_id=choose_voice(interp, theme["voice"]), voice_provider="edge",
                bgm_track=f"procedural_{music_mood}", bgm_volume=0.2 if music_mood in ("cinematic", "suspense") else 0.17,
                music_mood=music_mood, sfx_enabled=True, ducking_db=-14.0,
            ),
            rendering_settings=RenderingSettings(engine_type="motion_canvas", pillow_render_quality="high",
                                                 preview_resolution="720p"),
            creative_brief=brief,
            selected_direction=direction,
            creation_mode=brief.creation_mode.value,
            provenance={
                "provider": "deterministic_local_engine",
                "actual_provider_used": "deterministic_creative_provider",
                "generator": "prompt_story_engine",
                "is_deterministic": True,
                "external_model_called": False,
                "fallback_occurred": False,
                "creation_mode": brief.creation_mode.value,
                "theme": theme_name,
                "prompt_interpretation": {
                    "subject": interp.subject, "title": interp.title, "music_mood": music_mood,
                    "style": interp.style_words, "user_script_lines": len(interp.script_lines),
                    "user_scenes": len(interp.scenes), "instructions_kept_out_of_narration": len(interp.instruction_text),
                },
                "notes": "Prompt interpreted locally into subject, script, visual and audio directions; "
                         "built with the local story engine without external model calls.",
            },
        )
        CreativePlanValidator.validate_plan_structure(plan, target_duration=target)
        plan.quality_report = CreativePlanValidator.evaluate_quality(plan, brief=brief)
        return plan


def _blend(a: str, b: str, amount: float) -> str:
    try:
        ca = [int(a.lstrip("#")[k:k + 2], 16) for k in (0, 2, 4)]
        cb = [int(b.lstrip("#")[k:k + 2], 16) for k in (0, 2, 4)]
        return "#" + "".join(f"{round(x + (y - x) * amount):02X}" for x, y in zip(ca, cb))
    except Exception:
        return a


# ---------------------------------------------------------------------------
# Shared helpers for AI-generated plans (Grok / Gemini)
# ---------------------------------------------------------------------------
ALLOWED_SFX = ["whoosh", "sub_boom", "riser", "shimmer", "heartbeat", "click", "digital", "mechanical", "metal", "tick", "laser", "glass"]
ALLOWED_MOODS = ["cinematic", "technology", "documentary", "corporate", "suspense", "lo_fi"]


def beat_for_position(idx: int, total: int) -> str:
    layout = BEAT_LAYOUTS.get(total) or (["hook"] + ["detail", "emotion"] * 4)[: max(1, total - 2)] + ["reveal", "close"]
    return layout[min(idx, len(layout) - 1)]


def model_prompt_block(brief: CreativeBrief) -> Tuple[PromptInterpretation, str, str]:
    """Interpretation, theme name and the labelled block an AI model receives instead of the raw topic."""
    interp = PromptInterpreter.interpret(brief.topic, brief.prompt)
    topic_hint = brief.topic if not is_instruction_like_topic(brief.topic, brief.prompt) else ""
    theme_name = detect_theme(interp.subject, interp.title or "", topic_hint, brief.prompt or "")
    theme = THEMES[theme_name]
    motifs = ", ".join(m[0] for m in MOTIFS.get(theme_name, MOTIFS["generic"]))
    block = (
        "HOW TO READ THE USER'S REQUEST\n"
        "The user's message mixes instructions to you, visual direction, sound direction and (sometimes) lines to be spoken.\n"
        "Our parser separated it like this:\n"
        f"{interp.summary_for_model()}\n"
        f"- Suggested world: {theme_name} (look: {theme['style']}; music mood: {interp.music_mood or theme['music']})\n\n"
        "RULES\n"
        "1. Narration is ONLY what the viewer should hear. NEVER speak instructions, formats, durations, aspect ratios, "
        "camera/lighting directions, or words like 'create', 'video', 'film', 'scene', 'format', '9:16'.\n"
        "2. If the user wrote script lines, use them verbatim in order. Otherwise write an original, emotional, specific script about the subject.\n"
        "3. If the prompt is short or vague, invent a beautiful concept yourself: a clear story arc (hook, detail, emotion, reveal, close).\n"
        "4. Every scene's visual_prompt, on-screen title and sfx must illustrate THAT scene's narration.\n"
        "5. Do not invent statistics, awards, rankings or product features the user did not give.\n"
        f"6. metaphor must be one of: {motifs}, door, portal, target, radar, communication, network "
        "(abstract motion shapes with no text; the real picture goes in visual_prompt).\n"
    )
    return interp, theme_name, block


def align_ai_scene(s: dict, idx: int, total: int, interp: PromptInterpretation, theme_name: str,
                   brief: CreativeBrief, supported_metaphors: set) -> dict:
    """Clean one AI scene: keep instructions out of narration, honour the user's own lines,
    and make sure the scene has a picture description and sound cues that match its beat."""
    theme = THEMES[theme_name]
    beat = beat_for_position(idx, total)
    subject_ref = subject_reference(interp.subject)
    narration = (s.get("narration") or "").strip()
    sd = interp.scenes[idx] if idx < len(interp.scenes) else None
    leaked = False
    if sd and sd.narration:
        narration = sd.narration
    elif not narration or PromptInterpreter.echoes_instructions(narration, interp, brief.prompt) or \
            re.match(r"^scene \d+ voiceover\.?$", narration, re.IGNORECASE):
        leaked = bool(narration)
        narration = pick([o.replace("{S}", subject_ref) for o in theme["lines"][beat]], interp.subject, f"{beat}{idx}")

    title = (s.get("title") or "").strip()
    if sd and sd.on_screen_text:
        title = sd.on_screen_text
    elif not title or PromptInterpreter.echoes_instructions(title, interp, brief.prompt):
        title = theme["text"][beat].replace("{T}", (interp.title or subject_ref).upper()[:42])

    visual_prompt = (s.get("visual_prompt") or "").strip()
    if sd and sd.visual:
        visual_prompt = f"{sd.visual}. {visual_prompt}".strip(". ")
    if not visual_prompt:
        visual_prompt = f"{theme['visuals'][beat].replace('{V}', visual_reference(interp.subject))}. {CAMERA[beat][0]}. " \
                        f"{', '.join(interp.style_words) or theme['style']}"

    sfx = [str(x).strip().lower() for x in (s.get("sfx") or []) if str(x).strip()]
    sfx = [x for x in sfx if x in ALLOWED_SFX][:2] or list(theme["sfx"][beat])[:2]
    metaphor = str(s.get("metaphor") or "").strip().lower()
    if metaphor not in supported_metaphors or metaphor not in TEXT_FREE_MOTIFS:
        motifs = MOTIFS.get(theme_name, MOTIFS["generic"])
        metaphor = motifs[idx % len(motifs)][0]
    return {"narration": narration, "title": title, "visual_prompt": visual_prompt, "sfx": sfx,
            "metaphor": metaphor, "beat": beat, "leak_replaced": leaked}


def sfx_cues(names: List[str], dur: float, idx: int) -> List[SceneAudioCue]:
    cues = []
    for k, name in enumerate(names[:2]):
        offset = 0.05 if k == 0 else min(dur * 0.45, 1.2)
        if name == "riser":
            offset = max(0.05, dur - 1.8)
        cues.append(SceneAudioCue(cue_id=f"cue_{idx + 1}_{k + 1}_{name}", type="sfx", timestamp_offset=round(offset, 2),
                                  sound_name=name, volume=SFX_VOLUME.get(name, 0.4)))
    return cues
