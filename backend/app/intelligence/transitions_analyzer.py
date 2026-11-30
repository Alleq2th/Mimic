import logging
import numpy as np
from typing import List, Tuple
from ..schemas.visual_dna import SceneAnalysisSchema, Transitions, EditingRhythm, SceneDurations

logger = logging.getLogger("mimic.intelligence.transitions")


class TransitionsAnalyzer:
    """Reports scene-boundary pacing; does not claim fades or beat synchronization from still frames."""

    @classmethod
    def analyze_transitions_and_rhythm(cls, scenes: List[SceneAnalysisSchema], total_duration: float) -> Tuple[Transitions, EditingRhythm, SceneDurations]:
        if not scenes:
            return Transitions(), EditingRhythm(), SceneDurations(target_total_seconds=max(0.0, total_duration))
        durations = [s.duration_seconds for s in scenes if s.duration_seconds > 0]
        avg_dur = round(float(np.mean(durations)), 2) if durations else 0.0
        min_dur = round(float(np.min(durations)), 2) if durations else 0.0
        max_dur = round(float(np.max(durations)), 2) if durations else 0.0
        cut_count = max(0, len(scenes) - 1)
        cpm = round(cut_count * 60 / total_duration) if total_duration > 0 else 0
        # Per-scene labels retain FFmpeg's scene-score heuristic; they are not calibrated probabilities.
        hard_cut_count = sum(1 for scene in scenes if scene.transition_in == "likely_hard_cut")
        if len(durations) >= 3:
            mid = len(durations) // 2
            first = float(np.mean(durations[:mid]))
            second = float(np.mean(durations[mid:]))
            curve = "accelerating" if second < first * 0.75 else "decelerating" if second > first * 1.25 else "steady"
        else:
            curve = "steady" if durations else "unknown"
        return (
            Transitions(
                default_type="likely_hard_cut" if hard_cut_count else "scene_change_boundary" if cut_count else "none_detected",
                crossfade=None, cuts_on_beat=None,
                scene_change_boundaries_count=cut_count,
                likely_hard_cuts_count=hard_cut_count
            ),
            EditingRhythm(cuts_per_minute=cpm, sync_with_audio_beats=None, rhythm_curve=curve),
            SceneDurations(target_total_seconds=round(total_duration, 1), min_scene_duration=min_dur, max_scene_duration=max_dur, average_scene_duration=avg_dur)
        )
