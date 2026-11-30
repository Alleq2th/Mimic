import logging
from typing import Optional
from .base import StorageInterface
from ..core.errors import ConfigurationError

logger = logging.getLogger("mimic.storage.s3")


class S3CompatibleStorageAdapter(StorageInterface):
    """
    Adapter boundary for S3-compatible cloud object storage (Cloudflare R2, AWS S3).
    Currently marked explicitly as UNIMPLEMENTED until remote SDK (boto3) is integrated.
    Rejects configuration rather than silently storing files locally.
    """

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
        raise ConfigurationError(
            "S3CompatibleStorageAdapter is not yet implemented with a remote cloud SDK. "
            "Set STORAGE_PROVIDER=local. Silently falling back to local storage while "
            "configured for S3/R2 is strictly prohibited.",
            error_code="STORAGE_PROVIDER_NOT_IMPLEMENTED"
        )

    def save_file(self, content: bytes, destination_key: str, content_type: str = "application/octet-stream") -> str:
        raise NotImplementedError("S3/R2 storage is not yet implemented")

    def save_video(self, job_id: str, local_video_path: str) -> str:
        raise NotImplementedError("S3/R2 storage is not yet implemented")

    def save_audio(self, job_id: str, local_audio_path: str) -> str:
        raise NotImplementedError("S3/R2 storage is not yet implemented")

    def save_frame(self, job_id: str, frame_index: int, local_frame_path: str) -> str:
        raise NotImplementedError("S3/R2 storage is not yet implemented")

    def get_file_path(self, file_key: str) -> Optional[str]:
        raise NotImplementedError("S3/R2 storage is not yet implemented")

    def get_file_url(self, file_key: str) -> str:
        raise NotImplementedError("S3/R2 storage is not yet implemented")

    def delete_file(self, file_key: str) -> bool:
        raise NotImplementedError("S3/R2 storage is not yet implemented")

    def file_exists(self, file_key: str) -> bool:
        raise NotImplementedError("S3/R2 storage is not yet implemented")
