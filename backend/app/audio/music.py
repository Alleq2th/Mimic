"""Deterministic, locally generated Mimic background music (no external models/assets)."""
from __future__ import annotations

import math
import wave
from pathlib import Path

import numpy as np


MOODS = ("cinematic", "technology", "documentary", "corporate", "suspense", "lo_fi")
# Chord roots and interval sets are intentionally simple, original oscillator recipes.
MOOD_PROFILES = {
    "cinematic": {"roots": [55.00, 65.41, 73.42, 49.00], "intervals": [1.0, 1.25, 1.5], "bpm": 72, "brightness": 0.18},
    "technology": {"roots": [73.42, 82.41, 65.41, 98.00], "intervals": [1.0, 1.5, 2.0], "bpm": 108, "brightness": 0.35},
    "documentary": {"roots": [65.41, 73.42, 82.41, 73.42], "intervals": [1.0, 1.2, 1.5], "bpm": 84, "brightness": 0.22},
    "corporate": {"roots": [65.41, 82.41, 98.00, 73.42], "intervals": [1.0, 1.25, 1.5], "bpm": 104, "brightness": 0.3},
    "suspense": {"roots": [55.00, 58.27, 65.41, 58.27], "intervals": [1.0, 1.059, 1.5], "bpm": 68, "brightness": 0.14},
    "lo_fi": {"roots": [65.41, 98.00, 73.42, 55.00], "intervals": [1.0, 1.2, 1.5], "bpm": 78, "brightness": 0.2},
}


def normalize_mood(mood: str) -> str:
    normalized = str(mood or "lo_fi").strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {"lofi": "lo_fi", "tech": "technology"}
    normalized = aliases.get(normalized, normalized)
    if normalized not in MOOD_PROFILES:
        raise ValueError(f"Unsupported music mood '{mood}'. Supported: {', '.join(MOODS)}")
    return normalized


class MusicSynthesizer:
    """Block-based additive synthesis. The same mood and duration always make identical PCM."""

    @staticmethod
    def generate_ambient_loop(output_path: str, duration: float = 60.0, mood: str = "lo_fi", volume: float = 0.22, sample_rate: int = 44100) -> str:
        if duration <= 0 or duration > 3600:
            raise ValueError("Music duration must be in (0, 3600] seconds")
        if not 0 <= volume <= 1:
            raise ValueError("Music volume must be between 0 and 1")
        mood_key = normalize_mood(mood)
        profile = MOOD_PROFILES[mood_key]
        total = int(round(duration * sample_rate))
        block = 16384
        beat = 60.0 / profile["bpm"]
        bar = beat * 4
        roots = profile["roots"]
        intervals = profile["intervals"]
        output_path = str(output_path)
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        with wave.open(output_path, "wb") as wav:
            wav.setnchannels(2)
            wav.setsampwidth(2)
            wav.setframerate(sample_rate)
            for offset in range(0, total, block):
                n = min(block, total - offset)
                t = (np.arange(offset, offset + n, dtype=np.float64) / sample_rate)
                chord_index = (t / bar).astype(np.int64) % len(roots)
                root = np.take(np.asarray(roots), chord_index)
                signal = np.zeros(n, dtype=np.float64)
                # Sustained chord bed with a subtle downbeat envelope.
                chord_phase = np.mod(t, bar) / bar
                chord_env = 0.83 + 0.17 * np.cos(2 * np.pi * chord_phase)
                for index, ratio in enumerate(intervals):
                    tone = np.sin(2 * np.pi * (root * ratio) * t + index * 0.17)
                    signal += tone * chord_env * (0.50 if index == 0 else 0.28)
                # Quiet, deterministic high-note pulses; no random samples or beat claims.
                beat_phase = np.mod(t, beat)
                pulse_env = np.exp(-beat_phase * 5.0)
                pulse_freq = root * 4.0
                signal += profile["brightness"] * pulse_env * np.sin(2 * np.pi * pulse_freq * t)
                signal *= volume / 1.25
                signal = np.clip(signal, -0.95, 0.95)
                # Slight stereo spread from a deterministic low-amplitude phase offset.
                right = np.clip(signal * 0.96 + 0.025 * np.sin(2 * np.pi * (root * 1.003) * t), -0.95, 0.95)
                stereo = np.column_stack((signal, right))
                wav.writeframesraw((stereo * 32767).astype("<i2").tobytes())
        return output_path


class ProceduralMusicAdapter:
    """Standard adapter shell. play(t) samples the deterministic program at media time t."""
    def __init__(self, mood: str = "lo_fi", volume: float = 0.22):
        self.mood = normalize_mood(mood)
        self.volume = max(0.0, min(1.0, float(volume)))
        self.initialized = False

    def init(self) -> "ProceduralMusicAdapter":
        self.initialized = True
        return self

    def play(self, t: float) -> float:
        if not self.initialized:
            raise RuntimeError("Call init() before sampling procedural music")
        if t < 0:
            raise ValueError("time must be non-negative")
        profile = MOOD_PROFILES[self.mood]
        bar = (60.0 / profile["bpm"]) * 4
        root = profile["roots"][int(t / bar) % len(profile["roots"])]
        beat_phase = t % (60.0 / profile["bpm"])
        val = sum(math.sin(2 * math.pi * root * ratio * t + i * 0.17) * (0.50 if i == 0 else 0.28)
                  for i, ratio in enumerate(profile["intervals"]))
        val += profile["brightness"] * math.exp(-beat_phase * 5) * math.sin(2 * math.pi * root * 4 * t)
        return max(-1.0, min(1.0, val * self.volume / 1.25))

    def dispose(self) -> None:
        self.initialized = False
