"""
Google Gemini Primary Creative Producer Client for Mimic.

Directly integrates Google's Gemini Developer API (default: gemini-4-hydrogen).
Produces distinct creative directions, full structured production plans, and
natural-language scene regenerations with schema validation and factual claim tracking.
"""
import asyncio
import json
import logging
import os
import re
import uuid
from ..prompt_interpreter import PromptInterpreter, is_instruction_like_topic
from ..story_engine import (
    model_prompt_block, align_ai_scene, sfx_cues, choose_voice, ALLOWED_MOODS, ALLOWED_SFX,
)
from ..themes import THEMES
from typing import Any, Dict, List, Optional
import httpx

from ...core.errors import ValidationError
from ...planning.claims import ClaimAuditor
from ...planning.validator import CreativePlanValidator
from ...schemas.common import AspectRatio, ProductionMode
from ...schemas.creative import (
    CreativeBrief,
    CreativeDirection,
    SceneRegenerateRequest,
    VisualMetaphorDetail,
)
from ...schemas.production_plan import (
    AssetReference,
    AudioInstructions,
    CreativeDirectionSummary,
    ProductionPlanSchema,
    ProductionScript,
    ProjectSettingsSummary,
    RenderingSettings,
    ScriptBeat,
)
from ...schemas.scene import (
    SceneAnimation,
    SceneAudioCue,
    SceneBackground,
    SceneCamera,
    SceneLighting,
    SceneObject,
    SceneSchema,
    SceneTransition,
    SceneTypography,
)
from ...schemas.visual_dna import VisualDNAProfile
from ..exceptions import (
    GeminiAPIError,
    GeminiAuthenticationError,
    GeminiModelNotFoundError,
    GeminiRateLimitError,
    GeminiResponseValidationError, GeminiTimeoutError,
)
from ..models_config import (
    DEFAULT_MAX_RETRIES,
    DEFAULT_TIMEOUT_SECONDS,
    DEFAULT_GEMINI_MODEL,
    GEMINI_BASE_URL,
    OBSOLETE_MODEL_IDS,
    get_default_gemini_model,
    verify_gemini_model_availability,
)

logger = logging.getLogger("mimic.creative.gemini_client")


class GeminiCreativeClient:
    """
    Client for Google Gemini Developer API.
    Acts as Mimic's Primary Creative Producer.
    """

    provider_name = "gemini"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_id: Optional[str] = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        http_client: Optional[httpx.AsyncClient] = None,
        transport: Optional[Any] = None,
    ):
        self.api_key = (api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")).strip().strip('"').strip("'").strip()
        chosen_model = (model_id or get_default_gemini_model()).strip()
        if chosen_model in OBSOLETE_MODEL_IDS:
            raise GeminiModelNotFoundError(
                f"Model '{chosen_model}' is obsolete and has been retired from Google Gemini. "
                f"Please use '{DEFAULT_GEMINI_MODEL}'. Silent substitution is disabled.",
                status_code=400,
                details={"requested_model": chosen_model, "is_obsolete": True, "provider": "gemini"},
            )
        self.model_id = chosen_model
        self.timeout = timeout
        self.max_retries = max_retries
        if transport is not None and http_client is None:
            http_client = httpx.AsyncClient(transport=transport, timeout=timeout)
        self._http_client = http_client
        self.last_directions_provenance: Optional[Dict[str, Any]] = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._http_client is not None:
            return self._http_client
        return httpx.AsyncClient(timeout=self.timeout)

    async def check_availability(self) -> Dict[str, Any]:
        """Verifies that the configured model is available in the Gemini API account."""
        client = self._get_client()
        should_close = self._http_client is None
        try:
            return await verify_gemini_model_availability(
                api_key=self.api_key,
                target_model=self.model_id,
                client=client,
                timeout=self.timeout,
            )
        finally:
            if should_close:
                await client.aclose()

    @staticmethod
    def _parse_json_response(raw_text: str) -> Any:
        raw_clean = re.sub(r"^```(?:json)?\s*", "", raw_text.strip(), flags=re.IGNORECASE)
        raw_clean = re.sub(r"```$", "", raw_clean.strip())

        try:
            return json.loads(raw_clean)
        except json.JSONDecodeError:
            pass

        match = re.search(r"```json\s*(.*?)\s*```", raw_text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass

        decoder = json.JSONDecoder()
        objs = []
        pos = 0
        while pos < len(raw_clean):
            m = re.search(r"\{", raw_clean[pos:])
            if not m:
                break
            start = pos + m.start()
            try:
                obj, end = decoder.raw_decode(raw_clean[start:])
                objs.append(obj)
                pos = start + end
            except json.JSONDecodeError:
                pos = start + 1

        if objs:
            return objs

        raise GeminiResponseValidationError(
            f"Failed to parse JSON from Gemini response. Raw text snippet: {raw_text[:200]}"
        )

    async def _post_generate_content(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.7,
        max_output_tokens: int = 8192,
    ) -> Dict[str, Any]:
        """Sends a generateContent request to Gemini API with retries and structured JSON output."""
        if not self.api_key:
            raise GeminiAuthenticationError("GEMINI_API_KEY is not configured.")

        clean_model = self.model_id.replace("models/", "")
        url = f"{GEMINI_BASE_URL}/models/{clean_model}:generateContent"
        headers = {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
        }

        body: Dict[str, Any] = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": prompt}],
                }
            ],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": temperature,
                "maxOutputTokens": max_output_tokens,
            },
        }

        if system_instruction:
            body["systemInstruction"] = {
                "parts": [{"text": system_instruction}],
            }

        client = self._get_client()
        should_close = self._http_client is None

        attempt = 0
        last_error: Optional[Exception] = None

        try:
            while attempt <= self.max_retries:
                attempt += 1
                try:
                    response = await client.post(url, headers=headers, json=body)
                    if response.status_code in (401, 403):
                        raise GeminiAuthenticationError(
                            f"Gemini API authentication failed: {response.text}",
                            status_code=response.status_code,
                        )
                    if response.status_code == 404:
                        raise GeminiModelNotFoundError(
                            f"Gemini model '{clean_model}' not found or unavailable.",
                            status_code=404,
                        )
                    if response.status_code == 429:
                        if attempt <= self.max_retries:
                            await asyncio.sleep(1.5 * attempt)
                            continue
                        raise GeminiRateLimitError(
                            "Gemini rate limit exceeded after retries.",
                            status_code=429,
                        )
                    if response.status_code == 503:
                        if attempt <= self.max_retries:
                            retry_after = response.headers.get("retry-after")
                            delay = float(retry_after) if retry_after and retry_after.isdigit() else (2.0 * attempt)
                            await asyncio.sleep(min(delay, 10.0))
                            continue
                        raise GeminiAPIError(
                            f"Gemini service unavailable (503): High demand. {response.text}",
                            status_code=503,
                        )
                    if response.status_code >= 500:
                        if attempt <= self.max_retries:
                            await asyncio.sleep(1.0 * attempt)
                            continue
                        raise GeminiAPIError(
                            f"Gemini server error: {response.text}",
                            status_code=response.status_code,
                        )
                    if response.status_code != 200:
                        raise GeminiAPIError(
                            f"Gemini API error ({response.status_code}): {response.text}",
                            status_code=response.status_code,
                        )

                    data = response.json()
                    candidates = data.get("candidates", [])
                    if not candidates:
                        raise GeminiResponseValidationError("Gemini returned empty candidate list.")

                    first = candidates[0]
                    content = first.get("content", {})
                    parts = content.get("parts", [])
                    if not parts or "text" not in parts[0]:
                        raise GeminiResponseValidationError("Gemini candidate has no text content.")

                    raw_text = parts[0]["text"]
                    return self._parse_json_response(raw_text)

                except (GeminiAuthenticationError, GeminiModelNotFoundError, GeminiRateLimitError, GeminiResponseValidationError, GeminiTimeoutError, GeminiAPIError):
                    raise
                except httpx.TimeoutException as te:
                    last_error = te
                    if attempt <= self.max_retries:
                        await asyncio.sleep(1.0 * attempt)
                        continue
                    raise GeminiTimeoutError(f"Gemini API request timed out after {self.timeout}s.") from te
                except Exception as ex:
                    last_error = ex
                    if attempt <= self.max_retries:
                        await asyncio.sleep(1.0 * attempt)
                        continue
                    raise GeminiAPIError(f"Unexpected error calling Gemini API: {ex}") from ex

            raise GeminiAPIError(f"Gemini API call failed after retries: {last_error}")
        finally:
            if should_close:
                await client.aclose()

    # --- 1. Generate Directions ---

    async def verify_model_available(self) -> str:
        res = await self.check_availability()
        if not res.get("available", False):
            raise GeminiModelNotFoundError(
                f"Gemini model '{self.model_id}' is unavailable: {res.get('error') or res.get('reason') or 'Unsupported generation method or model not found'}",
                status_code=400 if res.get("error") else 404,
                details=res,
            )
        name = res.get("verified_model_id") or res.get("name") or res.get("id") or self.model_id
        return name.replace("models/", "")

    async def _post_generate(self, prompt: str, system_instruction: Optional[str] = None) -> Dict[str, Any]:
        return await self._post_generate_content(prompt=prompt, system_instruction=system_instruction)

    async def generate_creative_directions(self, brief: CreativeBrief, dna: Optional[VisualDNAProfile] = None) -> List[CreativeDirection]:
        return await self.generate_directions(brief=brief, dna=dna)

    def _ensure_api_key(self):
        if not self.api_key or not self.api_key.strip():
            raise GeminiAuthenticationError('GEMINI_API_KEY is not set or empty.')

    async def generate_directions(
        self,
        brief: CreativeBrief,
        dna: Optional[VisualDNAProfile] = None,
    ) -> List[CreativeDirection]:
        """Generates 3 genuinely distinct creative directions using Gemini."""
        system_instruction = (
            "You are Mimic's Primary Creative Producer. You create professional, high-retention video creative "
            "directions. Output MUST be valid JSON containing an array of 3 distinct creative direction objects."
        )

        dna_summary = ""
        if dna:
            color_pal = getattr(dna, "color_palette", None)
            dom_color = getattr(color_pal, "primary", None) or getattr(color_pal, "dominant", "#FFB800")
            audio_char = getattr(dna, "audio_characteristics", None)
            pacing = getattr(audio_char, "pacing_wpm", None) or getattr(dna, "pacing_wpm", 150)
            style_desc = (
                getattr(dna, "style_archetype", None)
                or getattr(dna, "name", None)
                or "Brand DNA"
            )
            dna_summary = f"\nReference Visual DNA:\n- Style: {style_desc}\n- Dominant color: {dom_color}\n- Pacing: {pacing} WPM"

        prompt = (
            f"Analyze this creative brief and generate exactly 3 genuinely distinct creative directions.\n"
            f"Brief:\n"
            f"- Topic: {brief.topic}\n"
            f"- Prompt: {brief.prompt or 'None'}\n"
            f"- Objective: {brief.objective}\n"
            f"- Target Audience: {brief.target_audience}\n"
            f"- Platform: {brief.platform}\n"
            f"- Tone: {brief.tone}\n"
            f"- CTA: {brief.call_to_action or 'Follow for Part 2'}\n"
            f"- Creation Mode: {brief.creation_mode.value}\n"
            f"{dna_summary}\n\n"
            f"Requirements:\n"
            f"1. Generate 3 directions with completely different visual archetypes, pacing, hook strategies, and motion languages.\n"
            f"2. Each object in the returned JSON array must follow this exact schema:\n"
            f"   - direction_id: string (e.g. 'dir_01', 'dir_02', 'dir_03')\n"
            f"   - title: string\n"
            f"   - concept: string\n"
            f"   - main_visual_approach: string\n"
            f"   - narrative_approach: string\n"
            f"   - hook_strategy: string\n"
            f"   - tone: string\n"
            f"   - color_and_typography_direction: string\n"
            f"   - motion_language: string\n"
            f"   - suggested_scene_structure: list of 4-6 beat strings\n"
            f"   - why_it_fits: string\n"
            f"   - archetype: string (e.g. 'minimalist_edutainment', 'high_octane_commercial', 'technical_blueprint')\n"
            f"   - pacing_wpm: integer (130-175)\n"
            f"   - estimated_scenes: integer (4-6)\n\n"
            f"Return ONLY the JSON array."
        )

        raw = await self._post_generate_content(
            prompt=prompt,
            system_instruction=system_instruction,
            temperature=0.8,
        )

        if isinstance(raw, dict) and "directions" in raw:
            raw = raw["directions"]

        if not isinstance(raw, list) or len(raw) < 2:
            raise GeminiResponseValidationError(
                f"Expected a list of at least 2 directions from Gemini, got {type(raw)}"
            )

        directions: List[CreativeDirection] = []
        for idx, item in enumerate(raw[:3]):
            if not isinstance(item, dict):
                continue
            item.setdefault("direction_id", f"dir_{idx+1:02d}")
            item.setdefault("title", f"Direction {idx+1}")
            item.setdefault("concept", f"Concept for {brief.topic}")
            item.setdefault("main_visual_approach", "Dynamic modern kinetic motion")
            item.setdefault("narrative_approach", "Problem, mechanism, proof, action")
            item.setdefault("hook_strategy", "Counter-intuitive question")
            item.setdefault("tone", brief.tone)
            item.setdefault("color_and_typography_direction", "High contrast with bold display headings")
            item.setdefault("motion_language", "Fluid ease-in-out with spring entrances")
            item.setdefault("suggested_scene_structure", ["Hook", "Core Problem", "Solution", "CTA"])
            item.setdefault("why_it_fits", "Tailored to the target audience and platform.")
            item.setdefault("archetype", "minimalist_edutainment")
            item.setdefault("pacing_wpm", 150)
            item.setdefault("estimated_scenes", 5)

            try:
                directions.append(CreativeDirection(**item))
            except Exception as e:
                logger.warning("Failed to parse CreativeDirection item from Gemini: %s", e)

        if len(directions) < 2:
            raise GeminiResponseValidationError("Failed to validate at least 2 CreativeDirection objects from Gemini.")

        self.last_directions_provenance = {
            "provider": "gemini",
            "adapter": "gemini",
            "model": self.model_id,
            "directions_count": len(directions),
            "is_deterministic": False,
            "external_model_called": True,
        }
        return directions

    # --- 2. Generate Production Plan ---

    async def generate_production_plan(
        self,
        brief: CreativeBrief,
        direction: CreativeDirection,
        dna: Optional[VisualDNAProfile] = None,
        project_id: Optional[str] = None,
    ) -> ProductionPlanSchema:
        """Generates a complete, structured video production plan using Gemini."""
        system_instruction = (
            "You are Mimic's Primary Creative Producer. You turn a user's request, however rough, into a cinematic, "
            "emotionally specific short video plan. You separate what is SAID (narration) from what is SHOWN "
            "(visual_prompt, on-screen text) and what is HEARD (music mood, sound effects). Instructions to you are never "
            "spoken. Every scene's picture and sound illustrate that scene's own narration, and scenes progress visually."
        )

        interp, theme_name, request_block = model_prompt_block(brief)
        if is_instruction_like_topic(brief.topic, brief.prompt) and interp.subject:
            brief = brief.model_copy(update={"topic": interp.subject})
        if interp.duration_seconds and abs(float(brief.target_duration_seconds) - 30.0) < 0.01 and 6 <= interp.duration_seconds <= 180:
            brief = brief.model_copy(update={"target_duration_seconds": float(interp.duration_seconds)})
        if (brief.call_to_action or "").strip() == "Follow for Part 2" and not interp.cta:
            brief = brief.model_copy(update={"call_to_action": None})
        elif interp.cta:
            brief = brief.model_copy(update={"call_to_action": interp.cta})
        target_duration = float(brief.target_duration_seconds)

        prompt = (
            f"Generate a full video production plan for the following brief and chosen direction.\n"
            f"{request_block}\n"
            f"User's raw request (reference only; these are instructions, NOT narration):\n<<<\n{brief.prompt or brief.topic}\n>>>\n\n"
            f"Brief:\n"
            f"- Subject: {brief.topic}\n"
            f"- Objective: {brief.objective}\n"
            f"- Target Duration: {target_duration}s\n"
            f"- Platform: {brief.platform}\n"
            f"- CTA: {brief.call_to_action or 'none requested; end on an emotional closing line'}\n\n"
            f"Chosen Direction:\n"
            f"- Title: {direction.title}\n"
            f"- Archetype: {direction.archetype}\n"
            f"- Visual Style: {direction.main_visual_approach}\n"
            f"- Motion Language: {direction.motion_language}\n\n"
            f"Requirements:\n"
            f"Create a JSON object containing:\n"
            f"1. 'script':\n"
            f"   - title: string\n"
            f"   - hook: string (opening 3-second hook, spoken)\n"
            f"   - beats: list of objects {{'beat_id': string, 'title': string, 'narration': string, 'estimated_seconds': float}}\n"
            f"   - cta: string\n"
            f"   - full_narration: string (exactly the scene narrations joined; spoken words only)\n"
            f"2. 'audio': {{'music_mood': one of {ALLOWED_MOODS}, 'voice': 'male'|'female'}}\n"
            f"3. 'storyboard': list of {len(interp.scenes) if interp.scenes else '4-6'} scene objects. Each scene must include:\n"
            f"   - scene_id: string ('sc_01', 'sc_02', ...)\n"
            f"   - index: integer\n"
            f"   - duration: float (sum of all scene durations MUST equal approximately {target_duration}s; longer lines get longer scenes)\n"
            f"   - purpose: string\n"
            f"   - narrative_beat: string ('hook', 'problem', 'mechanism', 'proof', or 'cta')\n"
            f"   - badge: string (short uppercase label)\n"
            f"   - title: string (on-screen headline that matches this scene's narration)\n"
            f"   - narration: string (spoken words only for this scene)\n"
            f"   - visual_prompt: string (a vivid, specific description of what this scene SHOWS: subject, setting, lighting, camera, mood; matches the narration)\n"
            f"   - sfx: list of 1-2 names from {ALLOWED_SFX}, chosen to fit this scene's moment\n"
            f"   - keyphrase: string (punchy uppercase keyphrase)\n"
            f"   - metaphor: string (see rule 6)\n"
            f"   - background: {{'type': 'gradient', 'color_hex': '#hex', 'gradient_to_hex': '#hex', 'grid_overlay': false}} (colours that suit the subject)\n"
            f"   - camera: {{'zoom': float, 'end_zoom': float, 'pan_x': float, 'pan_y': float, 'easing': 'power2.inOut'}}\n"
            f"     * IMPORTANT: Create dynamic visual progression! Vary zooms (e.g. 1.0 to 1.15 in scene 1, 1.25 in scene 2, 0.95 in scene 3).\n"
            f"   - typography: list of {{'text': string, 'role': 'title'|'callout'|'badge', 'position_x': float, 'position_y': float, 'font_size': int, 'reveal_type': string}}\n"
            f"   - objects: list of {{'object_id': string, 'type': 'metaphor', 'metaphor': string, 'position_x': float, 'position_y': float, 'scale': float, 'entry_animation': string}}\n"
            f"   - transitions: {{'transition_in': 'cut'|'zoom_wipe'|'fade_through_dark', 'transition_out': 'cut'|'zoom_wipe'|'fade_through_dark', 'duration': 0.3}}\n"
            f"   - animation: {{'entry_type': 'spring_in', 'exit_type': 'fade_out', 'duration': 0.5}}\n"
            f"   - style_instructions: detailed rendering instruction string\n\n"
            f"Output ONLY valid JSON."
        )

        raw = await self._post_generate_content(
            prompt=prompt,
            system_instruction=system_instruction,
            temperature=0.7,
            max_output_tokens=8192,
        )

        if not isinstance(raw, dict):
            raise GeminiResponseValidationError(f"Expected JSON object from Gemini for production plan, got {type(raw)}")

        plan_id = f"plan_{uuid.uuid4().hex[:12]}"
        actual_project_id = project_id or f"proj_{uuid.uuid4().hex[:12]}"

        # Process script
        script_raw = raw.get("script", {})
        beats: List[ScriptBeat] = []
        for idx, beat_data in enumerate(script_raw.get("beats", [])):
            beats.append(ScriptBeat(
                beat_id=beat_data.get("beat_id", f"beat_{idx+1:02d}"),
                title=beat_data.get("title", f"Beat {idx+1}"),
                narration=beat_data.get("narration", ""),
                estimated_seconds=float(beat_data.get("estimated_seconds", 6.0)),
            ))

        production_script = ProductionScript(
            title=script_raw.get("title", f"Mastering {brief.topic}"),
            hook=script_raw.get("hook", f"Here is how {brief.topic} actually works."),
            beats=beats,
            cta=script_raw.get("cta", brief.call_to_action or "Follow for Part 2"),
            full_narration=script_raw.get("full_narration", " ".join(b.narration for b in beats)),
        )

        # Process storyboard scenes
        storyboard_raw = raw.get("storyboard", [])
        if not storyboard_raw:
            raise GeminiResponseValidationError("Gemini generated plan with an empty storyboard.")

        scenes: List[SceneSchema] = []
        accumulated_time = 0.0
        leak_replacements = 0
        from ...rendering.plan_adapter import SUPPORTED_METAPHORS

        for idx, s in enumerate(storyboard_raw):
            aligned = align_ai_scene(s, idx, len(storyboard_raw), interp, theme_name, brief, SUPPORTED_METAPHORS)
            leak_replacements += int(aligned["leak_replaced"])
            s = {**s, "narration": aligned["narration"], "title": aligned["title"], "metaphor": aligned["metaphor"]}
            for _o in s.get("objects", []) or []:
                if isinstance(_o, dict) and str(_o.get("metaphor", "")).lower() not in SUPPORTED_METAPHORS:
                    _o["metaphor"] = aligned["metaphor"]
            sc_id = s.get("scene_id") or f"sc_{idx+1:02d}"
            dur = max(1.0, min(60.0, float(s.get("duration", target_duration / max(1, len(storyboard_raw))))))
            start_t = accumulated_time
            end_t = start_t + dur
            accumulated_time = end_t

            # Camera
            cam_data = s.get("camera", {})
            camera = SceneCamera(
                zoom=float(cam_data.get("zoom", 1.0)),
                end_zoom=float(cam_data.get("end_zoom", cam_data.get("zoom", 1.0) * 1.1)),
                pan_x=float(cam_data.get("pan_x", 0.0)),
                pan_y=float(cam_data.get("pan_y", 0.0)),
                easing=cam_data.get("easing", "power2.inOut"),
            )

            # Transitions
            trans_data = s.get("transitions", {})
            transitions = SceneTransition(
                transition_in=trans_data.get("transition_in", "cut"),
                transition_out=trans_data.get("transition_out", "cut"),
                duration=float(trans_data.get("duration", 0.2)),
            )

            # Background
            bg_data = s.get("background", {})
            background = SceneBackground(
                type=bg_data.get("type", "solid"),
                color_hex=bg_data.get("color_hex", THEMES[theme_name]["palette"][0]),
                gradient_to_hex=bg_data.get("gradient_to_hex"),
                grid_overlay=bg_data.get("grid_overlay", False),
            )

            # Typography
            typography: List[SceneTypography] = []
            for t_i, t in enumerate(s.get("typography", [])):
                t_text = t.get("text", s.get("title", ""))
                if t_i == 0 or PromptInterpreter.echoes_instructions(t_text, interp, brief.prompt):
                    t_text = aligned["title"] if t_i == 0 else s.get("keyphrase", "") or aligned["title"]
                typography.append(SceneTypography(
                    text=t_text,
                    role=t.get("role", "title"),
                    position_x=float(t.get("position_x", 0.5)),
                    position_y=float(t.get("position_y", 0.2)),
                    font_size=int(t.get("font_size", 28)),
                    reveal_type=t.get("reveal_type", "spring_in"),
                ))
            if not typography:
                typography.append(SceneTypography(
                    text=s.get("title", f"Scene {idx+1}"),
                    role="title",
                    position_x=0.5,
                    position_y=0.2,
                ))

            # Objects
            objects: List[SceneObject] = []
            for o_idx, o in enumerate(s.get("objects", [])):
                objects.append(SceneObject(
                    object_id=o.get("object_id", f"obj_{idx+1}_{o_idx+1}"),
                    type=o.get("type", "metaphor"),
                    metaphor=o.get("metaphor", s.get("metaphor", "network")),
                    position_x=float(o.get("position_x", 0.5)),
                    position_y=float(o.get("position_y", 0.5)),
                    scale=float(o.get("scale", 1.0)),
                    entry_animation=o.get("entry_animation", "spring_in"),
                ))
            if not objects:
                objects.append(SceneObject(
                    object_id=f"obj_{idx+1}_1",
                    type="metaphor",
                    metaphor=s.get("metaphor", "network"),
                    position_x=0.5,
                    position_y=0.5,
                ))

            # Narration
            narration = s.get("narration", f"Scene {idx+1} voiceover.")

            # Metaphor detail
            metaphor_detail = VisualMetaphorDetail(
                concept=s.get("purpose", s.get("title", "Core Concept")),
                visual_object=s.get("metaphor", "network"),
                rationale=f"Represents {s.get('metaphor', 'network')} in the context of {brief.topic}",
                suggested_animation=s.get("style_instructions", "Scale in with spring easing"),
            )

            # Build claims
            scene_claims = [ClaimAuditor.metaphor_claim(metaphor_detail.visual_object, metaphor_detail.concept)]
            if narration:
                scene_claims.extend(ClaimAuditor.classify_text(narration, brief, location="narration", origin=sc_id))
            scene_claims.extend(ClaimAuditor.claims_for_typography([(t.role, t.text) for t in typography], brief))

            scene = SceneSchema(
                scene_id=sc_id,
                index=idx,
                duration=dur,
                start_time=start_t,
                end_time=end_t,
                purpose=s.get("purpose", s.get("title")),
                narrative_beat=s.get("narrative_beat", "core_concept"),
                badge=s.get("badge", "CONCEPT"),
                title=s.get("title", f"Scene {idx+1}"),
                narration=narration,
                keyphrase=s.get("keyphrase", ""),
                metaphor=s.get("metaphor", "network"),
                metaphor_detail=metaphor_detail,
                background=background,
                objects=objects,
                typography=typography,
                camera=camera,
                transitions=transitions,
                style_instructions=s.get("style_instructions"),
                audio_cues=sfx_cues(aligned["sfx"], dur, idx),
                visual_prompt=aligned["visual_prompt"],
                sound_design=", ".join(aligned["sfx"]),
                claims=scene_claims,
            )
            scenes.append(scene)

        # Harmonize total duration to match target
        actual_total = sum(sc.duration for sc in scenes)
        if abs(actual_total - target_duration) > 2.0 and scenes:
            scale_factor = target_duration / actual_total
            cur_time = 0.0
            for sc in scenes:
                sc.duration = round(sc.duration * scale_factor, 2)
                sc.start_time = round(cur_time, 2)
                cur_time += sc.duration
                sc.end_time = round(cur_time, 2)
            actual_total = sum(sc.duration for sc in scenes)

        # The spoken script is exactly what the scenes say (no instruction text can hide in it).
        production_script.full_narration = " ".join(sc.narration for sc in scenes)
        production_script.hook = scenes[0].narration
        production_script.beats = [ScriptBeat(beat_id=f"beat_{i+1:02d}", title=sc.title, narration=sc.narration,
                                              estimated_seconds=sc.duration) for i, sc in enumerate(scenes)]
        if PromptInterpreter.echoes_instructions(production_script.title, interp, brief.prompt):
            production_script.title = interp.title or interp.subject or brief.topic
        audio_raw = raw.get("audio", {}) if isinstance(raw.get("audio"), dict) else {}
        music_mood = audio_raw.get("music_mood") if audio_raw.get("music_mood") in ALLOWED_MOODS else (interp.music_mood or THEMES[theme_name]["music"])
        if audio_raw.get("voice") in ("male", "female") and not interp.voice_gender:
            interp.voice_gender = audio_raw["voice"]
        voice_id = choose_voice(interp, THEMES[theme_name]["voice"])

        plan_claims = [c for sc in scenes for c in sc.claims]

        plan = ProductionPlanSchema(
            plan_id=plan_id,
            project_id=actual_project_id,
            project_settings=ProjectSettingsSummary(
                aspect_ratio=brief.aspect_ratio.value,
                width=720 if brief.aspect_ratio == AspectRatio.ratio_9_16 else 1280,
                height=1280 if brief.aspect_ratio == AspectRatio.ratio_9_16 else 720,
            ),
            creative_direction=CreativeDirectionSummary(
                topic=brief.topic,
                target_audience=brief.target_audience,
                tone=brief.tone,
                hook_strategy=direction.hook_strategy,
                visual_style=direction.main_visual_approach,
                direction_id=direction.direction_id,
                title=direction.title,
                concept=direction.concept,
                why_it_fits=direction.why_it_fits,
            ),
            script=production_script,
            storyboard=scenes,
            scene_sequence=[sc.scene_id for sc in scenes],
            claims=plan_claims,
            target_duration_seconds=target_duration,
            actual_duration_seconds=round(actual_total, 2),
            asset_references=brief.asset_references,
            audio_instructions=AudioInstructions(
                voice_id=voice_id,
                voice_provider="edge",
                bgm_track=f"procedural_{music_mood}",
                bgm_volume=0.18,
                music_mood=music_mood,
                sfx_enabled=True,
                ducking_db=-14.0,
            ),
            rendering_settings=RenderingSettings(
                engine_type="motion_canvas",
            ),
            creative_brief=brief,
            selected_direction=direction,
            creation_mode=brief.creation_mode.value,
            provenance={
                "provider": "gemini",
                "actual_provider_used": "gemini",
                "model": self.model_id,
                "is_deterministic": False,
                "external_model_called": True,
                "fallback_occurred": False,
                "creation_mode": brief.creation_mode.value,
                "notes": f"Generated using Google Gemini ({self.model_id}) with dynamic scene progression.",
                "theme": theme_name,
                "prompt_interpretation": {"subject": interp.subject, "title": interp.title, "music_mood": music_mood,
                                          "user_script_lines": len(interp.script_lines), "user_scenes": len(interp.scenes)},
                "instruction_leaks_replaced": leak_replacements,
            },
        )

        CreativePlanValidator.validate_plan_structure(plan, target_duration=target_duration)
        plan.quality_report = CreativePlanValidator.evaluate_quality(plan, brief=brief)

        return plan

    # --- 3. Regenerate Scene ---

    async def regenerate_scene(
        self,
        scene_id: str,
        plan: ProductionPlanSchema,
        request: SceneRegenerateRequest,
        brief: Optional[CreativeBrief] = None,
    ) -> SceneSchema:
        """Regenerates a single scene using Gemini based on natural language instructions."""
        target_scene = next((s for s in plan.storyboard if s.scene_id == scene_id), None)
        if not target_scene:
            raise ValidationError(f"Scene with ID '{scene_id}' not found in production plan.")

        system_instruction = (
            "You are Mimic's Primary Creative Producer. You update a single scene based on user feedback. "
            "CRITICAL: Do NOT turn visual instructions (e.g. camera, background, transitions, lighting) into narration! "
            "Only change narration if the user explicitly asks for narration changes or provides a narration override. "
            "Return the complete updated scene as a single JSON object matching the SceneSchema."
        )

        creative_dir = getattr(plan, "creative_direction", None)
        concept_title = (
            getattr(creative_dir, "concept", None)
            or getattr(creative_dir, "title", None)
            or "Video"
        )

        prompt = (
            f"Update scene '{scene_id}' in the video plan for '{concept_title}'.\n\n"
            f"Current Scene Details:\n"
            f"- Title: {target_scene.title}\n"
            f"- Narration: {target_scene.narration}\n"
            f"- Metaphor: {target_scene.metaphor}\n"
            f"- Duration: {target_scene.duration}s\n"
            f"- Camera: zoom={target_scene.camera.zoom}, end_zoom={target_scene.camera.end_zoom}\n"
            f"- Background: {target_scene.background.color_hex}\n\n"
            f"User Instructions:\n"
            f"- Instructions: {request.instructions or 'None'}\n"
            f"- Metaphor Override: {request.metaphor_override or 'None'}\n"
            f"- Narration Override: {request.narration_override or 'None'}\n"
            f"- Title Override: {request.title_override or 'None'}\n\n"
            f"Requirements:\n"
            f"1. Apply visual instructions to visual properties (camera, background, transitions, objects, style_instructions).\n"
            f"2. Keep the scene duration at {target_scene.duration}s unless instructed otherwise.\n"
            f"3. Return ONLY a single JSON object with the updated scene fields:\n"
            f"   scene_id, title, narration, duration, purpose, narrative_beat, badge, keyphrase, "
            f"   metaphor, background, camera, objects, typography, transitions, style_instructions.\n"
        )

        raw = await self._post_generate_content(
            prompt=prompt,
            system_instruction=system_instruction,
            temperature=0.6,
        )

        if not isinstance(raw, dict):
            raise GeminiResponseValidationError(f"Expected JSON object for regenerated scene, got {type(raw)}")

        # Apply explicit overrides if provided
        title = request.title_override or raw.get("title") or target_scene.title
        narration = request.narration_override or raw.get("narration") or target_scene.narration
        metaphor = request.metaphor_override or raw.get("metaphor") or target_scene.metaphor

        # Guard against visual instructions leaking into narration if no explicit narration override
        if not request.narration_override and request.instructions:
            inst_lower = request.instructions.lower()
            if any(k in inst_lower for k in ["camera", "background", "zoom", "cinematic", "lighting", "darker", "visual"]):
                if not any(nk in inst_lower for nk in ["say", "narrat", "voiceover", "speak", "text to speech"]):
                    # Keep existing narration if Gemini mistakenly altered narration based on visual prompt
                    narration = target_scene.narration

        # Camera - check nested object and flat keys
        cam_data = raw.get("camera", {}) if isinstance(raw.get("camera"), dict) else {}
        chosen_zoom = cam_data.get("zoom") or raw.get("camera_zoom") or target_scene.camera.zoom
        chosen_end_zoom = cam_data.get("end_zoom") or raw.get("camera_end_zoom") or (float(chosen_zoom) * 1.1)
        chosen_pan_x = cam_data.get("pan_x") or raw.get("camera_pan_x") or target_scene.camera.pan_x
        chosen_pan_y = cam_data.get("pan_y") or raw.get("camera_pan_y") or target_scene.camera.pan_y
        chosen_easing = cam_data.get("easing") or raw.get("camera_easing") or target_scene.camera.easing

        camera = SceneCamera(
            zoom=float(chosen_zoom),
            end_zoom=float(chosen_end_zoom),
            pan_x=float(chosen_pan_x),
            pan_y=float(chosen_pan_y),
            easing=str(chosen_easing),
        )

        # Background
        bg_data = raw.get("background", {})
        background = SceneBackground(
            type=bg_data.get("type", target_scene.background.type),
            color_hex=bg_data.get("color_hex", target_scene.background.color_hex),
            grid_overlay=bg_data.get("grid_overlay", target_scene.background.grid_overlay),
        )

        # Transitions - support nested transitions dict or flat transition_type
        tr_data = raw.get("transitions", {}) if isinstance(raw.get("transitions"), dict) else {}
        transition_in = tr_data.get("transition_in") or raw.get("transition_type") or target_scene.transitions.transition_in
        transition_out = tr_data.get("transition_out") or target_scene.transitions.transition_out
        transitions = SceneTransition(
            transition_in=str(transition_in),
            transition_out=str(transition_out),
            duration=float(tr_data.get("duration", target_scene.transitions.duration)),
        )

        # Typography
        typography: List[SceneTypography] = []
        for t in raw.get("typography", []):
            typography.append(SceneTypography(
                text=t.get("text", title),
                role=t.get("role", "title"),
                position_x=float(t.get("position_x", 0.5)),
                position_y=float(t.get("position_y", 0.2)),
                font_size=int(t.get("font_size", 28)),
            ))
        if not typography:
            typography = target_scene.typography

        # Objects
        objects: List[SceneObject] = []
        for o_idx, o in enumerate(raw.get("objects", [])):
            objects.append(SceneObject(
                object_id=o.get("object_id", f"obj_{scene_id}_{o_idx+1}"),
                type=o.get("type", "metaphor"),
                metaphor=o.get("metaphor", metaphor),
                position_x=float(o.get("position_x", 0.5)),
                position_y=float(o.get("position_y", 0.5)),
                scale=float(o.get("scale", 1.0)),
            ))
        if not objects:
            objects = target_scene.objects

        metaphor_detail = VisualMetaphorDetail(
            concept=raw.get("purpose", title),
            visual_object=metaphor,
            rationale=f"Updated metaphor for {title}",
            suggested_animation=raw.get("style_instructions", "Dynamic reveal"),
        )

        # Build claims
        topic_val = getattr(plan.creative_direction, 'concept', getattr(plan.creative_direction, 'title', 'Topic'))
        brief_to_use = brief or plan.creative_brief or CreativeBrief(topic=topic_val)
        scene_claims = [ClaimAuditor.metaphor_claim(metaphor_detail.visual_object, metaphor_detail.concept)]
        if narration:
            scene_claims.extend(ClaimAuditor.classify_text(narration, brief_to_use, location="narration", origin=scene_id))
        scene_claims.extend(ClaimAuditor.claims_for_typography([(t.role, t.text) for t in typography], brief_to_use))

        updated_scene = SceneSchema(
            scene_id=scene_id,
            index=target_scene.index,
            duration=target_scene.duration,
            start_time=target_scene.start_time,
            end_time=target_scene.end_time,
            purpose=raw.get("purpose", target_scene.purpose),
            narrative_beat=raw.get("narrative_beat", target_scene.narrative_beat),
            badge=raw.get("badge", target_scene.badge),
            title=title,
            narration=narration,
            keyphrase=raw.get("keyphrase", target_scene.keyphrase),
            metaphor=metaphor,
            metaphor_detail=metaphor_detail,
            background=background,
            objects=objects,
            typography=typography,
            camera=camera,
            transitions=transitions,
            style_instructions=raw.get("style_instructions", target_scene.style_instructions),
            claims=scene_claims,
        )

        # Replace in storyboard and update plan claims
        for idx, sc in enumerate(plan.storyboard):
            if sc.scene_id == scene_id:
                plan.storyboard[idx] = updated_scene
                break

        plan.claims = [c for sc in plan.storyboard for c in sc.claims]
        plan.quality_report = CreativePlanValidator.evaluate_quality(plan, brief=brief_to_use)

        return updated_scene

# Export alias



GeminiClient = GeminiCreativeClient
