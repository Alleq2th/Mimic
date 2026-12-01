/**
 * Professional animation easing curves for Mimic Motion Canvas Engine.
 */

function clamp(v, min = 0, max = 1) {
  return Math.min(Math.max(v, min), max);
}

function lerp(a, b, t) {
  return a + (b - a) * t;
}

function linear(t) {
  return clamp(t);
}

function easeInQuad(t) {
  t = clamp(t);
  return t * t;
}

function easeOutQuad(t) {
  t = clamp(t);
  return t * (2 - t);
}

function easeInOutQuad(t) {
  t = clamp(t);
  return t < 0.5 ? 2 * t * t : -1 + (4 - 2 * t) * t;
}

function easeInCubic(t) {
  t = clamp(t);
  return t * t * t;
}

function easeOutCubic(t) {
  t = clamp(t);
  return (--t) * t * t + 1;
}

function easeInOutCubic(t) {
  t = clamp(t);
  return t < 0.5 ? 4 * t * t * t : (t - 1) * (2 * t - 2) * (2 * t - 2) + 1;
}

function easeOutExpo(t) {
  t = clamp(t);
  return t === 1 ? 1 : 1 - Math.pow(2, -10 * t);
}

function easeOutBack(t, s = 1.70158) {
  t = clamp(t);
  return (t = t - 1) * t * ((s + 1) * t + s) + 1;
}

function spring(t, damping = 12, mass = 1, stiffness = 100) {
  t = clamp(t);
  if (t === 0) return 0;
  if (t === 1) return 1;
  const omega = Math.sqrt(stiffness / mass);
  const zeta = damping / (2 * Math.sqrt(stiffness * mass));
  const envelope = Math.exp(-zeta * omega * t);
  const oscillation = Math.cos(omega * Math.sqrt(Math.max(0, 1 - zeta * zeta)) * t);
  return 1 - envelope * oscillation;
}

function getEasing(name) {
  switch ((name || '').toLowerCase()) {
    case 'ease_out_cubic':
    case 'easeoutcubic':
      return easeOutCubic;
    case 'ease_in_out_cubic':
    case 'easeinoutcubic':
      return easeInOutCubic;
    case 'ease_out_expo':
    case 'easeoutexpo':
      return easeOutExpo;
    case 'ease_out_back':
    case 'easeoutback':
    case 'spring_in':
    case 'spring':
      return easeOutBack;
    case 'ease_in_out':
    case 'ease_in_out_quad':
    case 'easeinoutquad':
      return easeInOutQuad;
    case 'linear':
      return linear;
    default:
      return easeOutCubic;
  }
}

module.exports = {
  clamp,
  lerp,
  linear,
  easeInQuad,
  easeOutQuad,
  easeInOutQuad,
  easeInCubic,
  easeOutCubic,
  easeInOutCubic,
  easeOutExpo,
  easeOutBack,
  spring,
  getEasing
};
