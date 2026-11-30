from typing import Optional
from ..core.config import settings
from ..core.errors import ConfigurationError
from .base import StorageInterface
from .local import LocalStorageAdapter
from .s3 import S3CompatibleStorageAdapter

_storage_instance: Optional[StorageInterface] = None


def get_storage() -> StorageInterface:
    global _storage_instance
    if _storage_instance is None:
        provider = settings.STORAGE_PROVIDER.lower()
        if provider in ("s3", "r2"):
            # Explicitly reject unimplemented S3/R2 remote configuration
            raise ConfigurationError(
                "S3/R2 remote storage provider is not yet implemented. "
                "Set STORAGE_PROVIDER=local in your environment. "
                "Silently falling back to local disk under S3 configuration is prohibited.",
                error_code="STORAGE_PROVIDER_NOT_IMPLEMENTED"
            )
        _storage_instance = LocalStorageAdapter(base_dir=settings.STORAGE_LOCAL_DIR)
    return _storage_instance
