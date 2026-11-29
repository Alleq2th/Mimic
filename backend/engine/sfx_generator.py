import os
import wave
import math
import struct
import subprocess

def create_beep_wav(output_path: str, freq: float = 880, duration: float = 0.12, volume: float = 0.5):
    """Generates a clean UI blip/beep wave file."""
    sample_rate = 44100
    n_samples = int(sample_rate * duration)
    with wave.open(output_path, 'w') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        for i in range(n_samples):
            t = i / sample_rate
            env = math.exp(-12 * t)
            val = math.sin(2 * math.pi * freq * t) * env * volume
            clamped = max(-1.0, min(1.0, val))
            sample = int(clamped * 32767)
            wav.writeframes(struct.pack('<h', sample))

def create_whoosh_wav(output_path: str, duration: float = 0.35, volume: float = 0.4):
    """Generates a smooth whoosh/sweep wave file."""
    sample_rate = 44100
    n_samples = int(sample_rate * duration)
    with wave.open(output_path, 'w') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        for i in range(n_samples):
            t = i / sample_rate
            f_inst = 200 + 1200 * (1 - math.cos(math.pi * t / duration)) / 2
            env = math.sin(math.pi * t / duration)
            val = math.sin(2 * math.pi * f_inst * t) * env * volume
            clamped = max(-1.0, min(1.0, val))
            sample = int(clamped * 32767)
            wav.writeframes(struct.pack('<h', sample))

def create_ambient_synth_loop(output_path: str, duration: float = 60.0):
    """Generates subtle lo-fi cyberpunk ambient pulses."""
    sample_rate = 44100
    n_samples = int(sample_rate * duration)
    with wave.open(output_path, 'w') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        chord_freqs = [65.41, 98.00, 130.81, 196.00]  # C2, G2, C3, G3
        for i in range(n_samples):
            t = i / sample_rate
            val = 0.0
            for k, freq in enumerate(chord_freqs):
                lfo = 0.6 + 0.4 * math.sin(2 * math.pi * 0.15 * t + k)
                val += math.sin(2 * math.pi * freq * t) * lfo
            # Subtle low-pass filter simulation
            val = (val / len(chord_freqs)) * 0.18
            clamped = max(-1.0, min(1.0, val))
            sample = int(clamped * 32767)
            wav.writeframes(struct.pack('<h', sample))
