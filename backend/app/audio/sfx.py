import wave
import math
import struct


class SFXSynthesizer:
    """Procedural UI sound effect synthesizer generating wave buffers."""

    @staticmethod
    def generate_blip(output_path: str, freq: float = 880, duration: float = 0.12, volume: float = 0.5):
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

    @staticmethod
    def generate_whoosh(output_path: str, duration: float = 0.35, volume: float = 0.4):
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
