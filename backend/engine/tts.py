import os
import asyncio
import edge_tts
import subprocess

DEFAULT_VOICE = "en-US-ChristopherNeural"

VOICES = [
    {"id": "en-US-ChristopherNeural", "name": "Christopher (US Authority/Educational)", "gender": "Male"},
    {"id": "en-US-GuyNeural", "name": "Guy (US Conversational Tech)", "gender": "Male"},
    {"id": "en-US-JennyNeural", "name": "Jenny (US Crisp Modern)", "gender": "Female"},
    {"id": "en-GB-RyanNeural", "name": "Ryan (UK Documentary Narrative)", "gender": "Male"},
    {"id": "en-US-AriaNeural", "name": "Aria (US Dynamic Confident)", "gender": "Female"}
]

async def generate_speech_audio(text: str, output_path: str, voice: str = DEFAULT_VOICE, rate: str = "+0%") -> float:
    """Generates MP3 audio for speech text using Edge-TTS and returns duration in seconds."""
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await communicate.save(output_path)
    
    # Measure exact duration via ffprobe
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", output_path
    ]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        duration = float(result.stdout.strip())
    except Exception:
        duration = 5.0
    return duration
