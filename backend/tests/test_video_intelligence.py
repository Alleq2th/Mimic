import asyncio
import json
import os
import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import settings
from backend.app.core.errors import MediaValidationError
from backend.app.intelligence.audio_analyzer import AudioAnalyzer
from backend.app.intelligence.media_validator import MediaValidator
from backend.app.intelligence.motion_analyzer import MotionAnalyzer
from backend.app.intelligence.scene_detector import SceneDetector
from backend.app.intelligence.transitions_analyzer import TransitionsAnalyzer
from backend.app.intelligence.video_analyzer import VideoAnalyzerEngine
from backend.app.schemas.visual_dna import VisualDNAProfile
from backend.app.storage.local import LocalStorageAdapter
from backend.app.jobs.manager import DatabaseJobManager
from backend.app.services.job_service import JobService


def require_ffmpeg():
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("FFmpeg/ffprobe are required for media integration tests")


def make_synthetic_video(path, with_audio=True):
    require_ffmpeg()
    args = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "color=c=red:s=160x90:r=10:d=1",
            "-f", "lavfi", "-i", "color=c=blue:s=160x90:r=10:d=1"]
    if with_audio:
        args += ["-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=2",
                 "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]",
                 "-map", "[v]", "-map", "2:a:0", "-c:a", "aac"]
    else:
        args += ["-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]"]
    args += ["-c:v", "mpeg4", "-q:v", "5", "-t", "2", str(path)]
    subprocess.run(args, check=True, capture_output=True)
    return path


@pytest.fixture
def synthetic_video(tmp_path):
    return make_synthetic_video(tmp_path / "two-scenes.mp4", with_audio=True)


def test_validator_measures_real_metadata_and_rejects_corruption(tmp_path, synthetic_video):
    metadata = MediaValidator.validate_and_probe(str(synthetic_video), "two-scenes.mp4")
    assert metadata.width == 160
    assert metadata.height == 90
    assert 1.8 <= metadata.duration_seconds <= 2.2
    assert metadata.fps == 10
    assert metadata.video_codec == "mpeg4"
    assert metadata.has_audio is True
    assert metadata.audio_codec == "aac"
    assert metadata.audio_duration_seconds is not None

    corrupted = tmp_path / "broken.mp4"
    corrupted.write_bytes(b"not a media file")
    with pytest.raises(MediaValidationError):
        MediaValidator.validate_and_probe(str(corrupted), "broken.mp4")


def test_validator_rejects_unsupported_extension(tmp_path):
    path = tmp_path / "source.bin"
    path.write_bytes(b"not video")
    with pytest.raises(MediaValidationError) as err:
        MediaValidator.validate_and_probe(str(path), "source.bin")
    assert err.value.error_code == "UNSUPPORTED_FORMAT"


def test_scene_detection_keyframes_and_visual_palette(tmp_path, synthetic_video, monkeypatch):
    storage = LocalStorageAdapter(str(tmp_path / "assets"))
    monkeypatch.setattr("backend.app.intelligence.scene_detector.get_storage", lambda: storage)
    monkeypatch.setattr("backend.app.intelligence.visual_analyzer.get_storage", lambda: storage)
    monkeypatch.setattr(settings, "TEMP_DIR", str(tmp_path / "temp"))

    metadata = MediaValidator.validate_and_probe(str(synthetic_video), "two-scenes.mp4")
    scenes = SceneDetector.detect_scenes(str(synthetic_video), metadata.duration_seconds, "test-job")
    assert len(scenes) == 2
    assert scenes[0].start_seconds == 0
    assert scenes[0].end_seconds < scenes[1].end_seconds
    assert all(scene.keyframe_timestamp > scene.start_seconds for scene in scenes)
    assert all(storage.get_file_path(scene.keyframe_file) for scene in scenes)
    assert all(scene.keyframe_url.startswith("/api/analysis/jobs/test-job/keyframes/") for scene in scenes)
    assert not list((tmp_path / "temp").glob("keyframe_*"))

    from backend.app.intelligence.visual_analyzer import VisualAnalyzer
    appearance, palette = VisualAnalyzer.analyze_scenes_visuals(scenes)
    assert appearance.dominant_colors
    assert palette.primary.startswith("#")
    assert scenes[0].dominant_hex != scenes[1].dominant_hex
    assert 0 <= appearance.brightness_mean <= 1
    assert 0 <= appearance.saturation_mean <= 1


def test_motion_and_transition_confidence_are_bounded(synthetic_video):
    metadata = MediaValidator.validate_and_probe(str(synthetic_video), "two-scenes.mp4")
    from backend.app.schemas.visual_dna import SceneAnalysisSchema
    scenes = [
        SceneAnalysisSchema(scene_index=0, start_seconds=0, end_seconds=1, duration_seconds=1, keyframe_timestamp=.5),
        SceneAnalysisSchema(scene_index=1, start_seconds=1, end_seconds=2, duration_seconds=1, keyframe_timestamp=1.5),
    ]
    motion, camera, animation = MotionAnalyzer.analyze_video_motion(str(synthetic_video), scenes, metadata.fps)
    assert 0 <= motion.camera_movement_confidence <= 1
    assert 0 <= motion.motion_continuity_score <= 1
    assert all(scene.motion_intensity >= 0 for scene in scenes)

    transitions, rhythm, durations = TransitionsAnalyzer.analyze_transitions_and_rhythm(scenes, 2.0)
    assert rhythm.cuts_per_minute == 30
    assert rhythm.sync_with_audio_beats is None
    assert transitions.crossfade is None
    assert scenes[1].transition_in in ("scene_change_boundary", "likely_hard_cut")


def test_audio_measurement_never_fabricates_transcript_or_music(synthetic_video):
    audio, characteristics = AudioAnalyzer.analyze_audio(str(synthetic_video), True, 2.0)
    assert audio.has_audio
    assert audio.mean_volume_db is not None
    assert audio.speech_transcript is None
    assert audio.estimated_pacing_wpm is None
    assert characteristics.music_genre is None
    assert characteristics.voice_gender is None


def test_audio_absent_is_not_replaced_with_defaults(synthetic_video):
    audio, characteristics = AudioAnalyzer.analyze_audio(str(synthetic_video), False, 2.0)
    assert not audio.has_audio
    assert audio.mean_volume_db is None
    assert characteristics.pacing_wpm is None
    assert characteristics.ducking_db is None


def test_engine_returns_versioned_valid_profile_with_provenance(synthetic_video, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "TEMP_DIR", str(tmp_path / "engine-temp"))
    profile = VideoAnalyzerEngine.analyze_reference_video(
        str(synthetic_video), job_id="engine-test", original_filename="two-scenes.mp4"
    )
    validated = VisualDNAProfile.model_validate(profile.model_dump(mode="json"))
    assert validated.schema_version == "2.0.0"
    assert validated.source_metadata.duration_seconds > 0
    assert len(validated.scenes) >= 2
    assert validated.observation_provenance["source_metadata"] == "measured"
    assert validated.observation_provenance["camera_movement"].startswith("heuristic")
    assert "fade_and_dissolve_classification" in validated.unsupported_capabilities
    assert validated.audio_analysis.speech_transcript is None


def test_local_storage_blocks_path_traversal(tmp_path):
    storage = LocalStorageAdapter(str(tmp_path / "store"))
    outside = tmp_path / "secret.txt"
    outside.write_text("private")
    with pytest.raises(ValueError):
        storage.get_file_path("../secret.txt")
    with pytest.raises(ValueError):
        storage.save_file(b"x", "../../outside.txt")


def test_analysis_job_persists_profile_and_cleans_upload(db_session, tmp_path, monkeypatch):
    profile = VisualDNAProfile(profile_id="dna_test", name="persisted")
    monkeypatch.setattr(
        "backend.app.services.job_service.VisualDNAService.analyze_reference_video",
        lambda **kwargs: profile
    )
    service = JobService(db_session)
    job = service.create_analysis_job("clip.mp4")
    uploaded = tmp_path / "upload_test.mp4"
    uploaded.write_bytes(b"temporary")
    asyncio.run(service.execute_analysis_job_async(job.id, str(uploaded), original_filename="clip.mp4"))

    completed = service.job_manager.get_job(job.id)
    assert completed.status == "completed"
    assert not uploaded.exists()
    assert completed.output_ref and os.path.exists(completed.output_ref)
    assert service.job_manager.get_job(job.id).id == job.id
    from backend.app.db.models.job import JobModel
    assert db_session.query(JobModel).first().metadata_dict["visual_dna"]["profile_id"] == "dna_test"


def test_analysis_job_failure_is_persisted_and_upload_cleaned(db_session, tmp_path, monkeypatch):
    def fail(**kwargs):
        raise RuntimeError("synthetic analysis failure")
    monkeypatch.setattr("backend.app.services.job_service.VisualDNAService.analyze_reference_video", fail)
    service = JobService(db_session)
    job = service.create_analysis_job("clip.mp4")
    uploaded = tmp_path / "upload_failure.mp4"
    uploaded.write_bytes(b"temporary")
    asyncio.run(service.execute_analysis_job_async(job.id, str(uploaded)))
    failed = service.job_manager.get_job(job.id)
    assert failed.status == "failed"
    assert "synthetic analysis failure" in failed.error_message
    assert not uploaded.exists()




def test_interrupted_analysis_jobs_are_marked_failed(db_session):
    manager = DatabaseJobManager(db_session)
    queued = manager.create_job(job_type="dna_extraction", topic="queued analysis")
    processing = manager.create_job(job_type="dna_extraction", topic="processing analysis")
    manager.update_job_status(processing.id, status="processing", stage="motion_analysis", progress=50)

    recovered = manager.recover_stale_or_interrupted_jobs()

    assert recovered >= 2
    for job_id in (queued.id, processing.id):
        job = manager.get_job(job_id)
        assert job.status == "failed"
        assert job.error_code == "INTERRUPTED_BY_RESTART"

def test_upload_api_rejects_corrupt_media_and_cleans_temp(client, tmp_path, monkeypatch):
    import app.core.config as runtime_config
    monkeypatch.setattr(runtime_config.settings, "TEMP_DIR", str(tmp_path / "uploads"))
    response = client.post("/api/analysis/upload", files={"file": ("broken.mp4", b"not video", "video/mp4")})
    assert response.status_code == 400
    assert not list((tmp_path / "uploads").glob("upload_*"))


def test_analysis_api_profile_and_job_type_guard(client, db_session):
    manager = DatabaseJobManager(db_session)
    render = manager.create_job(job_type="video_render", topic="test")
    dna_response = client.get(f"/api/analysis/jobs/{render.id}/dna")
    status_response = client.get(f"/api/analysis/jobs/{render.id}")
    assert dna_response.status_code == 404
    assert status_response.status_code == 404


def test_upload_api_queues_validated_video_and_exposes_status(client, tmp_path, monkeypatch):
    video_path = make_synthetic_video(tmp_path / "upload-source.mp4", with_audio=False)
    import app.core.config as runtime_config
    monkeypatch.setattr(runtime_config.settings, "TEMP_DIR", str(tmp_path / "api-temp"))
    captured = {}

    class Worker:
        def enqueue_analysis_job(self, **kwargs):
            captured.update(kwargs)

    monkeypatch.setattr("app.api.analysis.get_job_worker", lambda: Worker())
    with open(video_path, "rb") as source:
        response = client.post("/api/analysis/upload", files={"file": ("../upload-source.mp4", source, "video/mp4")})
    assert response.status_code == 202
    job = response.json()
    assert job["job_type"] == "dna_extraction"
    assert job["status"] == "queued"
    assert captured["job_id"] == job["id"]
    assert os.path.basename(captured["video_path"]).startswith("upload_")
    assert os.path.exists(captured["video_path"])
    status_response = client.get(f"/api/analysis/jobs/{job['id']}")
    assert status_response.status_code == 200
    os.remove(captured["video_path"])


def test_completed_visual_dna_api_reads_persisted_metadata(client, db_session):
    manager = DatabaseJobManager(db_session)
    job = manager.create_job(job_type="dna_extraction", topic="test")
    profile = VisualDNAProfile(profile_id="dna_api", name="API profile")
    manager.update_job_status(
        job.id, status="completed", stage="completed", progress=100,
        metadata_update={"visual_dna": profile.model_dump(mode="json")}
    )
    response = client.get(f"/api/analysis/jobs/{job.id}/dna")
    assert response.status_code == 200
    assert response.json()["profile_id"] == "dna_api"
    assert response.json()["schema_version"] == "2.0.0"


def test_keyframe_route_scopes_assets_to_analysis_job(client, db_session, tmp_path, monkeypatch):
    manager = DatabaseJobManager(db_session)
    job = manager.create_job(job_type="dna_extraction", topic="test")
    other = manager.create_job(job_type="dna_extraction", topic="other")
    storage = LocalStorageAdapter(str(tmp_path / "keyframe-storage"))
    from PIL import Image
    frame = tmp_path / "frame.png"
    Image.new("RGB", (12, 12), "green").save(frame)
    saved = storage.save_frame(job.id, 0, str(frame))
    filename = os.path.basename(saved)
    manager.update_job_status(job.id, status="completed", stage="completed", progress=100,
                              metadata_update={"visual_dna": {"scenes": [{"keyframe_file": saved}]}})
    monkeypatch.setattr("app.api.analysis.get_storage", lambda: storage)

    own = client.get(f"/api/analysis/jobs/{job.id}/keyframes/{filename}")
    foreign = client.get(f"/api/analysis/jobs/{other.id}/keyframes/{filename}")
    assert own.status_code == 200
    assert own.headers["content-type"] == "image/png"
    assert foreign.status_code == 404
