import os
import requests
import edge_tts
from typing import List, Dict, Optional
from ..core.config import settings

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


class VoiceProvider:
    """Voice provider supporting Microsoft Neural Edge-TTS (free default) and optional ElevenLabs via backend config."""

    def __init__(self):
        self.api_key = settings.ELEVENLABS_API_KEY

    def is_configured(self) -> bool:
        return True

    def list_voices(self) -> List[Dict[str, str]]:
        return VOICES

    async def generate_speech(
        self,
        text: str,
        output_path: str,
        voice: str = DEFAULT_VOICE,
        rate: str = "+0%"
    ) -> float:
        """Synthesizes speech to an MP3 file using backend credentials and returns audio duration in seconds."""
        api_key = settings.ELEVENLABS_API_KEY
        selected_voice = next((v for v in VOICES if v["id"] == voice), None)

        if selected_voice and selected_voice.get("provider") == "elevenlabs" and api_key:
            voice_id = selected_voice.get("voice_id", "pNInz6obpgDQGcFmaJgB")
            url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
            headers = {"xi-api-key": api_key, "Content-Type": "application/json"}
            payload = {
                "text": text,
                "model_id": "eleven_multilingual_v2",
                "voice_settings": {"stability": 0.5, "similarity_boost": 0.8}
            }
            try:
                res = requests.post(url, json=payload, headers=headers, timeout=30)
                if res.status_code == 200:
                    with open(output_path, "wb") as f:
                        f.write(res.content)
                else:
                    communicate = edge_tts.Communicate(text=text, voice=DEFAULT_VOICE, rate=rate)
                    await communicate.save(output_path)
            except Exception:
                communicate = edge_tts.Communicate(text=text, voice=DEFAULT_VOICE, rate=rate)
                await communicate.save(output_path)
        else:
            clean_voice = voice if (selected_voice and selected_voice.get("provider") == "edge") else DEFAULT_VOICE
            communicate = edge_tts.Communicate(text=text, voice=clean_voice, rate=rate)
            await communicate.save(output_path)

        # Estimate duration using file size or fallback calculation
        if os.path.exists(output_path):
            file_bytes = os.path.getsize(output_path)
            # Edge-TTS CBR roughly 6KB/sec (48kbps mono MP3)
            return max(1.5, round(file_bytes / 6000.0, 2))
        return 5.0
