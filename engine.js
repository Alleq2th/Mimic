// MIMIC Motion Graphics Core Renderer & Timeline Engine (v2)
// Handles canvas rendering, particle fields, kinetic typography, progress docks, and voice sync.

const STYLES = {
  neon: { name: 'Neon Cyber', bg: '#05060a', fg: '#ffffff', ac: '#ffd23f', ac2: '#ff4d5e', glow: 1, pw: 0.36 },
  chalk: { name: 'Minimalist Dark', bg: '#0b0b0f', fg: '#eeeeee', ac: '#eab308', ac2: '#94a3b8', glow: 0.3, pw: 0.38 },
  clean: { name: 'SaaS UI Tech', bg: '#f8fafc', fg: '#0f172a', ac: '#2563eb', ac2: '#dc2626', glow: 0, pw: 0.34 },
  retro: { name: '80s Wireframe', bg: '#0c0714', fg: '#f5f3ff', ac: '#ec4899', ac2: '#06b6d4', glow: 1, pw: 0.35 },
  luxury: { name: 'Obsidian Gold', bg: '#09090b', fg: '#fafafa', ac: '#d97706', ac2: '#fbbf24', glow: 0.5, pw: 0.40 }
};

const easeOutBack = x => {
  x = Math.min(1, Math.max(0, x));
  return 1 + 2.7 * Math.pow(x - 1, 3) + 1.7 * Math.pow(x - 1, 2);
};
const clamp = x => Math.min(1, Math.max(0, x));

// Plan project timeline from scene descriptions
function plan(p) {
  let T = 0;
  p.scenes.forEach((s, idx) => {
    const rawWords = s.say.split(/\s+/);
    s.hl = rawWords.map(x => x[0] === '*' || x.endsWith('*'));
    s.words = rawWords.map(x => x.replace(/\*/g, ''));
    const pw = (STYLES[p.style] || {}).pw || 0.36;
    s.dur = Math.max(3.2, s.words.length * pw + 0.8);
    s.t0 = T;
    T += s.dur;
    
    // Position elements in scene
    s.els.forEach((e, i) => {
      if (e.w != null && e.w >= 0) {
        e.at = 0.2 + (e.w * (s.dur - 0.8)) / Math.max(1, s.words.length);
      } else if (e.at == null) {
        e.at = 0.3 + i * 0.9;
      }
    });
  });
  p.total = T;
  return p;
}

// Responsive text fitting utility
function fit(ctx, txt, size, max, wt = '800') {
  ctx.font = `${wt} ${size}px Inter, -apple-system, sans-serif`;
  while (ctx.measureText(txt).width > max && size > 16) {
    size -= 2;
    ctx.font = `${wt} ${size}px Inter, -apple-system, sans-serif`;
  }
}

// Master Canvas Draw Call
function draw(ctx, proj, t) {
  const S = STYLES[proj.style] || STYLES.neon;
  const W = ctx.canvas.width, H = ctx.canvas.height;
  
  // 1. Background
  ctx.fillStyle = S.bg;
  ctx.fillRect(0, 0, W, H);
  
  // Background grid / ambiance
  if (S.glow) {
    ctx.save();
    ctx.strokeStyle = S.ac;
    ctx.globalAlpha = 0.04;
    ctx.lineWidth = 1;
    for (let x = 0; x < W; x += 40) {
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke();
    }
    for (let y = 0; y < H; y += 40) {
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke();
    }
    ctx.restore();
  }

  // Find active scene
  const sIdx = proj.scenes.findIndex(s => t >= s.t0 && t < s.t0 + s.dur);
  const curIdx = sIdx >= 0 ? sIdx : proj.scenes.length - 1;
  const s = proj.scenes[curIdx];
  const st = t - s.t0; // scene local time
  const sp = clamp(st / s.dur);

  // 2. Scene Concept Category Header
  ctx.save();
  ctx.fillStyle = S.ac2 || S.ac;
  ctx.font = 'bold 16px Inter, monospace';
  ctx.textAlign = 'center';
  ctx.letterSpacing = '2px';
  ctx.fillText(`SCENE 0${curIdx + 1} // ${proj.scenes.length}`, W / 2, 70);
  ctx.restore();

  // 3. Central Visual Metaphors & Elements
  s.els.forEach(e => {
    if (st < e.at) return;
    const ep = clamp((st - e.at) / 1.2);
    ctx.save();
    
    // Trigger sound effects on entry
    if (!e._sfx && Math.abs(st - e.at) < 0.08) {
      e._sfx = true;
      if (e.t === 'meta' && META[e.k] && META[e.k].sfx) {
        if (SFX[META[e.k].sfx]) SFX[META[e.k].sfx]();
      } else if (e.t === 'counter' || e.t === 'pie') {
        SFX.whoosh();
      } else if (e.t === 'stamp') {
        SFX.hit();
      }
    }

    if (e.t === 'meta' && META[e.k]) {
      ctx.translate(W / 2, H * 0.42);
      const sc = easeOutBack(Math.min(1, ep * 1.5));
      ctx.scale(sc, sc);
      META[e.k].d(ctx, ep, S, t);
      
      // Label under metaphor
      if (e.label) {
        ctx.fillStyle = S.fg;
        ctx.font = 'bold 20px Inter, sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText(e.label, 0, 115);
      }
    } else if (e.t === 'counter') {
      ctx.translate(W / 2, H * 0.42);
      const val = Math.round(e.from + (e.to - e.from) * clamp(ep * 1.2));
      const str = `${e.prefix || ''}${val.toLocaleString()}${e.suffix || ''}`;
      ctx.fillStyle = S.ac;
      ctx.font = '900 68px Inter, sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText(str, 0, 0);
      if (e.label) {
        ctx.fillStyle = S.fg;
        ctx.font = 'bold 22px Inter, sans-serif';
        ctx.fillText(e.label, 0, 48);
      }
    } else if (e.t === 'pie') {
      ctx.translate(W / 2, H * 0.42);
      const ang = Math.PI * 2 * e.v * ep;
      ctx.beginPath(); ctx.arc(0, 0, 80, -Math.PI / 2, -Math.PI / 2 + ang);
      ctx.strokeStyle = S.ac; ctx.lineWidth = 18; ctx.stroke();
      ctx.fillStyle = S.fg; ctx.font = '900 48px Inter, sans-serif'; ctx.textAlign = 'center';
      ctx.fillText(e.label || `${Math.round(e.v * 100)}%`, 0, 16);
    } else if (e.t === 'stamp') {
      ctx.translate(W / 2, H * 0.42);
      ctx.rotate(-0.12);
      const sc = easeOutBack(Math.min(1, ep * 1.8));
      ctx.scale(sc, sc);
      ctx.strokeStyle = S.ac2; ctx.lineWidth = 8;
      ctx.strokeRect(-120, -45, 240, 90);
      ctx.fillStyle = S.ac2; ctx.font = '900 44px Inter, sans-serif'; ctx.textAlign = 'center';
      ctx.fillText(e.text, 0, 15);
    }
    ctx.restore();
  });

  // 4. Kinetic Subtitles (Word-by-Word Highlight)
  ctx.save();
  const wordIdx = Math.min(s.words.length - 1, Math.floor(clamp((st - 0.2) / (s.dur - 0.8)) * s.words.length));
  const activeWord = s.words[wordIdx] || '';
  
  // Sentence display area
  ctx.textAlign = 'center';
  ctx.fillStyle = S.fg;
  fit(ctx, s.words.join(' '), 36, W - 60, '700');
  
  // Highlight active word
  const fullText = s.words.map((w, i) => i === wordIdx ? `[ ${w} ]` : w).join(' ');
  ctx.fillText(fullText, W / 2, H * 0.72);
  
  // Highlighted callout badge for current key word
  if (activeWord) {
    ctx.fillStyle = S.ac;
    ctx.font = '900 48px Inter, sans-serif';
    ctx.shadowColor = S.ac;
    ctx.shadowBlur = S.glow ? 24 : 0;
    ctx.fillText(activeWord.toUpperCase(), W / 2, H * 0.80);
  }
  ctx.restore();

  // 5. Floating Bottom Progress Dock
  ctx.save();
  const dockW = W - 80, dockH = 10, dockX = 40, dockY = H - 65;
  ctx.fillStyle = 'rgba(255,255,255,0.12)';
  ctx.beginPath(); ctx.roundRect(dockX, dockY, dockW, dockH, 5); ctx.fill();
  
  // Filled progress
  const totalP = clamp(t / Math.max(1, proj.total));
  ctx.fillStyle = S.ac;
  ctx.beginPath(); ctx.roundRect(dockX, dockY, dockW * totalP, dockH, 5); ctx.fill();
  
  // Stage Dots
  proj.scenes.forEach((sc, i) => {
    const dotX = dockX + (i / Math.max(1, proj.scenes.length - 1)) * dockW;
    ctx.fillStyle = i <= curIdx ? S.ac : 'rgba(255,255,255,0.3)';
    ctx.beginPath(); ctx.arc(dotX, dockY + dockH / 2, 7, 0, Math.PI * 2); ctx.fill();
  });
  ctx.restore();
}

// Playback Runner with Speech Synthesis
let playAnimId = null;
function play(ctx, proj, opts = {}) {
  stop();
  let t0 = performance.now();
  Music.start(proj.music || 'tension');

  // Optional Voiceover Synthesis via Browser SpeechSynthesis
  if (window.speechSynthesis && opts.voice !== false) {
    window.speechSynthesis.cancel();
    const fullScript = proj.scenes.map(s => s.say).join('. ');
    const utter = new SpeechSynthesisUtterance(fullScript);
    utter.rate = 1.05;
    utter.pitch = 1.0;
    window.speechSynthesis.speak(utter);
  }

  // Reset SFX triggers
  proj.scenes.forEach(s => s.els.forEach(e => e._sfx = false));

  function frame(now) {
    const t = (now - t0) / 1000;
    if (t >= proj.total) {
      draw(ctx, proj, proj.total);
      stop();
      if (opts.onEnd) opts.onEnd();
      return;
    }
    draw(ctx, proj, t);
    playAnimId = requestAnimationFrame(frame);
  }
  playAnimId = requestAnimationFrame(frame);
}

function stop() {
  if (playAnimId) {
    cancelAnimationFrame(playAnimId);
    playAnimId = null;
  }
  Music.stop();
  if (window.speechSynthesis) window.speechSynthesis.cancel();
}
