import os
import asyncio
import edge_tts
import subprocess
import requests

DEFAULT_VOICE = "en-US-ChristopherNeural"

VOICES = [
    {"id": "en-US-ChristopherNeural", "name": "Christopher (US Authority/Documentary)", "gender": "Male", "provider": "edge"},
    {"id": "en-US-GuyNeural", "name": "Guy (US Conversational Tech Creator)", "gender": "Male", "provider": "edge"},
    {"id": "en-US-JennyNeural", "name": "Jenny (US Crisp Modern)", "gender": "Female", "provider": "edge"},
    {"id": "en-GB-RyanNeural", "name": "Ryan (UK Narrative / Story)", "gender": "Male", "provider": "edge"},
    {"id": "en-US-AriaNeural", "name": "Aria (US Dynamic Confident)", "gender": "Female", "provider": "edge"},
    {"id": "eleven_adam", "name": "Adam (ElevenLabs Deep Narration)", "gender": "Male", "provider": "elevenlabs", "voice_id": "pNInz6obpgDQGcFmaJgB"},
    {"id": "eleven_rachel", "name": "Rachel (ElevenLabs Natural Female)", "gender": "Female", "provider": "elevenlabs", "voice_id": "21m00Tcm4TlvDq8ikWAM"}
]

async def generate_speech_audio(
    text: str,
    output_path: str,
    voice: str = DEFAULT_VOICE,
    rate: str = "+0%",
    elevenlabs_key: str = None
) -> float:
    """Generates high-fidelity neural MP3 audio using Edge-TTS or ElevenLabs, returning duration in seconds."""
    
    # Check if ElevenLabs voice requested and key provided
    selected_voice = next((v for v in VOICES if v["id"] == voice), None)
    
    if selected_voice and selected_voice.get("provider") == "elevenlabs" and elevenlabs_key:
        voice_id = selected_voice.get("voice_id", "pNInz6obpgDQGcFmaJgB")
        url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
        headers = {
            "xi-api-key": elevenlabs_key,
            "Content-Type": "application/json"
        }
        payload = {
            "text": text,
            "model_id": "eleven_multilingual_v2",
            "voice_settings": {
                "stability": 0.5,
                "similarity_boost": 0.8
            }
        }
        res = requests.post(url, json=payload, headers=headers, timeout=30)
        if res.status_code == 200:
            with open(output_path, "wb") as f:
                f.write(res.content)
        else:
            # Fallback to Edge-TTS Christopher
            communicate = edge_tts.Communicate(text=text, voice=DEFAULT_VOICE, rate=rate)
            await communicate.save(output_path)
    else:
        # Microsoft Neural Edge-TTS (No key required, ultra high quality)
        clean_voice = voice if (selected_voice and selected_voice.get("provider") == "edge") else DEFAULT_VOICE
        communicate = edge_tts.Communicate(text=text, voice=clean_voice, rate=rate)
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
