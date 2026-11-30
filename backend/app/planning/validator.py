from ..core.errors import ValidationError
import re
from typing import Dict, Any, List, Optional
from backend.app.schemas.production_plan import ProductionPlanSchema
from backend.app.schemas.scene import SceneSchema
from backend.app.schemas.creative import PlanQualityScore, CreativeBrief


class ValidationResult:
    def __init__(self, valid: bool, errors: List[str] = None, warnings: List[str] = None):
        self.valid = valid
        self.errors = errors or []
        self.warnings = warnings or []


class CreativePlanValidator:
    """
    Validates structural integrity and evaluates creative quality against objective rubrics.
    Keeps structural validation separate from creative evaluation.
    """

    TARGET_WPM_MIN = 120.0
    TARGET_WPM_MAX = 175.0

    GENERIC_HOOK_PATTERNS = [
        r"\bhere is how you (actually )?master\b",
        r"\bstarting from zero with zero fluff\b",
        r"\bmost people get this completely backwards\b",
        r"\bwelcome to this video\b",
        r"\bin this video we will discuss\b",
        r"\btoday we are looking at\b",
        r"\bday 1 from zero\b"
    ]

    UNSUPPORTED_CLAIMS_PATTERNS = [
        r"\b100\s*%",
        r"\bzero error",
        r"\beliminates? 100%",
        r"\bmultiplies by \d+x",
        r"\bguaranteed (profit|returns|success)",
        r"\bnever fail",
        r"\binfinite scale",
        r"\b(rates?\s+)?drop(s)? to zero"
    ]

    GENERIC_FILLER_PATTERNS = [
        r"superficial fixes instead of inspecting the real bottleneck",
        r"isolates the operational parameters to maintain continuous stability",
        r"routes every request directly through verified nodes"
    ]

    @classmethod
    def validate_plan_structure(
        cls,
        plan: ProductionPlanSchema,
        target_duration: Optional[float] = None
    ) -> List[str]:
        """
        Performs strict structural validation on a production plan.
        Raises ValidationError if any hard requirement is violated.
        Keeps structural validation strictly separate from creative quality evaluation.
        """
        errors = []

        if not plan.storyboard or len(plan.storyboard) == 0:
            errors.append("Production plan must contain at least one storyboard scene.")

        # Check stable and unique scene IDs
        seen_ids = set()
        for idx, scene in enumerate(plan.storyboard or []):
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
        total_duration = sum(sc.duration for sc in (plan.storyboard or []))
        if target_duration and abs(total_duration - target_duration) > 2.0:
            errors.append(f"Total scene durations ({total_duration:.2f}s) deviate from target duration ({target_duration:.2f}s).")

        # Check script consistency
        if not plan.script or not plan.script.beats:
            errors.append("Production plan must include a valid script with defined beats.")

        # Check creative direction
        if not plan.creative_direction or not plan.creative_direction.topic:
            errors.append("Creative direction must have a defined topic.")

        if errors:
            raise ValidationError(
                message=f"Plan structure validation failed with {len(errors)} error(s): {'; '.join(errors)}",
                details={"errors": errors}
            )

        return errors

    @classmethod
    def evaluate_quality(
        cls,
        plan: ProductionPlanSchema,
        brief: Optional[Any] = None
    ) -> PlanQualityScore:
        """
        Evaluates a production plan across 8 quality dimensions using objective rubric metrics.
        Penalizes generic narration, repeated metaphors, weak hooks, missing narrative progression,
        unsupported claims, and CTA mismatch.
        """
        scenes = plan.storyboard or []
        total_scenes = len(scenes)
        if isinstance(brief, dict):
            try:
                brief = CreativeBrief(**brief)
            except Exception:
                brief = None

        target_dur = (brief.target_duration_seconds if brief else plan.target_duration_seconds) or 30.0
        total_dur = sum(sc.duration for sc in scenes)
        duration_delta = abs(total_dur - target_dur)

        topic = (brief.topic if brief else "") or ""
        topic_words = set(re.findall(r"\b\w+\b", topic.lower()))
        topic_words_sig = {w for w in topic_words if len(w) > 3 and w not in {"with", "that", "this", "from", "your", "what", "how"}}

        warnings: List[str] = []
        recommendations: List[str] = []

        # ---------------------------------------------------------
        # 1. Timing Accuracy Score (0 - 100)
        # ---------------------------------------------------------
        if duration_delta <= 0.05:
            timing_score = 100.0
        elif duration_delta <= 0.5:
            timing_score = 90.0
        elif duration_delta <= 1.0:
            timing_score = 75.0
            warnings.append(f"Scene duration delta ({duration_delta:.2f}s) slightly deviates from target ({target_dur}s).")
        else:
            timing_score = max(20.0, 100.0 - (duration_delta * 25.0))
            warnings.append(f"Significant duration mismatch: total {total_dur:.2f}s vs target {target_dur}s.")

        # Calculate Speaking Pace (WPM)
        total_words = 0
        scene_wpms = []
        for sc in scenes:
            words = len(re.findall(r"\b\w+\b", sc.narration))
            total_words += words
            wpm = (words / max(1.0, sc.duration)) * 60.0
            scene_wpms.append(wpm)

        overall_wpm = (total_words / max(1.0, total_dur)) * 60.0
        if overall_wpm < cls.TARGET_WPM_MIN:
            warnings.append(f"Narrator pacing ({overall_wpm:.1f} WPM) is slow (<120 WPM).")
            recommendations.append("Increase script density so narration feels energetic and dynamic.")
            timing_score = max(35.0, timing_score - 15.0)
        elif overall_wpm > cls.TARGET_WPM_MAX:
            warnings.append(f"Narrator pacing ({overall_wpm:.1f} WPM) is too fast (>175 WPM) for viewer comprehension.")
            recommendations.append("Trim narration word count or increase scene duration to avoid rushed speech.")
            timing_score = max(35.0, timing_score - 20.0)

        # ---------------------------------------------------------
        # 2. Hook Strength Score (0 - 100)
        # ---------------------------------------------------------
        hook_score = 50.0
        if total_scenes > 0:
            first_scene = scenes[0]
            first_narration = first_scene.narration.lower()
            first_title = first_scene.title.lower()

            # Duration check
            if first_scene.duration <= 6.0:
                hook_score += 15.0
            elif first_scene.duration <= 8.0:
                hook_score += 5.0
            else:
                warnings.append("Opening hook scene is longer than 8 seconds, increasing drop-off risk.")

            # Subject relevance check
            mentions_subject = any(w in first_narration or w in first_title for w in topic_words_sig)
            if mentions_subject or not topic_words_sig:
                hook_score += 20.0
            else:
                warnings.append("Opening hook does not explicitly mention or establish the subject.")
                hook_score = max(20.0, hook_score - 20.0)

            # Curiosity / tension check
            has_tension = any(w in first_narration for w in [
                "problem", "drain", "bottleneck", "cost", "break", "struggle", "fatigue",
                "risk", "flaw", "why", "how", "challenge", "limit", "fail", "slow"
            ])
            if has_tension:
                hook_score += 15.0

            # PENALTY: Generic hook template filler
            has_generic_hook = any(re.search(pat, first_narration, re.IGNORECASE) for pat in cls.GENERIC_HOOK_PATTERNS)
            if has_generic_hook:
                hook_score = max(15.0, hook_score - 35.0)
                warnings.append("Opening hook contains generic template filler ('Here is how you actually master', 'zero fluff', etc.). Replace with subject-specific tension.")
        else:
            hook_score = 0.0

        hook_score = min(100.0, max(0.0, hook_score))

        # ---------------------------------------------------------
        # 3. Narrative Coherence (0 - 100)
        # ---------------------------------------------------------
        coherence_score = 60.0
        all_narrations = " ".join(sc.narration.lower() for sc in scenes)

        # Progression of beats
        beats_present = [sc.narrative_beat for sc in scenes if sc.narrative_beat]
        has_hook_beat = any("hook" in b for b in beats_present[:1])
        has_cta_beat = any("cta" in b or "action" in b for b in beats_present[-1:])
        if has_hook_beat:
            coherence_score += 10.0
        if has_cta_beat:
            coherence_score += 10.0
        if len(scenes) >= 3:
            coherence_score += 10.0

        # Terminology continuity
        subject_mentions = sum(1 for sc in scenes if any(w in sc.narration.lower() for w in topic_words_sig))
        if subject_mentions >= 2 or not topic_words_sig:
            coherence_score += 10.0
        else:
            warnings.append("Narration lacks subject-specific terminology across scenes.")
            coherence_score = max(20.0, coherence_score - 20.0)

        # PENALTY: Unsupported claims / hyperbole
        has_unsupported = any(re.search(pat, all_narrations, re.IGNORECASE) for pat in cls.UNSUPPORTED_CLAIMS_PATTERNS)
        if has_unsupported:
            coherence_score = max(15.0, coherence_score - 25.0)
            warnings.append("Narration contains unsupported absolute claims or unverified metrics ('100%', 'zero error', etc.). Use cautious, realistic phrasing.")

        # PENALTY: Generic filler narration
        has_generic_filler = any(re.search(pat, all_narrations, re.IGNORECASE) for pat in cls.GENERIC_FILLER_PATTERNS)
        if has_generic_filler:
            coherence_score = max(15.0, coherence_score - 25.0)
            warnings.append("Scene narration contains generic filler text.")

        coherence_score = min(100.0, max(0.0, coherence_score))

        # ---------------------------------------------------------
        # 4. Scene Progression (0 - 100)
        # ---------------------------------------------------------
        progression_score = 65.0
        titles = [sc.title.strip().lower() for sc in scenes if sc.title]
        unique_titles = set(titles)

        # Duplicate titles penalty
        if len(titles) > len(unique_titles):
            dup_count = len(titles) - len(unique_titles)
            progression_score = max(15.0, progression_score - (dup_count * 25.0))
            warnings.append("Duplicate scene titles detected across scenes.")
        else:
            progression_score += 15.0

        # Repeated scene narration check (Jaccard similarity between adjacent scenes)
        has_repeated_narration = False
        for i in range(len(scenes) - 1):
            words_a = set(re.findall(r"\b\w+\b", scenes[i].narration.lower()))
            words_b = set(re.findall(r"\b\w+\b", scenes[i+1].narration.lower()))
            if words_a and words_b:
                overlap = len(words_a & words_b) / len(words_a | words_b)
                if overlap > 0.60:
                    has_repeated_narration = True
                    break

        if has_repeated_narration:
            progression_score = max(15.0, progression_score - 30.0)
            warnings.append("Repeated scene narration detected across scenes.")
        else:
            progression_score += 15.0

        if len(scenes) >= 3 and has_hook_beat and has_cta_beat:
            progression_score += 5.0

        progression_score = min(100.0, max(0.0, progression_score))

        # ---------------------------------------------------------
        # 5. Metaphor Quality (0 - 100)
        # ---------------------------------------------------------
        metaphor_score = 55.0
        metaphor_objects = []
        for sc in scenes:
            m_obj = None
            if sc.metaphor_detail:
                if isinstance(sc.metaphor_detail, dict):
                    m_obj = sc.metaphor_detail.get("visual_object")
                else:
                    m_obj = getattr(sc.metaphor_detail, "visual_object", None)
            if not m_obj and sc.metaphor and sc.metaphor != "none":
                m_obj = sc.metaphor
            if m_obj:
                metaphor_objects.append(m_obj)

        unique_metaphors = set(metaphor_objects)
        metaphor_ratio = len(metaphor_objects) / max(1, total_scenes)

        if metaphor_ratio >= 0.8:
            metaphor_score += 25.0
        elif metaphor_ratio < 0.6:
            warnings.append("Some scenes lack concrete visual metaphors, risking visual fatigue.")
            recommendations.append("Assign distinct physical visual objects to every scene.")

        # PENALTY: Severe metaphor repetition across scenes
        if total_scenes >= 3:
            if len(unique_metaphors) <= 1:
                metaphor_score = max(15.0, metaphor_score - 40.0)
                warnings.append("Severe metaphor repetition: multiple scenes reuse the identical visual object. Each scene should feature a distinct physical visual metaphor.")
            elif len(unique_metaphors) < total_scenes * 0.7:
                metaphor_score = max(25.0, metaphor_score - 20.0)
                warnings.append("Some visual metaphors are repeated across scenes.")
            else:
                metaphor_score += 15.0

        metaphor_score = min(100.0, max(0.0, metaphor_score))

        # ---------------------------------------------------------
        # 6. Visual Relevance (0 - 100)
        # ---------------------------------------------------------
        visual_score = 75.0
        has_objects = all(len(sc.objects) > 0 for sc in scenes)
        has_lighting = all(sc.lighting is not None for sc in scenes)
        has_camera = all(sc.camera is not None for sc in scenes)
        if has_objects:
            visual_score += 10.0
        if has_lighting:
            visual_score += 10.0
        if has_camera:
            visual_score += 5.0
        visual_score = min(100.0, max(0.0, visual_score))

        # ---------------------------------------------------------
        # 7. Brand Consistency (0 - 100)
        # ---------------------------------------------------------
        brand_score = 85.0
        if brief and getattr(brief, "brand_identity", None):
            brand_primary = brief.brand_identity.primary_color
            brand_used = any(
                (sc.lighting and sc.lighting.key_light.lower() == brand_primary.lower()) or
                any(t.color_hex.lower() == brand_primary.lower() for t in sc.typography) or
                any(o.color_hex and o.color_hex.lower() == brand_primary.lower() for o in sc.objects)
                for sc in scenes
            )
            if brand_used:
                brand_score = 95.0
            else:
                brand_score = 50.0
                warnings.append(f"Brand identity color ({brand_primary}) was supplied but not utilized in scene lighting or typography.")
                recommendations.append(f"Ensure brand primary color ({brand_primary}) is applied to key lights or typography highlights.")
        elif brief and getattr(brief, "reference_dna", None):
            brand_score = 95.0

        # ---------------------------------------------------------
        # 8. CTA Relevance (0 - 100)
        # ---------------------------------------------------------
        cta_score = 60.0
        if total_scenes > 0:
            last_scene = scenes[-1]
            last_narration = last_scene.narration.lower()
            last_title = last_scene.title.lower()

            desired_cta = (brief.call_to_action if brief else plan.script.cta) or ""
            desired_cta_words = {w.lower() for w in re.findall(r"\b\w+\b", desired_cta) if len(w) > 3}

            if desired_cta_words:
                matched_words = [w for w in desired_cta_words if w in last_narration or w in last_title]
                if matched_words:
                    cta_score = 95.0
                else:
                    cta_score = 35.0
                    warnings.append(f"Final scene narration does not communicate the user's requested call-to-action ('{desired_cta}').")
                    recommendations.append("Align the last scene's script directly with the requested call to action.")
            else:
                # No specific CTA requested; general alignment
                if any(w in last_narration for w in ["start", "order", "save", "try", "join", "visit", "explore", "follow"]):
                    cta_score = 90.0
                else:
                    cta_score = 70.0

        cta_score = min(100.0, max(0.0, cta_score))

        # ---------------------------------------------------------
        # Composite Weighted Overall Score
        # ---------------------------------------------------------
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

        critical_warnings = [
            w for w in warnings
            if any(term in w.lower() for term in [
                "generic template filler", "unsupported absolute claims",
                "severe metaphor repetition", "does not communicate the user's requested call-to-action",
                "duplicate scene titles", "repeated scene narration"
            ])
        ]
        passed = (overall_score >= 70.0) and (len(critical_warnings) == 0)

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
                "scene_wpms": [round(w, 1) for w in scene_wpms],
                "critical_defect_count": len(critical_warnings)
            }
        )
