"""
Regression test for audio manifest and asset path resolution in Docker layout.

Reproduces the exact Docker container filesystem layout:
/app/
  assets/
    manifest.json
    kenney/ui-audio/Audio/click1.ogg
  app/
    audio/
      library.py
  motion_engine/
    lottie_engine.js
    three_engine.js
"""

import os
import shutil
import subprocess
import pytest
from pathlib import Path

from app.audio.library import (
    find_repo_root,
    find_asset_manifest,
    KenneyAudioAdapter,
    DEFAULT_MANIFEST,
    REPO_ROOT,
)


@pytest.fixture
def simulated_docker_app(tmp_path):
    """
    Creates the /app directory structure inside tmp_path (simulating container root):
    tmp_path/ (simulating /)
      app/
        assets/
          manifest.json
          kenney/...
        app/
          audio/
            library.py
    """
    app_dir = tmp_path / "app"
    app_dir.mkdir(parents=True)

    # 1. Assets copied to /app/assets/
    assets_dest = app_dir / "assets"
    real_repo_root = Path(__file__).resolve().parents[2]
    real_assets_dir = real_repo_root / "assets"
    
    shutil.copytree(
        real_assets_dir,
        assets_dest,
        ignore=shutil.ignore_patterns("*.gltf", "*.bin", "*.lottie")
    )

    # 2. Backend copied to /app/
    real_backend_app = real_repo_root / "backend" / "app"
    shutil.copytree(real_backend_app, app_dir / "app")

    return app_dir


def test_docker_layout_ancestor_search_resolves_manifest(simulated_docker_app):
    """
    Verifies that starting from /app/app/audio/library.py in Docker layout:
    - The old parents[3] resolved to /assets/manifest.json which does NOT exist in Docker.
    - The new ancestor directory resolution correctly finds /app/assets/manifest.json.
    """
    simulated_library_file = simulated_docker_app / "app" / "audio" / "library.py"
    assert simulated_library_file.exists()

    # Old logic: Path(__file__).resolve().parents[3]
    # In Docker: parents[0]=audio, parents[1]=app, parents[2]=/app, parents[3]=/
    # So parents[3] / "assets" / "manifest.json" evaluates to /assets/manifest.json
    container_filesystem_root = simulated_docker_app.parent
    old_broken_root = simulated_library_file.resolve().parents[3]
    assert old_broken_root == container_filesystem_root
    assert not (old_broken_root / "assets" / "manifest.json").exists(), (
        "In Docker layout, /assets/manifest.json does not exist (it is at /app/assets/manifest.json)"
    )

    # New robust logic: ancestor directory search
    resolved_root = find_repo_root(start_path=simulated_library_file)
    assert resolved_root == simulated_docker_app, (
        f"Expected root {simulated_docker_app}, got {resolved_root}"
    )

    resolved_manifest = find_asset_manifest(start_path=simulated_library_file)
    expected_manifest = simulated_docker_app / "assets" / "manifest.json"
    assert resolved_manifest == expected_manifest
    assert resolved_manifest.exists()


def test_docker_layout_audio_adapter_initialization(simulated_docker_app):
    """
    Runs a subprocess with cwd and python code placed in the simulated Docker layout,
    verifying KenneyAudioAdapter().init() loads successfully without [Errno 2] No such file or directory.
    """
    test_script = """
import sys, os
from app.audio.library import KenneyAudioAdapter, find_asset_manifest
manifest = find_asset_manifest()
assert manifest.exists(), f"Manifest missing at {manifest}"
adapter = KenneyAudioAdapter().init()
assert len(adapter.assets) > 0
asset = adapter.resolve("kenney-ui-audio-click1")
assert asset is not None, "Failed to resolve asset"
resolved_path = adapter.asset_path(asset)
assert resolved_path is not None and resolved_path.is_file(), "Failed to locate file"
print(f"SUCCESS_RESOLVED_PATH={resolved_path}")
"""

    env = os.environ.copy()
    # Strip any MIMIC env overrides to test pure directory discovery
    env.pop("MIMIC_REPO_ROOT", None)
    env.pop("MIMIC_ASSET_MANIFEST", None)
    env["PYTHONPATH"] = str(simulated_docker_app)

    result = subprocess.run(
        ["python3", "-c", test_script],
        cwd=str(simulated_docker_app),
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 0, f"Subprocess failed:\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    assert "SUCCESS_RESOLVED_PATH=" in result.stdout
    assert str(simulated_docker_app / "assets") in result.stdout


def test_env_var_override_mimic_repo_root(tmp_path):
    """
    Verifies that MIMIC_REPO_ROOT environment variable takes highest priority.
    """
    fake_root = tmp_path / "custom_env_root"
    (fake_root / "assets").mkdir(parents=True)
    custom_manifest = fake_root / "assets" / "manifest.json"
    custom_manifest.write_text('{"schema_version": "1.0.0", "assets": []}', encoding="utf-8")

    os.environ["MIMIC_REPO_ROOT"] = str(fake_root)
    try:
        resolved_root = find_repo_root()
        assert resolved_root == fake_root
        resolved_manifest = find_asset_manifest()
        assert resolved_manifest == custom_manifest
    finally:
        os.environ.pop("MIMIC_REPO_ROOT", None)


def test_env_var_override_mimic_asset_manifest(tmp_path):
    """
    Verifies that MIMIC_ASSET_MANIFEST environment variable takes highest priority for manifest path.
    """
    custom_manifest = tmp_path / "direct_manifest.json"
    custom_manifest.write_text('{"schema_version": "1.0.0", "assets": []}', encoding="utf-8")

    os.environ["MIMIC_ASSET_MANIFEST"] = str(custom_manifest)
    try:
        resolved_manifest = find_asset_manifest()
        assert resolved_manifest == custom_manifest
    finally:
        os.environ.pop("MIMIC_ASSET_MANIFEST", None)


def test_motion_engine_find_repo_root_docker_layout(simulated_docker_app):
    """
    Verifies that Node motion engine (lottie_engine and three_engine) findRepoRoot
    also correctly discovers the container root from a simulated motion_engine path.
    """
    simulated_motion_engine = simulated_docker_app / "motion_engine"
    simulated_motion_engine.mkdir(parents=True, exist_ok=True)

    real_repo_root = Path(__file__).resolve().parents[2]
    lottie_script = real_repo_root / "backend" / "motion_engine" / "lottie_engine.js"
    three_script = real_repo_root / "backend" / "motion_engine" / "three_engine.js"

    node_code = f"""
    const path = require('path');
    const {{ findRepoRoot: lottieFind }} = require('{lottie_script}');
    const {{ findRepoRoot: threeFind }} = require('{three_script}');
    const startDir = '{simulated_motion_engine}';
    const lottieRoot = lottieFind(startDir);
    const threeRoot = threeFind(startDir);
    if (lottieRoot !== '{simulated_docker_app}') {{
        console.error('Lottie root mismatch:', lottieRoot);
        process.exit(1);
    }}
    if (threeRoot !== '{simulated_docker_app}') {{
        console.error('Three root mismatch:', threeRoot);
        process.exit(1);
    }}
    console.log('NODE_ROOT_SUCCESS');
    """

    res = subprocess.run(
        ["node", "-e", node_code],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"Node script failed:\n{res.stderr}\n{res.stdout}"
    assert "NODE_ROOT_SUCCESS" in res.stdout
