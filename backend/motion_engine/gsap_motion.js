/**
 * Deterministic GSAP-driven scene timelines for Mimic's Canvas renderer.
 *
 * Timelines are paused, scene-local, sampled explicitly by render time, and
 * disposed after a render job. No GSAP ticker drives the Canvas frames.
 */
'use strict';

const { gsap } = require('gsap');
const { clamp } = require('./easing');

const PROPERTY_MAP = {
  position: ['x', 'y'],
  scale: ['scale'],
  rotation: ['rotation'],
  opacity: ['opacity']
};
const CAMERA_PROPERTY_MAP = {
  position: ['pan_x', 'pan_y'],
  pan: ['pan_x', 'pan_y'],
  pan_x: ['pan_x'],
  pan_y: ['pan_y'],
  zoom: ['zoom'],
  scale: ['zoom']
};
const DIRECT_PROPERTIES = new Set(['x', 'y', 'scale', 'rotation', 'opacity']);
const EASE_ALIASES = {
  linear: 'none',
  easeinquad: 'power1.in', easeoutquad: 'power1.out', easeinoutquad: 'power1.inOut',
  easeincubic: 'power2.in', easeoutcubic: 'power2.out', easeinoutcubic: 'power2.inOut',
  easeoutexpo: 'expo.out', easeoutback: 'back.out(1.7)', spring: 'back.out(1.7)',
  springin: 'back.out(1.7)', easeinout: 'power2.inOut'
};
const MAX_SCENE_SECONDS = 3600;

function finite(value, fallback) {
  if (value === null || value === undefined || value === '') return fallback;
  const number = Number(value);
  return Number.isFinite(number) ? number : fallback;
}

function normalizeEase(ease, warnings, context) {
  const raw = typeof ease === 'string' && ease.trim() ? ease.trim() : 'power2.inOut';
  const compact = raw.toLowerCase().replace(/[-_]/g, '');
  const candidate = EASE_ALIASES[compact] || raw;
  if (typeof gsap.parseEase(candidate) === 'function') return candidate;
  warnings.push(`${context}: unsupported GSAP ease '${raw}', defaulted to 'power2.inOut'`);
  return 'power2.inOut';
}

function initialState(entity, isCamera = false) {
  if (isCamera) {
    const startZoom = finite(entity.zoom, 1);
    return {
      zoom: startZoom,
      pan_x: finite(entity.pan_x, 0),
      pan_y: finite(entity.pan_y, 0)
    };
  }
  return {
    x: finite(entity.position_x, 0.5),
    y: finite(entity.position_y, 0.5),
    scale: finite(entity.scale, 1),
    rotation: finite(entity.rotation, 0),
    opacity: clamp(finite(entity.opacity, 1), 0, 1)
  };
}

function toPropertyValues(property, value, allowed) {
  const keys = allowed[property] || (DIRECT_PROPERTIES.has(property) ? [property] : null);
  if (!keys) return null;
  if (property === 'position' || property === 'pan') {
    if (Array.isArray(value)) {
      return { [keys[0]]: finite(value[0], 0), [keys[1]]: finite(value[1], 0) };
    }
    if (value && typeof value === 'object') {
      const xKey = keys[0];
      const yKey = keys[1];
      return { [xKey]: finite(value[xKey] ?? value.x ?? value.pan_x, 0), [yKey]: finite(value[yKey] ?? value.y ?? value.pan_y, 0) };
    }
    return null;
  }
  if (keys.length === 2) {
    if (Array.isArray(value)) return { [keys[0]]: finite(value[0], 0), [keys[1]]: finite(value[1], 0) };
    if (value && typeof value === 'object') return { [keys[0]]: finite(value.x ?? value[keys[0]], 0), [keys[1]]: finite(value.y ?? value[keys[1]], 0) };
    return null;
  }
  const number = finite(value, NaN);
  return Number.isFinite(number) ? { [keys[0]]: number } : null;
}

function propertyNames(property, allowed) {
  return allowed[property] || (DIRECT_PROPERTIES.has(property) ? [property] : null);
}

function trackDuration(track, sceneDuration) {
  const start = Math.max(0, finite(track.start_time, 0));
  const requestedEnd = track.end_time !== undefined && track.end_time !== null ? finite(track.end_time, NaN) : NaN;
  const duration = track.duration !== undefined && track.duration !== null ? finite(track.duration, NaN) : NaN;
  const end = Number.isFinite(requestedEnd) ? requestedEnd : (Number.isFinite(duration) ? start + duration : sceneDuration);
  return Math.max(0.001, Math.min(sceneDuration, end) - start);
}

function addFromTo(timeline, target, property, track, allowed, startOffset, sceneDuration, warnings, context) {
  const names = propertyNames(property, allowed);
  if (!names) {
    warnings.push(`${context}: unsupported animation property '${property}'`);
    return;
  }
  const start = Math.max(0, finite(track.start_time, 0)) + startOffset;
  const duration = Math.min(MAX_SCENE_SECONDS, trackDuration(track, sceneDuration));
  const baseValues = Object.fromEntries(names.map((name) => [name, finite(target[name], name === 'scale' || name === 'zoom' || name === 'opacity' ? 1 : 0)]));
  const pairDefault = [baseValues[names[0]], baseValues[names[1]]];
  const defaultValue = names.length === 2 ? pairDefault : baseValues[names[0]];
  const fromValue = track.from ?? track.start_value ?? defaultValue;
  const toValue = track.to ?? track.end_value ?? defaultValue;
  const fromVars = toPropertyValues(property, fromValue, allowed);
  const toVars = toPropertyValues(property, toValue, allowed);
  if (!fromVars || !toVars) {
    warnings.push(`${context}: invalid from/to values for '${property}'`);
    return;
  }
  Object.assign(target, fromVars);
  timeline.fromTo(target, fromVars, {
    ...toVars,
    duration,
    ease: normalizeEase(track.ease || track.easing, warnings, context),
    immediateRender: false,
    overwrite: false
  }, start);
}

function addKeyframes(timeline, target, property, track, allowed, startOffset, sceneDuration, warnings, context) {
  const names = propertyNames(property, allowed);
  if (!names) {
    warnings.push(`${context}: unsupported animation property '${property}'`);
    return;
  }
  const frames = Array.isArray(track.keyframes) ? track.keyframes.filter((frame) => frame && Number.isFinite(Number(frame.time))) : [];
  if (frames.length < 2) {
    warnings.push(`${context}: '${property}' needs at least two valid keyframes`);
    return;
  }
  const sorted = [...frames].sort((a, b) => Number(a.time) - Number(b.time));
  const duration = trackDuration(track, sceneDuration);
  const maxTime = Math.max(...sorted.map((frame) => Number(frame.time)));
  const normalized = maxTime <= 1 && duration > 1;
  const scaleTime = normalized ? duration : 1;
  const start = Math.max(0, finite(track.start_time, 0)) + startOffset;
  let previous = null;
  for (const [index, frame] of sorted.entries()) {
    const time = Math.max(0, Math.min(duration, Number(frame.time) * scaleTime));
    const values = toPropertyValues(property, frame.value, allowed);
    if (!values) {
      warnings.push(`${context}: invalid keyframe value for '${property}' at ${frame.time}`);
      continue;
    }
    if (!previous) Object.assign(target, values);
    if (previous && time > previous.time) {
      timeline.fromTo(target, previous.values, {
        ...values,
        duration: time - previous.time,
        ease: normalizeEase(previous.ease || track.ease || track.easing, warnings, context),
        immediateRender: false,
        overwrite: false
      }, start + previous.time);
    } else if (index === 0) {
      timeline.set(target, values, start + time);
    }
    previous = { time, values, ease: frame.ease || frame.easing };
  }
}

function catmullRom(points, progress) {
  const t = clamp(progress, 0, 1);
  const scaled = t * (points.length - 1);
  const index = Math.min(points.length - 2, Math.floor(scaled));
  const local = scaled - index;
  const p0 = points[Math.max(0, index - 1)];
  const p1 = points[index];
  const p2 = points[index + 1];
  const p3 = points[Math.min(points.length - 1, index + 2)];
  const interpolate = (axis) => 0.5 * ((2 * p1[axis]) + (-p0[axis] + p2[axis]) * local + (2 * p0[axis] - 5 * p1[axis] + 4 * p2[axis] - p3[axis]) * local ** 2 + (-p0[axis] + 3 * p1[axis] - 3 * p2[axis] + p3[axis]) * local ** 3);
  return [interpolate(0), interpolate(1)];
}

function addMotionPath(timeline, target, config, startOffset, sceneDuration, warnings, context) {
  const rawPoints = Array.isArray(config) ? config : config && config.points;
  if (!Array.isArray(rawPoints) || rawPoints.length < 2) {
    warnings.push(`${context}: motion_path needs at least two points`);
    return null;
  }
  const points = rawPoints.map((point) => Array.isArray(point)
    ? [finite(point[0], NaN), finite(point[1], NaN)]
    : [finite(point && (point.x ?? point.position_x), NaN), finite(point && (point.y ?? point.position_y), NaN)]);
  if (points.some(([x, y]) => !Number.isFinite(x) || !Number.isFinite(y))) {
    warnings.push(`${context}: motion_path contains an invalid point`);
    return null;
  }
  const start = Math.max(0, finite(config.start_time, 0)) + startOffset;
  const duration = Math.min(MAX_SCENE_SECONDS, Math.max(0.001, finite(config.duration, sceneDuration)));
  target.pathProgress = 0;
  timeline.fromTo(target, { pathProgress: 0 }, {
    pathProgress: 1,
    duration,
    ease: normalizeEase(config.ease || config.easing, warnings, context),
    immediateRender: false,
    overwrite: false
  }, start);
  return points;
}

function addSequence(timeline, target, sequence, allowed, startOffset, sceneDuration, warnings, context) {
  if (!Array.isArray(sequence)) return;
  sequence.forEach((step, index) => {
    if (!step || typeof step !== 'object' || !step.to || typeof step.to !== 'object') {
      warnings.push(`${context}: timeline step ${index} requires a 'to' object`);
      return;
    }
    const vars = {};
    for (const [property, value] of Object.entries(step.to)) {
      const mapped = toPropertyValues(property, value, allowed);
      if (!mapped) {
        warnings.push(`${context}: unsupported timeline property '${property}'`);
        continue;
      }
      Object.assign(vars, mapped);
    }
    if (!Object.keys(vars).length) return;
    const at = Math.max(0, finite(step.at ?? step.start_time, 0)) + startOffset;
    const duration = Math.max(0.001, Math.min(sceneDuration, finite(step.duration, 0.4)));
    if (step.from && typeof step.from === 'object') {
      const fromVars = {};
      for (const [property, value] of Object.entries(step.from)) {
        const mapped = toPropertyValues(property, value, allowed);
        if (mapped) Object.assign(fromVars, mapped);
        else warnings.push(`${context}: unsupported timeline 'from' property '${property}'`);
      }
      timeline.fromTo(target, fromVars, { ...vars, duration, ease: normalizeEase(step.ease || step.easing, warnings, context), immediateRender: false, overwrite: false }, at);
    } else {
      timeline.to(target, { ...vars, duration, ease: normalizeEase(step.ease || step.easing, warnings, context), overwrite: false }, at);
    }
  });
}

function addEntityAnimations(timeline, entity, target, index, stagger, duration, warnings, entityStates, context) {
  const animations = entity.animations || entity.animation_tracks || {};
  const requestedStagger = finite(animations.stagger, stagger);
  if (requestedStagger < 0 || requestedStagger > 5) {
    warnings.push(`${context}: stagger must be between 0 and 5 seconds; value was clamped`);
  }
  const localStagger = Math.max(0, Math.min(5, requestedStagger));
  const order = Math.max(0, finite(entity.order, index));
  const offset = localStagger * order;
  if (offset > 0) {
    timeline.fromTo(target, { opacity: 0 }, {
      opacity: clamp(finite(entity.opacity, 1), 0, 1),
      duration: Math.min(0.35, duration),
      ease: 'power2.out',
      immediateRender: false,
      overwrite: false
    }, offset);
  }
  const known = new Set(['position', 'scale', 'rotation', 'opacity', 'stagger', 'timeline', 'motion_path']);
  for (const [property, track] of Object.entries(animations)) {
    if (!known.has(property)) {
      warnings.push(`${context}: unsupported animation instruction '${property}'`);
      continue;
    }
    if (['position', 'scale', 'rotation', 'opacity'].includes(property) && (!track || typeof track !== 'object' || Array.isArray(track))) {
      warnings.push(`${context}: animation '${property}' must be an object`);
    }
    if (track && typeof track === 'object' && Number(track.start_time) < 0) {
      warnings.push(`${context}: negative start_time for '${property}' was clamped to 0`);
    }
  }
  for (const property of ['position', 'scale', 'rotation', 'opacity']) {
    const track = animations[property];
    if (!track) continue;
    if (Array.isArray(track.keyframes)) addKeyframes(timeline, target, property, track, PROPERTY_MAP, offset, duration, warnings, context);
    else addFromTo(timeline, target, property, track, PROPERTY_MAP, offset, duration, warnings, context);
  }
  if (animations.motion_path !== undefined) {
    const path = addMotionPath(timeline, target, animations.motion_path, offset, duration, warnings, context);
    if (path) entityStates.set(entity, { target, path });
  }
  addSequence(timeline, target, animations.timeline, PROPERTY_MAP, offset, duration, warnings, context);
  const shorthand = [
    ['position', entity.end_position_x !== undefined || entity.end_position_y !== undefined, [finite(entity.position_x, 0.5), finite(entity.position_y, 0.5)], [finite(entity.end_position_x, finite(entity.position_x, 0.5)), finite(entity.end_position_y, finite(entity.position_y, 0.5))]],
    ['scale', entity.end_scale !== undefined, finite(entity.scale, 1), finite(entity.end_scale, 1)],
    ['rotation', entity.end_rotation !== undefined, finite(entity.rotation, 0), finite(entity.end_rotation, 0)],
    ['opacity', entity.end_opacity !== undefined, finite(entity.opacity, 1), finite(entity.end_opacity, 1)]
  ];
  for (const [property, enabled, from, to] of shorthand) {
    if (enabled && animations[property] === undefined) {
      addFromTo(timeline, target, property, {
        from, to, start_time: finite(entity.start_time, 0),
        duration: finite(entity.duration, duration),
        ease: entity.easing || 'power2.inOut'
      }, PROPERTY_MAP, offset, duration, warnings, context);
    }
  }
}

class GSAPSceneTimeline {
  constructor(scene, duration) {
    this.scene = scene || {};
    this.duration = Math.max(0.5, Math.min(MAX_SCENE_SECONDS, finite(duration, 0.5)));
    this.timeline = gsap.timeline({ paused: true, smoothChildTiming: false, autoRemoveChildren: false });
    this.entityStates = new WeakMap();
    this.cameraState = initialState(this.scene.camera || {}, true);
    this.transitionState = { inProgress: 1, outProgress: 1 };
    this.warnings = [];
    this.disposed = false;

    const stagger = finite(this.scene.animation && this.scene.animation.stagger, 0);
    if (stagger < 0 || stagger > 5) {
      this.warnings.push('scene animation stagger must be between 0 and 5 seconds; value was clamped');
    }
    for (const [index, entity] of (this.scene.objects || []).entries()) {
      const state = initialState(entity);
      this.entityStates.set(entity, { target: state, path: null });
      addEntityAnimations(this.timeline, entity, state, index, stagger, this.duration, this.warnings, this.entityStates, `object '${entity.object_id || index}'`);
    }
    for (const [index, entity] of (this.scene.typography || []).entries()) {
      const state = initialState(entity);
      this.entityStates.set(entity, { target: state, path: null });
      addEntityAnimations(this.timeline, entity, state, index, stagger, this.duration, this.warnings, this.entityStates, `typography[${index}]`);
    }
    this.addCameraTimeline();
    this.addTransitionTimeline();
  }

  addCameraTimeline() {
    const camera = this.scene.camera || {};
    const endZoom = finite(camera.end_zoom, this.cameraState.zoom * 1.04);
    const endPanX = finite(camera.end_pan_x, this.cameraState.pan_x);
    const endPanY = finite(camera.end_pan_y, this.cameraState.pan_y);
    const cameraAnimations = camera.animations || {};
    const customPan = Boolean(cameraAnimations.position || cameraAnimations.pan);
    const fromVars = {};
    const toVars = {};
    if (!cameraAnimations.zoom && !cameraAnimations.scale) {
      fromVars.zoom = this.cameraState.zoom;
      toVars.zoom = endZoom;
    }
    if (!customPan && !cameraAnimations.pan_x) {
      fromVars.pan_x = this.cameraState.pan_x;
      toVars.pan_x = endPanX;
    }
    if (!customPan && !cameraAnimations.pan_y) {
      fromVars.pan_y = this.cameraState.pan_y;
      toVars.pan_y = endPanY;
    }
    if (Object.keys(toVars).length) {
      this.timeline.fromTo(this.cameraState, fromVars, {
        ...toVars, duration: this.duration,
        ease: normalizeEase(camera.easing || 'power2.inOut', this.warnings, 'camera'), immediateRender: false
      }, 0);
    }
    for (const [property, track] of Object.entries(cameraAnimations)) {
      if (!['position', 'pan', 'pan_x', 'pan_y', 'zoom', 'scale'].includes(property)) {
        this.warnings.push(`camera: unsupported animation instruction '${property}'`);
        continue;
      }
      if (Array.isArray(track && track.keyframes)) addKeyframes(this.timeline, this.cameraState, property, track, CAMERA_PROPERTY_MAP, 0, this.duration, this.warnings, 'camera');
      else if (track && typeof track === 'object') addFromTo(this.timeline, this.cameraState, property, track, CAMERA_PROPERTY_MAP, 0, this.duration, this.warnings, 'camera');
    }
  }

  addTransitionTimeline() {
    const transition = (this.scene.transitions && this.scene.transitions.duration) || 0.35;
    const transitionDuration = Math.max(0.001, Math.min(this.duration / 2, finite(transition, 0.35)));
    this.transitionState.inProgress = 0;
    this.transitionState.outProgress = 1;
    this.timeline.fromTo(this.transitionState, { inProgress: 0 }, {
      inProgress: 1, duration: transitionDuration, ease: 'power2.inOut', immediateRender: false
    }, 0);
    this.timeline.fromTo(this.transitionState, { outProgress: 1 }, {
      outProgress: 0, duration: transitionDuration, ease: 'power2.inOut', immediateRender: false
    }, Math.max(0, this.duration - transitionDuration));
  }

  sample(timeSeconds) {
    if (this.disposed) throw new Error('Cannot sample a disposed GSAP scene timeline');
    const time = clamp(finite(timeSeconds, 0), 0, this.duration);
    this.timeline.time(time, false);
    for (const entity of [...(this.scene.objects || []), ...(this.scene.typography || [])]) {
      const state = this.entityStates.get(entity);
      if (state && state.path) {
        const [x, y] = catmullRom(state.path, state.target.pathProgress || 0);
        state.target.x = x;
        state.target.y = y;
      }
    }
    return this;
  }

  stateFor(entity) {
    const state = this.entityStates.get(entity);
    return state ? state.target : null;
  }

  cameraForRender() {
    return { ...this.cameraState };
  }

  transitionsForRender() {
    return { ...this.transitionState };
  }

  dispose() {
    if (this.disposed) return;
    this.disposed = true;
    this.timeline.kill();
    this.timeline.clear();
    this.entityStates = new WeakMap();
  }
}

function createSceneTimeline(scene, duration) {
  return new GSAPSceneTimeline(scene, duration);
}

module.exports = {
  GSAPSceneTimeline,
  createSceneTimeline,
  normalizeEase,
  catmullRom,
  gsap
};
