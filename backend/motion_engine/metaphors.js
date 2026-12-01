/**
 * Visual Metaphors and Animated Diagrams for Mimic Motion Engine.
 */

const { drawRoundedRect, drawCircle, drawPolygon, drawAnimatedLine } = require('./shapes');
const { clamp, easeOutBack, easeOutCubic, lerp } = require('./easing');

function renderMetaphor(ctx, metaphorName, cx, cy, scale, t, duration, accentColor = '#FFB800', properties = {}) {
  ctx.save();
  ctx.translate(cx, cy);
  ctx.scale(scale, scale);

  const name = (metaphorName || 'network').toLowerCase();
  const progress = clamp(t / Math.max(0.1, duration), 0, 1);

  switch (name) {
    case 'shield':
    case 'security':
      renderShield(ctx, t, progress, accentColor);
      break;

    case 'firewall':
    case 'barrier':
      renderFirewall(ctx, t, progress, accentColor);
      break;

    case 'terminal':
    case 'code':
      renderTerminal(ctx, t, progress, accentColor);
      break;

    case 'database':
    case 'server':
      renderServer(ctx, t, progress, accentColor);
      break;

    case 'coins':
    case 'payment':
    case 'finance':
      renderCoins(ctx, t, progress, accentColor);
      break;

    case 'chains':
    case 'blockchain':
      renderChains(ctx, t, progress, accentColor);
      break;

    case 'target':
    case 'radar':
      renderTarget(ctx, t, progress, accentColor);
      break;

    case 'door':
    case 'portal':
      renderDoor(ctx, t, progress, accentColor);
      break;

    case 'metric':
    case 'diagram':
    case 'chart':
      renderMetricDiagram(ctx, t, progress, accentColor);
      break;

    case 'network':
    default:
      renderNetwork(ctx, t, progress, accentColor);
      break;
  }

  ctx.restore();
}

function renderNetwork(ctx, t, progress, accent) {
  // Center hub
  const enterScale = easeOutBack(clamp(progress * 3, 0, 1));
  const hubRadius = 38 * enterScale;

  // Outer nodes
  const nodeCount = 5;
  const orbitRadius = 140;

  for (let i = 0; i < nodeCount; i++) {
    const angle = (i * 2 * Math.PI) / nodeCount + (t * 0.15);
    const nodeX = Math.cos(angle) * orbitRadius;
    const nodeY = Math.sin(angle) * orbitRadius;

    const lineProg = clamp((progress - 0.2 - i * 0.08) * 4, 0, 1);
    if (lineProg > 0) {
      drawAnimatedLine(ctx, 0, 0, nodeX, nodeY, lineProg, 'rgba(56, 189, 248, 0.4)', 2, [4, 4]);

      // Moving packet dot
      const packetT = ((t * 0.8 + i * 0.25) % 1.0);
      const px = nodeX * packetT;
      const py = nodeY * packetT;
      drawCircle(ctx, px, py, 4, accent, null, 0, { color: accent, blur: 8 });
    }

    // Node pod
    const nodeScale = clamp((progress - 0.3 - i * 0.08) * 3, 0, 1);
    if (nodeScale > 0) {
      drawCircle(ctx, nodeX, nodeY, 18 * nodeScale, '#0F172A', 'rgba(255, 255, 255, 0.2)', 1.5);
      drawCircle(ctx, nodeX, nodeY, 8 * nodeScale, '#38BDF8', null, 0, { color: '#38BDF8', blur: 6 });
    }
  }

  // Draw central server pod
  drawCircle(ctx, 0, 0, hubRadius, '#1E293B', accent, 3, { color: accent, blur: 20 });
  drawPolygon(ctx, 0, 0, 6, 18 * enterScale, t * 0.5, null, '#FFFFFF', 2);
}

function renderShield(ctx, t, progress, accent) {
  const enter = easeOutBack(clamp(progress * 2.5, 0, 1));
  const pulse = 1.0 + 0.04 * Math.sin(t * 4);

  // Outer pulse ring
  const ringScale = (t * 0.6) % 1;
  drawCircle(ctx, 0, 0, 130 * ringScale, null, `rgba(56, 189, 248, ${0.4 * (1 - ringScale)})`, 2);

  // Shield body
  ctx.save();
  ctx.scale(enter * pulse, enter * pulse);
  ctx.beginPath();
  ctx.moveTo(0, -90);
  ctx.bezierCurveTo(60, -90, 95, -70, 95, -10);
  ctx.bezierCurveTo(95, 60, 45, 105, 0, 125);
  ctx.bezierCurveTo(-45, 105, -95, 60, -95, -10);
  ctx.bezierCurveTo(-95, -70, -60, -90, 0, -90);
  ctx.closePath();

  ctx.fillStyle = '#0F172A';
  ctx.shadowColor = accent;
  ctx.shadowBlur = 24;
  ctx.fill();

  ctx.lineWidth = 3;
  ctx.strokeStyle = accent;
  ctx.stroke();

  // Scanning laser beam inside shield
  const scanY = -70 + 160 * ((t * 0.5) % 1);
  ctx.beginPath();
  ctx.moveTo(-60, scanY);
  ctx.lineTo(60, scanY);
  ctx.strokeStyle = 'rgba(56, 189, 248, 0.8)';
  ctx.lineWidth = 2;
  ctx.shadowColor = '#38BDF8';
  ctx.shadowBlur = 10;
  ctx.stroke();

  // Central lock icon
  drawRoundedRect(ctx, -22, 0, 44, 38, 6, '#FFFFFF', null, 0);
  drawCircle(ctx, 0, -12, 16, null, '#FFFFFF', 4);
  drawCircle(ctx, 0, 18, 5, '#0F172A', null, 0);
  ctx.restore();
}

function renderFirewall(ctx, t, progress, accent) {
  const enter = clamp(progress * 2.5, 0, 1);

  // Central wall barrier
  const wallH = 220 * enter;
  drawRoundedRect(ctx, -14, -wallH / 2, 28, wallH, 6, '#1E293B', accent, 2.5, { color: accent, blur: 16 });

  // Barrier status bars
  for (let i = -3; i <= 3; i++) {
    const y = i * 28;
    const barW = (12 + 6 * Math.sin(t * 6 + i)) * enter;
    drawRoundedRect(ctx, -barW / 2, y - 3, barW, 6, 2, accent);
  }

  // Left incoming packets (red / blocked)
  for (let i = 0; i < 4; i++) {
    const pT = ((t * 0.7 + i * 0.25) % 1);
    const px = -180 + pT * 150;
    const py = -60 + i * 40;
    if (px < -15) {
      drawCircle(ctx, px, py, 6, '#EF4444', null, 0, { color: '#EF4444', blur: 8 });
    } else {
      // Impact spark
      drawCircle(ctx, -15, py, 9, null, 'rgba(239, 68, 68, 0.8)', 2);
    }
  }

  // Right authorized traffic (green / allowed)
  for (let i = 0; i < 3; i++) {
    const pT = ((t * 0.9 + i * 0.33) % 1);
    const px = 20 + pT * 160;
    const py = -40 + i * 45;
    drawCircle(ctx, px, py, 5, '#10B981', null, 0, { color: '#10B981', blur: 6 });
  }
}

function renderTerminal(ctx, t, progress, accent) {
  const enter = easeOutBack(clamp(progress * 2.5, 0, 1));
  const w = 320 * enter;
  const h = 200 * enter;

  // Window frame
  drawRoundedRect(ctx, -w / 2, -h / 2, w, h, 10, '#090D14', 'rgba(255, 255, 255, 0.15)', 1.5, {
    color: 'rgba(0,0,0,0.6)',
    blur: 20
  });

  // Title bar dots
  if (enter > 0.5) {
    drawCircle(ctx, -w / 2 + 20, -h / 2 + 18, 5, '#EF4444');
    drawCircle(ctx, -w / 2 + 36, -h / 2 + 18, 5, '#F59E0B');
    drawCircle(ctx, -w / 2 + 52, -h / 2 + 18, 5, '#10B981');
    drawAnimatedLine(ctx, -w / 2, -h / 2 + 32, w / 2, -h / 2 + 32, 1.0, 'rgba(255, 255, 255, 0.08)', 1);

    // Code lines
    ctx.save();
    ctx.font = '13px monospace';
    ctx.fillStyle = '#38BDF8';
    ctx.fillText('> initialize_runtime()', -w / 2 + 20, -h / 2 + 60);

    ctx.fillStyle = '#10B981';
    ctx.fillText('  [OK] verified provenance: true', -w / 2 + 20, -h / 2 + 86);

    ctx.fillStyle = accent;
    const cursor = Math.sin(t * 8) > 0 ? '█' : ' ';
    ctx.fillText(`> stream_render_job ${cursor}`, -w / 2 + 20, -h / 2 + 112);
    ctx.restore();
  }
}

function renderServer(ctx, t, progress, accent) {
  const enter = clamp(progress * 2.5, 0, 1);
  const layers = 3;

  for (let i = 0; i < layers; i++) {
    const y = (i - 1) * 60;
    const layerProg = clamp((progress - i * 0.1) * 3, 0, 1);
    if (layerProg > 0) {
      drawRoundedRect(ctx, -90, y - 22, 180, 44, 8, '#141E28', 'rgba(255, 255, 255, 0.2)', 1.5);
      // Status LED
      const blink = Math.sin(t * 5 + i * 2) > 0;
      drawCircle(ctx, 60, y, 5, blink ? accent : '#38BDF8', null, 0, {
        color: blink ? accent : '#38BDF8',
        blur: 8
      });
      // Slot slits
      drawRoundedRect(ctx, -70, y - 8, 80, 6, 2, 'rgba(255, 255, 255, 0.1)');
      drawRoundedRect(ctx, -70, y + 4, 110, 6, 2, 'rgba(255, 255, 255, 0.1)');
    }
  }
}

function renderCoins(ctx, t, progress, accent) {
  const count = 4;
  for (let i = 0; i < count; i++) {
    const coinProg = clamp((progress - i * 0.1) * 2.5, 0, 1);
    const y = 50 - i * 26 * easeOutBack(coinProg);
    drawCircle(ctx, 0, y, 46, '#1E293B', accent, 2.5, { color: accent, blur: 10 });
    drawCircle(ctx, 0, y, 32, null, 'rgba(255, 255, 255, 0.2)', 1);
  }
}

function renderChains(ctx, t, progress, accent) {
  const count = 3;
  for (let i = -1; i <= 1; i++) {
    const x = i * 65;
    const rot = i === 0 ? 0 : Math.PI / 4;
    ctx.save();
    ctx.translate(x, 0);
    ctx.rotate(rot + Math.sin(t * 2) * 0.1);
    drawRoundedRect(ctx, -24, -48, 48, 96, 24, null, i === 0 ? accent : '#38BDF8', 6, {
      color: i === 0 ? accent : '#38BDF8',
      blur: 12
    });
    ctx.restore();
  }
}

function renderTarget(ctx, t, progress, accent) {
  const enter = easeOutBack(clamp(progress * 2.5, 0, 1));
  const r1 = 110 * enter;
  const r2 = 70 * enter;
  const r3 = 30 * enter;

  drawCircle(ctx, 0, 0, r1, null, 'rgba(56, 189, 248, 0.25)', 1.5);
  drawCircle(ctx, 0, 0, r2, null, 'rgba(56, 189, 248, 0.4)', 1.5);
  drawCircle(ctx, 0, 0, r3, null, accent, 2, { color: accent, blur: 12 });

  // Crosshairs
  drawAnimatedLine(ctx, -r1 - 20, 0, r1 + 20, 0, enter, 'rgba(255, 255, 255, 0.3)', 1);
  drawAnimatedLine(ctx, 0, -r1 - 20, 0, r1 + 20, enter, 'rgba(255, 255, 255, 0.3)', 1);

  // Rotating scanner sweep
  const angle = t * 3.5;
  ctx.save();
  ctx.rotate(angle);
  drawAnimatedLine(ctx, 0, 0, r1, 0, 1.0, accent, 2.5);
  ctx.restore();
}

function renderDoor(ctx, t, progress, accent) {
  const enter = clamp(progress * 2, 0, 1);
  const openProg = easeOutCubic(clamp((progress - 0.2) * 2, 0, 1));

  // Door frame
  drawRoundedRect(ctx, -60, -110, 120, 220, 4, null, 'rgba(255, 255, 255, 0.3)', 3);

  // Light beam coming out
  if (openProg > 0) {
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(0, -90);
    ctx.lineTo(160 * openProg, 130);
    ctx.lineTo(-60, 130);
    ctx.closePath();
    ctx.fillStyle = `rgba(255, 184, 0, ${0.25 * openProg})`;
    ctx.fill();
    ctx.restore();
  }

  // Swinging door panel
  ctx.save();
  ctx.translate(-55, 0);
  ctx.transform(Math.cos(openProg * 1.3), 0, -Math.sin(openProg * 1.3) * 0.2, 1, 0, 0);
  drawRoundedRect(ctx, 0, -105, 110, 210, 4, '#1E293B', accent, 2, { color: accent, blur: 14 });
  drawCircle(ctx, 95, 0, 6, '#FFFFFF');
  ctx.restore();
}

function renderMetricDiagram(ctx, t, progress, accent) {
  const enter = easeOutBack(clamp(progress * 2.5, 0, 1));
  const w = 280 * enter;
  const h = 180 * enter;

  drawRoundedRect(ctx, -w / 2, -h / 2, w, h, 12, '#0B111A', 'rgba(255, 255, 255, 0.15)', 1.5, {
    color: 'rgba(0,0,0,0.5)',
    blur: 16
  });

  // Animated bars
  const bars = [0.45, 0.72, 0.94];
  const barW = 32;
  const spacing = 28;
  const startX = -((bars.length * barW + (bars.length - 1) * spacing) / 2) + barW / 2;

  for (let i = 0; i < bars.length; i++) {
    const x = startX + i * (barW + spacing);
    const targetH = 100 * bars[i];
    const currentH = targetH * easeOutCubic(clamp((progress - 0.2 - i * 0.1) * 3, 0, 1));
    const y = 50 - currentH;
    const isPeak = i === bars.length - 1;
    drawRoundedRect(ctx, x - barW / 2, y, barW, currentH, 4, isPeak ? accent : '#38BDF8', null, 0, {
      color: isPeak ? accent : '#38BDF8',
      blur: 8
    });
  }
}

module.exports = {
  renderMetaphor
};
