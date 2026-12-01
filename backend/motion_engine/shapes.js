/**
 * 2D vector shapes, diagrams, cards, icons, and compositing primitives.
 */

function drawRoundedRect(ctx, x, y, width, height, radius, fill = null, stroke = null, strokeWidth = 1, glow = null) {
  ctx.save();
  if (glow) {
    ctx.shadowColor = glow.color || 'rgba(0,0,0,0.5)';
    ctx.shadowBlur = glow.blur || 15;
    ctx.shadowOffsetX = glow.offsetX || 0;
    ctx.shadowOffsetY = glow.offsetY || 0;
  }
  ctx.beginPath();
  const r = Math.min(radius, Math.abs(width) / 2, Math.abs(height) / 2);
  ctx.moveTo(x + r, y);
  ctx.lineTo(x + width - r, y);
  ctx.quadraticCurveTo(x + width, y, x + width, y + r);
  ctx.lineTo(x + width, y + height - r);
  ctx.quadraticCurveTo(x + width, y + height, x + width - r, y + height);
  ctx.lineTo(x + r, y + height);
  ctx.quadraticCurveTo(x, y + height, x, y + height - r);
  ctx.lineTo(x, y + r);
  ctx.quadraticCurveTo(x, y, x + r, y);
  ctx.closePath();

  if (fill) {
    ctx.fillStyle = fill;
    ctx.fill();
  }
  if (stroke) {
    ctx.lineWidth = strokeWidth;
    ctx.strokeStyle = stroke;
    ctx.stroke();
  }
  ctx.restore();
}

function drawCircle(ctx, cx, cy, radius, fill = null, stroke = null, strokeWidth = 1, glow = null) {
  ctx.save();
  if (glow) {
    ctx.shadowColor = glow.color;
    ctx.shadowBlur = glow.blur || 12;
  }
  ctx.beginPath();
  ctx.arc(cx, cy, Math.max(0.1, radius), 0, Math.PI * 2);
  if (fill) {
    ctx.fillStyle = fill;
    ctx.fill();
  }
  if (stroke) {
    ctx.lineWidth = strokeWidth;
    ctx.strokeStyle = stroke;
    ctx.stroke();
  }
  ctx.restore();
}

function drawPolygon(ctx, cx, cy, sides, radius, rotation = 0, fill = null, stroke = null, strokeWidth = 1) {
  if (sides < 3) return;
  ctx.save();
  ctx.beginPath();
  for (let i = 0; i < sides; i++) {
    const angle = rotation + (i * 2 * Math.PI) / sides;
    const x = cx + radius * Math.cos(angle);
    const y = cy + radius * Math.sin(angle);
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.closePath();
  if (fill) {
    ctx.fillStyle = fill;
    ctx.fill();
  }
  if (stroke) {
    ctx.lineWidth = strokeWidth;
    ctx.strokeStyle = stroke;
    ctx.stroke();
  }
  ctx.restore();
}

function drawAnimatedLine(ctx, x1, y1, x2, y2, progress = 1.0, stroke = '#38BDF8', strokeWidth = 2, dash = null) {
  const currentX = x1 + (x2 - x1) * progress;
  const currentY = y1 + (y2 - y1) * progress;

  ctx.save();
  ctx.beginPath();
  if (dash) ctx.setLineDash(dash);
  ctx.moveTo(x1, y1);
  ctx.lineTo(currentX, currentY);
  ctx.lineWidth = strokeWidth;
  ctx.strokeStyle = stroke;
  ctx.stroke();
  ctx.restore();
}

function drawGrid(ctx, width, height, spacing = 60, color = 'rgba(255, 255, 255, 0.04)', offsetY = 0, offsetX = 0) {
  ctx.save();
  ctx.lineWidth = 1;
  ctx.strokeStyle = color;

  const startY = (offsetY % spacing) - spacing;
  for (let y = startY; y <= height + spacing; y += spacing) {
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(width, y);
    ctx.stroke();
  }

  const startX = (offsetX % spacing) - spacing;
  for (let x = startX; x <= width + spacing; x += spacing) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, height);
    ctx.stroke();
  }
  ctx.restore();
}

function drawRing(ctx, cx, cy, radius, strokeWidth = 4, progress = 1.0, stroke = '#38BDF8', bgStroke = 'rgba(255, 255, 255, 0.1)', glow = null) {
  ctx.save();
  // Background track
  if (bgStroke) {
    ctx.beginPath();
    ctx.arc(cx, cy, radius, 0, Math.PI * 2);
    ctx.lineWidth = strokeWidth;
    ctx.strokeStyle = bgStroke;
    ctx.stroke();
  }
  // Progress arc
  if (progress > 0) {
    if (glow) {
      ctx.shadowColor = glow.color || stroke;
      ctx.shadowBlur = glow.blur || 12;
    }
    ctx.beginPath();
    const startAngle = -Math.PI / 2;
    const endAngle = startAngle + Math.PI * 2 * Math.min(1.0, Math.max(0.001, progress));
    ctx.arc(cx, cy, radius, startAngle, endAngle, false);
    ctx.lineWidth = strokeWidth;
    ctx.strokeStyle = stroke;
    ctx.lineCap = 'round';
    ctx.stroke();
  }
  ctx.restore();
}

function drawArrow(ctx, x1, y1, x2, y2, progress = 1.0, stroke = '#38BDF8', strokeWidth = 2, headSize = 8) {
  const curX = x1 + (x2 - x1) * progress;
  const curY = y1 + (y2 - y1) * progress;
  const angle = Math.atan2(y2 - y1, x2 - x1);

  ctx.save();
  ctx.beginPath();
  ctx.moveTo(x1, y1);
  ctx.lineTo(curX, curY);
  ctx.lineWidth = strokeWidth;
  ctx.strokeStyle = stroke;
  ctx.stroke();

  if (progress >= 0.95) {
    ctx.beginPath();
    ctx.moveTo(curX, curY);
    ctx.lineTo(curX - headSize * Math.cos(angle - Math.PI / 6), curY - headSize * Math.sin(angle - Math.PI / 6));
    ctx.lineTo(curX - headSize * Math.cos(angle + Math.PI / 6), curY - headSize * Math.sin(angle + Math.PI / 6));
    ctx.closePath();
    ctx.fillStyle = stroke;
    ctx.fill();
  }
  ctx.restore();
}

function drawCard(ctx, x, y, width, height, radius = 12, options = {}) {
  const bg = options.fill || 'rgba(15, 23, 42, 0.85)';
  const border = options.stroke || 'rgba(255, 255, 255, 0.12)';
  const borderWidth = options.strokeWidth || 1;
  const glow = options.glow || { color: 'rgba(0, 0, 0, 0.5)', blur: 16 };

  drawRoundedRect(ctx, x, y, width, height, radius, bg, border, borderWidth, glow);

  // Optional top header highlight bar
  if (options.headerColor) {
    ctx.save();
    ctx.beginPath();
    const r = Math.min(radius, width / 2, 4);
    ctx.moveTo(x + r, y);
    ctx.lineTo(x + width - r, y);
    ctx.quadraticCurveTo(x + width, y, x + width, y + 4);
    ctx.lineTo(x, y + 4);
    ctx.quadraticCurveTo(x, y, x + r, y);
    ctx.closePath();
    ctx.fillStyle = options.headerColor;
    ctx.fill();
    ctx.restore();
  }
}

function drawIcon(ctx, iconName, cx, cy, size = 24, color = '#FFFFFF', options = {}) {
  const half = size / 2;
  ctx.save();
  ctx.translate(cx, cy);

  const name = (iconName || 'shield').toLowerCase();
  switch (name) {
    case 'shield':
    case 'security':
      ctx.beginPath();
      ctx.moveTo(0, -half);
      ctx.lineTo(half * 0.9, -half * 0.5);
      ctx.quadraticCurveTo(half * 0.8, half * 0.5, 0, half);
      ctx.quadraticCurveTo(-half * 0.8, half * 0.5, -half * 0.9, -half * 0.5);
      ctx.closePath();
      if (options.fill) {
        ctx.fillStyle = options.fill;
        ctx.fill();
      }
      ctx.lineWidth = options.lineWidth || 2;
      ctx.strokeStyle = color;
      ctx.stroke();
      break;

    case 'lock':
      // Shackle
      ctx.beginPath();
      ctx.arc(0, -half * 0.2, half * 0.45, Math.PI, 0, false);
      ctx.lineWidth = 2;
      ctx.strokeStyle = color;
      ctx.stroke();
      // Body
      drawRoundedRect(ctx, -half * 0.7, -half * 0.1, half * 1.4, half * 0.95, 4, options.fill || '#1E293B', color, 1.5);
      // Keyhole
      drawCircle(ctx, 0, half * 0.28, 2.5, color);
      break;

    case 'coin':
      drawCircle(ctx, 0, 0, half, options.fill || '#FFB800', 'rgba(255, 255, 255, 0.4)', 2);
      ctx.fillStyle = '#080B10';
      ctx.font = `bold ${Math.round(size * 0.65)}px sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText('$', 0, 1);
      break;

    case 'chart':
      const barW = size * 0.22;
      const barH = [0.4, 0.7, 1.0];
      for (let i = 0; i < 3; i++) {
        const bx = -half + i * (barW + 3);
        const bh = size * barH[i];
        drawRoundedRect(ctx, bx, half - bh, barW, bh, 2, color);
      }
      break;

    case 'terminal':
      drawRoundedRect(ctx, -half, -half * 0.8, size, size * 0.85, 4, '#0F172A', color, 1.5);
      ctx.fillStyle = color;
      ctx.font = `bold ${Math.round(size * 0.45)}px monospace`;
      ctx.textAlign = 'left';
      ctx.textBaseline = 'middle';
      ctx.fillText('>', -half * 0.7, -half * 0.35);
      break;

    case 'cpu':
      drawRoundedRect(ctx, -half * 0.7, -half * 0.7, size * 0.7, size * 0.7, 3, options.fill || '#1E293B', color, 1.5);
      // Pins
      ctx.lineWidth = 1.5;
      ctx.strokeStyle = color;
      for (let i = -1; i <= 1; i++) {
        // Top and bottom pins
        ctx.beginPath();
        ctx.moveTo(i * 6, -half * 0.7);
        ctx.lineTo(i * 6, -half);
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(i * 6, half * 0.7);
        ctx.lineTo(i * 6, half);
        ctx.stroke();
      }
      break;

    case 'nodes':
      drawCircle(ctx, 0, -half * 0.5, 4, color);
      drawCircle(ctx, -half * 0.6, half * 0.4, 4, color);
      drawCircle(ctx, half * 0.6, half * 0.4, 4, color);
      ctx.beginPath();
      ctx.moveTo(0, -half * 0.5);
      ctx.lineTo(-half * 0.6, half * 0.4);
      ctx.lineTo(half * 0.6, half * 0.4);
      ctx.closePath();
      ctx.lineWidth = 1.5;
      ctx.strokeStyle = color;
      ctx.stroke();
      break;

    case 'check':
      ctx.beginPath();
      ctx.moveTo(-half * 0.6, 0);
      ctx.lineTo(-half * 0.1, half * 0.5);
      ctx.lineTo(half * 0.7, -half * 0.4);
      ctx.lineWidth = options.lineWidth || 3;
      ctx.strokeStyle = color;
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      ctx.stroke();
      break;

    case 'trend':
      drawArrow(ctx, -half * 0.6, half * 0.5, half * 0.6, -half * 0.5, 1.0, color, 2.5, 6);
      break;

    default:
      drawCircle(ctx, 0, 0, half * 0.6, color);
      break;
  }

  ctx.restore();
}

module.exports = {
  drawRoundedRect,
  drawCircle,
  drawPolygon,
  drawAnimatedLine,
  drawGrid,
  drawRing,
  drawArrow,
  drawCard,
  drawIcon
};
