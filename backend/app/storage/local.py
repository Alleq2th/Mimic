import os
import shutil
import logging
from typing import Optional
from .base import StorageInterface

logger = logging.getLogger("mimic.storage.local")


class LocalStorageAdapter(StorageInterface):
    """Local filesystem storage adapter for development and standalone deployments."""

    def __init__(self, base_dir: str = "/app/outputs"):
        self.base_dir = os.path.abspath(base_dir)
        os.makedirs(self.base_dir, exist_ok=True)
        logger.info(f"LocalStorageAdapter initialized at {self.base_dir}")

    def _full_path(self, key: str) -> str:
        candidate = os.path.realpath(key if os.path.isabs(key) else os.path.join(self.base_dir, key.lstrip("/")))
        base = os.path.realpath(self.base_dir)
        try:
            if os.path.commonpath((base, candidate)) != base:
                raise ValueError("Storage key escapes the configured storage directory")
        except ValueError as exc:
            raise ValueError("Storage key escapes the configured storage directory") from exc
        return candidate

    def save_file(self, content: bytes, destination_key: str, content_type: str = "application/octet-stream") -> str:
        target = self._full_path(destination_key)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as f:
            f.write(content)
        return target

    def save_video(self, job_id: str, local_video_path: str) -> str:
        filename = f"video_{job_id}_{os.path.basename(local_video_path)}"
        target = self._full_path(f"videos/{filename}")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        if os.path.abspath(local_video_path) != os.path.abspath(target):
            shutil.copy2(local_video_path, target)
        return target

    def save_audio(self, job_id: str, local_audio_path: str) -> str:
        filename = f"audio_{job_id}_{os.path.basename(local_audio_path)}"
        target = self._full_path(f"audio/{filename}")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        if os.path.abspath(local_audio_path) != os.path.abspath(target):
            shutil.copy2(local_audio_path, target)
        return target

    def save_frame(self, job_id: str, frame_index: int, local_frame_path: str) -> str:
        filename = f"frame_{job_id}_{frame_index:05d}.png"
        storage_key = f"frames/{filename}"
        target = self._full_path(storage_key)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copy2(local_frame_path, target)
        return storage_key

    def get_file_path(self, file_key: str) -> Optional[str]:
        target = self._full_path(file_key)
        if os.path.isfile(target):
            return target
        # Backward compatibility for bare filenames located in frames/
        if not file_key.startswith("frames/") and not os.path.isabs(file_key):
            fallback = self._full_path(f"frames/{file_key}")
            if os.path.isfile(fallback):
                return fallback
        return None

    def get_file_url(self, file_key: str) -> str:
        filename = os.path.basename(file_key)
        return f"/api/storage/files/{filename}"

    def delete_file(self, file_key: str) -> bool:
        target = self._full_path(file_key)
        if os.path.exists(target):
            try:
                os.remove(target)
                return True
            except Exception as e:
                logger.error(f"Failed to delete {target}: {e}")
                return False
        return False

    def file_exists(self, file_key: str) -> bool:
        target = self._full_path(file_key)
        if os.path.isfile(target):
            return True
        if not file_key.startswith("frames/") and not os.path.isabs(file_key):
            fallback = self._full_path(f"frames/{file_key}")
            if os.path.isfile(fallback):
                return True
        return False
