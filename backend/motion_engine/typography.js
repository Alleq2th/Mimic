/**
 * Kinetic Typography and Text Animation Engine.
 */

const { clamp, easeOutCubic, easeOutBack, lerp } = require('./easing');
const { drawRoundedRect } = require('./shapes');

function wrapText(ctx, text, maxWidth) {
  if (!text) return [];
  const words = text.split(' ');
  const lines = [];
  let currentLine = words[0];

  for (let i = 1; i < words.length; i++) {
    const word = words[i];
    const width = ctx.measureText(currentLine + ' ' + word).width;
    if (width < maxWidth) {
      currentLine += ' ' + word;
    } else {
      lines.push(currentLine);
      currentLine = word;
    }
  }
  lines.push(currentLine);
  return lines;
}

function renderBadge(ctx, text, cx, cy, t, accentColor = '#FFB800') {
  if (!text) return;
  const enter = easeOutBack(clamp(t * 3.5, 0, 1));
  if (enter <= 0) return;

  ctx.save();
  ctx.translate(cx, cy);
  ctx.scale(enter, enter);

  ctx.font = 'bold 16px sans-serif';
  const textWidth = ctx.measureText(text.toUpperCase()).width;
  const paddingX = 20;
  const paddingY = 8;
  const badgeW = textWidth + paddingX * 2;
  const badgeH = 32;

  // Background pill
  drawRoundedRect(
    ctx,
    -badgeW / 2,
    -badgeH / 2,
    badgeW,
    badgeH,
    badgeH / 2,
    'rgba(255, 184, 0, 0.12)',
    accentColor,
    1.5,
    { color: accentColor, blur: 10 }
  );

  // Text
  ctx.fillStyle = '#FFFFFF';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(text.toUpperCase(), 0, 1);
  ctx.restore();
}

function renderKineticHeadline(ctx, text, cx, cy, t, duration, maxWidth = 600, options = {}) {
  if (!text) return;

  const accentColor = options.accentColor || '#FFB800';
  const fontSize = options.fontSize || 38;
  const animType = options.animationType || 'char_reveal'; // 'char_reveal', 'word_reveal', 'scale_tracking'

  ctx.save();
  ctx.font = `bold ${fontSize}px sans-serif`;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';

  const lines = wrapText(ctx, text, maxWidth);
  const lineHeight = fontSize * 1.25;
  const totalH = lines.length * lineHeight;
  const startY = cy - (totalH / 2) + (lineHeight / 2);

  if (animType === 'word_reveal') {
    // Word by word reveal
    let totalWordIndex = 0;
    lines.forEach((line, lIdx) => {
      const words = line.split(' ');
      const lineY = startY + lIdx * lineHeight;
      const fullLineWidth = ctx.measureText(line).width;
      let currentX = cx - (fullLineWidth / 2);

      words.forEach((word) => {
        const wordWidth = ctx.measureText(word + ' ').width;
        const wordDelay = totalWordIndex * 0.1;
        const wordProg = easeOutBack(clamp((t - wordDelay) * 3, 0, 1));

        if (wordProg > 0) {
          ctx.save();
          const wordCenterX = currentX + wordWidth / 2;
          ctx.translate(wordCenterX, lineY);
          ctx.scale(wordProg, wordProg);
          ctx.fillStyle = (word.toLowerCase().includes('zero') || word.toLowerCase().includes('mimic') || word.startsWith('#')) ? accentColor : '#FFFFFF';
          ctx.shadowColor = 'rgba(0,0,0,0.7)';
          ctx.shadowBlur = 12;
          ctx.fillText(word, 0, 0);
          ctx.restore();
        }

        currentX += wordWidth;
        totalWordIndex++;
      });
    });
  } else if (animType === 'char_reveal') {
    // Staggered character reveal
    let globalCharIndex = 0;
    lines.forEach((line, lIdx) => {
      const lineY = startY + lIdx * lineHeight;
      const lineWidth = ctx.measureText(line).width;
      let charX = cx - (lineWidth / 2);

      for (let i = 0; i < line.length; i++) {
        const char = line[i];
        const charWidth = ctx.measureText(char).width;
        const charDelay = globalCharIndex * 0.035;
        const charT = easeOutCubic(clamp((t - charDelay) * 3.5, 0, 1));

        if (charT > 0) {
          const charY = lineY + (1 - charT) * 18;
          ctx.save();
          ctx.globalAlpha = charT;
          ctx.fillStyle = '#FFFFFF';
          ctx.shadowColor = 'rgba(0,0,0,0.6)';
          ctx.shadowBlur = 10;
          ctx.fillText(char, charX + charWidth / 2, charY);
          ctx.restore();
        }

        charX += charWidth;
        globalCharIndex++;
      }
    });
  } else {
    // Tracking & scale reveal
    const enter = easeOutCubic(clamp(t * 2, 0, 1));
    const scale = lerp(0.9, 1.0, enter);
    const tracking = lerp(8, 0, enter);

    ctx.translate(cx, cy);
    ctx.scale(scale, scale);
    ctx.globalAlpha = enter;

    lines.forEach((line, lIdx) => {
      const lineY = startY - cy + lIdx * lineHeight;
      ctx.fillStyle = '#FFFFFF';
      ctx.shadowColor = 'rgba(0,0,0,0.8)';
      ctx.shadowBlur = 16;
      ctx.fillText(line, 0, lineY);
    });
  }

  ctx.restore();
}

function renderSubtitle(ctx, text, cx, cy, t, maxWidth = 560) {
  if (!text) return;
  const enter = clamp((t - 0.3) * 2.5, 0, 1);
  if (enter <= 0) return;

  ctx.save();
  ctx.globalAlpha = enter * 0.85;
  ctx.font = '20px sans-serif';
  ctx.fillStyle = '#94A3B8';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';

  const lines = wrapText(ctx, text, maxWidth);
  const lineHeight = 28;
  const startY = cy - ((lines.length - 1) * lineHeight) / 2;

  lines.forEach((line, i) => {
    ctx.fillText(line, cx, startY + i * lineHeight);
  });
  ctx.restore();
}

module.exports = {
  wrapText,
  renderBadge,
  renderKineticHeadline,
  renderSubtitle
};
