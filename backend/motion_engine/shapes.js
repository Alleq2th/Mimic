/**
 * 2D vector shapes, diagrams, and compositing primitives.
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
  const r = Math.min(radius, width / 2, height / 2);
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

function drawGrid(ctx, width, height, spacing = 60, color = 'rgba(255, 255, 255, 0.04)', offsetY = 0) {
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

  for (let x = 0; x <= width; x += spacing) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, height);
    ctx.stroke();
  }
  ctx.restore();
}

module.exports = {
  drawRoundedRect,
  drawCircle,
  drawPolygon,
  drawAnimatedLine,
  drawGrid
};
