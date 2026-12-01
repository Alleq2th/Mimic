'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { createCanvas } = require('@napi-rs/canvas');
const { createSceneTimeline } = require('./gsap_motion');
const { renderSceneFrame } = require('./scene_renderer');

function baseScene(overrides = {}) {
  return {
    duration: 3,
    camera: { zoom: 1, end_zoom: 1.2, pan_x: 0, end_pan_x: 0.1 },
    transitions: { duration: 0.3, transition_in: 'fade', transition_out: 'fade' },
    animation: { stagger: 0 },
    objects: [],
    typography: [],
    ...overrides
  };
}

test('creates paused scene-local timelines and disposes them safely', () => {
  const scene = baseScene();
  const timeline = createSceneTimeline(scene, 3);
  assert.equal(timeline.timeline.paused(), true);
  timeline.sample(1.25);
  timeline.dispose();
  assert.equal(timeline.disposed, true);
  assert.throws(() => timeline.sample(0.5), /disposed/);
});

test('sequences and overlaps independent property tracks at explicit timestamps', () => {
  const object = {
    object_id: 'card', position_x: 0.1, position_y: 0.2, scale: 1, opacity: 1,
    animations: {
      position: { from: [0.1, 0.2], to: [0.9, 0.8], start_time: 0.5, duration: 1, ease: 'none' },
      opacity: { from: 0, to: 1, start_time: 0, duration: 0.5, ease: 'none' },
      timeline: [{ at: 1, duration: 0.5, to: { rotation: 90 }, ease: 'none' }]
    }
  };
  const timeline = createSceneTimeline(baseScene({ objects: [object] }), 3);
  timeline.sample(0.25);
  assert.equal(timeline.stateFor(object).opacity, 0.5);
  timeline.sample(1);
  assert.ok(Math.abs(timeline.stateFor(object).x - 0.5) < 0.001);
  timeline.sample(1.25);
  assert.ok(Math.abs(timeline.stateFor(object).rotation - 45) < 0.01);
  timeline.dispose();
});

test('retains legacy end-state shorthand and keyframe pre-roll semantics', () => {
  const shorthand = { object_id: 'legacy-shorthand', position_x: 0.1, position_y: 0.2, scale: 1, opacity: 1,
    end_position_x: 0.9, end_scale: 2, end_opacity: 0.2, duration: 2 };
  const keyed = { object_id: 'legacy-keyframes', position_x: 0.1, position_y: 0.2,
    animations: { position: { keyframes: [{ time: 0.2, value: [0.3, 0.4] }, { time: 1, value: [0.8, 0.8] }], duration: 2 } } };
  const timeline = createSceneTimeline(baseScene({ objects: [shorthand, keyed] }), 3);
  timeline.sample(0);
  assert.equal(timeline.stateFor(keyed).x, 0.3);
  timeline.sample(1);
  assert.ok(Math.abs(timeline.stateFor(shorthand).x - 0.5) < 0.01);
  assert.ok(Math.abs(timeline.stateFor(shorthand).scale - 1.5) < 0.01);
  assert.ok(timeline.stateFor(shorthand).opacity < 1);
  timeline.dispose();
});

test('retains the legacy camera end-zoom default when optional values are null', () => {
  const timeline = createSceneTimeline(baseScene({ camera: { zoom: 1, end_zoom: null, end_pan_x: 0.4, end_pan_y: null, animations: { zoom: { from: 1, to: 1.2, duration: 3 } } } }), 3);
  timeline.sample(3);
  assert.ok(Math.abs(timeline.cameraForRender().zoom - 1.2) < 0.001);
  assert.ok(Math.abs(timeline.cameraForRender().pan_x - 0.4) < 0.001);
  timeline.dispose();
});

test('animates typography independently and applies staggered reveal timing', () => {
  const early = { text: 'FIRST', position_x: 0.5, position_y: 0.3, order: 0, opacity: 1,
    animations: { opacity: { from: 0, to: 1, duration: 0.4, ease: 'none' } } };
  const later = { text: 'SECOND', position_x: 0.5, position_y: 0.5, order: 1, opacity: 1,
    animations: { opacity: { from: 0, to: 1, duration: 0.4, ease: 'none' } } };
  const timeline = createSceneTimeline(baseScene({ animation: { stagger: 0.5 }, typography: [early, later] }), 3);
  timeline.sample(0.2);
  assert.ok(timeline.stateFor(early).opacity > timeline.stateFor(later).opacity);
  timeline.sample(0.8);
  assert.ok(timeline.stateFor(later).opacity > 0.5);
  timeline.dispose();
});

test('supports advanced easing and curved motion paths deterministically', () => {
  const object = {
    object_id: 'orb', position_x: 0, position_y: 0, opacity: 1,
    animations: { motion_path: { points: [[0.1, 0.8], [0.5, 0.2], [0.9, 0.8]], duration: 2, ease: 'power3.inOut' } }
  };
  const timeline = createSceneTimeline(baseScene({ objects: [object] }), 3);
  timeline.sample(1);
  const first = { ...timeline.stateFor(object) };
  timeline.sample(0.2);
  timeline.sample(1);
  const repeated = timeline.stateFor(object);
  assert.equal(repeated.x, first.x);
  assert.equal(repeated.y, first.y);
  assert.ok(repeated.x > 0.1 && repeated.x < 0.9);
  assert.ok(repeated.y < 0.8);
  timeline.dispose();
});

test('isolates scenes and warns on unsupported instructions or invalid easing', () => {
  const a = { object_id: 'a', animations: { position: { from: [0, 0], to: [1, 0], duration: 1, ease: 'warp_speed' } } };
  const b = { object_id: 'b', animations: { glitter: { enabled: true }, motion_path: { points: [[0, 0]], duration: 1 } } };
  const timelineA = createSceneTimeline(baseScene({ objects: [a] }), 3);
  const timelineB = createSceneTimeline(baseScene({ objects: [b] }), 3);
  assert.ok(timelineA.warnings.some((warning) => warning.includes('warp_speed')));
  assert.ok(timelineB.warnings.some((warning) => warning.includes('glitter')));
  assert.ok(timelineB.warnings.some((warning) => warning.includes('at least two points')));
  timelineA.sample(1);
  const stateA = timelineA.stateFor(a);
  timelineB.sample(2);
  assert.notEqual(timelineA.stateFor(a), timelineB.stateFor(b));
  assert.equal(stateA.x, timelineA.stateFor(a).x);
  timelineA.dispose();
  timelineB.dispose();
});

test('keeps old plans renderable without a GSAP timeline', () => {
  const canvas = createCanvas(320, 568);
  const ctx = canvas.getContext('2d');
  const scene = baseScene({
    background: { color_hex: '#101820', grid_overlay: false },
    objects: [{ object_id: 'legacy', type: 'shape', shape_type: 'circle', position_x: 0.5, position_y: 0.5, scale: 0.5 }]
  });
  assert.doesNotThrow(() => renderSceneFrame(ctx, 320, 568, scene, 0.5, 3, 0, 1, 0.5));
  assert.ok(ctx.getImageData(0, 0, 320, 568).data.some((value) => value !== 0));
});
