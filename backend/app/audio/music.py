import wave
import math
import struct


class MusicSynthesizer:
    """Procedural ambient synthesizer generating lo-fi electronic background music loops."""

    @staticmethod
    def generate_ambient_loop(output_path: str, duration: float = 60.0):
        sample_rate = 44100
        n_samples = int(sample_rate * duration)
        with wave.open(output_path, 'w') as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(sample_rate)
            chord_freqs = [65.41, 98.00, 130.81, 196.00]
            for i in range(n_samples):
                t = i / sample_rate
                val = 0.0
                for k, freq in enumerate(chord_freqs):
                    lfo = 0.6 + 0.4 * math.sin(2 * math.pi * 0.15 * t + k)
                    val += math.sin(2 * math.pi * freq * t) * lfo
                val = (val / len(chord_freqs)) * 0.18
                clamped = max(-1.0, min(1.0, val))
                sample = int(clamped * 32767)
                wav.writeframes(struct.pack('<h', sample))
