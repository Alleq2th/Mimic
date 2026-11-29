// MIMIC Multi-Voice Narration & Speech Sequencing Engine
// Supports per-scene voice actor selection, pitch, rate, and speech synchronization.

const TTS = (() => {
  let voices = [];
  const initVoices = () => {
    if (typeof window !== 'undefined' && window.speechSynthesis) {
      voices = window.speechSynthesis.getVoices();
      window.speechSynthesis.onvoiceschanged = () => {
        voices = window.speechSynthesis.getVoices();
      };
    }
  };
  initVoices();

  return {
    getVoices() {
      if (!voices.length && window.speechSynthesis) voices = window.speechSynthesis.getVoices();
      return voices;
    },

    // Categorized voice profiles
    getProfiles() {
      const all = this.getVoices();
      const english = all.filter(v => v.lang.startsWith('en'));
      return [
        { id: 'host-1', name: '🎙️ Alex (Authoritative Lead)', voice: english[0] || all[0], pitch: 1.0, rate: 1.05 },
        { id: 'expert-2', name: '⚡ Marcus (Fast Energetic)', voice: english[1] || all[1] || all[0], pitch: 1.15, rate: 1.15 },
        { id: 'deep-3', name: '🎬 Morgan (Deep Cinematic)', voice: english[2] || all[2] || all[0], pitch: 0.85, rate: 0.98 },
        { id: 'tech-4', name: '💻 Cyber Narrator', voice: english[3] || all[3] || all[0], pitch: 1.0, rate: 1.1 }
      ];
    },

    speakScene(scene, onEnd) {
      if (!window.speechSynthesis) {
        if (onEnd) onEnd();
        return;
      }
      window.speechSynthesis.cancel();
      const cleanText = scene.say.replace(/\*/g, '');
      const utter = new SpeechSynthesisUtterance(cleanText);

      // Apply per-scene voice profile
      const profiles = this.getProfiles();
      const profile = profiles.find(p => p.id === scene.voiceId) || profiles[0];
      
      if (scene.voiceName) {
        const found = voices.find(v => v.name === scene.voiceName);
        if (found) utter.voice = found;
      } else if (profile && profile.voice) {
        utter.voice = profile.voice;
      }

      utter.rate = scene.voiceRate || (profile ? profile.rate : 1.05);
      utter.pitch = scene.voicePitch || (profile ? profile.pitch : 1.0);
      utter.volume = scene.voiceVol != null ? scene.voiceVol : 1.0;

      utter.onend = () => { if (onEnd) onEnd(); };
      utter.onerror = () => { if (onEnd) onEnd(); };

      const delay = (scene.voiceDelay || 0) * 1000;
      if (delay > 0) {
        setTimeout(() => window.speechSynthesis.speak(utter), delay);
      } else {
        window.speechSynthesis.speak(utter);
      }
    },

    stop() {
      if (window.speechSynthesis) window.speechSynthesis.cancel();
    }
  };
})();
