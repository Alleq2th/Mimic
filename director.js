// MIMIC Director: Turns Natural Language Prompts or Outlines into Timed Visual Scenes
// Intelligent keyword-to-metaphor mapper with metric and emphasis detection.

async function direct(prompt, style) {
  if (window.DIRECTOR_URL) {
    try {
      const res = await fetch(DIRECTOR_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt, style })
      });
      return await res.json();
    } catch (e) {
      console.warn('Backend director unavailable, falling back to local engine:', e);
    }
  }

  // Local Rule-Based Scene Director
  const rawSentences = (prompt.match(/[^.!?\n]+[.!?]?/g) || [])
    .map(s => s.trim())
    .filter(Boolean);

  const scenes = rawSentences.map((say, sIdx) => {
    const els = [];
    const tokens = say.split(/\s+/);
    const seenMetas = new Set();

    tokens.forEach((w, wIdx) => {
      if (els.length >= 2) return;
      const cleanWord = w.toLowerCase().replace(/[^a-z]/g, '');
      if (cleanWord.length < 3) return;

      const match = KW.find(k => k[0].test(cleanWord));
      if (match && !seenMetas.has(match[1])) {
        seenMetas.add(match[1]);
        els.push({
          t: 'meta',
          k: match[1],
          w: wIdx,
          label: cleanWord.toUpperCase()
        });
      }
    });

    // Number & Currency Detection (e.g. "$4,000,000", "60%", "10x")
    const metricMatch = say.match(/(\$?)([\d,.]+)\s*(%|million|billion|k|x)?/i);
    if (metricMatch && els.length < 2) {
      const num = parseFloat(metricMatch[2].replace(/,/g, ''));
      const wIdx = tokens.findIndex(t => t.includes(metricMatch[2]));
      if (metricMatch[3] === '%') {
        els.push({ t: 'pie', v: num / 100, label: `${num}%`, w: wIdx });
      } else {
        els.push({
          t: 'counter',
          from: 0,
          to: num,
          prefix: metricMatch[1],
          suffix: metricMatch[3] ? ` ${metricMatch[3]}` : '',
          label: '',
          w: wIdx
        });
      }
    }

    // Impact Warning Stamps (e.g. "BANNED", "HACK", "LOOPHOLE", "DEFENSE")
    const impactMatch = say.match(/\b(tax|taxes|debt|loss|banned|illegal|scam|hack|defense|breach|loophole)\b/i);
    if (impactMatch && els.length < 3) {
      els.push({
        t: 'stamp',
        text: impactMatch[1].toUpperCase(),
        w: tokens.findIndex(t => t.toLowerCase().includes(impactMatch[1].toLowerCase()))
      });
    }

    // Fallback if no specific keyword matched
    if (!els.length) {
      els.push({
        t: 'meta',
        k: 'target',
        w: 0,
        label: tokens.slice(0, 2).join(' ').toUpperCase()
      });
    }

    return { say, els };
  });

  return {
    style: style || 'neon',
    music: 'tension',
    scenes
  };
}
