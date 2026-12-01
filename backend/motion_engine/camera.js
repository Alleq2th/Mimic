/**
 * 2D Camera and Parallax Layering Engine.
 */

const { lerp, easeInOutCubic } = require('./easing');

class Camera2D {
  constructor(options = {}) {
    this.startZoom = options.startZoom || 1.0;
    this.endZoom = options.endZoom || 1.05; // Subtle cinematic push-in
    this.panX = options.panX || 0;
    this.panY = options.panY || 0;
  }

  applyTransform(ctx, width, height, progress, parallaxFactor = 1.0) {
    const p = easeInOutCubic(progress);
    const zoom = lerp(this.startZoom, this.endZoom, p);
    const offsetX = this.panX * p * parallaxFactor;
    const offsetY = this.panY * p * parallaxFactor;

    ctx.translate(width / 2, height / 2);
    ctx.scale(zoom, zoom);
    ctx.translate(-width / 2 + offsetX, -height / 2 + offsetY);
  }
}

module.exports = {
  Camera2D
};
