/**
 * Master Scene Renderer combining layers, typography, metaphors, camera, and transitions.
 */

const { drawGrid, drawRoundedRect, drawCircle } = require('./shapes');
const { renderMetaphor } = require('./metaphors');
const { renderBadge, renderKineticHeadline, renderSubtitle } = require('./typography');
const { applySceneTransitionIn, applySceneTransitionOut } = require('./transitions');
const { Camera2D } = require('./camera');
const { clamp } = require('./easing');

function renderSceneFrame(ctx, width, height, scene, sceneTime, sceneDuration, sceneIndex, totalScenes, globalTime) {
  const accentColor = (scene.lighting && scene.lighting.key_light) || '#FFB800';
  const progress = clamp(sceneTime / Math.max(0.1, sceneDuration), 0, 1);
  const remainingTime = Math.max(0, sceneDuration - sceneTime);

  ctx.save();

  // 1. Scene Transitions (In & Out)
  const transIn = (scene.transitions && scene.transitions.transition_in) || 'fade';
  const transOut = (scene.transitions && scene.transitions.transition_out) || 'fade';
  const transDur = (scene.transitions && scene.transitions.duration) || 0.35;

  applySceneTransitionIn(ctx, width, height, sceneTime, transIn, transDur);
  applySceneTransitionOut(ctx, width, height, remainingTime, transOut, transDur);

  // 2. Background Layer
  ctx.save();
  const bg = scene.background || {};
  const bgColor = bg.color_hex || '#080B10';

  if (bg.gradient_to_hex) {
    const grad = ctx.createLinearGradient(0, 0, 0, height);
    grad.addColorStop(0, bgColor);
    grad.addColorStop(1, bg.gradient_to_hex);
    ctx.fillStyle = grad;
  } else {
    ctx.fillStyle = bgColor;
  }
  ctx.fillRect(0, 0, width, height);

  // Subtle animated cyber grid
  if (bg.grid_overlay !== false) {
    drawGrid(ctx, width, height, Math.round(width / 12), 'rgba(255, 255, 255, 0.035)', sceneTime * 15);
  }
  ctx.restore();

  // 3. Camera Setup
  const camData = scene.camera || {};
  const camera = new Camera2D({
    startZoom: camData.zoom || 1.0,
    endZoom: (camData.zoom || 1.0) * 1.04,
    panX: camData.pan_x || 0,
    panY: camData.pan_y || 0
  });

  // 4. Middleground: Visual Metaphor & Objects
  ctx.save();
  camera.applyTransform(ctx, width, height, progress, 1.0);

  const metaphorName = scene.metaphor || (scene.objects && scene.objects[0] && scene.objects[0].metaphor) || 'network';
  const metaphorObj = (scene.objects && scene.objects[0]) || {};
  const posX = (metaphorObj.position_x !== undefined ? metaphorObj.position_x : 0.5) * width;
  const posY = (metaphorObj.position_y !== undefined ? metaphorObj.position_y : 0.48) * height;
  const scale = (metaphorObj.scale !== undefined ? metaphorObj.scale : 1.0) * (width / 720);

  renderMetaphor(ctx, metaphorName, posX, posY, scale, sceneTime, sceneDuration, accentColor, metaphorObj.properties);
  ctx.restore();

  // 5. Foreground: Typography & Badges
  ctx.save();
  camera.applyTransform(ctx, width, height, progress, 1.15); // Slight parallax depth

  // Badge
  const badgeText = scene.badge || (scene.narrative_beat ? scene.narrative_beat.toUpperCase() : 'CONCEPT');
  const badgeY = height * 0.14;
  renderBadge(ctx, badgeText, width / 2, badgeY, sceneTime, accentColor);

  // Kinetic Headline
  const headline = scene.title || '';
  const headlineY = height * 0.22;
  const animType = (scene.animation && scene.animation.entry_type === 'spring_in') ? 'word_reveal' : 'char_reveal';
  renderKineticHeadline(ctx, headline, width / 2, headlineY, sceneTime, sceneDuration, width * 0.85, {
    accentColor,
    fontSize: Math.round(width * 0.052),
    animationType: animType
  });

  // Subtitle / Narration Beat Callout
  const subtitle = scene.keyphrase || (scene.narration ? scene.narration.slice(0, 90) : '');
  const subtitleY = height * 0.82;
  renderSubtitle(ctx, subtitle, width / 2, subtitleY, sceneTime, width * 0.85);

  ctx.restore();

  // 6. Dock / Stage Progress Bar at Bottom
  renderProgressDock(ctx, width, height, sceneIndex, totalScenes, progress, accentColor);

  ctx.restore();
}

function renderProgressDock(ctx, width, height, activeIdx, total, sceneProgress, accentColor) {
  if (total <= 1) return;
  const dockY = height - 42;
  const totalW = Math.min(width * 0.8, total * 60);
  const startX = (width - totalW) / 2;
  const segmentW = totalW / total;

  ctx.save();
  // Pill container
  drawRoundedRect(ctx, startX - 12, dockY - 10, totalW + 24, 20, 10, 'rgba(15, 23, 42, 0.75)', 'rgba(255, 255, 255, 0.1)', 1);

  for (let i = 0; i < total; i++) {
    const segX = startX + i * segmentW;
    const isPast = i < activeIdx;
    const isCurrent = i === activeIdx;

    if (isPast) {
      drawRoundedRect(ctx, segX + 4, dockY - 2, segmentW - 8, 4, 2, accentColor);
    } else if (isCurrent) {
      // Background bar
      drawRoundedRect(ctx, segX + 4, dockY - 2, segmentW - 8, 4, 2, 'rgba(255, 255, 255, 0.2)');
      // Filled progress
      const fillW = (segmentW - 8) * sceneProgress;
      drawRoundedRect(ctx, segX + 4, dockY - 2, fillW, 4, 2, accentColor, null, 0, { color: accentColor, blur: 6 });
    } else {
      drawRoundedRect(ctx, segX + 4, dockY - 2, segmentW - 8, 4, 2, 'rgba(255, 255, 255, 0.15)');
    }
  }
  ctx.restore();
}

module.exports = {
  renderSceneFrame
};
