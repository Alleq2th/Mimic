import os
import json
import shutil
import subprocess
from typing import Dict, Any, Optional


class QualityControlInspector:
    """Strictly inspect the exported MP4 and any requested production constraints."""

    @staticmethod
    def _rate(value: Optional[str]) -> Optional[float]:
        if not value or value == "0/0":
            return None
        try:
            numerator, denominator = value.split("/", 1)
            denominator_value = float(denominator)
            return float(numerator) / denominator_value if denominator_value else None
        except (ValueError, TypeError):
            try:
                return float(value)
            except (TypeError, ValueError):
                return None

    @staticmethod
    def inspect_video(
        video_path: str,
        *,
        expected_width: Optional[int] = None,
        expected_height: Optional[int] = None,
        expected_fps: Optional[float] = None,
        expected_duration: Optional[float] = None,
        require_audio: bool = False,
    ) -> Dict[str, Any]:
        if not os.path.exists(video_path):
            return {"valid": False, "error": "File does not exist", "probed": False}
        file_size = os.path.getsize(video_path)
        if file_size <= 0:
            return {"valid": False, "error": "File is empty", "probed": False}
        if not shutil.which("ffprobe"):
            return {"valid": False, "error": "ffprobe is required for production quality control but is unavailable", "probed": False}

        cmd = [
            "ffprobe", "-v", "error", "-print_format", "json",
            "-show_format", "-show_streams", video_path,
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if res.returncode != 0:
            return {"valid": False, "error": f"ffprobe error: {res.stderr.strip()}", "probed": True}

        try:
            data = json.loads(res.stdout)
            format_info = data.get("format", {})
            streams = data.get("streams", [])
            video_stream = next((stream for stream in streams if stream.get("codec_type") == "video"), None)
            audio_stream = next((stream for stream in streams if stream.get("codec_type") == "audio"), None)
            duration = float(format_info.get("duration") or (video_stream or {}).get("duration") or 0.0)
            width = int((video_stream or {}).get("width") or 0)
            height = int((video_stream or {}).get("height") or 0)
            fps = QualityControlInspector._rate((video_stream or {}).get("avg_frame_rate"))
            if fps is None:
                fps = QualityControlInspector._rate((video_stream or {}).get("r_frame_rate"))
            format_name = str(format_info.get("format_name") or "")
            errors = []
            if not video_stream or duration <= 0:
                errors.append("A decodable video stream with positive duration is required")
            if "mp4" not in format_name.lower():
                errors.append(f"Output container is not MP4 (ffprobe format: {format_name or 'unknown'})")
            if expected_width is not None and width != int(expected_width):
                errors.append(f"Expected width {expected_width}px, received {width}px")
            if expected_height is not None and height != int(expected_height):
                errors.append(f"Expected height {expected_height}px, received {height}px")
            if expected_fps is not None and (fps is None or abs(fps - float(expected_fps)) > 0.02):
                errors.append(f"Expected {expected_fps} fps, received {fps if fps is not None else 'unknown'} fps")
            if expected_duration is not None:
                tolerance = max(0.25, (2.0 / float(expected_fps)) if expected_fps else 0.25)
                if abs(duration - float(expected_duration)) > tolerance:
                    errors.append(f"Expected duration {expected_duration:.3f}s ± {tolerance:.3f}s, received {duration:.3f}s")
            if require_audio and not audio_stream:
                errors.append("Audio was requested but the exported MP4 has no audio stream")

            return {
                "valid": not errors,
                "errors": errors,
                "duration": duration,
                "expected_duration": expected_duration,
                "width": width,
                "height": height,
                "fps": fps,
                "file_size_bytes": file_size,
                "file_size_mb": round(file_size / (1024 * 1024), 2),
                "has_video": bool(video_stream),
                "has_audio": bool(audio_stream),
                "format_name": format_name,
                "video_codec": (video_stream or {}).get("codec_name"),
                "audio_codec": (audio_stream or {}).get("codec_name") if audio_stream else None,
                "bit_rate": format_info.get("bit_rate"),
                "probed": True,
            }
        except Exception as exc:
            return {"valid": False, "error": str(exc), "probed": True}
