import os
import json
import logging
import subprocess
import math
from typing import Dict, Any, Optional
from ..core.config import settings
from ..core.errors import MediaValidationError
from ..schemas.visual_dna import VideoMetadataSchema

logger = logging.getLogger("mimic.intelligence.validator")

SUPPORTED_CONTAINER_FORMATS = {
    ".mp4": {"mov", "mp4", "m4a", "3gp", "3g2", "mj2"},
    ".mov": {"mov", "mp4", "m4a", "3gp", "3g2", "mj2"},
    ".mkv": {"matroska", "webm"},
    ".webm": {"webm"},
    ".avi": {"avi"},
}
SUPPORTED_EXTENSIONS = set(SUPPORTED_CONTAINER_FORMATS)


def run_subprocess_safe(cmd: list, timeout: int = 30) -> subprocess.CompletedProcess:
    """Executes a command safely without shell=True, enforcing a strict timeout."""
    try:
        return subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
            check=False
        )
    except subprocess.TimeoutExpired as e:
        logger.error(f"Command {' '.join(cmd[:3])}... timed out after {timeout}s")
        raise MediaValidationError(
            f"Media processing operation timed out after {timeout} seconds",
            error_code="ANALYSIS_TIMEOUT"
        ) from e
    except Exception as e:
        logger.error(f"Failed to execute command: {e}")
        raise MediaValidationError(
            "Underlying system command execution failed",
            error_code="SUBPROCESS_FAILED",
            details=str(e)
        ) from e


class MediaValidator:
    """Validates uploaded media files and extracts authoritative container/stream metadata."""

    @classmethod
    def validate_and_probe(cls, file_path: str, original_filename: Optional[str] = None) -> VideoMetadataSchema:
        if not os.path.exists(file_path):
            raise MediaValidationError("File does not exist on disk", error_code="FILE_NOT_FOUND")

        file_size = os.path.getsize(file_path)
        if file_size == 0:
            raise MediaValidationError("Uploaded file is empty (0 bytes)", error_code="EMPTY_FILE")

        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        if file_size > max_bytes:
            raise MediaValidationError(
                f"File size ({round(file_size / (1024*1024), 1)} MB) exceeds maximum allowed limit of {settings.MAX_UPLOAD_SIZE_MB} MB",
                error_code="FILE_TOO_LARGE"
            )

        display_name = original_filename or os.path.basename(file_path)
        ext = os.path.splitext(display_name)[1].lower()
        if ext and ext not in SUPPORTED_EXTENSIONS:
            raise MediaValidationError(
                f"Unsupported container format '{ext}'. Supported formats: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
                error_code="UNSUPPORTED_FORMAT"
            )

        # Run ffprobe to verify actual media payload
        cmd = [
            "ffprobe",
            "-v", "error",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            file_path
        ]
        proc = run_subprocess_safe(cmd, timeout=settings.ANALYSIS_SUBPROCESS_TIMEOUT)
        if proc.returncode != 0 or not proc.stdout.strip():
            logger.warning(f"ffprobe validation failed: {proc.stderr}")
            raise MediaValidationError(
                "File is not a valid video or is corrupted. Unable to decode media container.",
                error_code="INVALID_MEDIA_FILE",
                details=proc.stderr[:300] if proc.stderr else None
            )

        try:
            probe_data = json.loads(proc.stdout)
        except Exception as e:
            raise MediaValidationError(
                "Failed to parse media probe diagnostics",
                error_code="PROBE_PARSE_FAILED"
            ) from e

        streams = probe_data.get("streams", [])
        actual_formats = set((probe_data.get("format", {}).get("format_name") or "").split(","))
        if ext and not (actual_formats & SUPPORTED_CONTAINER_FORMATS[ext]):
            raise MediaValidationError(
                f"The uploaded media container does not match the supported '{ext}' extension",
                error_code="CONTAINER_EXTENSION_MISMATCH"
            )
        video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
        audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

        if not video_stream:
            raise MediaValidationError(
                "Uploaded file contains no decodable video stream",
                error_code="NO_VIDEO_STREAM"
            )

        fmt = probe_data.get("format", {})
        
        # Duration resolution
        raw_dur = video_stream.get("duration") or fmt.get("duration")
        try:
            duration_sec = float(raw_dur) if raw_dur else 0.0
        except Exception:
            duration_sec = 0.0

        if not math.isfinite(duration_sec) or duration_sec <= 0.0:
            raise MediaValidationError(
                "Video duration could not be measured from the media streams",
                error_code="DURATION_UNAVAILABLE"
            )

        if duration_sec > settings.MAX_VIDEO_DURATION_SECONDS:
            raise MediaValidationError(
                f"Video duration ({round(duration_sec, 1)}s) exceeds maximum allowed limit of {settings.MAX_VIDEO_DURATION_SECONDS}s",
                error_code="DURATION_EXCEEDED"
            )

        # Dimension and aspect ratio
        try:
            width = int(video_stream.get("width") or 0)
            height = int(video_stream.get("height") or 0)
        except (TypeError, ValueError):
            width = height = 0
        if width <= 0 or height <= 0:
            raise MediaValidationError(
                "Video dimensions could not be measured from the video stream",
                error_code="DIMENSIONS_UNAVAILABLE"
            )
        
        aspect_ratio = "9:16"
        if height > 0:
            ratio = width / height
            if 0.5 <= ratio <= 0.65:
                aspect_ratio = "9:16"
            elif 1.6 <= ratio <= 1.9:
                aspect_ratio = "16:9"
            elif 0.9 <= ratio <= 1.1:
                aspect_ratio = "1:1"
            elif 0.7 <= ratio <= 0.85:
                aspect_ratio = "4:5"
            else:
                aspect_ratio = f"{width}:{height}"

        # Frame rate calculation
        fps = None
        for raw_fps in (video_stream.get("avg_frame_rate"), video_stream.get("r_frame_rate")):
            try:
                if raw_fps and "/" in raw_fps:
                    num, den = raw_fps.split("/", 1)
                    candidate_fps = float(num) / float(den)
                else:
                    candidate_fps = float(raw_fps)
                if math.isfinite(candidate_fps) and candidate_fps > 0:
                    fps = round(candidate_fps, 3)
                    break
            except (TypeError, ValueError, ZeroDivisionError):
                continue
        if fps is None:
            raise MediaValidationError(
                "Video frame rate could not be measured from the video stream",
                error_code="FPS_UNAVAILABLE"
            )

        # Bitrate
        bitrate = None
        raw_bitrate = fmt.get("bit_rate") or video_stream.get("bit_rate")
        try:
            if raw_bitrate:
                bitrate = int(int(raw_bitrate) / 1000)
        except Exception:
            bitrate = None

        try:
            total_frames = int(video_stream.get("nb_frames")) if video_stream.get("nb_frames") else round(duration_sec * fps)
        except (TypeError, ValueError):
            total_frames = round(duration_sec * fps)

        # Audio stream properties
        has_audio = audio_stream is not None
        audio_codec = audio_stream.get("codec_name") if audio_stream else None
        try:
            audio_channels = int(audio_stream.get("channels")) if audio_stream and audio_stream.get("channels") else None
        except (TypeError, ValueError):
            audio_channels = None
        try:
            audio_sample_rate = int(audio_stream.get("sample_rate")) if audio_stream and audio_stream.get("sample_rate") else None
        except (TypeError, ValueError):
            audio_sample_rate = None
        try:
            audio_duration = float(audio_stream.get("duration")) if audio_stream and audio_stream.get("duration") else None
            if audio_duration is not None and (not math.isfinite(audio_duration) or audio_duration <= 0):
                audio_duration = None
        except (TypeError, ValueError):
            audio_duration = None

        return VideoMetadataSchema(
            filename=display_name,
            file_size_bytes=file_size,
            duration_seconds=round(duration_sec, 2),
            width=width,
            height=height,
            aspect_ratio=aspect_ratio,
            fps=fps,
            video_codec=video_stream.get("codec_name", "unknown"),
            bitrate_kbps=bitrate,
            total_frames_estimate=total_frames,
            has_audio=has_audio,
            audio_codec=audio_codec,
            audio_channels=audio_channels,
            audio_sample_rate=audio_sample_rate,
            audio_duration_seconds=round(audio_duration, 3) if audio_duration is not None else None
        )
