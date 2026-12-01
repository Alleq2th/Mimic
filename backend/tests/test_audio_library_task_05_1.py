import json
import math
import subprocess
import wave
from pathlib import Path

import pytest

from backend.app.audio.events import build_audio_events
from backend.app.audio.library import KenneyAudioAdapter, LibraryError, generate_attribution_file
from backend.app.audio.mixer import AudioEvent, AudioMixer, ffprobe_summary
from backend.app.audio.music import MusicSynthesizer, ProceduralMusicAdapter, normalize_mood
from backend.app.schemas.production_plan import AudioInstructions


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "assets" / "manifest.json"


def test_manifest_records_validate_and_pin_real_bytes():
    data = json.loads(MANIFEST.read_text())
    assert data["schema_version"] == "1.0.0"
    assert data["assets"]
    adapter = KenneyAudioAdapter(MANIFEST, attribution_path=ROOT / "assets" / "test-attribution.txt").init()
    assert len(adapter.assets) == sum(record["asset_type"] == "sound_effect" for record in data["assets"])
    assert all(asset.asset_type == "sound_effect" for asset in adapter.assets.values())
    for asset in adapter.assets.values():
        assert asset.license == "CC0-1.0"
        assert asset.sha256
        assert adapter.asset_path(asset) is not None
    adapter.dispose()
    test_attribution = ROOT / "assets" / "test-attribution.txt"
    assert not test_attribution.exists()


def test_tag_search_returns_relevant_stable_results():
    adapter = KenneyAudioAdapter(MANIFEST).init()
    ui = adapter.search(["ui-click"])
    assert ui and all("ui-click" in asset.tags for asset in ui)
    assert [asset.id for asset in ui] == sorted(asset.id for asset in ui)
    assert adapter.search(["digital", "notification"], match_all=True)
    adapter.dispose()


def test_noncommercial_and_unknown_licenses_are_rejected(tmp_path):
    record = {"id": "bad", "asset_type": "sound_effect", "tags": ["impact"], "file_location": "assets/no.ogg", "license": "CC-BY-NC-4.0", "author": "A", "source_url": "https://example.com", "attribution_required": False}
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"schema_version": "1.0.0", "assets": [record]}))
    with pytest.raises(LibraryError, match="unknown or non-commercial"):
        KenneyAudioAdapter(manifest).init()


def test_missing_audio_asset_fails_gracefully(tmp_path):
    record = {"id": "missing", "asset_type": "sound_effect", "tags": ["impact"], "file_location": "assets/missing.ogg", "license": "CC0-1.0", "author": "Kenney", "source_url": "https://example.com/source", "attribution_required": False}
    manifest = tmp_path / "assets" / "manifest.json"
    manifest.parent.mkdir()
    manifest.write_text(json.dumps({"schema_version": "1.0.0", "assets": [record]}))
    adapter = KenneyAudioAdapter(manifest).init()
    assert adapter.resolve("missing") is None
    result = build_audio_events([{"duration": 2, "metaphor": "unknown", "audio_cues": [{"cue_id": "bad", "sound_name": "not-in-library", "timestamp_offset": 0.5}]}], adapter)
    assert not result.events
    assert "skipped" in result.warnings[0]


def test_explicit_and_visual_audio_events_are_timestamped_deterministically():
    adapter = KenneyAudioAdapter(MANIFEST).init()
    scenes = [
        {"duration": 2.0, "metaphor": "network", "audio_cues": [{"cue_id": "pulse", "sound_name": "digital", "timestamp_offset": 0.4, "volume": 0.7}]},
        {"duration": 3.0, "metaphor": "door", "audio_cues": []},
    ]
    first = build_audio_events(scenes, adapter)
    second = build_audio_events(scenes, adapter)
    assert [(e.asset_id, e.timestamp, e.event_id) for e in first.events] == [(e.asset_id, e.timestamp, e.event_id) for e in second.events]
    assert first.events[0].timestamp == pytest.approx(0.4)
    assert first.events[0].asset_id == "kenney-sci-fi-sounds-laserlarge-000"
    assert first.events[1].timestamp == pytest.approx(2.0)
    assert first.events[1].asset_id == "kenney-sci-fi-sounds-dooropen-000"
    adapter.dispose()


def test_adapter_play_t_emits_each_event_once():
    adapter = KenneyAudioAdapter(MANIFEST).init()
    asset = adapter.resolve("ui-click")
    adapter.schedule([__import__("backend.app.audio.library", fromlist=["ScheduledSound"]).ScheduledSound(asset.id, 0.5)])
    assert adapter.play(0.49) == []
    due = adapter.play(0.5)
    assert len(due) == 1 and due[0][1].exists()
    assert adapter.play(1.0) == []
    adapter.dispose()


def test_procedural_music_supports_all_moods_and_adapter_contract(tmp_path):
    for mood in ("cinematic", "technology", "documentary", "corporate", "suspense", "lo-fi"):
        output = tmp_path / f"{mood}.wav"
        MusicSynthesizer.generate_ambient_loop(str(output), duration=0.2, mood=mood)
        with wave.open(str(output), "rb") as wav:
            assert wav.getnchannels() == 2
            assert wav.getframerate() == 44100
            assert wav.getnframes() > 0
    music = ProceduralMusicAdapter("lo-fi").init()
    assert math.isfinite(music.play(0.1))
    music.dispose()
    with pytest.raises(ValueError):
        normalize_mood("unknown")



def test_audio_instructions_validate_mood_volume_fades_and_ducking():
    settings = AudioInstructions(music_mood="cinematic", bgm_volume=0.4, music_fade_in_seconds=1.2, music_fade_out_seconds=1.8, ducking_db=-18)
    assert settings.music_mood == "cinematic" and settings.bgm_volume == 0.4
    with pytest.raises(Exception):
        AudioInstructions(music_mood="unknown")
    with pytest.raises(Exception):
        AudioInstructions(bgm_volume=1.5)

def _lavfi(path, source, *, audio=True, duration=2, size="320x240"):
    if audio:
        command = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", source, "-t", str(duration), "-c:a", "pcm_s16le", path]
    else:
        command = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", source, "-t", str(duration), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", path]
    subprocess.run(command, check=True, capture_output=True)


def _mean_volume(path, start, duration, filters=""):
    af = (filters + "," if filters else "") + "volumedetect"
    res = subprocess.run(["ffmpeg", "-v", "info", "-ss", str(start), "-t", str(duration), "-i", str(path), "-af", af, "-f", "null", "-"], capture_output=True, text=True, check=True)
    import re
    match = re.search(r"mean_volume: ([\-\d.]+) dB", res.stderr)
    assert match, res.stderr
    return float(match.group(1))


def test_audio_mixer_ducks_under_voice_and_fades(tmp_path):
    video, voice, music, output = [str(tmp_path / name) for name in ("video.mp4", "voice.wav", "music.wav", "mix.mp4")]
    _lavfi(video, "color=c=black:s=320x240:r=24", audio=False, duration=2)
    _lavfi(voice, "sine=frequency=440:duration=1", audio=True, duration=1)
    _lavfi(music, "sine=frequency=1000:duration=2", audio=True, duration=2)
    padded_voice = str(tmp_path / "voice_padded.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", voice, "-af", "apad=whole_dur=2", "-t", "2", padded_voice], check=True, capture_output=True)
    graph, _ = AudioMixer.build_filtergraph(duration=2, has_voice=True, has_music=True, events=[], music_volume=0.5, fade_in=0.1, fade_out=0.3, ducking_db=-18)
    assert "sidechaincompress" in graph and "asplit=2" in graph
    # Render the exact production sidechain stage separately so the voice's own frequency cannot mask BGM attenuation.
    ducked = str(tmp_path / "ducked_music.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", music, "-i", padded_voice,
        "-filter_complex", "[0:a]volume=0.5,afade=t=in:st=0:d=0.1,afade=t=out:st=1.7:d=0.3[m];[1:a]aresample=44100[v];[m][v]sidechaincompress=threshold=0.005:ratio=11:attack=10:release=350:makeup=1[out]",
        "-map", "[out]", "-c:a", "pcm_s16le", ducked], check=True, capture_output=True)
    active = _mean_volume(ducked, 0.6, 0.2)
    recovered = _mean_volume(ducked, 1.4, 0.2)
    assert active < recovered - 8.0, (active, recovered)

    mixer = AudioMixer()
    mixer.mix(video_path=video, output_path=output, duration=2, voice_path=padded_voice, music_path=music, music_volume=0.5, fade_in=0.1, fade_out=0.3, ducking_db=-18)
    info = ffprobe_summary(output)
    assert info["video_codec"] == "h264" and info["audio_codec"] == "aac"
    assert info["duration"] == pytest.approx(2, abs=0.12)

    faded = str(tmp_path / "faded.mp4")
    mixer.mix(video_path=video, output_path=faded, duration=2, music_path=music, music_volume=0.5, fade_in=0.4, fade_out=0.4)
    start = _mean_volume(faded, 0.0, 0.08)
    middle = _mean_volume(faded, 0.8, 0.2)
    end = _mean_volume(faded, 1.9, 0.08)
    assert start < middle - 8.0 and end < middle - 8.0, (start, middle, end)


def test_sfx_is_muxed_at_declared_timestamp(tmp_path):
    video, voice, music, effect, output = [str(tmp_path / name) for name in ("video.mp4", "voice.wav", "music.wav", "effect.wav", "mix.mp4")]
    _lavfi(video, "color=c=black:s=320x240:r=24", audio=False, duration=2)
    _lavfi(voice, "sine=frequency=440:duration=2", audio=True, duration=2)
    _lavfi(music, "sine=frequency=1000:duration=2", audio=True, duration=2)
    _lavfi(effect, "sine=frequency=2200:duration=0.12", audio=True, duration=0.12)
    AudioMixer().mix(video_path=video, output_path=output, duration=2, voice_path=voice, music_path=music, events=[AudioEvent("test", 0.75, 0.8, "cue", effect)], fade_in=0, fade_out=0)
    assert ffprobe_summary(output)["audio_codec"] == "aac"
    early = _mean_volume(output, 0.2, 0.3, "highpass=f=1800,lowpass=f=2600")
    at_event = _mean_volume(output, 0.75, 0.2, "highpass=f=1800,lowpass=f=2600")
    assert at_event > early + 5.0, (early, at_event)


def test_attribution_file_is_generated_only_for_required_assets(tmp_path):
    records = [
        {"id": "z", "author": "Author B", "license": "CC-BY-4.0", "source_url": "https://source.example/b", "attribution_required": True},
        {"id": "a", "author": "Author A", "license": "CC0-1.0", "source_url": "https://source.example/a", "attribution_required": False},
    ]
    path = generate_attribution_file(records, tmp_path / "attribution.txt")
    assert path.exists()
    text = path.read_text()
    assert "Author B" in text and "CC-BY-4.0" in text and "https://source.example/b" in text
    assert "Author A" not in text
    assert generate_attribution_file([records[1]], tmp_path / "none.txt") is None
    assert not (tmp_path / "none.txt").exists()
