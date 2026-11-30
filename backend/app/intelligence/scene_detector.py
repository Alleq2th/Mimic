import os
import re
import logging
from typing import List, Tuple
from ..core.config import settings
from ..storage import get_storage
from ..schemas.visual_dna import SceneAnalysisSchema
from .media_validator import run_subprocess_safe

logger = logging.getLogger("mimic.intelligence.scenes")


class SceneDetector:
    """Detects FFmpeg scene-change boundaries and stores a midpoint keyframe per segment."""

    @classmethod
    def detect_scenes(cls, video_path: str, total_duration: float, job_id: str) -> List[SceneAnalysisSchema]:
        if total_duration <= 0:
            raise ValueError("A measured positive duration is required for scene detection")
        storage = get_storage()
        os.makedirs(settings.TEMP_DIR, exist_ok=True)
        cmd = [
            "ffmpeg", "-hide_banner", "-nostats", "-i", video_path,
            "-filter_complex", "select='gt(scene,0.28)',metadata=print:file=-",
            "-f", "null", "-"
        ]
        proc = run_subprocess_safe(cmd, timeout=settings.ANALYSIS_SUBPROCESS_TIMEOUT)
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg scene detection failed: {(proc.stderr or '')[-500:]}")
        # FFmpeg filter metadata is emitted to stderr by some builds and stdout by others.
        diagnostic = (proc.stdout or "") + "\n" + (proc.stderr or "")
        scored_cuts: List[Tuple[float, float]] = []
        pending_timestamp = None
        for line in diagnostic.splitlines():
            timestamp_match = re.search(r"pts_time:([0-9]+(?:\.[0-9]+)?)", line)
            if timestamp_match:
                pending_timestamp = float(timestamp_match.group(1))
            score_match = re.search(r"lavfi\.scene_score=([0-9]+(?:\.[0-9]+)?)", line)
            if score_match and pending_timestamp is not None:
                timestamp = pending_timestamp
                if 0.3 < timestamp < total_duration - 0.2:
                    scored_cuts.append((round(timestamp, 3), float(score_match.group(1))))
                pending_timestamp = None
        filtered: List[float] = []
        cut_scores = {}
        for timestamp, score in sorted(scored_cuts):
            if not filtered or timestamp - filtered[-1] >= 0.4:
                filtered.append(timestamp)
                cut_scores[timestamp] = score
        filtered = filtered[:settings.MAX_SCENE_DETECTIONS]

        boundaries: List[Tuple[float, float]] = []
        start = 0.0
        for cut in filtered:
            boundaries.append((start, cut))
            start = cut
        boundaries.append((start, round(total_duration, 3)))

        scenes: List[SceneAnalysisSchema] = []
        for index, (start, end) in enumerate(boundaries):
            duration = max(0.001, round(end - start, 3))
            timestamp = round(start + duration / 2.0, 3)
            local_path = os.path.join(settings.TEMP_DIR, f"keyframe_{job_id}_{index:03d}.png")
            try:
                extract = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", str(timestamp), "-i", video_path, "-frames:v", "1", local_path]
                result = run_subprocess_safe(extract, timeout=settings.ANALYSIS_SUBPROCESS_TIMEOUT)
                if result.returncode != 0 or not os.path.isfile(local_path) or os.path.getsize(local_path) == 0:
                    raise RuntimeError(f"FFmpeg could not extract keyframe at {timestamp:.3f}s")
                stored_ref = storage.save_frame(job_id=job_id, frame_index=index, local_frame_path=local_path)
                keyframe_url = f"/api/analysis/jobs/{job_id}/keyframes/{os.path.basename(stored_ref)}"
            finally:
                if os.path.exists(local_path):
                    try:
                        os.remove(local_path)
                    except OSError:
                        logger.warning("Unable to remove temporary keyframe %s", local_path)
            scenes.append(SceneAnalysisSchema(
                scene_index=index, start_seconds=round(start, 3), end_seconds=round(end, 3),
                duration_seconds=duration, keyframe_timestamp=timestamp, keyframe_file=stored_ref,
                keyframe_url=keyframe_url,
                transition_in=("start" if index == 0 else "likely_hard_cut" if cut_scores.get(start, 0) >= 0.35 else "scene_change_boundary"),
                transition_confidence=cut_scores.get(start) if index > 0 else None
            ))
        return scenes
