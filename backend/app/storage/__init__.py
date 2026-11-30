from typing import Optional
from ..core.config import settings
from .base import StorageInterface
from .local import LocalStorageAdapter
from .s3 import S3CompatibleStorageAdapter

_storage_instance: Optional[StorageInterface] = None


def get_storage() -> StorageInterface:
    global _storage_instance
    if _storage_instance is None:
        provider = settings.STORAGE_PROVIDER.lower()
        if provider in ("s3", "r2"):
            _storage_instance = S3CompatibleStorageAdapter(
                bucket=settings.STORAGE_BUCKET,
                access_key=settings.STORAGE_ACCESS_KEY,
                secret_key=settings.STORAGE_SECRET_KEY,
                endpoint_url=settings.STORAGE_ENDPOINT_URL,
                region=settings.STORAGE_REGION,
                fallback_local_dir=settings.STORAGE_LOCAL_DIR
            )
        else:
            _storage_instance = LocalStorageAdapter(base_dir=settings.STORAGE_LOCAL_DIR)
    return _storage_instance
