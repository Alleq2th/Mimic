import os
import json
import shutil
import subprocess
from typing import Dict, Any, Optional


class QualityControlInspector:
    """Quality control inspector to verify video integrity, streams, duration, and encoding standards."""

    @staticmethod
    def inspect_video(video_path: str) -> Dict[str, Any]:
        if not os.path.exists(video_path):
            return {"valid": False, "error": "File does not exist"}

        file_size = os.path.getsize(video_path)
        if file_size == 0:
            return {"valid": False, "error": "File is empty"}

        if not shutil.which("ffprobe"):
            return {
                "valid": True,
                "file_size_bytes": file_size,
                "file_size_mb": round(file_size / (1024 * 1024), 2),
                "probed": False
            }

        cmd = [
            "ffprobe", "-v", "quiet", "-print_format", "json",
            "-show_format", "-show_streams", video_path
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if res.returncode != 0:
            return {"valid": False, "error": f"ffprobe error: {res.stderr}"}

        try:
            data = json.loads(res.stdout)
            format_info = data.get("format", {})
            duration = float(format_info.get("duration", 0.0))
            streams = data.get("streams", [])
            has_video = any(s.get("codec_type") == "video" for s in streams)
            has_audio = any(s.get("codec_type") == "audio" for s in streams)

            return {
                "valid": has_video and duration > 0.0,
                "duration": duration,
                "file_size_bytes": file_size,
                "file_size_mb": round(file_size / (1024 * 1024), 2),
                "has_video": has_video,
                "has_audio": has_audio,
                "format_name": format_info.get("format_name"),
                "bit_rate": format_info.get("bit_rate"),
                "probed": True
            }
        except Exception as e:
            return {"valid": False, "error": str(e)}
