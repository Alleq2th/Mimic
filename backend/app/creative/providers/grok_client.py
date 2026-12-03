"""
xAI Grok Independent Creative Reviewer Client for Mimic.

Directly integrates xAI API (/v1/chat/completions; default: grok-4.7).
Provides independent critique, detects repetitive scenes, checks narration-visual alignment,
identifies vague visual instructions, and suggests concrete structural improvements that
can be validated and incorporated into production plans before rendering.
"""
import asyncio
import json
import logging
import os
import re
from typing import Any, Dict, List, Optional
import httpx
from pydantic import BaseModel, Field

from ...planning.validator import CreativePlanValidator
from ...schemas.creative import CreativeBrief, CreativeDirection
from ...schemas.production_plan import ProductionPlanSchema
from ..exceptions import (
    GrokAPIError,
    GrokAuthenticationError,
    GrokModelNotFoundError,
    GrokRateLimitError,
    GrokResponseValidationError, GrokTimeoutError,
)
from ..models_config import (
    DEFAULT_MAX_RETRIES,
    DEFAULT_TIMEOUT_SECONDS,
    DEFAULT_GROK_MODEL,
    GROK_BASE_URL,
    OBSOLETE_MODEL_IDS,
    get_default_grok_model,
    verify_grok_model_availability,
)

logger = logging.getLogger("mimic.creative.grok_client")

SUPPORTED_EASINGS = {
    "power1.in", "power1.out", "power1.inOut",
    "power2.in", "power2.out", "power2.inOut",
    "power3.in", "power3.out", "power3.inOut",
    "sine.in", "sine.out", "sine.inOut",
    "expo.in", "expo.out", "expo.inOut",
    "none", "linear",
}

SUPPORTED_TRANSITIONS = {
    "cut", "fade_through_dark", "zoom_wipe", "crossfade",
    "slide_left", "slide_right", "none",
}

SUPPORTED_TYPOGRAPHY_REVEALS = {
    "auto", "none", "word", "char", "scale_tracking", "fade", "spring_in"
}


class SceneImprovementRecommendation(BaseModel):
    """Specific actionable recommendation to improve an individual scene."""
    scene_id: str
    issue_detected: str = Field(..., description="Why this scene needs refinement (e.g. repetitive camera, vague instruction)")
    suggested_camera_zoom: Optional[float] = Field(default=None, ge=0.5, le=2.5)
    suggested_camera_end_zoom: Optional[float] = Field(default=None, ge=0.5, le=2.5)
    suggested_camera_pan_x: Optional[float] = Field(default=None, ge=-1.0, le=1.0)
    suggested_camera_pan_y: Optional[float] = Field(default=None, ge=-1.0, le=1.0)
    suggested_camera_easing: Optional[str] = None
    suggested_transition_in: Optional[str] = None
    suggested_transition_out: Optional[str] = None
    suggested_visual_instructions: Optional[str] = None
    suggested_typography_reveal: Optional[str] = None

    @property
    def camera_zoom(self) -> Optional[float]:
        return self.suggested_camera_zoom

    @property
    def camera_end_zoom(self) -> Optional[float]:
        return self.suggested_camera_end_zoom

    @property
    def camera_easing(self) -> Optional[str]:
        return self.suggested_camera_easing

    @property
    def transition_in(self) -> Optional[str]:
        return self.suggested_transition_in

    @property
    def visual_instructions(self) -> Optional[str]:
        return self.suggested_visual_instructions


class GrokReviewReport(BaseModel):
    """Structured quality-control critique and improvement report produced by Grok."""
    reviewer_provider: str = "xai"
    reviewer_model: str = "grok-4.7"
    review_completed: bool = True
    critique: str = Field(..., description="Independent critical appraisal of the narrative and visual composition")
    narrative_progression_assessment: str = Field(..., description="Evaluation of opening hook, middle mechanism, and closing CTA")
    repetitive_scenes: List[Dict[str, Any]] = Field(default_factory=list, description="Scenes with repeated framing or static setups")
    alignment_issues: List[Dict[str, Any]] = Field(default_factory=list, description="Narration voiceover claims not represented visually")
    vague_instructions: List[Dict[str, Any]] = Field(default_factory=list, description="Abstract or non-executable visual instructions")
    scene_recommendations: List[SceneImprovementRecommendation] = Field(default_factory=list)

    @property
    def recommendations(self) -> List[SceneImprovementRecommendation]:
        return self.scene_recommendations
    narration_visual_alignment_score: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    pacing_evaluation: Optional[str] = None
    applied_recommendations_count: int = 0
    error: Optional[str] = None


class GrokReviewClient:
    """
    Client for xAI Grok API.
    Acts as Mimic's Independent Creative Reviewer.
    """

    provider_name = "xai"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_id: Optional[str] = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        http_client: Optional[httpx.AsyncClient] = None,
        transport: Optional[Any] = None,
    ):
        self.api_key = (api_key if api_key is not None else os.getenv("XAI_API_KEY", "")).strip().strip('"').strip("'").strip()
        chosen_model = (model_id or get_default_grok_model()).strip()
        if chosen_model in OBSOLETE_MODEL_IDS:
            raise GrokModelNotFoundError(
                f"Model '{chosen_model}' is obsolete and has been retired from xAI Grok. "
                f"Please use '{DEFAULT_GROK_MODEL}'. Silent substitution is disabled.",
                status_code=400,
                details={"requested_model": chosen_model, "is_obsolete": True, "provider": "xai"},
            )
        self.model_id = chosen_model
        self.timeout = timeout
        self.max_retries = max_retries
        if transport is not None and http_client is None:
            http_client = httpx.AsyncClient(transport=transport, timeout=timeout)
        self._http_client = http_client

    def _get_client(self) -> httpx.AsyncClient:
        if self._http_client is not None:
            return self._http_client
        return httpx.AsyncClient(timeout=self.timeout)

    async def check_availability(self) -> Dict[str, Any]:
        """Verifies that the configured model is available in the xAI account."""
        client = self._get_client()
        should_close = self._http_client is None
        try:
            return await verify_grok_model_availability(
                api_key=self.api_key,
                target_model=self.model_id,
                client=client,
                timeout=self.timeout,
            )
        finally:
            if should_close:
                await client.aclose()

    async def _post_chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.4,
    ) -> Dict[str, Any]:
        """Calls xAI /v1/chat/completions with JSON object response format and retries."""
        if not self.api_key:
            raise GrokAuthenticationError("XAI_API_KEY is not configured.")

        url = f"{GROK_BASE_URL}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        body = {
            "model": self.model_id,
            "messages": messages,
            "response_format": {"type": "json_object"},
            "temperature": temperature,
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
                        raise GrokAuthenticationError(
                            f"xAI Grok authentication failed: {response.text}",
                            status_code=response.status_code,
                        )
                    if response.status_code == 404:
                        raise GrokModelNotFoundError(
                            f"xAI Grok model '{self.model_id}' not found or unavailable.",
                            status_code=404,
                        )
                    if response.status_code == 429:
                        if attempt <= self.max_retries:
                            await asyncio.sleep(1.5 * attempt)
                            continue
                        raise GrokRateLimitError(
                            "xAI Grok rate limit exceeded after retries.",
                            status_code=429,
                        )
                    if response.status_code >= 500:
                        if attempt <= self.max_retries:
                            await asyncio.sleep(1.0 * attempt)
                            continue
                        raise GrokAPIError(
                            f"xAI Grok server error: {response.text}",
                            status_code=response.status_code,
                        )
                    if response.status_code != 200:
                        raise GrokAPIError(
                            f"xAI Grok API error ({response.status_code}): {response.text}",
                            status_code=response.status_code,
                        )

                    data = response.json()
                    choices = data.get("choices", [])
                    if not choices:
                        raise GrokResponseValidationError("Grok returned empty choices array.")

                    message = choices[0].get("message", {})
                    content = message.get("content", "")
                    if not content:
                        raise GrokResponseValidationError("Grok returned empty message content.")

                    try:
                        return json.loads(content)
                    except json.JSONDecodeError as jde:
                        match = re.search(r"```json\s*(.*?)\s*```", content, re.DOTALL)
                        if match:
                            return json.loads(match.group(1))
                        raise GrokResponseValidationError(
                            f"Failed to parse JSON from Grok response: {jde}. Raw content: {content[:200]}"
                        ) from jde

                except (GrokAuthenticationError, GrokModelNotFoundError, GrokRateLimitError, GrokResponseValidationError, GrokTimeoutError, GrokAPIError):
                    raise
                except httpx.TimeoutException as te:
                    last_error = te
                    if attempt <= self.max_retries:
                        await asyncio.sleep(1.0 * attempt)
                        continue
                    raise GrokTimeoutError(f"xAI Grok API request timed out after {self.timeout}s.") from te
                except Exception as ex:
                    last_error = ex
                    if attempt <= self.max_retries:
                        await asyncio.sleep(1.0 * attempt)
                        continue
                    raise GrokAPIError(f"Unexpected error calling xAI Grok API: {ex}") from ex

            raise GrokAPIError(f"xAI Grok API call failed after retries: {last_error}")
        finally:
            if should_close:
                await client.aclose()

    # --- Review Production Plan ---

    async def verify_model_available(self) -> str:
        res = await self.check_availability()
        if not res.get("available", False):
            raise GrokModelNotFoundError(
                f"xAI Grok model '{self.model_id}' is unavailable: {res.get('error') or res.get('reason') or 'Unsupported modalities or model not found'}",
                status_code=400 if res.get("error") else 404,
                details=res,
            )
        return res.get("verified_model_id") or res.get("id") or self.model_id

    async def _post_chat(self, system_prompt: str, user_prompt: str) -> Dict[str, Any]:
        messages = [
            {'role': 'system', 'content': system_prompt},
            {'role': 'user', 'content': user_prompt}
        ]
        return await self._post_chat_completion(messages=messages)

    def _ensure_api_key(self):
        if not self.api_key or not self.api_key.strip():
            raise GrokAuthenticationError('XAI_API_KEY is not set or empty.')

    def apply_recommendations(self, plan: ProductionPlanSchema, review: 'GrokReviewReport') -> ProductionPlanSchema:
        return apply_review_recommendations(plan=plan, review=review)

    async def review_production_plan(
        self,
        plan: ProductionPlanSchema,
        brief: Optional[CreativeBrief] = None,
    ) -> GrokReviewReport:
        """
        Independently reviews a production plan created by Gemini.
        Detects repetitive scenes, checks alignment, and returns structured improvement recommendations.
        """
        system_prompt = (
            "You are Mimic's Independent Creative Reviewer. You are a senior creative director and motion graphics critic. "
            "Your role is to independently audit and critique video production plans produced by the primary creative generator. "
            "Critique honestly. Do not merely praise or echo the input. Identify repetitive setups, static camera shots, "
            "and vague visual instructions. Provide concrete, actionable improvement recommendations with exact camera, "
            "transition, and visual instruction improvements. Output MUST be valid JSON matching the review schema."
        )

        scenes_summary = []
        for s in plan.storyboard:
            scenes_summary.append({
                "scene_id": s.scene_id,
                "title": s.title,
                "duration": s.duration,
                "narration": s.narration,
                "metaphor": s.metaphor,
                "camera_zoom": s.camera.zoom,
                "camera_end_zoom": s.camera.end_zoom,
                "camera_easing": s.camera.easing,
                "transition_in": s.transitions.transition_in,
                "transition_out": s.transitions.transition_out,
                "typography_count": len(s.typography),
                "style_instructions": s.style_instructions,
            })

        creative_dir = getattr(plan, "creative_direction", None)
        topic = (
            getattr(creative_dir, "concept", None)
            or getattr(creative_dir, "title", None)
            or "Video Plan"
        )
        visual_style = (
            getattr(creative_dir, "main_visual_approach", None)
            or getattr(creative_dir, "visual_style", None)
            or "Dynamic"
        )
        hook_strategy = getattr(creative_dir, "hook_strategy", "Hook")

        user_prompt = (
            f"Review this video production plan independently.\n\n"
            f"Topic: {topic}\n"
            f"Visual Style: {visual_style}\n"
            f"Hook Strategy: {hook_strategy}\n"
            f"Storyboard Scenes:\n{json.dumps(scenes_summary, indent=2)}\n\n"
            f"Audit tasks:\n"
            f"1. Detect repetitive scenes (e.g. repeated static camera zooms, same transitions, identical layouts).\n"
            f"2. Check narration-to-visual alignment (does voiceover mention things visuals don't show?).\n"
            f"3. Identify vague or unsupported visual instructions.\n"
            f"4. Assess narrative progression (opening hook, middle tension/mechanism, closing CTA).\n"
            f"5. Suggest concrete scene improvements (camera zooms 0.5-2.0, transitions like 'fade_through_dark' or 'zoom_wipe', "
            f"   easings like 'power2.inOut', concrete visual instructions).\n\n"
            f"Return a JSON object with this exact structure:\n"
            f"{{\n"
            f"  \"critique\": \"Comprehensive 2-3 sentence critique of pacing and visual variety\",\n"
            f"  \"narrative_progression_assessment\": \"Assessment of hook, middle, and closing arc\",\n"
            f"  \"repetitive_scenes\": [{{\"scene_id\": \"...\", \"issue\": \"...\"}}],\n"
            f"  \"alignment_issues\": [{{\"scene_id\": \"...\", \"narration_phrase\": \"...\", \"issue\": \"...\"}}],\n"
            f"  \"vague_instructions\": [{{\"scene_id\": \"...\", \"vague_text\": \"...\", \"suggestion\": \"...\"}}],\n"
            f"  \"scene_recommendations\": [\n"
            f"    {{\n"
            f"      \"scene_id\": \"...\",\n"
            f"      \"issue_detected\": \"...\",\n"
            f"      \"suggested_camera_zoom\": 1.15,\n"
            f"      \"suggested_camera_end_zoom\": 1.30,\n"
            f"      \"suggested_camera_easing\": \"power2.inOut\",\n"
            f"      \"suggested_transition_in\": \"cut\",\n"
            f"      \"suggested_transition_out\": \"fade_through_dark\",\n"
            f"      \"suggested_visual_instructions\": \"Specific layout and motion direction\"\n"
            f"    }}\n"
            f"  ]\n"
            f"}}"
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        raw = await self._post_chat_completion(messages=messages, temperature=0.3)

        recommendations: List[SceneImprovementRecommendation] = []
        for r in raw.get("scene_recommendations", []):
            if not isinstance(r, dict) or "scene_id" not in r:
                continue
            try:
                # Clamp zoom numbers safely
                if "suggested_camera_zoom" in r and r["suggested_camera_zoom"] is not None:
                    r["suggested_camera_zoom"] = max(0.5, min(2.5, float(r["suggested_camera_zoom"])))
                if "suggested_camera_end_zoom" in r and r["suggested_camera_end_zoom"] is not None:
                    r["suggested_camera_end_zoom"] = max(0.5, min(2.5, float(r["suggested_camera_end_zoom"])))
                recommendations.append(SceneImprovementRecommendation(**r))
            except Exception as e:
                logger.warning("Skipping invalid recommendation item from Grok: %s", e)

        return GrokReviewReport(
            reviewer_provider="xai",
            reviewer_model=self.model_id,
            review_completed=True,
            critique=raw.get("critique", "Plan audited for pacing and visual coherence."),
            narrative_progression_assessment=raw.get("narrative_progression_assessment", "Standard beat progression."),
            repetitive_scenes=raw.get("repetitive_scenes", []),
            alignment_issues=raw.get("alignment_issues", []),
            vague_instructions=raw.get("vague_instructions", []),
            scene_recommendations=recommendations,
            narration_visual_alignment_score=raw.get("narration_visual_alignment_score"),
            pacing_evaluation=raw.get("pacing_evaluation"),
        )


def apply_review_recommendations(
    plan: ProductionPlanSchema,
    review: GrokReviewReport,
    brief: Optional[CreativeBrief] = None,
) -> ProductionPlanSchema:
    """
    Validates and incorporates Grok's improvement recommendations into the production plan.
    Ensures that only supported, schema-compliant settings are applied and that structural integrity is preserved.
    """
    if not review.review_completed:
        # Record incomplete review honestly
        plan.provenance["reviewer_provider"] = "xai_grok"
        plan.provenance["reviewer_model"] = review.reviewer_model
        plan.provenance["review_completed"] = False
        plan.provenance["grok_review"] = {
            "reviewer_provider": review.reviewer_provider,
            "reviewer_model": review.reviewer_model,
            "review_completed": False,
            "error": review.error or "Review incomplete",
            "notes": "Independent review was not completed.",
        }
        return plan

    applied_count = 0
    scenes_by_id = {s.scene_id: s for s in plan.storyboard}

    for rec in review.scene_recommendations:
        target_scene = scenes_by_id.get(rec.scene_id)
        if not target_scene:
            continue

        changed = False

        # Apply camera zoom
        if rec.suggested_camera_zoom is not None and 0.5 <= rec.suggested_camera_zoom <= 2.5:
            target_scene.camera.zoom = rec.suggested_camera_zoom
            changed = True
        if rec.suggested_camera_end_zoom is not None and 0.5 <= rec.suggested_camera_end_zoom <= 2.5:
            target_scene.camera.end_zoom = rec.suggested_camera_end_zoom
            changed = True

        # Apply camera pan
        if rec.suggested_camera_pan_x is not None:
            target_scene.camera.pan_x = float(rec.suggested_camera_pan_x)
            changed = True
        if rec.suggested_camera_pan_y is not None:
            target_scene.camera.pan_y = float(rec.suggested_camera_pan_y)
            changed = True

        # Apply camera easing
        if rec.suggested_camera_easing and rec.suggested_camera_easing in SUPPORTED_EASINGS:
            target_scene.camera.easing = rec.suggested_camera_easing
            changed = True

        # Apply transitions
        if rec.suggested_transition_in and rec.suggested_transition_in in SUPPORTED_TRANSITIONS:
            target_scene.transitions.transition_in = rec.suggested_transition_in
            changed = True
        if rec.suggested_transition_out and rec.suggested_transition_out in SUPPORTED_TRANSITIONS:
            target_scene.transitions.transition_out = rec.suggested_transition_out
            changed = True

        # Apply visual instructions
        if rec.suggested_visual_instructions and rec.suggested_visual_instructions.strip():
            target_scene.style_instructions = rec.suggested_visual_instructions.strip()
            changed = True

        if changed:
            applied_count += 1

    review.applied_recommendations_count = applied_count

    # Record complete review in plan provenance
    plan.provenance["reviewer_provider"] = "xai_grok"
    plan.provenance["reviewer_model"] = review.reviewer_model
    plan.provenance["review_completed"] = True
    plan.provenance["recommendations_applied"] = applied_count
    plan.provenance["grok_review"] = {
        "reviewer_provider": review.reviewer_provider,
        "reviewer_model": review.reviewer_model,
        "review_completed": True,
        "critique": review.critique,
        "narrative_progression_assessment": review.narrative_progression_assessment,
        "repetitive_scenes_detected": len(review.repetitive_scenes),
        "alignment_issues_detected": len(review.alignment_issues),
        "vague_instructions_detected": len(review.vague_instructions),
        "recommendations_applied": applied_count,
    }

    # Re-evaluate plan structure and quality report
    brief_to_use = brief or plan.creative_brief or CreativeBrief(topic=plan.creative_direction.topic)
    CreativePlanValidator.validate_plan_structure(plan)
    plan.quality_report = CreativePlanValidator.evaluate_quality(plan, brief=brief_to_use)

    return plan

# Export aliases



GrokClient = GrokReviewClient
GrokPlanReview = GrokReviewReport
GrokSceneRecommendation = SceneImprovementRecommendation
