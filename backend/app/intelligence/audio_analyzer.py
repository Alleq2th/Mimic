import re
import logging
from typing import Tuple, List, Dict
from ..core.config import settings
from ..schemas.visual_dna import AudioAnalysisSchema, AudioCharacteristics
from .media_validator import run_subprocess_safe

logger = logging.getLogger("mimic.intelligence.audio")


class AudioAnalyzer:
    """Measures audio loudness and silence with FFmpeg; does not infer speech or music identity."""

    @classmethod
    def analyze_audio(cls, video_path: str, has_audio: bool, duration: float = None) -> Tuple[AudioAnalysisSchema, AudioCharacteristics]:
        if not has_audio:
            return (
                AudioAnalysisSchema(
                    has_audio=False, duration_seconds=None, loudness_classification="silent",
                    notes="No audio stream was detected in the source container."
                ),
                AudioCharacteristics()
            )

        duration = duration if duration and duration > 0 else None
        vol_cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", video_path, "-vn", "-af", "volumedetect", "-f", "null", "-"]
        vol_proc = run_subprocess_safe(vol_cmd, timeout=settings.ANALYSIS_SUBPROCESS_TIMEOUT)
        mean_vol = max_vol = None
        for line in (vol_proc.stderr or "").splitlines():
            for label, target in (("mean_volume", "mean"), ("max_volume", "max")):
                if label in line:
                    match = re.search(rf"{label}:\s*([\-+0-9.]+)\s*dB", line)
                    if match:
                        try:
                            value = float(match.group(1))
                            if target == "mean": mean_vol = value
                            else: max_vol = value
                        except ValueError:
                            pass

        silence_cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", video_path, "-vn", "-af", "silencedetect=noise=-30dB:d=0.3", "-f", "null", "-"]
        silence_proc = run_subprocess_safe(silence_cmd, timeout=settings.ANALYSIS_SUBPROCESS_TIMEOUT)
        starts: List[float] = []
        intervals: List[Dict[str, float]] = []
        for line in (silence_proc.stderr or "").splitlines():
            start_match = re.search(r"silence_start:\s*([0-9.]+)", line)
            end_match = re.search(r"silence_end:\s*([0-9.]+)", line)
            if start_match:
                starts.append(float(start_match.group(1)))
            if end_match and starts:
                end = float(end_match.group(1))
                start = starts.pop(0)
                if end >= start:
                    intervals.append({"start_seconds": round(start, 3), "end_seconds": round(min(end, duration) if duration is not None else end, 3)})
        if starts and duration is not None:
            intervals.append({"start_seconds": round(starts.pop(0), 3), "end_seconds": round(duration, 3)})

        if duration is not None:
            for interval in intervals:
                interval["end_seconds"] = min(interval["end_seconds"], duration)
            total_silence = min(duration, sum(max(0.0, i["end_seconds"] - i["start_seconds"]) for i in intervals))
            silence_ratio = round(total_silence / duration, 3)
            active_ratio = round(max(0.0, 1.0 - silence_ratio), 3)
        else:
            silence_ratio = active_ratio = None
            intervals = [i for i in intervals if "end_seconds" in i]
        loudness = "unknown"
        if mean_vol is not None:
            loudness = "high_energy" if mean_vol > -15 else "moderate_energy" if mean_vol > -25 else "low_energy"
        notes = "Mean/peak sample volume and silence intervals measured with FFmpeg. Speech transcription, beat detection, music classification, and speech-rate estimation are unavailable."
        if duration is None:
            notes += " Audio stream duration was not reported by ffprobe, so silence ratios are unavailable."
        audio = AudioAnalysisSchema(
            has_audio=True, duration_seconds=round(duration, 2) if duration is not None else None, mean_volume_db=mean_vol, max_volume_db=max_vol,
            dynamic_range_db=round(max_vol - mean_vol, 2) if max_vol is not None and mean_vol is not None else None,
            silence_ratio=silence_ratio, active_audio_ratio=active_ratio,
            silence_intervals=intervals, loudness_classification=loudness,
            speech_transcription_available=False, speech_transcript=None, estimated_pacing_wpm=None,
            volume_spikes_count=None, notes=notes
        )
        return audio, AudioCharacteristics()
