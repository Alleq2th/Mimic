/**
 * Advanced Visual Metaphors and Coordinated Multi-Object Systems (Task 04.2).
 * Implements meaningful, composable visual systems:
 * - Money / Finance: coins, transaction card, financial flows.
 * - Security / Protection: shields, vault locks, perimeter boundaries.
 * - Communication: interconnected nodes, signal wave transmitter, message flows.
 * - Technology / Systems: terminals, CPU bus, data packets.
 * - Growth / Analytics: dynamic multi-bar charts, apex trendline, growth badge.
 * - Business / Operations: operational dashboard, radial metric gauge, workflow pipeline.
 */

const {
  drawRoundedRect,
  drawCircle,
  drawPolygon,
  drawAnimatedLine,
  drawRing,
  drawCard,
  drawIcon,
  drawArrow
} = require('./shapes');
const { clamp, easeOutBack, easeOutCubic, lerp } = require('./easing');

function renderMetaphor(ctx, metaphorName, cx, cy, scale, t, duration, accentColor = '#FFB800', properties = {}) {
  ctx.save();
  ctx.translate(cx, cy);
  ctx.scale(scale, scale);

  const name = (metaphorName || 'network').toLowerCase();
  const progress = clamp(t / Math.max(0.1, duration), 0, 1);

  switch (name) {
    // Money / Finance
    case 'money':
    case 'coins':
    case 'payment':
    case 'finance':
    case 'financial_flow':
      renderMoneySystem(ctx, t, progress, accentColor, properties);
      break;

    // Security / Shields / Locks
    case 'shield':
    case 'security':
    case 'lock':
    case 'vault':
    case 'firewall':
    case 'barrier':
      renderSecuritySystem(ctx, t, progress, accentColor, properties);
      break;

    // Communication / Nodes / Message Flow
    case 'communication':
    case 'network':
    case 'nodes':
    case 'message_flow':
    case 'transmitter':
      renderCommunicationSystem(ctx, t, progress, accentColor, properties);
      break;

    // Technology / Terminals / Systems
    case 'technology':
    case 'terminal':
    case 'code':
    case 'database':
    case 'server':
    case 'cpu':
    case 'data_packet':
      renderTechnologySystem(ctx, t, progress, accentColor, properties);
      break;

    // Growth / Charts / Progress
    case 'growth':
    case 'chart':
    case 'diagram':
    case 'metric':
    case 'trend':
    case 'progress':
    case 'expanding_structure':
      renderGrowthSystem(ctx, t, progress, accentColor, properties);
      break;

    // Business / Dashboards / Operations
    case 'business':
    case 'dashboard':
    case 'operational_system':
    case 'workflow':
    case 'pipeline':
      renderBusinessSystem(ctx, t, progress, accentColor, properties);
      break;

    // Additional Vector Systems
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

    default:
      renderCommunicationSystem(ctx, t, progress, accentColor, properties);
      break;
  }

  ctx.restore();
}

/**
 * Money / Finance System:
 * 3D rotating gold coins, ascending currency flows, transaction card.
 */
function renderMoneySystem(ctx, t, progress, accent, properties = {}) {
  const enter = easeOutBack(clamp(progress * 2.5, 0, 1));

  // 1. Flowing currency particles/beams (Background layer)
  const beamCount = 6;
  for (let i = 0; i < beamCount; i++) {
    const bx = -140 + i * 56;
    const speed = 0.8 + (i % 3) * 0.3;
    const by = 130 - ((t * speed * 120 + i * 45) % 260);
    const beamAlpha = clamp(Math.sin((by + 130) / 260 * Math.PI), 0, 1) * 0.35;

    ctx.save();
    drawAnimatedLine(ctx, bx, by + 25, bx, by, 1.0, `rgba(255, 184, 0, ${beamAlpha})`, 2);
    drawCircle(ctx, bx, by, 3, accent, null, 0, { color: accent, blur: 8 });
    ctx.restore();
  }

  // 2. Coordinated Coin Cluster (Middleground layer)
  const coins = [
    { x: -55, y: -20, r: 40, rot: t * 0.6, z: 0.9 },
    { x: 55, y: -10, r: 36, rot: t * 0.8 + 1, z: 0.85 },
    { x: 0, y: 35, r: 48, rot: t * 0.5 + 2, z: 1.0 }
  ];

  coins.forEach((coin) => {
    ctx.save();
    const cEnter = easeOutBack(clamp(progress * 3 - (1 - coin.z) * 1.5, 0, 1));
    ctx.translate(coin.x * enter, coin.y * enter);
    ctx.scale(cEnter * coin.z, cEnter * coin.z);

    // Coin 3D perspective ellipse simulation
    const squash = Math.abs(Math.cos(coin.rot));
    const coinW = coin.r * 2 * (0.4 + squash * 0.6);
    const coinH = coin.r * 2;

    // Drop shadow
    drawCircle(ctx, 0, coin.r * 0.9, coin.r * 0.8, 'rgba(0, 0, 0, 0.45)');

    // Outer rim & body
    ctx.save();
    ctx.beginPath();
    ctx.ellipse(0, 0, coinW / 2, coinH / 2, 0, 0, Math.PI * 2);
    ctx.fillStyle = '#D97706';
    ctx.fill();
    ctx.lineWidth = 3;
    ctx.strokeStyle = accent;
    ctx.stroke();

    // Inner rim
    ctx.beginPath();
    ctx.ellipse(0, 0, (coinW / 2) * 0.78, (coinH / 2) * 0.78, 0, 0, Math.PI * 2);
    ctx.fillStyle = '#F59E0B';
    ctx.fill();
    ctx.lineWidth = 1.5;
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.6)';
    ctx.stroke();

    // Currency symbol
    if (squash > 0.3) {
      ctx.fillStyle = '#080B10';
      ctx.font = `bold ${Math.round(coin.r * 0.85)}px sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText('$', 0, 2);
    }
    ctx.restore();

    ctx.restore();
  });

  // 3. Transaction Card (Foreground layer)
  const cardProg = clamp((progress - 0.3) * 3, 0, 1);
  if (cardProg > 0) {
    const cardEnter = easeOutCubic(cardProg);
    ctx.save();
    ctx.translate(0, 110 * enter);
    ctx.scale(cardEnter, cardEnter);

    const cardW = 200;
    const cardH = 46;
    drawCard(ctx, -cardW / 2, -cardH / 2, cardW, cardH, 10, {
      fill: 'rgba(15, 23, 42, 0.9)',
      stroke: accent,
      strokeWidth: 1.5,
      headerColor: accent,
      glow: { color: accent, blur: 16 }
    });

    drawIcon(ctx, 'coin', -cardW / 2 + 24, 0, 20, accent);

    ctx.fillStyle = '#FFFFFF';
    ctx.font = 'bold 15px monospace';
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText('+$12,500.00', -cardW / 2 + 42, 0);

    drawIcon(ctx, 'check', cardW / 2 - 20, 0, 14, '#10B981', { lineWidth: 2 });
    ctx.restore();
  }
}

/**
 * Security / Protection System:
 * Pulsing boundary barrier, metallic security shield, hardened lock mechanism.
 */
function renderSecuritySystem(ctx, t, progress, accent, properties = {}) {
  const enter = easeOutBack(clamp(progress * 2.5, 0, 1));

  // 1. Outer perimeter barrier & scanning ring (Background)
  const pulse = 1.0 + 0.05 * Math.sin(t * 4);
  const ringScale = ((t * 0.5) % 1.0);
  drawCircle(ctx, 0, 0, 145 * ringScale, null, `rgba(56, 189, 248, ${0.45 * (1 - ringScale)})`, 2);

  // Hexagonal perimeter
  ctx.save();
  ctx.globalAlpha = 0.35 * enter;
  drawPolygon(ctx, 0, 0, 6, 135 * pulse, t * 0.15, null, accent, 1.5);
  ctx.restore();

  // 2. Layered Shield Body (Middleground)
  ctx.save();
  ctx.scale(enter, enter);

  // Outer shield glow
  ctx.shadowColor = accent;
  ctx.shadowBlur = 24;

  const sw = 100;
  const sh = 125;
  ctx.beginPath();
  ctx.moveTo(0, -sh);
  ctx.lineTo(sw, -sh * 0.45);
  ctx.quadraticCurveTo(sw * 0.85, sh * 0.6, 0, sh);
  ctx.quadraticCurveTo(-sw * 0.85, sh * 0.6, -sw, -sh * 0.45);
  ctx.closePath();
  ctx.fillStyle = 'rgba(15, 23, 42, 0.9)';
  ctx.fill();
  ctx.lineWidth = 3.5;
  ctx.strokeStyle = accent;
  ctx.stroke();

  // Inner metallic shield bevel
  ctx.beginPath();
  ctx.moveTo(0, -sh * 0.8);
  ctx.lineTo(sw * 0.75, -sh * 0.35);
  ctx.quadraticCurveTo(sw * 0.65, sh * 0.45, 0, sh * 0.75);
  ctx.quadraticCurveTo(-sw * 0.65, sh * 0.45, -sw * 0.75, -sh * 0.35);
  ctx.closePath();
  ctx.fillStyle = 'rgba(30, 41, 59, 0.6)';
  ctx.fill();
  ctx.lineWidth = 1.5;
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.2)';
  ctx.stroke();
  ctx.restore();

  // 3. Vault Lock Tumbler Mechanism (Foreground)
  const lockProg = clamp((progress - 0.2) * 3, 0, 1);
  if (lockProg > 0) {
    const lockEnter = easeOutBack(lockProg);
    ctx.save();
    ctx.translate(0, 0);
    ctx.scale(lockEnter, lockEnter);

    // Shackle snap animation
    const shackleOffset = (1 - lockProg) * -12;
    ctx.beginPath();
    ctx.arc(0, -22 + shackleOffset, 20, Math.PI, 0, false);
    ctx.lineWidth = 5;
    ctx.strokeStyle = '#FFFFFF';
    ctx.lineCap = 'round';
    ctx.stroke();

    // Lock body
    drawRoundedRect(ctx, -28, -8, 56, 44, 8, '#0F172A', accent, 2.5, { color: accent, blur: 14 });

    // Keyhole / Tumbler Core
    drawCircle(ctx, 0, 8, 6, accent);
    ctx.beginPath();
    ctx.moveTo(-2.5, 8);
    ctx.lineTo(-4, 20);
    ctx.lineTo(4, 20);
    ctx.lineTo(2.5, 8);
    ctx.closePath();
    ctx.fillStyle = accent;
    ctx.fill();
    ctx.restore();
  }

  // 4. Verification Badge (Overlay)
  const badgeProg = clamp((progress - 0.4) * 3, 0, 1);
  if (badgeProg > 0) {
    ctx.save();
    ctx.translate(0, 105);
    ctx.scale(easeOutCubic(badgeProg), easeOutCubic(badgeProg));
    drawRoundedRect(ctx, -75, -14, 150, 28, 14, 'rgba(16, 185, 129, 0.15)', '#10B981', 1.5);
    drawIcon(ctx, 'check', -55, 0, 14, '#10B981', { lineWidth: 2 });
    ctx.fillStyle = '#FFFFFF';
    ctx.font = 'bold 12px monospace';
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText('256-BIT SECURE', -42, 1);
    ctx.restore();
  }
}

/**
 * Communication System:
 * Central transmitter hub, signal wave emitter, satellite node constellation, packet flows.
 */
function renderCommunicationSystem(ctx, t, progress, accent, properties = {}) {
  const enterScale = easeOutBack(clamp(progress * 2.8, 0, 1));
  const hubRadius = 38 * enterScale;

  // 1. Concentric Signal Radiations (Background)
  for (let r = 0; r < 3; r++) {
    const waveT = ((t * 0.7 + r * 0.33) % 1.0);
    const waveRadius = 40 + waveT * 120;
    const waveAlpha = (1 - waveT) * 0.4 * enterScale;
    drawCircle(ctx, 0, 0, waveRadius, null, `rgba(56, 189, 248, ${waveAlpha})`, 1.5);
  }

  // 2. Satellite Nodes and Dynamic Connectors (Middleground)
  const nodeCount = 5;
  const orbitRadius = 135;

  for (let i = 0; i < nodeCount; i++) {
    const angle = (i * 2 * Math.PI) / nodeCount + (t * 0.2);
    const nodeX = Math.cos(angle) * orbitRadius;
    const nodeY = Math.sin(angle) * orbitRadius;

    const lineProg = clamp((progress - 0.15 - i * 0.08) * 3.5, 0, 1);
    if (lineProg > 0) {
      drawAnimatedLine(ctx, 0, 0, nodeX, nodeY, lineProg, 'rgba(56, 189, 248, 0.35)', 2, [5, 4]);

      // Flowing data packets along connectors
      const packetT = ((t * 0.9 + i * 0.22) % 1.0);
      const px = nodeX * packetT;
      const py = nodeY * packetT;
      drawCircle(ctx, px, py, 4, accent, null, 0, { color: accent, blur: 10 });
    }

    const nodeScale = clamp((progress - 0.25 - i * 0.08) * 3, 0, 1);
    if (nodeScale > 0) {
      ctx.save();
      ctx.translate(nodeX, nodeY);
      ctx.scale(nodeScale, nodeScale);
      drawCircle(ctx, 0, 0, 18, '#0F172A', 'rgba(255, 255, 255, 0.25)', 1.5);
      drawCircle(ctx, 0, 0, 7, '#38BDF8', null, 0, { color: '#38BDF8', blur: 8 });
      ctx.restore();
    }
  }

  // 3. Central Transmitter Pod (Foreground)
  drawCircle(ctx, 0, 0, hubRadius, '#1E293B', accent, 3, { color: accent, blur: 22 });
  drawPolygon(ctx, 0, 0, 6, 18 * enterScale, t * 0.6, null, '#FFFFFF', 2);
  drawCircle(ctx, 0, 0, 6 * enterScale, accent, null, 0, { color: accent, blur: 12 });
}

/**
 * Technology / Systems:
 * Central CPU chip, streaming data bus, typing cyber console terminal.
 */
function renderTechnologySystem(ctx, t, progress, accent, properties = {}) {
  const enter = easeOutBack(clamp(progress * 2.5, 0, 1));

  // 1. Circuit Bus Traces (Background)
  const busLines = [
    { x1: -140, y1: -70, x2: -45, y2: -70 },
    { x1: 45, y1: -70, x2: 140, y2: -70 },
    { x1: -140, y1: 70, x2: -45, y2: 70 },
    { x1: 45, y1: 70, x2: 140, y2: 70 }
  ];

  busLines.forEach((line, idx) => {
    drawAnimatedLine(ctx, line.x1, line.y1, line.x2, line.y2, enter, 'rgba(56, 189, 248, 0.4)', 2);
    // Data packet pulse
    const pktT = ((t * 1.2 + idx * 0.25) % 1.0);
    const px = lerp(line.x1, line.x2, pktT);
    const py = lerp(line.y1, line.y2, pktT);
    drawCircle(ctx, px, py, 3.5, accent, null, 0, { color: accent, blur: 8 });
  });

  // 2. Central CPU Microchip (Middleground)
  ctx.save();
  ctx.scale(enter, enter);
  const chipSize = 90;
  drawCard(ctx, -chipSize / 2, -chipSize / 2, chipSize, chipSize, 12, {
    fill: '#0F172A',
    stroke: accent,
    strokeWidth: 2,
    glow: { color: accent, blur: 20 }
  });

  // Chip inner die
  drawRoundedRect(ctx, -26, -26, 52, 52, 6, '#1E293B', 'rgba(255, 255, 255, 0.2)', 1.5);
  drawIcon(ctx, 'cpu', 0, 0, 32, accent);
  ctx.restore();

  // 3. Cyber Terminal Window (Foreground)
  const termProg = clamp((progress - 0.25) * 3, 0, 1);
  if (termProg > 0) {
    const termEnter = easeOutCubic(termProg);
    ctx.save();
    ctx.translate(0, 85);
    ctx.scale(termEnter, termEnter);

    const tw = 220;
    const th = 68;
    drawCard(ctx, -tw / 2, -th / 2, tw, th, 8, {
      fill: 'rgba(8, 11, 16, 0.95)',
      stroke: 'rgba(255, 255, 255, 0.15)',
      strokeWidth: 1.5,
      glow: { color: 'rgba(0, 0, 0, 0.8)', blur: 16 }
    });

    // Window topbar dots
    drawCircle(ctx, -tw / 2 + 14, -th / 2 + 12, 3.5, '#EF4444');
    drawCircle(ctx, -tw / 2 + 25, -th / 2 + 12, 3.5, '#F59E0B');
    drawCircle(ctx, -tw / 2 + 36, -th / 2 + 12, 3.5, '#10B981');

    // Code lines
    ctx.fillStyle = '#10B981';
    ctx.font = '11px monospace';
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText('> init_cluster --threads 32', -tw / 2 + 14, -th / 2 + 32);

    ctx.fillStyle = '#38BDF8';
    ctx.fillText('✓ synchronized · 240 Gbit/s', -tw / 2 + 14, -th / 2 + 48);
    ctx.restore();
  }
}

/**
 * Growth / Analytics System:
 * Dynamic multi-bar chart, ascending trendline, glowing apex node, metric callout.
 */
function renderGrowthSystem(ctx, t, progress, accent, properties = {}) {
  const enter = easeOutCubic(clamp(progress * 2.2, 0, 1));

  // 1. Grid axes (Background)
  ctx.save();
  ctx.translate(0, 20);
  const chartW = 240;
  const chartH = 130;
  const startX = -chartW / 2;
  const baseY = chartH / 2;

  // Horizontal guide lines
  for (let g = 0; g <= 3; g++) {
    const gy = baseY - (g * chartH / 3);
    drawAnimatedLine(ctx, startX, gy, startX + chartW, gy, enter, 'rgba(255, 255, 255, 0.08)', 1);
  }

  // 2. Multi-Bar Chart (Middleground)
  const barCount = 5;
  const barW = 28;
  const barGap = 16;
  const barHeights = [35, 52, 75, 96, 122];
  const barPoints = [];

  for (let b = 0; b < barCount; b++) {
    const bx = startX + 16 + b * (barW + barGap);
    const targetH = barHeights[b];
    const barDelay = b * 0.1;
    const bProg = easeOutBack(clamp((progress - barDelay) * 3, 0, 1));
    const curH = targetH * bProg;

    // Draw Bar
    if (curH > 0) {
      drawRoundedRect(
        ctx,
        bx,
        baseY - curH,
        barW,
        curH,
        4,
        b === barCount - 1 ? accent : 'rgba(56, 189, 248, 0.45)',
        b === barCount - 1 ? '#FFFFFF' : accent,
        1,
        b === barCount - 1 ? { color: accent, blur: 16 } : null
      );
    }
    barPoints.push({ x: bx + barW / 2, y: baseY - curH });
  }

  // 3. Ascending Trendline (Foreground)
  const lineProg = clamp((progress - 0.3) * 2.5, 0, 1);
  if (lineProg > 0 && barPoints.length >= 2) {
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(barPoints[0].x, barPoints[0].y);
    for (let p = 1; p < barPoints.length; p++) {
      const pt = barPoints[p];
      ctx.lineTo(pt.x, pt.y);
    }
    ctx.lineWidth = 3;
    ctx.strokeStyle = '#FFFFFF';
    ctx.shadowColor = accent;
    ctx.shadowBlur = 14;
    ctx.stroke();

    // Apex node
    const lastPt = barPoints[barPoints.length - 1];
    drawCircle(ctx, lastPt.x, lastPt.y, 6, accent, '#FFFFFF', 2, { color: accent, blur: 12 });
    const apexPulse = ((t * 1.5) % 1.0);
    drawCircle(ctx, lastPt.x, lastPt.y, 14 * apexPulse, null, `rgba(255, 184, 0, ${0.8 * (1 - apexPulse)})`, 2);
    ctx.restore();
  }
  ctx.restore();

  // 4. Metric Surge Badge (Overlay)
  const calloutProg = clamp((progress - 0.45) * 3, 0, 1);
  if (calloutProg > 0) {
    ctx.save();
    ctx.translate(65, -75);
    ctx.scale(easeOutBack(calloutProg), easeOutBack(calloutProg));
    drawRoundedRect(ctx, -55, -16, 110, 32, 16, 'rgba(16, 185, 129, 0.2)', '#10B981', 1.5, { color: '#10B981', blur: 14 });
    drawIcon(ctx, 'trend', -38, 0, 16, '#10B981');
    ctx.fillStyle = '#FFFFFF';
    ctx.font = 'bold 14px sans-serif';
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText('+142%', -24, 1);
    ctx.restore();
  }
}

/**
 * Business / Dashboards / Operations:
 * Operational dashboard, radial metric gauge, workflow pipeline nodes.
 */
function renderBusinessSystem(ctx, t, progress, accent, properties = {}) {
  const enter = easeOutBack(clamp(progress * 2.5, 0, 1));

  // 1. Dashboard Window Container (Background)
  const dw = 250;
  const dh = 150;
  ctx.save();
  ctx.scale(enter, enter);
  drawCard(ctx, -dw / 2, -dh / 2, dw, dh, 12, {
    fill: 'rgba(15, 23, 42, 0.92)',
    stroke: 'rgba(255, 255, 255, 0.15)',
    strokeWidth: 1.5,
    headerColor: accent,
    glow: { color: 'rgba(0, 0, 0, 0.8)', blur: 20 }
  });

  // 2. Radial Gauge Metric (Middleground Left)
  const gaugeProg = clamp((progress - 0.2) * 2, 0, 0.94);
  drawRing(ctx, -dw / 2 + 55, 5, 34, 6, gaugeProg, accent, 'rgba(255, 255, 255, 0.1)', { color: accent, blur: 14 });
  ctx.fillStyle = '#FFFFFF';
  ctx.font = 'bold 15px sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText('94%', -dw / 2 + 55, 5);

  ctx.fillStyle = '#94A3B8';
  ctx.font = '10px monospace';
  ctx.fillText('EFFICIENCY', -dw / 2 + 55, 24);

  // 3. Operational Workflow Pipeline (Middleground Right)
  const steps = ['INGEST', 'PROCESS', 'DELIVER'];
  const stepColors = ['#38BDF8', accent, '#10B981'];

  for (let s = 0; s < steps.length; s++) {
    const sy = -dh / 2 + 38 + s * 34;
    const sProg = clamp((progress - 0.3 - s * 0.1) * 3, 0, 1);
    const sx = 30;

    if (sProg > 0) {
      drawRoundedRect(ctx, sx - 10, sy - 11, 85, 22, 6, 'rgba(30, 41, 59, 0.7)', stepColors[s], 1);
      drawCircle(ctx, sx - 2, sy, 3.5, stepColors[s], null, 0, { color: stepColors[s], blur: 6 });
      ctx.fillStyle = '#FFFFFF';
      ctx.font = 'bold 9px monospace';
      ctx.textAlign = 'left';
      ctx.textBaseline = 'middle';
      ctx.fillText(steps[s], sx + 8, sy);
    }
  }

  ctx.restore();
}

/**
 * Retained Systems from Task 04.1
 */
function renderChains(ctx, t, progress, accent) {
  const enter = easeOutBack(clamp(progress * 2.5, 0, 1));
  ctx.save();
  ctx.scale(enter, enter);
  const count = 3;
  for (let i = -1; i <= 1; i++) {
    const cx = i * 75;
    const cy = 0;
    drawRoundedRect(ctx, cx - 40, cy - 25, 80, 50, 20, null, accent, 4, { color: accent, blur: 14 });
    drawCircle(ctx, cx, cy, 10, '#0F172A', '#FFFFFF', 2);
  }
  ctx.restore();
}

function renderTarget(ctx, t, progress, accent) {
  const enter = easeOutBack(clamp(progress * 2.5, 0, 1));
  ctx.save();
  ctx.scale(enter, enter);
  for (let r = 1; r <= 3; r++) {
    drawCircle(ctx, 0, 0, r * 42, null, `rgba(56, 189, 248, ${0.3 * r})`, 1.5);
  }
  const sweepAngle = t * 2.5;
  ctx.save();
  ctx.rotate(sweepAngle);
  drawAnimatedLine(ctx, 0, 0, 126, 0, 1.0, accent, 2.5);
  ctx.restore();
  drawCircle(ctx, 0, 0, 8, accent, '#FFFFFF', 2, { color: accent, blur: 14 });
  ctx.restore();
}

function renderDoor(ctx, t, progress, accent) {
  const enter = easeOutCubic(clamp(progress * 2.2, 0, 1));
  ctx.save();
  ctx.scale(enter, enter);
  drawRoundedRect(ctx, -55, -95, 110, 190, 8, 'rgba(15, 23, 42, 0.9)', accent, 2.5, { color: accent, blur: 16 });
  const openW = 55 * clamp((progress - 0.3) * 2, 0, 1);
  drawRoundedRect(ctx, -55 + openW, -95, 110 - openW, 190, 8, 'rgba(30, 41, 59, 0.95)', '#38BDF8', 2);
  drawCircle(ctx, 35, 0, 5, accent);
  ctx.restore();
}

module.exports = {
  renderMetaphor,
  renderMoneySystem,
  renderSecuritySystem,
  renderCommunicationSystem,
  renderTechnologySystem,
  renderGrowthSystem,
  renderBusinessSystem,
  renderChains,
  renderTarget,
  renderDoor
};
