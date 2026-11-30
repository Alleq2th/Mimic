import os
import pytest
from backend.app.storage.local import LocalStorageAdapter
from backend.app.storage.s3 import S3CompatibleStorageAdapter
from backend.app.storage import get_storage
from backend.app.core.config import settings
from backend.app.core.errors import ConfigurationError


def test_local_storage_adapter(tmp_path):
    storage = LocalStorageAdapter(base_dir=str(tmp_path))
    test_key = "media/test_file.txt"
    content = b"Mimic local storage payload test"

    # Save
    stored_path = storage.save_file(content, test_key)
    assert os.path.exists(stored_path)
    assert storage.file_exists(test_key)

    # Get path
    assert storage.get_file_path(test_key) == stored_path

    # Delete
    assert storage.delete_file(test_key) is True
    assert storage.file_exists(test_key) is False


def test_unconfigured_s3_r2_cannot_falsely_report_storage():
    """Proves that S3/R2 adapter raises ConfigurationError and never falsely reports remote storage."""
    with pytest.raises(ConfigurationError) as exc_info:
        S3CompatibleStorageAdapter(bucket="my-bucket")
    assert "not yet implemented" in str(exc_info.value)

    # Test factory rejection
    original_provider = settings.STORAGE_PROVIDER
    try:
        settings.STORAGE_PROVIDER = "s3"
        # reset cached singleton
        import backend.app.storage as storage_mod
        storage_mod._storage_instance = None
        with pytest.raises(ConfigurationError):
            get_storage()
    finally:
        settings.STORAGE_PROVIDER = original_provider
        storage_mod._storage_instance = None
