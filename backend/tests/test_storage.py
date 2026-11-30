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


def test_save_frame_returns_relative_storage_key(tmp_path):
    """Proves that LocalStorageAdapter.save_frame returns a relative storage key and not an absolute path."""
    storage = LocalStorageAdapter(base_dir=str(tmp_path))
    dummy_frame = tmp_path / "raw_frame.png"
    dummy_frame.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDRmock_png")

    job_id = "test-job-123"
    frame_index = 0
    storage_key = storage.save_frame(job_id=job_id, frame_index=frame_index, local_frame_path=str(dummy_frame))

    # Verify return value is a relative storage key, not an absolute path
    assert storage_key == f"frames/frame_{job_id}_{frame_index:05d}.png"
    assert not os.path.isabs(storage_key)
    assert not storage_key.startswith("/app/outputs")
    assert not storage_key.startswith("/")

    # Verify storage abstraction can resolve relative key to local path
    resolved_path = storage.get_file_path(storage_key)
    assert resolved_path is not None
    assert os.path.isabs(resolved_path)
    assert os.path.exists(resolved_path)
    assert storage.file_exists(storage_key) is True
