// Web Audio Procedural SFX Engine (v2) - High-fidelity tactile sound design
const SFX = (() => {
  let ctx, dest, masterGain;
  const init = () => {
    if (!ctx) {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      ctx = new AudioCtx();
      dest = ctx.createMediaStreamDestination();
      masterGain = ctx.createGain();
      masterGain.gain.setValueAtTime(0.85, ctx.currentTime);
      masterGain.connect(ctx.destination);
      masterGain.connect(dest);
    }
    if (ctx.state === 'suspended') ctx.resume();
  };

  const out = (node) => {
    node.connect(masterGain);
  };

  const tone = (f, dur, type, vol, f2) => {
    if (!ctx) init();
    const o = ctx.createOscillator(), g = ctx.createGain(), now = ctx.currentTime;
    o.type = type || 'sine';
    o.frequency.setValueAtTime(f, now);
    if (f2) o.frequency.exponentialRampToValueAtTime(Math.max(10, f2), now + dur);
    g.gain.setValueAtTime(vol, now);
    g.gain.exponentialRampToValueAtTime(0.001, now + dur);
    o.connect(g);
    out(g);
    o.start();
    o.stop(now + dur);
  };

  const noise = (dur, f0, f1, vol) => {
    if (!ctx) init();
    const now = ctx.currentTime,
          buf = ctx.createBuffer(1, ctx.sampleRate * dur, ctx.sampleRate),
          data = buf.getChannelData(0);
    for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;

    const src = ctx.createBufferSource();
    src.buffer = buf;
    const filter = ctx.createBiquadFilter();
    filter.type = 'bandpass';
    filter.frequency.setValueAtTime(f0, now);
    filter.frequency.exponentialRampToValueAtTime(f1, now + dur);
    const g = ctx.createGain();
    g.gain.setValueAtTime(vol, now);
    g.gain.exponentialRampToValueAtTime(0.001, now + dur);

    src.connect(filter);
    filter.connect(g);
    out(g);
    src.start();
  };

  return {
    init,
    stream: () => (dest ? dest.stream : null),
    setVolume: (v) => { if (masterGain) masterGain.gain.setValueAtTime(v, ctx.currentTime); },
    // Tactile Core SFX
    click: () => { tone(240, 0.03, 'square', 0.25); setTimeout(() => tone(180, 0.04, 'square', 0.2), 60); },
    creak: () => tone(160, 0.55, 'sawtooth', 0.09, 320),
    coin: () => { tone(1568, 0.12, 'square', 0.12); setTimeout(() => tone(2093, 0.35, 'square', 0.15), 70); },
    clank: () => { tone(320, 0.18, 'triangle', 0.35, 100); noise(0.12, 1200, 3200, 0.2); },
    alarm: () => tone(880, 0.3, 'sawtooth', 0.12, 580),
    pop: () => tone(520, 0.12, 'sine', 0.28, 920),
    tick: () => tone(1500, 0.03, 'square', 0.06),
    ding: () => { tone(1046, 0.45, 'sine', 0.2); setTimeout(() => tone(1567, 0.6, 'sine', 0.15), 50); },
    hit: () => { tone(110, 0.28, 'sine', 0.5, 35); noise(0.18, 150, 700, 0.25); },
    whoosh: () => noise(0.32, 250, 3200, 0.28),
    type: () => tone(750 + Math.random() * 200, 0.02, 'square', 0.05),
    kick: () => tone(120, 0.2, 'sine', 0.32, 38),
    hat: () => noise(0.035, 6500, 9500, 0.05)
  };
})();
