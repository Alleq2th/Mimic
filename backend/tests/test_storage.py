import os
from backend.app.storage.local import LocalStorageAdapter
from backend.app.storage.s3 import S3CompatibleStorageAdapter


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


def test_s3_fallback_behavior(tmp_path):
    s3 = S3CompatibleStorageAdapter(fallback_local_dir=str(tmp_path))
    assert s3.is_configured is False
    path = s3.save_file(b"fallback test", "test_fallback.txt")
    assert os.path.exists(path)
