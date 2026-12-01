/**
 * Independent Multi-Track Animation Evaluator (Task 04.2.1).
 * Supports independently timed Position, Scale, Rotation, and Opacity tracks
 * with start_time, end_time, duration, easing, and keyframe interpolation.
 */

const {
  clamp,
  lerp,
  getEasing,
  easeInQuad,
  easeOutQuad,
  easeInOutQuad,
  easeInCubic,
  easeOutCubic,
  easeInOutCubic,
  easeOutExpo,
  easeOutBack,
  linear
} = require('./easing');

/**
 * Maps string easing names to interpolation functions.
 */
function resolveEasing(name) {
  if (!name) return easeInOutCubic;
  if (typeof name === 'function') return name;

  const n = String(name).toLowerCase().replace(/[-_]/g, '');
  switch (n) {
    case 'linear':
      return linear;
    case 'easeinquad':
      return easeInQuad;
    case 'easeoutquad':
      return easeOutQuad;
    case 'easeinoutquad':
      return easeInOutQuad;
    case 'easeincubic':
      return easeInCubic;
    case 'easeoutcubic':
      return easeOutCubic;
    case 'easeinoutcubic':
      return easeInOutCubic;
    case 'easeoutexpo':
      return easeOutExpo;
    case 'easeoutback':
    case 'springin':
    case 'spring':
      return easeOutBack;
    default:
      return getEasing(name) || easeInOutCubic;
  }
}

/**
 * Interpolates keyframe sequences.
 * Keyframe format: { time: number (seconds or normalized 0-1), value: number | [x, y], easing?: string }
 */
function interpolateKeyframes(keyframes, trackTime, defaultEasing = 'easeInOutCubic', isNormalized = false) {
  if (!keyframes || keyframes.length === 0) return null;
  if (keyframes.length === 1) return keyframes[0].value;

  // Sort keyframes ascending by time
  const sorted = [...keyframes].sort((a, b) => a.time - b.time);

  // Clamping outside bounds
  if (trackTime <= sorted[0].time) return sorted[0].value;
  if (trackTime >= sorted[sorted.length - 1].time) return sorted[sorted.length - 1].value;

  // Find surrounding interval
  for (let i = 0; i < sorted.length - 1; i++) {
    const k1 = sorted[i];
    const k2 = sorted[i + 1];
    if (trackTime >= k1.time && trackTime <= k2.time) {
      const segSpan = Math.max(0.00001, k2.time - k1.time);
      const segProgress = clamp((trackTime - k1.time) / segSpan, 0, 1);
      const easingFn = resolveEasing(k1.easing || defaultEasing);
      const easedT = easingFn(segProgress);

      return interpolateValues(k1.value, k2.value, easedT);
    }
  }

  return sorted[sorted.length - 1].value;
}

/**
 * Interpolates scalars, 2D arrays, or 2D objects.
 */
function interpolateValues(v1, v2, t) {
  if (typeof v1 === 'number' && typeof v2 === 'number') {
    return lerp(v1, v2, t);
  }
  if (Array.isArray(v1) && Array.isArray(v2)) {
    return [
      lerp(v1[0], v2[0], t),
      lerp(v1[1] !== undefined ? v1[1] : v1[0], v2[1] !== undefined ? v2[1] : v2[0], t)
    ];
  }
  if (typeof v1 === 'object' && typeof v2 === 'object' && v1 !== null && v2 !== null) {
    return {
      x: lerp(v1.x || 0, v2.x || 0, t),
      y: lerp(v1.y || 0, v2.y || 0, t)
    };
  }
  return t < 0.5 ? v1 : v2;
}

/**
 * Evaluates a single animation track (position, scale, rotation, or opacity).
 */
function evaluateTrack(track, sceneTime, sceneDuration, baseValue) {
  if (!track || typeof track !== 'object') return baseValue;

  const startTime = track.start_time !== undefined ? Number(track.start_time) : 0;
  let endTime;
  if (track.end_time !== undefined) {
    endTime = Number(track.end_time);
  } else if (track.duration !== undefined) {
    endTime = startTime + Number(track.duration);
  } else {
    endTime = sceneDuration;
  }

  const duration = Math.max(0.0001, endTime - startTime);
  const easingFn = resolveEasing(track.easing || 'easeInOutCubic');

  // Keyframe track
  if (Array.isArray(track.keyframes) && track.keyframes.length > 0) {
    // Check if keyframe times are normalized (<= 1.0) or absolute seconds
    const maxKTime = Math.max(...track.keyframes.map((k) => k.time));
    const isNormalized = maxKTime <= 1.0 && duration > 1.0;

    let evalTime;
    if (isNormalized) {
      evalTime = clamp((sceneTime - startTime) / duration, 0, 1);
    } else {
      evalTime = sceneTime - startTime;
    }

    return interpolateKeyframes(track.keyframes, evalTime, track.easing, isNormalized);
  }

  // From -> To track
  const fromVal = track.from !== undefined ? track.from : (track.start_value !== undefined ? track.start_value : baseValue);
  const toVal = track.to !== undefined ? track.to : (track.end_value !== undefined ? track.end_value : baseValue);

  if (sceneTime <= startTime) {
    return fromVal;
  }
  if (sceneTime >= endTime) {
    return toVal;
  }

  const progress = clamp((sceneTime - startTime) / duration, 0, 1);
  const easedT = easingFn(progress);

  return interpolateValues(fromVal, toVal, easedT);
}

/**
 * Master evaluator for all independent tracks of an entity (SceneObject or SceneTypography).
 *
 * @param {Object} entity The scene object or typography definition
 * @param {number} sceneTime Current scene elapsed time in seconds
 * @param {number} sceneDuration Total scene duration in seconds
 * @returns {{ x: number, y: number, scale: number, rotation: number, opacity: number }}
 */
function evaluateAnimationTracks(entity, sceneTime, sceneDuration) {
  const basePos = [
    entity.position_x !== undefined ? Number(entity.position_x) : 0.5,
    entity.position_y !== undefined ? Number(entity.position_y) : 0.5
  ];
  const baseScale = entity.scale !== undefined ? Number(entity.scale) : 1.0;
  const baseRotation = entity.rotation !== undefined ? Number(entity.rotation) : 0.0;
  const baseOpacity = entity.opacity !== undefined ? Number(entity.opacity) : 1.0;

  const tracks = entity.animations || entity.animation_tracks || {};

  // 1. Position Track
  let currentPos = basePos;
  if (tracks.position) {
    const rawPos = evaluateTrack(tracks.position, sceneTime, sceneDuration, basePos);
    if (Array.isArray(rawPos)) {
      currentPos = rawPos;
    } else if (typeof rawPos === 'object' && rawPos !== null) {
      currentPos = [rawPos.x !== undefined ? rawPos.x : basePos[0], rawPos.y !== undefined ? rawPos.y : basePos[1]];
    }
  } else if (entity.end_position_x !== undefined || entity.end_position_y !== undefined) {
    // Shorthand position animation
    const toPos = [
      entity.end_position_x !== undefined ? Number(entity.end_position_x) : basePos[0],
      entity.end_position_y !== undefined ? Number(entity.end_position_y) : basePos[1]
    ];
    currentPos = evaluateTrack({
      start_time: entity.start_time || 0,
      duration: entity.duration || sceneDuration,
      easing: entity.easing || 'easeInOutCubic',
      from: basePos,
      to: toPos
    }, sceneTime, sceneDuration, basePos);
  }

  // 2. Scale Track
  let currentScale = baseScale;
  if (tracks.scale) {
    currentScale = evaluateTrack(tracks.scale, sceneTime, sceneDuration, baseScale);
  } else if (entity.end_scale !== undefined) {
    currentScale = evaluateTrack({
      start_time: entity.start_time || 0,
      duration: entity.duration || sceneDuration,
      easing: entity.easing || 'easeInOutCubic',
      from: baseScale,
      to: Number(entity.end_scale)
    }, sceneTime, sceneDuration, baseScale);
  }

  // 3. Rotation Track
  let currentRotation = baseRotation;
  if (tracks.rotation) {
    currentRotation = evaluateTrack(tracks.rotation, sceneTime, sceneDuration, baseRotation);
  } else if (entity.end_rotation !== undefined) {
    currentRotation = evaluateTrack({
      start_time: entity.start_time || 0,
      duration: entity.duration || sceneDuration,
      easing: entity.easing || 'easeInOutCubic',
      from: baseRotation,
      to: Number(entity.end_rotation)
    }, sceneTime, sceneDuration, baseRotation);
  }

  // 4. Opacity Track
  let currentOpacity = baseOpacity;
  if (tracks.opacity) {
    currentOpacity = evaluateTrack(tracks.opacity, sceneTime, sceneDuration, baseOpacity);
  } else if (entity.end_opacity !== undefined) {
    currentOpacity = evaluateTrack({
      start_time: entity.start_time || 0,
      duration: entity.duration || sceneDuration,
      easing: entity.easing || 'easeInOutCubic',
      from: baseOpacity,
      to: Number(entity.end_opacity)
    }, sceneTime, sceneDuration, baseOpacity);
  }

  return {
    x: Array.isArray(currentPos) ? currentPos[0] : basePos[0],
    y: Array.isArray(currentPos) ? currentPos[1] : basePos[1],
    scale: typeof currentScale === 'number' ? currentScale : baseScale,
    rotation: typeof currentRotation === 'number' ? currentRotation : baseRotation,
    opacity: clamp(typeof currentOpacity === 'number' ? currentOpacity : baseOpacity, 0, 1)
  };
}

module.exports = {
  resolveEasing,
  interpolateKeyframes,
  evaluateTrack,
  evaluateAnimationTracks
};
