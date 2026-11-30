import re
from typing import List, Dict, Any, Optional
from ..schemas.production_plan import ProductionPlanSchema
from ..schemas.scene import SceneSchema
from ..schemas.creative import CreativeBrief, PlanQualityScore
from ..schemas.common import AspectRatio
from ..core.errors import ValidationError


class CreativePlanValidator:
    """Validates structural integrity and evaluates creative quality for video production plans."""

    TARGET_WPM_MIN = 110.0
    TARGET_WPM_MAX = 180.0
    OPTIMAL_WPM = 145.0

    @classmethod
    def validate_plan_structure(
        cls,
        plan: ProductionPlanSchema,
        target_duration: Optional[float] = None
    ) -> List[str]:
        """
        Performs strict structural validation on a production plan.
        Raises ValidationError if any hard requirement is violated.
        """
        errors = []

        if not plan.storyboard or len(plan.storyboard) == 0:
            errors.append("Production plan must contain at least one storyboard scene.")

        # Check stable and unique scene IDs
        seen_ids = set()
        for idx, scene in enumerate(plan.storyboard):
            if not scene.scene_id or not scene.scene_id.strip():
                errors.append(f"Scene at index {idx} has an empty scene_id.")
            elif scene.scene_id in seen_ids:
                errors.append(f"Duplicate scene_id '{scene.scene_id}' detected at index {idx}.")
            seen_ids.add(scene.scene_id)

            if scene.duration <= 0.5:
                errors.append(f"Scene '{scene.scene_id}' duration ({scene.duration}s) must be greater than 0.5 seconds.")
            if scene.duration > 60.0:
                errors.append(f"Scene '{scene.scene_id}' duration ({scene.duration}s) exceeds maximum 60 seconds per scene.")

            if not scene.title or not scene.title.strip():
                errors.append(f"Scene '{scene.scene_id}' is missing a title.")

            if not scene.narration or not scene.narration.strip():
                errors.append(f"Scene '{scene.scene_id}' is missing narration voiceover text.")

        # Check total duration alignment
        total_duration = sum(sc.duration for sc in plan.storyboard)
        expected_duration = target_duration or plan.target_duration_seconds or 30.0
        duration_delta = abs(total_duration - expected_duration)
        if duration_delta > 0.5:
            errors.append(
                f"Total scene durations ({total_duration:.2f}s) do not match target duration ({expected_duration:.2f}s). Delta: {duration_delta:.2f}s."
            )

        # Check aspect ratio
        valid_ratios = [r.value for r in AspectRatio]
        if plan.project_settings.aspect_ratio not in valid_ratios:
            errors.append(
                f"Unsupported aspect ratio '{plan.project_settings.aspect_ratio}'. Supported ratios: {valid_ratios}"
            )

        if errors:
            raise ValidationError(
                message=f"Production plan validation failed with {len(errors)} error(s): " + "; ".join(errors),
                details={"validation_errors": errors}
            )

        return errors

    @classmethod
    def evaluate_quality(
        cls,
        plan: ProductionPlanSchema,
        brief: Optional[CreativeBrief] = None
    ) -> PlanQualityScore:
        """
        Evaluates a production plan across 8 quality dimensions and returns explainable scores.
        Does NOT generate arbitrary high scores; uses rubric metrics.
        """
        scenes = plan.storyboard
        total_scenes = len(scenes)
        if isinstance(brief, dict):
            try:
                brief = CreativeBrief(**brief)
            except Exception:
                brief = None
        target_dur = (brief.target_duration_seconds if brief else plan.target_duration_seconds) or 30.0
        total_dur = sum(sc.duration for sc in scenes)
        duration_delta = abs(total_dur - target_dur)

        warnings: List[str] = []
        recommendations: List[str] = []

        # 1. Timing Accuracy Score (0 - 100)
        if duration_delta <= 0.1:
            timing_score = 100.0
        elif duration_delta <= 0.5:
            timing_score = 90.0
        elif duration_delta <= 1.0:
            timing_score = 75.0
            warnings.append(f"Scene duration delta ({duration_delta:.2f}s) slightly deviates from target ({target_dur}s).")
        else:
            timing_score = max(30.0, 100.0 - (duration_delta * 20.0))
            warnings.append(f"Significant duration mismatch: total {total_dur:.2f}s vs target {target_dur}s.")

        # Calculate Speaking Pace (WPM)
        total_words = 0
        scene_wpms = []
        for sc in scenes:
            words = len(re.findall(r'\b\w+\b', sc.narration))
            total_words += words
            wpm = (words / max(1.0, sc.duration)) * 60.0
            scene_wpms.append(wpm)

        overall_wpm = (total_words / max(1.0, total_dur)) * 60.0
        if overall_wpm < cls.TARGET_WPM_MIN:
            warnings.append(f"Narrator pacing ({overall_wpm:.1f} WPM) is slow. Consider adding more descriptive beats.")
            recommendations.append("Increase script density so narration feels energetic and dynamic.")
            timing_score = max(40.0, timing_score - 10.0)
        elif overall_wpm > cls.TARGET_WPM_MAX:
            warnings.append(f"Narrator pacing ({overall_wpm:.1f} WPM) is too fast for viewer comprehension.")
            recommendations.append("Trim narration word count or increase scene duration to avoid rushed speech.")
            timing_score = max(40.0, timing_score - 15.0)

        # 2. Hook Strength Score (0 - 100)
        hook_score = 70.0
        if total_scenes > 0:
            first_scene = scenes[0]
            first_words = first_scene.narration.lower()
            # Check for curiosity triggers, numbers, questions, or bold misconceptions
            has_curiosity = any(w in first_words for w in [
                "how", "why", "stop", "never", "secret", "truth", "zero", "everyone",
                "mistake", "wrong", "master", "discover", "expose", "here is"
            ])
            has_strong_title = any(w in first_scene.title.lower() for w in [
                "mastering", "truth", "secret", "why", "from zero", "day 1", "unveiling"
            ])
            if has_curiosity:
                hook_score += 15.0
            if has_strong_title:
                hook_score += 10.0
            if first_scene.duration <= 7.0:
                hook_score += 5.0
            else:
                warnings.append("Opening hook scene is longer than 7 seconds, which may increase viewer drop-off.")
        else:
            hook_score = 0.0

        hook_score = min(100.0, hook_score)

        # 3. Narrative Coherence & Scene Progression (0 - 100)
        coherence_score = 75.0
        progression_score = 75.0

        beats_present = [sc.narrative_beat for sc in scenes if sc.narrative_beat]
        has_hook_beat = any("hook" in b for b in beats_present[:1])
        has_cta_beat = any("cta" in b or "action" in b for b in beats_present[-1:])

        if has_hook_beat:
            coherence_score += 10.0
        else:
            warnings.append("First scene narrative beat does not explicitly specify a hook.")

        if has_cta_beat:
            progression_score += 10.0
        else:
            warnings.append("Final scene does not specify a clear call_to_action beat.")

        if len(scenes) >= 3:
            coherence_score += 10.0
            progression_score += 10.0

        coherence_score = min(100.0, coherence_score)
        progression_score = min(100.0, progression_score)

        # 4. Metaphor Quality (0 - 100)
        metaphor_score = 70.0
        concrete_metaphors = 0
        for sc in scenes:
            m_obj = None
            if sc.metaphor_detail:
                if isinstance(sc.metaphor_detail, dict):
                    m_obj = sc.metaphor_detail.get("visual_object")
                else:
                    m_obj = getattr(sc.metaphor_detail, "visual_object", None)
            if m_obj:
                concrete_metaphors += 1
            elif sc.metaphor and sc.metaphor != "none":
                concrete_metaphors += 1

        metaphor_ratio = concrete_metaphors / max(1, total_scenes)
        metaphor_score = round(min(100.0, 50.0 + (metaphor_ratio * 45.0)), 1)
        if metaphor_ratio < 0.6:
            warnings.append("Some scenes lack concrete visual metaphors, risking abstract visual fatigue.")
            recommendations.append("Assign distinct physical visual objects to every scene.")

        # 5. Visual Relevance (0 - 100)
        visual_score = 80.0
        has_objects = all(len(sc.objects) > 0 for sc in scenes)
        has_lighting = all(sc.lighting is not None for sc in scenes)
        if has_objects:
            visual_score += 10.0
        if has_lighting:
            visual_score += 10.0
        visual_score = min(100.0, visual_score)

        # 6. Brand Consistency (0 - 100)
        brand_score = 85.0
        if brief and brief.brand_identity:
            brand_primary = brief.brand_identity.primary_color
            # Check if key light or typography reflects brand color
            brand_used = any(
                sc.lighting.key_light.lower() == brand_primary.lower() or
                any(t.color_hex.lower() == brand_primary.lower() for t in sc.typography) or
                any(o.color_hex and o.color_hex.lower() == brand_primary.lower() for o in sc.objects)
                for sc in scenes
            )
            if brand_used:
                brand_score = 95.0
            else:
                brand_score = 70.0
                recommendations.append(f"Ensure brand primary color ({brand_primary}) is applied to key lights or typography highlights.")

        # 7. CTA Relevance (0 - 100)
        cta_score = 75.0
        if total_scenes > 0:
            last_scene = scenes[-1]
            last_narration = last_scene.narration.lower()
            desired_cta = (brief.call_to_action if brief else plan.script.cta) or "follow"
            desired_cta_words = [w.lower() for w in re.findall(r'\b\w+\b', desired_cta)]
            if any(w in last_narration for w in desired_cta_words if len(w) > 3):
                cta_score = 95.0
            else:
                cta_score = 70.0
                warnings.append(f"Final scene narration does not explicitly reinforce the CTA ('{desired_cta}').")
                recommendations.append("Align the last scene's script directly with the requested call to action.")

        # Composite Weighted Overall Score
        weights = {
            "narrative_coherence": 0.15,
            "hook_strength": 0.15,
            "scene_progression": 0.10,
            "visual_relevance": 0.15,
            "metaphor_quality": 0.15,
            "brand_consistency": 0.10,
            "timing_accuracy": 0.10,
            "cta_relevance": 0.10
        }

        scores_dict = {
            "narrative_coherence": round(coherence_score, 1),
            "hook_strength": round(hook_score, 1),
            "scene_progression": round(progression_score, 1),
            "visual_relevance": round(visual_score, 1),
            "metaphor_quality": round(metaphor_score, 1),
            "brand_consistency": round(brand_score, 1),
            "timing_accuracy": round(timing_score, 1),
            "cta_relevance": round(cta_score, 1)
        }

        overall_score = round(sum(scores_dict[k] * weights[k] for k in weights), 1)
        passed = overall_score >= 70.0 and len(warnings) <= 3

        return PlanQualityScore(
            overall_score=overall_score,
            passed=passed,
            scores=scores_dict,
            speaking_rate_wpm=round(overall_wpm, 1),
            total_duration_seconds=round(total_dur, 2),
            target_duration_seconds=round(target_dur, 2),
            duration_delta_seconds=round(duration_delta, 2),
            warnings=warnings,
            recommendations=recommendations,
            details={
                "scene_count": total_scenes,
                "total_words": total_words,
                "average_scene_duration": round(total_dur / max(1, total_scenes), 2),
                "scene_wpms": [round(w, 1) for w in scene_wpms]
            }
        )
