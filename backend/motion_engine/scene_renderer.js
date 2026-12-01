/**
 * Master Scene Renderer (Task 04.2).
 * Advanced 2.5D compositor with multi-object scene composition,
 * complete typography execution, independent timing, layering, and parallax.
 */

const {
  drawGrid,
  drawRoundedRect,
  drawCircle,
  drawPolygon,
  drawAnimatedLine,
  drawCard,
  drawRing,
  drawArrow,
  drawIcon
} = require('./shapes');
const { renderMetaphor } = require('./metaphors');
const { renderTypographyLayer, renderBadge, renderKineticHeadline, renderSubtitle } = require('./typography');
const { applySceneTransitionIn, applySceneTransitionOut } = require('./transitions');
const { Camera2D } = require('./camera');
const { clamp, easeOutBack, easeOutCubic, easeInCubic, lerp } = require('./easing');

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

  // 2. Camera Setup
  const camData = scene.camera || {};
  const camera = new Camera2D({
    startZoom: camData.zoom || 1.0,
    endZoom: camData.end_zoom !== undefined ? camData.end_zoom : (camData.zoom || 1.0) * 1.04,
    panX: camData.pan_x || 0,
    endPanX: camData.end_pan_x !== undefined ? camData.end_pan_x : camData.pan_x,
    panY: camData.pan_y || 0,
    endPanY: camData.end_pan_y !== undefined ? camData.end_pan_y : camData.pan_y,
    parallaxEnabled: camData.parallax_enabled !== false
  });

  // 3. Base Background Layer (Depth ~ 0.2)
  ctx.save();
  camera.applyTransform(ctx, width, height, progress, 0.2);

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
  ctx.fillRect(-width * 0.2, -height * 0.2, width * 1.4, height * 1.4);

  // Animated cyber grid
  if (bg.grid_overlay !== false) {
    drawGrid(ctx, width, height, Math.round(width / 12), 'rgba(255, 255, 255, 0.035)', sceneTime * 15, sceneTime * 5);
  }
  ctx.restore();

  // 4. Categorize visual objects and typography by layers
  const rawObjects = scene.objects || [];
  const rawTypo = scene.typography || [];

  const layers = [
    { name: 'background', defaultDepth: 0.4, objects: [], typography: [] },
    { name: 'middleground', defaultDepth: 1.0, objects: [], typography: [] },
    { name: 'foreground', defaultDepth: 1.3, objects: [], typography: [] },
    { name: 'overlay', defaultDepth: 0.0, objects: [], typography: [] }
  ];

  // Distribute objects into layers
  rawObjects.forEach((obj) => {
    const lName = (obj.layer || 'middleground').toLowerCase();
    const target = layers.find((l) => l.name === lName) || layers[1];
    target.objects.push(obj);
  });

  // Distribute typography into layers
  rawTypo.forEach((typo) => {
    const lName = (typo.layer || 'foreground').toLowerCase();
    const target = layers.find((l) => l.name === lName) || layers[2];
    target.typography.push(typo);
  });

  // Sort objects and typography by order within each layer
  layers.forEach((layer) => {
    layer.objects.sort((a, b) => (a.order || 0) - (b.order || 0));
    layer.typography.sort((a, b) => (a.order || 0) - (b.order || 0));
  });

  // 5. Render Layers in strict Z-order (Background -> Middleground -> Foreground -> Overlay)
  layers.forEach((layer) => {
    const layerDepth = layer.defaultDepth;

    ctx.save();
    camera.applyTransform(ctx, width, height, progress, layerDepth);

    // Render Layer Visual Objects
    layer.objects.forEach((obj) => {
      renderVisualObject(ctx, obj, sceneTime, sceneDuration, width, height, accentColor);
    });

    // Render Layer Typography
    layer.typography.forEach((typo) => {
      renderTypographyLayer(ctx, typo, sceneTime, sceneDuration, width, height, accentColor);
    });

    ctx.restore();
  });

  // 6. Fixed HUD & Dock Progress Bar (Overlay - Fixed Camera)
  renderProgressDock(ctx, width, height, sceneIndex, totalScenes, progress, accentColor);

  ctx.restore();
}

/**
 * Renders an individual visual object with its independent timing, easing, and transforms.
 */
function renderVisualObject(ctx, obj, sceneTime, sceneDuration, width, height, accentColor) {
  const startTime = Math.max(0, obj.start_time || 0);
  if (sceneTime < startTime) return; // Not yet visible

  if (obj.duration !== null && obj.duration !== undefined) {
    if (sceneTime > startTime + obj.duration) return; // Exited
  }

  const localTime = sceneTime - startTime;
  const animDur = Math.max(0.05, obj.animation_duration || 0.4);
  const entryProg = clamp(localTime / animDur, 0, 1);

  // Calculate entrance animation factor
  const entryType = (obj.entry_animation || 'fade_in').toLowerCase();
  let enterAlpha = 1.0;
  let enterScale = 1.0;
  let enterOffsetX = 0;
  let enterOffsetY = 0;

  switch (entryType) {
    case 'spring_in':
    case 'spring':
      enterScale = easeOutBack(entryProg);
      enterAlpha = clamp(entryProg * 2, 0, 1);
      break;
    case 'zoom_in':
      enterScale = lerp(0.4, 1.0, easeOutCubic(entryProg));
      enterAlpha = easeOutCubic(entryProg);
      break;
    case 'slide_up':
      enterOffsetY = (1 - easeOutCubic(entryProg)) * 50;
      enterAlpha = easeOutCubic(entryProg);
      break;
    case 'slide_down':
      enterOffsetY = (1 - easeOutCubic(entryProg)) * -50;
      enterAlpha = easeOutCubic(entryProg);
      break;
    case 'slide_left':
      enterOffsetX = (1 - easeOutCubic(entryProg)) * 50;
      enterAlpha = easeOutCubic(entryProg);
      break;
    case 'slide_right':
      enterOffsetX = (1 - easeOutCubic(entryProg)) * -50;
      enterAlpha = easeOutCubic(entryProg);
      break;
    case 'fade_in':
    default:
      enterAlpha = easeOutCubic(entryProg);
      break;
    case 'none':
      enterAlpha = 1.0;
      break;
  }

  // Calculate exit animation factor if duration is bounded
  let exitAlpha = 1.0;
  let exitScale = 1.0;
  if (obj.duration !== null && obj.duration !== undefined) {
    const timeUntilExit = (startTime + obj.duration) - sceneTime;
    if (timeUntilExit < animDur && timeUntilExit >= 0) {
      const exitProg = 1 - clamp(timeUntilExit / animDur, 0, 1);
      const exitAnim = (obj.exit_animation || 'fade_out').toLowerCase();
      if (exitAnim === 'fade_out') {
        exitAlpha = 1 - exitProg;
      } else if (exitAnim === 'zoom_out') {
        exitAlpha = 1 - exitProg;
        exitScale = 1 - exitProg * 0.3;
      } else if (exitAnim === 'slide_down') {
        exitAlpha = 1 - exitProg;
        enterOffsetY += exitProg * 40;
      }
    }
  }

  const finalAlpha = clamp((obj.opacity !== undefined ? obj.opacity : 1.0) * enterAlpha * exitAlpha, 0, 1);
  if (finalAlpha <= 0) return;

  const posX = (obj.position_x !== undefined ? obj.position_x : 0.5) * width + enterOffsetX;
  const posY = (obj.position_y !== undefined ? obj.position_y : 0.5) * height + enterOffsetY;
  const scale = (obj.scale !== undefined ? obj.scale : 1.0) * enterScale * exitScale * (width / 720);
  const rot = (obj.rotation || 0) * (Math.PI / 180);
  const objColor = obj.color_hex || accentColor;

  ctx.save();
  ctx.translate(posX, posY);
  if (rot !== 0) ctx.rotate(rot);
  ctx.scale(scale, scale);
  ctx.globalAlpha = finalAlpha;

  const objType = (obj.type || 'metaphor').toLowerCase();

  if (objType === 'metaphor') {
    renderMetaphor(
      ctx,
      obj.metaphor || 'network',
      0,
      0,
      1.0,
      localTime,
      sceneDuration,
      objColor,
      obj.properties || {}
    );
  } else if (objType === 'shape') {
    renderShapeObject(ctx, obj, objColor, localTime);
  } else if (objType === 'card') {
    renderCardObject(ctx, obj, objColor, localTime);
  } else if (objType === 'icon') {
    const iconName = (obj.properties && obj.properties.icon) || 'shield';
    const iconSize = (obj.properties && obj.properties.size) || 36;
    drawIcon(ctx, iconName, 0, 0, iconSize, objColor, obj.properties || {});
  } else {
    // Default fallback: draw circle node
    drawCircle(ctx, 0, 0, 24, objColor, '#FFFFFF', 1.5);
  }

  ctx.restore();
}

function renderShapeObject(ctx, obj, color, localTime) {
  const shape = (obj.shape_type || (obj.properties && obj.properties.shape) || 'rect').toLowerCase();
  const stroke = obj.stroke_color_hex || (obj.properties && obj.properties.stroke) || null;
  const strokeW = obj.stroke_width !== undefined ? obj.stroke_width : 1.5;
  const w = (obj.properties && obj.properties.width) || 80;
  const h = (obj.properties && obj.properties.height) || 80;
  const radius = (obj.properties && obj.properties.radius) || 12;

  switch (shape) {
    case 'circle':
      drawCircle(ctx, 0, 0, radius || w / 2, color, stroke, strokeW);
      break;

    case 'rounded_rect':
    case 'rect':
      drawRoundedRect(ctx, -w / 2, -h / 2, w, h, radius, color, stroke, strokeW);
      break;

    case 'polygon':
      const sides = (obj.properties && obj.properties.sides) || 6;
      drawPolygon(ctx, 0, 0, sides, w / 2, 0, color, stroke, strokeW);
      break;

    case 'ring':
      const ringProg = obj.properties && obj.properties.progress !== undefined ? obj.properties.progress : 1.0;
      drawRing(ctx, 0, 0, w / 2, strokeW * 2, ringProg, color, stroke);
      break;

    case 'arrow':
      drawArrow(ctx, -w / 2, 0, w / 2, 0, 1.0, color, strokeW, 10);
      break;

    case 'icon':
      const iName = (obj.properties && obj.properties.icon) || 'shield';
      drawIcon(ctx, iName, 0, 0, w / 2, color, obj.properties || {});
      break;

    default:
      drawRoundedRect(ctx, -w / 2, -h / 2, w, h, radius, color, stroke, strokeW);
      break;
  }
}

function renderCardObject(ctx, obj, color, localTime) {
  const props = obj.properties || {};
  const w = props.width || 220;
  const h = props.height || 90;
  const radius = props.radius || 12;

  drawCard(ctx, -w / 2, -h / 2, w, h, radius, {
    fill: props.fill || 'rgba(15, 23, 42, 0.88)',
    stroke: color || 'rgba(255, 255, 255, 0.15)',
    strokeWidth: props.strokeWidth || 1.5,
    headerColor: props.headerColor || color,
    glow: props.glow || { color, blur: 16 }
  });

  if (props.title) {
    ctx.fillStyle = '#FFFFFF';
    ctx.font = 'bold 15px sans-serif';
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText(props.title, -w / 2 + 18, -h / 2 + 28);
  }

  if (props.subtitle) {
    ctx.fillStyle = '#94A3B8';
    ctx.font = '12px sans-serif';
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText(props.subtitle, -w / 2 + 18, -h / 2 + 52);
  }

  if (props.metric) {
    ctx.fillStyle = color;
    ctx.font = 'bold 18px monospace';
    ctx.textAlign = 'right';
    ctx.textBaseline = 'middle';
    ctx.fillText(props.metric, w / 2 - 18, -h / 2 + 40);
  }
}

function renderProgressDock(ctx, width, height, activeIdx, total, sceneProgress, accentColor) {
  if (total <= 1) return;
  const dockY = height - 42;
  const totalW = Math.min(width * 0.8, total * 60);
  const startX = (width - totalW) / 2;
  const segmentW = totalW / total;

  ctx.save();
  // Pill container
  drawRoundedRect(
    ctx,
    startX - 12,
    dockY - 10,
    totalW + 24,
    20,
    10,
    'rgba(15, 23, 42, 0.75)',
    'rgba(255, 255, 255, 0.1)',
    1
  );

  for (let i = 0; i < total; i++) {
    const segX = startX + i * segmentW;
    const isPast = i < activeIdx;
    const isCurrent = i === activeIdx;

    if (isPast) {
      drawRoundedRect(ctx, segX + 4, dockY - 2, segmentW - 8, 4, 2, accentColor);
    } else if (isCurrent) {
      drawRoundedRect(ctx, segX + 4, dockY - 2, segmentW - 8, 4, 2, 'rgba(255, 255, 255, 0.2)');
      const fillW = (segmentW - 8) * sceneProgress;
      drawRoundedRect(ctx, segX + 4, dockY - 2, fillW, 4, 2, accentColor, null, 0, { color: accentColor, blur: 6 });
    } else {
      drawRoundedRect(ctx, segX + 4, dockY - 2, segmentW - 8, 4, 2, 'rgba(255, 255, 255, 0.15)');
    }
  }
  ctx.restore();
}

module.exports = {
  renderSceneFrame,
  renderVisualObject,
  renderProgressDock
};
