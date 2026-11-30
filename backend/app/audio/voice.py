from typing import List, Dict
from ..integrations.voice_provider import VoiceProvider, VOICES, DEFAULT_VOICE


class VoiceService:
    def __init__(self):
        self.provider = VoiceProvider()

    def get_available_voices(self) -> List[Dict[str, str]]:
        return self.provider.list_voices()
