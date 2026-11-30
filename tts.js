// High-Fidelity Neural Audio TTS engine (Edge-TTS & ElevenLabs)
let currentAudio = null;

function stopAudio() {
  if (currentAudio) {
    currentAudio.pause();
    currentAudio.currentTime = 0;
    currentAudio = null;
  }
  if ('speechSynthesis' in window) {
    window.speechSynthesis.cancel();
  }
}

async function playNeuralVoice(text, voiceId = "en-US-ChristopherNeural") {
  stopAudio();
  if (!text || !text.trim()) return;

  const apiBase = window.location.origin.includes('github.io') ? 'https://mimic-ggt5.onrender.com' : '';
  const elevenlabsKey = localStorage.getItem('mimic_elevenlabs_key') || null;

  try {
    const res = await fetch(`${apiBase}/api/preview-voice`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        text: text.trim(),
        voice: voiceId,
        elevenlabs_key: elevenlabsKey
      })
    });

    if (res.ok) {
      const blob = await res.blob();
      const audioUrl = URL.createObjectURL(blob);
      currentAudio = new Audio(audioUrl);
      await currentAudio.play();
      return currentAudio;
    }
  } catch (err) {
    console.warn('Backend neural voice preview failed, falling back:', err);
  }

  // Fallback to browser speech only if backend is unreachable
  if ('speechSynthesis' in window) {
    const utter = new SpeechSynthesisUtterance(text);
    utter.rate = 1.05;
    window.speechSynthesis.speak(utter);
  }
}
