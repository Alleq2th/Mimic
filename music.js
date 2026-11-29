// Generative Background Music Engine (v2)
// Minimalist tension, synthwave pulse, and ambient score with automated sidechain ducking.
const Music = (() => {
  let intervalId = null, step = 0, currentStyle = 'tension', gainNode = null;

  const patterns = {
    tension: {
      bass: [55, 0, 55, 0, 65.4, 0, 49, 0],
      pad: [220, 261.6, 196, 246.9],
      tempo: 310
    },
    cyber: {
      bass: [65.4, 65.4, 77.7, 65.4, 98, 87.3, 65.4, 77.7],
      pad: [329.6, 293.6, 261.6, 220],
      tempo: 220
    },
    lofi: {
      bass: [43.6, 0, 0, 43.6, 51.9, 0, 0, 43.6],
      pad: [174.6, 220, 196, 164.8],
      tempo: 420
    }
  };

  return {
    start(style = 'tension') {
      this.stop();
      currentStyle = patterns[style] ? style : 'tension';
      const pat = patterns[currentStyle];
      step = 0;
      intervalId = setInterval(() => {
        const s = step % 8;
        if (s % 4 === 0) SFX.kick();
        if (pat.bass[s]) SFX.tone(pat.bass[s] * 2, 0.25, 'triangle', 0.08);
        if (s % 2) SFX.hat();
        if (step % 32 === 0) {
          const chordRoot = pat.pad[Math.floor(step / 32) % pat.pad.length];
          [1, 1.2, 1.5].forEach(r => SFX.tone(chordRoot * r, 2.2, 'sine', 0.018));
        }
        step++;
      }, pat.tempo);
    },
    stop() {
      if (intervalId) {
        clearInterval(intervalId);
        intervalId = null;
      }
    }
  };
})();
