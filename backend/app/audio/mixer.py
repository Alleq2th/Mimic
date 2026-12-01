"""FFmpeg final audio bus for synchronized voice, music, and timestamped SFX."""
from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class AudioEvent:
    asset_id: str
    timestamp: float
    volume: float = 1.0
    event_id: str = ""
    path: str | None = None


class AudioMixError(RuntimeError):
    pass


class AudioMixer:
    def __init__(self, ffmpeg: str = "ffmpeg", timeout_seconds: int = 180):
        self.ffmpeg = ffmpeg
        self.timeout_seconds = timeout_seconds

    @staticmethod
    def build_filtergraph(*, duration: float, has_voice: bool, has_music: bool, events: list[AudioEvent], music_volume: float, fade_in: float, fade_out: float, ducking_db: float, ducking_enabled: bool = True) -> tuple[str, str]:
        if duration <= 0:
            raise ValueError("duration must be positive")
        labels = []
        filters = []
        next_input = 1
        voice_label = None
        music_label = None
        if has_voice:
            voice_label = "voice"
            filters.append(f"[{next_input}:a]aresample=44100,apad,atrim=duration={duration:.6f},volume=1.0[{voice_label}]")
            next_input += 1
        if has_music:
            music_label = "music_raw"
            filters.append(f"[{next_input}:a]aresample=44100,apad,atrim=duration={duration:.6f},volume={music_volume:.6f},afade=t=in:st=0:d={max(0.0, fade_in):.6f},afade=t=out:st={max(0.0, duration-max(0.0, fade_out)):.6f}:d={max(0.0, fade_out):.6f}[{music_label}]")
            next_input += 1
        base = None
        if voice_label and music_label:
            if ducking_enabled and ducking_db < 0:
                # Split speech: one copy controls BGM attenuation, the other remains unity in the mix.
                filters.append("[voice]asplit=2[voice_sc][voice_mix]")
                ratio = max(2.0, min(20.0, 2.0 + abs(float(ducking_db)) / 2.0))
                filters.append(f"[{music_label}][voice_sc]sidechaincompress=threshold=0.005:ratio={ratio:.2f}:attack=10:release=350:makeup=1[ducked]")
                filters.append("[ducked][voice_mix]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0[base]")
            else:
                filters.append("[music_raw][voice]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0[base]")
            base = "base"
        elif voice_label:
            base = voice_label
        elif music_label:
            base = music_label
        else:
            # The caller supplies a lavfi silence input at index 1 when only SFX exist.
            filters.append("[1:a]atrim=duration=" + f"{duration:.6f}" + "[base]")
            next_input = 2
            base = "base"

        for index, event in enumerate(events):
            if not event.path or not Path(event.path).is_file() or event.timestamp >= duration:
                continue
            input_index = next_input
            output_label = f"sfx{index}"
            delay_ms = max(0, int(round(event.timestamp * 1000)))
            filters.append(f"[{input_index}:a]aresample=44100,adelay={delay_ms}|{delay_ms},atrim=duration={duration:.6f},volume={max(0.0,min(2.0,event.volume)):.6f}[{output_label}]")
            labels.append(f"[{output_label}]")
            next_input += 1
        if labels:
            all_inputs = "".join([f"[{base}]"] + labels)
            filters.append(f"{all_inputs}amix=inputs={len(labels)+1}:duration=longest:dropout_transition=0:normalize=0[out]")
            output_label = "out"
        else:
            output_label = base
        return ";".join(filters), f"[{output_label}]"

    def mix(self, *, video_path: str, output_path: str, duration: float, voice_path: str | None = None, music_path: str | None = None, events: Iterable[AudioEvent] = (), music_volume: float = 0.18, fade_in: float = 0.5, fade_out: float = 0.7, ducking_db: float = -14.0, ducking_enabled: bool = True) -> str:
        if not 0 < duration <= 3600:
            raise ValueError("duration must be in (0, 3600] seconds")
        if not 0 <= music_volume <= 1 or not 0 <= fade_in <= 10 or not 0 <= fade_out <= 10:
            raise ValueError("Music volume must be 0..1 and fade durations must be 0..10 seconds")
        if not -30 <= ducking_db <= 0:
            raise ValueError("ducking_db must be between -30 and 0")
        events = [event for event in events if event.path and Path(event.path).is_file() and 0 <= event.timestamp < duration]
        if not voice_path and not music_path and not events:
            raise AudioMixError("No valid voice, music, or sound-effect audio is available")
        has_voice, has_music = bool(voice_path), bool(music_path)
        graph, output_label = self.build_filtergraph(
            duration=duration, has_voice=has_voice, has_music=has_music, events=events,
            music_volume=music_volume, fade_in=fade_in, fade_out=fade_out,
            ducking_db=ducking_db, ducking_enabled=ducking_enabled
        )
        cmd = [self.ffmpeg, "-y", "-i", video_path]
        if voice_path:
            cmd += ["-i", voice_path]
        if music_path:
            cmd += ["-i", music_path]
        if not voice_path and not music_path:
            cmd += ["-f", "lavfi", "-t", f"{duration:.6f}", "-i", "anullsrc=r=44100:cl=stereo"]
        for event in events:
            cmd += ["-i", event.path]
        cmd += ["-filter_complex", graph, "-map", "0:v:0", "-map", output_label,
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{duration:.6f}",
                "-movflags", "+faststart", output_path]
        try:
            result = subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=self.timeout_seconds)
        except subprocess.TimeoutExpired as exc:
            raise AudioMixError(f"Audio mix exceeded {self.timeout_seconds}s timeout") from exc
        if result.returncode != 0:
            raise AudioMixError(f"FFmpeg audio mix failed: {result.stderr[-1800:]}")
        if not Path(output_path).is_file() or Path(output_path).stat().st_size == 0:
            raise AudioMixError("FFmpeg completed without creating the mixed output")
        return output_path


def ffprobe_summary(path: str) -> dict:
    result = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path], check=True, capture_output=True, text=True, timeout=30)
    data = json.loads(result.stdout)
    audio = next((stream for stream in data.get("streams", []) if stream.get("codec_type") == "audio"), None)
    video = next((stream for stream in data.get("streams", []) if stream.get("codec_type") == "video"), None)
    return {"duration": float(data.get("format", {}).get("duration", 0)), "video_codec": video.get("codec_name") if video else None, "audio_codec": audio.get("codec_name") if audio else None, "audio_sample_rate": audio.get("sample_rate") if audio else None}
