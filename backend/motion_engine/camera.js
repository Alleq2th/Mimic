/**
 * 2D Camera and 2.5D Parallax Layering Engine (Task 04.2).
 * Provides frame-accurate camera movement, zoom, pan, and depth-based parallax.
 */

const { lerp, easeInOutCubic } = require('./easing');

class Camera2D {
  constructor(options = {}) {
    this.startZoom = options.startZoom !== undefined ? options.startZoom : (options.zoom || 1.0);
    this.endZoom = options.endZoom !== undefined ? options.endZoom : (this.startZoom * 1.04);
    this.panX = options.panX || 0;
    this.endPanX = options.endPanX !== undefined ? options.endPanX : this.panX;
    this.panY = options.panY || 0;
    this.endPanY = options.endPanY !== undefined ? options.endPanY : this.panY;
    this.parallaxEnabled = options.parallaxEnabled !== false;
  }

  /**
   * Applies the camera transform to the canvas context for a specific layer depth.
   * @param {CanvasRenderingContext2D} ctx
   * @param {number} width
   * @param {number} height
   * @param {number} progress Normalized scene progress (0 to 1)
   * @param {number} depth Parallax depth: 0 = overlay/fixed, 0.3-0.5 = background, 1.0 = middleground, 1.2-1.5 = foreground
   */
  applyTransform(ctx, width, height, progress, depth = 1.0) {
    if (depth === 0) {
      // Fixed overlay layer - no camera pan or zoom
      return;
    }

    const p = easeInOutCubic(progress);
    const baseZoom = lerp(this.startZoom, this.endZoom, p);
    const basePanX = lerp(this.panX, this.endPanX, p);
    const basePanY = lerp(this.panY, this.endPanY, p);

    // Parallax depth calculation:
    // Background (depth < 1) moves slower and scales less.
    // Foreground (depth > 1) moves faster and scales more.
    const depthFactor = this.parallaxEnabled ? Math.max(0.1, depth) : 1.0;
    const layerZoom = 1.0 + (baseZoom - 1.0) * depthFactor;
    const offsetX = basePanX * depthFactor;
    const offsetY = basePanY * depthFactor;

    ctx.translate(width / 2, height / 2);
    ctx.scale(layerZoom, layerZoom);
    ctx.translate(-width / 2 + offsetX, -height / 2 + offsetY);
  }
}

module.exports = {
  Camera2D
};
