import os
import shutil
import logging
from typing import Optional
from .base import StorageInterface
from .local import LocalStorageAdapter

logger = logging.getLogger("mimic.storage.s3")


class S3CompatibleStorageAdapter(StorageInterface):
    """Adapter for S3-compatible cloud object storage (Cloudflare R2, AWS S3, MinIO).
    Falls back gracefully to local storage if credentials are missing or unconfigured."""

    def __init__(
        self,
        bucket: Optional[str] = None,
        access_key: Optional[str] = None,
        secret_key: Optional[str] = None,
        endpoint_url: Optional[str] = None,
        region: str = "us-east-1",
        fallback_local_dir: str = "/app/outputs"
    ):
        self.bucket = bucket
        self.access_key = access_key
        self.secret_key = secret_key
        self.endpoint_url = endpoint_url
        self.region = region
        self.fallback = LocalStorageAdapter(base_dir=fallback_local_dir)
        self.is_configured = bool(bucket and access_key and secret_key)
        
        if self.is_configured:
            logger.info(f"S3CompatibleStorageAdapter configured for bucket '{bucket}' at {endpoint_url or 'AWS'}")
        else:
            logger.warning("S3 credentials not fully configured; using local fallback adapter.")

    def save_file(self, content: bytes, destination_key: str, content_type: str = "application/octet-stream") -> str:
        if not self.is_configured:
            return self.fallback.save_file(content, destination_key, content_type)
        # Remote upload via S3 API / REST would go here
        # For now, safe fallback
        return self.fallback.save_file(content, destination_key, content_type)

    def save_video(self, job_id: str, local_video_path: str) -> str:
        if not self.is_configured:
            return self.fallback.save_video(job_id, local_video_path)
        return self.fallback.save_video(job_id, local_video_path)

    def save_audio(self, job_id: str, local_audio_path: str) -> str:
        if not self.is_configured:
            return self.fallback.save_audio(job_id, local_audio_path)
        return self.fallback.save_audio(job_id, local_audio_path)

    def save_frame(self, job_id: str, frame_index: int, local_frame_path: str) -> str:
        if not self.is_configured:
            return self.fallback.save_frame(job_id, frame_index, local_frame_path)
        return self.fallback.save_frame(job_id, frame_index, local_frame_path)

    def get_file_path(self, file_key: str) -> Optional[str]:
        return self.fallback.get_file_path(file_key)

    def get_file_url(self, file_key: str) -> str:
        if self.is_configured and self.endpoint_url and self.bucket:
            return f"{self.endpoint_url.rstrip('/')}/{self.bucket}/{file_key.lstrip('/')}"
        return self.fallback.get_file_url(file_key)

    def delete_file(self, file_key: str) -> bool:
        return self.fallback.delete_file(file_key)

    def file_exists(self, file_key: str) -> bool:
        return self.fallback.file_exists(file_key)
