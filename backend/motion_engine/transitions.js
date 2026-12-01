/**
 * Scene transitions and masking transforms.
 */

const { clamp, easeInOutCubic, easeOutCubic } = require('./easing');

function applySceneTransitionIn(ctx, width, height, t, transitionType = 'fade', duration = 0.4, easedProgress = null) {
  if (t >= duration) return;
  const progress = clamp(t / duration, 0, 1);
  const curved = easedProgress === null ? easeInOutCubic(progress) : clamp(easedProgress, 0, 1);

  switch ((transitionType || '').toLowerCase()) {
    case 'slide_left':
      ctx.translate((1 - curved) * width, 0);
      break;
    case 'slide_right':
      ctx.translate(-(1 - curved) * width, 0);
      break;
    case 'slide_up':
      ctx.translate(0, (1 - curved) * height);
      break;
    case 'slide_down':
      ctx.translate(0, -(1 - curved) * height);
      break;
    case 'zoom':
    case 'scale': {
      const s = 0.85 + 0.15 * curved;
      ctx.translate(width / 2, height / 2);
      ctx.scale(s, s);
      ctx.translate(-width / 2, -height / 2);
      ctx.globalAlpha *= curved;
      break;
    }
    case 'wipe': {
      ctx.beginPath();
      ctx.rect(0, 0, width * curved, height);
      ctx.clip();
      break;
    }
    case 'mask_circle': {
      const maxR = Math.hypot(width, height) / 2;
      ctx.beginPath();
      ctx.arc(width / 2, height / 2, maxR * curved, 0, Math.PI * 2);
      ctx.clip();
      break;
    }
    case 'fade':
    default:
      ctx.globalAlpha *= curved;
      break;
  }
}

function applySceneTransitionOut(ctx, width, height, remainingTime, transitionType = 'fade', duration = 0.4, easedProgress = null) {
  if (remainingTime >= duration) return;
  const progress = clamp(remainingTime / duration, 0, 1);
  const curved = easedProgress === null ? easeInOutCubic(progress) : clamp(easedProgress, 0, 1);

  switch ((transitionType || '').toLowerCase()) {
    case 'slide_left':
      ctx.translate(-(1 - curved) * width, 0);
      break;
    case 'slide_right':
      ctx.translate((1 - curved) * width, 0);
      break;
    case 'zoom':
    case 'scale': {
      const s = 1.0 + (1 - curved) * 0.15;
      ctx.translate(width / 2, height / 2);
      ctx.scale(s, s);
      ctx.translate(-width / 2, -height / 2);
      ctx.globalAlpha *= curved;
      break;
    }
    case 'fade':
    default:
      ctx.globalAlpha *= curved;
      break;
  }
}

module.exports = {
  applySceneTransitionIn,
  applySceneTransitionOut
};
