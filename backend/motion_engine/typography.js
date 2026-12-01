/**
 * Kinetic Typography and Multi-Role Text Rendering Engine (Task 04.2 / 04.2.1).
 * Supports headlines, subheadings, supporting text, labels, captions, badges, numerical highlights,
 * word/character kinetic reveals, tracking, alignment, line spacing, independent animation tracks,
 * and individual entrance/exit animations.
 */

const { clamp, easeOutCubic, easeOutBack, easeInCubic, lerp } = require('./easing');
const { drawRoundedRect } = require('./shapes');
const { evaluateAnimationTracks } = require('./animation_tracks');

function wrapText(ctx, text, maxWidth) {
  if (!text) return [];
  const words = String(text).split(' ');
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
  if (currentLine !== undefined) {
    lines.push(currentLine);
  }
  return lines;
}

function drawTextWithTracking(ctx, text, x, y, tracking = 0) {
  if (tracking <= 0) {
    ctx.fillText(text, x, y);
    return ctx.measureText(text).width;
  }
  let curX = x;
  let totalW = 0;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    ctx.fillText(ch, curX, y);
    const w = ctx.measureText(ch).width + tracking;
    curX += w;
    totalW += w;
  }
  return totalW;
}

/**
 * Master typography layer renderer executing complete typography instructions.
 */
function renderTypographyLayer(ctx, typo, sceneTime, sceneDuration, width, height, accentColor = '#FFB800', motionTimeline = null) {
  if (!typo || !typo.text) return;

  const startTime = Math.max(0, typo.start_time || 0);
  if (sceneTime < startTime) return; // Not yet visible

  const endTime = typo.end_time !== null && typo.end_time !== undefined
    ? Number(typo.end_time)
    : (typo.duration !== null && typo.duration !== undefined ? startTime + Number(typo.duration) : null);

  if (endTime !== null && sceneTime > endTime) {
    return; // Already exited
  }

  const localTime = sceneTime - startTime;
  const animDur = Math.max(0.08, typo.animation_duration || 0.4);
  const entryProg = clamp(localTime / animDur, 0, 1);

  // Evaluate independent animation tracks (position, scale, rotation, opacity)
  const trackState = (motionTimeline && motionTimeline.stateFor(typo)) || evaluateAnimationTracks(typo, sceneTime, sceneDuration);

  // Calculate entrance animation
  let enterAlpha = 1.0;
  let enterScale = 1.0;
  let enterOffsetX = 0;
  let enterOffsetY = 0;
  const entryAnim = (typo.entry_animation || 'fade_in').toLowerCase();

  switch (entryAnim) {
    case 'spring_in':
    case 'spring':
      enterScale = easeOutBack(entryProg);
      enterAlpha = clamp(entryProg * 2, 0, 1);
      break;
    case 'zoom_in':
      enterScale = lerp(0.3, 1.0, easeOutCubic(entryProg));
      enterAlpha = easeOutCubic(entryProg);
      break;
    case 'slide_up':
      enterOffsetY = (1 - easeOutCubic(entryProg)) * 40;
      enterAlpha = easeOutCubic(entryProg);
      break;
    case 'slide_down':
      enterOffsetY = (1 - easeOutCubic(entryProg)) * -40;
      enterAlpha = easeOutCubic(entryProg);
      break;
    case 'slide_left':
      enterOffsetX = (1 - easeOutCubic(entryProg)) * 40;
      enterAlpha = easeOutCubic(entryProg);
      break;
    case 'slide_right':
      enterOffsetX = (1 - easeOutCubic(entryProg)) * -40;
      enterAlpha = easeOutCubic(entryProg);
      break;
    case 'fade_in':
    case 'fade':
      enterAlpha = easeOutCubic(entryProg);
      break;
    case 'none':
      enterAlpha = 1.0;
      break;
    default:
      enterAlpha = easeOutCubic(entryProg);
      break;
  }

  // Calculate exit animation
  let exitAlpha = 1.0;
  let exitScale = 1.0;
  let exitOffsetY = 0;
  let exitOffsetX = 0;
  if (endTime !== null) {
    const timeUntilExit = endTime - sceneTime;
    if (timeUntilExit < animDur && timeUntilExit >= 0) {
      const exitProg = 1 - clamp(timeUntilExit / animDur, 0, 1);
      const exitAnim = (typo.exit_animation || 'fade_out').toLowerCase();
      if (exitAnim === 'fade_out' || exitAnim === 'fade') {
        exitAlpha = 1 - easeInCubic(exitProg);
      } else if (exitAnim === 'zoom_out') {
        exitAlpha = 1 - easeInCubic(exitProg);
        exitScale = 1 - exitProg * 0.3;
      } else if (exitAnim === 'slide_down') {
        exitAlpha = 1 - easeInCubic(exitProg);
        exitOffsetY = exitProg * 40;
      } else if (exitAnim === 'slide_up') {
        exitAlpha = 1 - easeInCubic(exitProg);
        exitOffsetY = -exitProg * 40;
      }
    }
  }

  const finalAlpha = clamp(trackState.opacity * enterAlpha * exitAlpha, 0, 1);
  if (finalAlpha <= 0) return;

  // Base positioning & transforms
  const posX = trackState.x * width + enterOffsetX + exitOffsetX;
  const posY = trackState.y * height + enterOffsetY + exitOffsetY;
  const baseScale = trackState.scale * enterScale * exitScale;
  const rotation = trackState.rotation;

  const role = (typo.role || 'supporting').toLowerCase();
  const color = typo.color_hex || '#FFFFFF';
  const weight = typo.weight || 'bold';
  const alignment = typo.alignment || typo.anchor || 'center';
  const tracking = typo.tracking || 0;
  const lineSpacingMult = typo.line_spacing || 1.25;
  const maxWidth = typo.max_width ? typo.max_width * width : width * 0.85;

  ctx.save();
  ctx.translate(posX, posY);
  if (rotation !== 0) ctx.rotate((rotation * Math.PI) / 180);
  ctx.globalAlpha = finalAlpha;

  switch (role) {
    case 'badge':
      renderBadgeRole(ctx, typo.text, entryProg, baseScale, accentColor, color, typo.font_size || 16, tracking);
      break;

    case 'headline':
    case 'title':
      renderHeadlineRole(
        ctx,
        typo.text,
        localTime,
        sceneDuration,
        maxWidth,
        accentColor,
        color,
        typo.font_size || Math.round(width * 0.052),
        weight,
        alignment,
        typo.reveal_type,
        typo.highlight_words || [],
        tracking,
        baseScale
      );
      break;

    case 'subheading':
    case 'subtitle':
      renderSubheadingRole(
        ctx,
        typo.text,
        entryProg,
        maxWidth,
        color === '#FFFFFF' ? '#94A3B8' : color,
        typo.font_size || 22,
        weight,
        alignment,
        lineSpacingMult,
        tracking,
        baseScale
      );
      break;

    case 'callout':
    case 'highlight':
    case 'numerical':
      renderNumericalRole(
        ctx,
        typo.text,
        entryProg,
        localTime,
        accentColor,
        color,
        typo.font_size || 34,
        weight,
        alignment,
        baseScale
      );
      break;

    case 'label':
      renderLabelRole(ctx, typo.text, entryProg, color, typo.font_size || 14, weight, alignment, tracking, baseScale);
      break;

    case 'caption':
      renderCaptionRole(
        ctx,
        typo.text,
        entryProg,
        maxWidth,
        color === '#FFFFFF' ? '#64748B' : color,
        typo.font_size || 14,
        alignment,
        lineSpacingMult,
        baseScale
      );
      break;

    case 'supporting':
    case 'body':
    default:
      renderSupportingRole(
        ctx,
        typo.text,
        entryProg,
        maxWidth,
        color,
        typo.font_size || 18,
        weight,
        alignment,
        lineSpacingMult,
        baseScale
      );
      break;
  }

  ctx.restore();
}

function renderBadgeRole(ctx, text, progress, scale, accentColor, textColor, fontSize, tracking) {
  const enter = easeOutBack(progress);
  if (enter <= 0) return;

  ctx.save();
  ctx.scale(enter * scale, enter * scale);
  ctx.font = `bold ${fontSize}px sans-serif`;

  const rawWidth = ctx.measureText(text.toUpperCase()).width + (text.length * (tracking || 1));
  const paddingX = 18;
  const paddingY = 8;
  const badgeW = rawWidth + paddingX * 2;
  const badgeH = fontSize + paddingY * 2;

  // Background pill container
  drawRoundedRect(
    ctx,
    -badgeW / 2,
    -badgeH / 2,
    badgeW,
    badgeH,
    badgeH / 2,
    'rgba(15, 23, 42, 0.75)',
    accentColor,
    1.5,
    { color: accentColor, blur: 12 }
  );

  ctx.fillStyle = textColor || '#FFFFFF';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  drawTextWithTracking(ctx, text.toUpperCase(), -rawWidth / 2, 1, tracking || 1);
  ctx.restore();
}

function renderHeadlineRole(
  ctx,
  text,
  localTime,
  duration,
  maxWidth,
  accentColor,
  textColor,
  fontSize,
  weight,
  alignment,
  revealType,
  highlightWords,
  tracking,
  scale = 1.0
) {
  ctx.save();
  if (scale !== 1.0) ctx.scale(scale, scale);
  ctx.font = `${weight} ${fontSize}px sans-serif`;
  ctx.textBaseline = 'middle';

  const lines = wrapText(ctx, text, maxWidth);
  const lineHeight = fontSize * 1.25;
  const totalH = lines.length * lineHeight;
  const startY = -totalH / 2 + lineHeight / 2;

  const mode = (revealType || 'word_reveal').toLowerCase();

  if (mode === 'char_reveal' || mode === 'char') {
    let globalCharIndex = 0;
    lines.forEach((line, lIdx) => {
      const lineY = startY + lIdx * lineHeight;
      const lineWidth = ctx.measureText(line).width;
      let startX = alignment === 'left' ? -maxWidth / 2 : alignment === 'right' ? maxWidth / 2 - lineWidth : -lineWidth / 2;

      for (let i = 0; i < line.length; i++) {
        const char = line[i];
        const charWidth = ctx.measureText(char).width;
        const charDelay = globalCharIndex * 0.035;
        const charT = easeOutCubic(clamp((localTime - charDelay) * 3.5, 0, 1));

        if (charT > 0) {
          const charY = lineY + (1 - charT) * 16;
          ctx.save();
          ctx.globalAlpha = charT;
          ctx.fillStyle = textColor;
          ctx.shadowColor = 'rgba(0,0,0,0.7)';
          ctx.shadowBlur = 10;
          ctx.fillText(char, startX, charY);
          ctx.restore();
        }
        startX += charWidth + (tracking || 0);
        globalCharIndex++;
      }
    });
  } else if (mode === 'scale_tracking') {
    const enter = easeOutCubic(clamp(localTime * 2.5, 0, 1));
    const sc = lerp(0.85, 1.0, enter);
    ctx.scale(sc, sc);
    ctx.globalAlpha = enter;

    lines.forEach((line, lIdx) => {
      const lineY = startY + lIdx * lineHeight;
      ctx.fillStyle = textColor;
      ctx.textAlign = alignment;
      ctx.shadowColor = 'rgba(0,0,0,0.8)';
      ctx.shadowBlur = 14;
      ctx.fillText(line, 0, lineY);
    });
  } else if (mode === 'fade') {
    const enter = easeOutCubic(clamp(localTime * 2.5, 0, 1));
    ctx.globalAlpha = enter;
    lines.forEach((line, lIdx) => {
      const lineY = startY + lIdx * lineHeight;
      ctx.fillStyle = textColor;
      ctx.textAlign = alignment;
      ctx.shadowColor = 'rgba(0,0,0,0.8)';
      ctx.shadowBlur = 14;
      ctx.fillText(line, 0, lineY);
    });
  } else if (mode === 'spring_in' || mode === 'spring') {
    const enter = easeOutBack(clamp(localTime * 2.2, 0, 1));
    ctx.scale(enter, enter);
    lines.forEach((line, lIdx) => {
      const lineY = startY + lIdx * lineHeight;
      ctx.fillStyle = textColor;
      ctx.textAlign = alignment;
      ctx.shadowColor = 'rgba(0,0,0,0.8)';
      ctx.shadowBlur = 14;
      ctx.fillText(line, 0, lineY);
    });
  } else if (mode === 'slide_up') {
    const enter = easeOutCubic(clamp(localTime * 2.5, 0, 1));
    const offset = (1 - enter) * 30;
    ctx.globalAlpha = enter;
    lines.forEach((line, lIdx) => {
      const lineY = startY + lIdx * lineHeight + offset;
      ctx.fillStyle = textColor;
      ctx.textAlign = alignment;
      ctx.shadowColor = 'rgba(0,0,0,0.8)';
      ctx.shadowBlur = 14;
      ctx.fillText(line, 0, lineY);
    });
  } else if (mode === 'none') {
    lines.forEach((line, lIdx) => {
      const lineY = startY + lIdx * lineHeight;
      ctx.fillStyle = textColor;
      ctx.textAlign = alignment;
      ctx.shadowColor = 'rgba(0,0,0,0.8)';
      ctx.shadowBlur = 14;
      ctx.fillText(line, 0, lineY);
    });
  } else {
    // Default: kinetic word reveal with highlighting
    let totalWordIdx = 0;
    lines.forEach((line, lIdx) => {
      const words = line.split(' ');
      const lineY = startY + lIdx * lineHeight;
      const fullLineWidth = ctx.measureText(line).width;
      let currentX = alignment === 'left' ? -maxWidth / 2 : alignment === 'right' ? maxWidth / 2 - fullLineWidth : -fullLineWidth / 2;

      words.forEach((word) => {
        const wordWidth = ctx.measureText(word + ' ').width;
        const wordDelay = totalWordIdx * 0.09;
        const wordProg = easeOutBack(clamp((localTime - wordDelay) * 3.2, 0, 1));

        if (wordProg > 0) {
          ctx.save();
          const wordCenterX = currentX + wordWidth / 2;
          ctx.translate(wordCenterX, lineY);
          ctx.scale(wordProg, wordProg);

          const cleanWord = word.toLowerCase().replace(/[^a-z0-9]/g, '');
          const isHighlight =
            highlightWords.some((hw) => cleanWord.includes(hw.toLowerCase())) ||
            word.startsWith('#') ||
            cleanWord === 'mimic' ||
            cleanWord === 'zero';

          ctx.fillStyle = isHighlight ? accentColor : textColor;
          ctx.shadowColor = 'rgba(0,0,0,0.75)';
          ctx.shadowBlur = 12;
          ctx.textAlign = 'center';
          ctx.fillText(word, 0, 0);
          ctx.restore();
        }

        currentX += wordWidth;
        totalWordIdx++;
      });
    });
  }

  ctx.restore();
}

function renderSubheadingRole(ctx, text, progress, maxWidth, color, fontSize, weight, alignment, lineSpacingMult, tracking, scale = 1.0) {
  const enter = easeOutCubic(progress);
  if (enter <= 0) return;

  ctx.save();
  if (scale !== 1.0) ctx.scale(scale, scale);
  ctx.globalAlpha = enter * 0.9;
  ctx.translate(0, (1 - enter) * 12); // subtle slide up
  ctx.font = `${weight} ${fontSize}px sans-serif`;
  ctx.fillStyle = color;
  ctx.textAlign = alignment;
  ctx.textBaseline = 'middle';

  const lines = wrapText(ctx, text, maxWidth);
  const lineHeight = fontSize * lineSpacingMult;
  const startY = -((lines.length - 1) * lineHeight) / 2;

  lines.forEach((line, i) => {
    ctx.fillText(line, 0, startY + i * lineHeight);
  });
  ctx.restore();
}

function renderSupportingRole(ctx, text, progress, maxWidth, color, fontSize, weight, alignment, lineSpacingMult, scale = 1.0) {
  const enter = easeOutCubic(progress);
  if (enter <= 0) return;

  ctx.save();
  if (scale !== 1.0) ctx.scale(scale, scale);
  ctx.globalAlpha = enter;
  ctx.font = `${weight} ${fontSize}px sans-serif`;
  ctx.fillStyle = color;
  ctx.textAlign = alignment;
  ctx.textBaseline = 'middle';

  const lines = wrapText(ctx, text, maxWidth);
  const lineHeight = fontSize * lineSpacingMult;
  const startY = -((lines.length - 1) * lineHeight) / 2;

  lines.forEach((line, i) => {
    ctx.fillText(line, 0, startY + i * lineHeight);
  });
  ctx.restore();
}

function renderNumericalRole(ctx, text, progress, localTime, accentColor, color, fontSize, weight, alignment, scale = 1.0) {
  const enter = easeOutBack(progress);
  if (enter <= 0) return;

  // Pulse effect
  const pulse = 1.0 + 0.03 * Math.sin(localTime * 5);

  ctx.save();
  const effScale = enter * pulse * scale;
  ctx.scale(effScale, effScale);
  ctx.font = `${weight} ${fontSize}px sans-serif`;
  ctx.fillStyle = accentColor || color;
  ctx.textAlign = alignment;
  ctx.textBaseline = 'middle';
  ctx.shadowColor = accentColor;
  ctx.shadowBlur = 16;
  ctx.fillText(text, 0, 0);
  ctx.restore();
}

function renderLabelRole(ctx, text, progress, color, fontSize, weight, alignment, tracking, scale = 1.0) {
  const enter = easeOutCubic(progress);
  if (enter <= 0) return;

  ctx.save();
  if (scale !== 1.0) ctx.scale(scale, scale);
  ctx.globalAlpha = enter * 0.85;
  ctx.font = `${weight} ${fontSize}px sans-serif`;
  ctx.fillStyle = color;
  ctx.textAlign = alignment;
  ctx.textBaseline = 'middle';
  drawTextWithTracking(ctx, text.toUpperCase(), 0, 0, tracking || 1.5);
  ctx.restore();
}

function renderCaptionRole(ctx, text, progress, maxWidth, color, fontSize, alignment, lineSpacingMult, scale = 1.0) {
  const enter = easeOutCubic(progress);
  if (enter <= 0) return;

  ctx.save();
  if (scale !== 1.0) ctx.scale(scale, scale);
  ctx.globalAlpha = enter * 0.75;
  ctx.font = `normal ${fontSize}px sans-serif`;
  ctx.fillStyle = color;
  ctx.textAlign = alignment;
  ctx.textBaseline = 'middle';

  const lines = wrapText(ctx, text, maxWidth);
  const lineHeight = fontSize * lineSpacingMult;
  const startY = -((lines.length - 1) * lineHeight) / 2;

  lines.forEach((line, i) => {
    ctx.fillText(line, 0, startY + i * lineHeight);
  });
  ctx.restore();
}

// Backward-compatibility exports for Task 04.1
function renderBadge(ctx, text, cx, cy, t, accentColor = '#FFB800') {
  renderBadgeRole(ctx, text, clamp(t * 3.5, 0, 1), 1.0, accentColor, '#FFFFFF', 16, 1.5);
}

function renderKineticHeadline(ctx, text, cx, cy, t, duration, maxWidth = 600, options = {}) {
  ctx.save();
  ctx.translate(cx, cy);
  renderHeadlineRole(
    ctx,
    text,
    t,
    duration,
    maxWidth,
    options.accentColor || '#FFB800',
    '#FFFFFF',
    options.fontSize || 38,
    'bold',
    'center',
    options.animationType || 'char_reveal',
    ['zero', 'mimic'],
    0,
    1.0
  );
  ctx.restore();
}

function renderSubtitle(ctx, text, cx, cy, t, maxWidth = 560) {
  ctx.save();
  ctx.translate(cx, cy);
  renderSubheadingRole(ctx, text, clamp((t - 0.2) * 2.5, 0, 1), maxWidth, '#94A3B8', 20, 'normal', 'center', 1.25, 0, 1.0);
  ctx.restore();
}

module.exports = {
  wrapText,
  renderTypographyLayer,
  renderBadge,
  renderKineticHeadline,
  renderSubtitle
};
