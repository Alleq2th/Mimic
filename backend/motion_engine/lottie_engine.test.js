'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { createCanvas } = require('@napi-rs/canvas');
const { LottieEngine, resolveAssetPath, validateDotLottieArchive } = require('./lottie_engine');
const { createSceneTimeline } = require('./gsap_motion');
const { renderSceneFrame } = require('./scene_renderer');

const ROOT = path.resolve(__dirname, '../..');
const ASSETS = path.join(ROOT, 'assets', 'lottie');

function pixels(ctx, width, height) {
  return Buffer.from(ctx.getImageData(0, 0, width, height).data);
}
function hash(buf) { return crypto.createHash('sha256').update(buf).digest('hex'); }
function visiblePixels(buf) {
  let count = 0;
  for (let i = 3; i < buf.length; i += 4) if (buf[i] > 0) count++;
  return count;
}

async function readyEngine() {
  const engine = new LottieEngine({ repoRoot: ROOT });
  await engine.loadAsset('lottie-icon-shield');
  return engine;
}

test('loads real Lottie JSON and dotLottie assets into Node Canvas', async () => {
  const engine = new LottieEngine({ repoRoot: ROOT });
  const json = await engine.loadAsset('lottie-icon-shield');
  const zipped = await engine.loadAsset('assets/lottie/icon_shield.lottie');
  assert.ok(json && json.totalFrames >= 30 && json.width > 0);
  assert.ok(zipped && zipped.totalFrames >= 30 && zipped.duration > 0);
  assert.ok(visiblePixels(pixels(json.ctx, json.width, json.height)) > 0);
  engine.dispose();
  assert.equal(engine.cache.size, 0);
  assert.equal(engine.sample({ asset_id: 'lottie-icon-shield' }, 0), null);
});

test('implements the standard deterministic init/play/dispose adapter contract', async () => {
  const engine = new LottieEngine({ repoRoot: ROOT });
  assert.equal(engine.init(), engine);
  assert.equal(engine.play(1.25), 1.25);
  assert.equal(engine.currentTime, 1.25);
  assert.equal(engine.play(-1), 1.25);
  assert.ok(engine.warnings.some((warning) => /Invalid play timestamp/.test(warning)));
  engine.dispose();
  assert.throws(() => engine.play(2), /disposed/);
});

test('samples explicit timestamps deterministically and changes across frames', async () => {
  const engine = await readyEngine();
  const obj = { asset_id: 'lottie-icon-shield', start_time: 0, playback_speed: 1, loop: false };
  const a = engine.sample(obj, 0.2);
  const frameA = hash(pixels(a.ctx, a.width, a.height));
  engine.sample(obj, 1.0);
  const frameB = hash(pixels(a.ctx, a.width, a.height));
  engine.sample(obj, 0.2);
  const frameAAgain = hash(pixels(a.ctx, a.width, a.height));
  assert.notEqual(frameA, frameB, 'different timestamps should render different pixels');
  assert.equal(frameA, frameAAgain, 're-seeking must reproduce the same pixels');
  engine.dispose();
});

test('respects start/end timing, speed, segments, loops, and missing assets', async () => {
  const engine = await readyEngine();
  const base = { asset_id: 'lottie-icon-shield', start_time: 0.5, duration: 1.0, playback_speed: 2, loop: false };
  assert.equal(engine.sample(base, 0.2), null);
  const atStartFrame = engine.sample(base, 0.5).sampledFrame;
  assert.equal(atStartFrame, 0);
  const fastFrame = engine.sample(base, 0.8).sampledFrame;
  assert.ok(fastFrame > atStartFrame);
  assert.ok(engine.sample({ ...base, segment: [5, 25] }, 1.0));
  const looped = engine.sample({ ...base, duration: 4.0, playback_speed: 5, loop: true }, 1.4);
  assert.ok(looped.sampledFrame >= 0 && looped.sampledFrame < looped.totalFrames);
  assert.equal(engine.sample({ ...base, duration: 0.1 }, 1.0), null);
  assert.equal(await engine.loadAsset('not-in-manifest.json'), null);
  assert.ok(engine.warnings.some((warning) => /not registered|not found|local/i.test(warning)));
  engine.dispose();
});

test('caches assets once and rejects path traversal, remote URLs, and non-Lottie files', async () => {
  const engine = new LottieEngine({ repoRoot: ROOT });
  const first = await engine.loadAsset('lottie-icon-shield');
  const second = await engine.loadAsset('lottie-icon-shield');
  assert.equal(first, second);
  assert.equal(engine.cache.size, 1);
  assert.throws(() => resolveAssetPath('../../etc/passwd', ROOT), /not registered|assets\/lottie/);
  assert.throws(() => resolveAssetPath('/etc/passwd', ROOT), /not registered|assets\/lottie/);
  assert.throws(() => resolveAssetPath('https://example.invalid/a.json', ROOT), /Remote/);
  assert.throws(() => resolveAssetPath('assets/kenney/ui/click.wav', ROOT), /not registered|assets\/lottie/);
  engine.dispose();
});

test('renders transparent Lottie over scene background and composes with GSAP motion', async () => {
  const engine = await readyEngine();
  const object = {
    object_id: 'moving-shield', type: 'lottie', asset_id: 'lottie-icon-shield',
    position_x: 0.2, position_y: 0.53, scale: 0.9, opacity: 1, rotation: 0,
    start_time: 0, duration: 2.5, entry_animation: 'none', exit_animation: 'none',
    animation_duration: 0.25, playback_speed: 1, loop: true,
    animations: { position: { from: [0.2, 0.53], to: [0.8, 0.47], start_time: 0, duration: 2.5, ease: 'none' } }
  };
  const scene = {
    duration: 2.5,
    background: { color_hex: '#10182A', gradient_to_hex: '#172A45', grid_overlay: false },
    camera: { zoom: 1, end_zoom: 1, pan_x: 0, end_pan_x: 0, pan_y: 0, end_pan_y: 0, parallax_enabled: false },
    transitions: { transition_in: 'cut', transition_out: 'cut', duration: 0.2 },
    lighting: { key_light: '#34D5FF' },
    objects: [object], typography: [], animation: { stagger: 0 }
  };
  const timeline = createSceneTimeline(scene, scene.duration);
  const canvas = createCanvas(360, 640);
  const ctx = canvas.getContext('2d');
  timeline.sample(0.5);
  renderSceneFrame(ctx, 360, 640, scene, 0.5, scene.duration, 0, 1, 0.5, timeline, engine);
  const early = pixels(ctx, 360, 640);
  assert.ok(visiblePixels(early) > 360 * 640 * 0.9, 'background and transparent vector should composite');
  const earlyHash = hash(early);
  timeline.sample(2.0);
  renderSceneFrame(ctx, 360, 640, scene, 2.0, scene.duration, 0, 1, 2.0, timeline, engine);
  const lateHash = hash(pixels(ctx, 360, 640));
  assert.notEqual(earlyHash, lateHash, 'GSAP-driven position and Lottie frame should change rendered scene');
  timeline.dispose();
  engine.dispose();
});

test('actual scene rendering applies Lottie scale and opacity transforms', async () => {
  const engine = await readyEngine();
  const width = 360, height = 640;
  const sceneFor = (object) => ({
    duration: 3,
    background: { color_hex: '#000000', gradient_to_hex: null, grid_overlay: false },
    camera: { zoom: 1, end_zoom: 1, pan_x: 0, end_pan_x: 0, pan_y: 0, end_pan_y: 0, parallax_enabled: false },
    transitions: { transition_in: 'cut', transition_out: 'cut', duration: 0.05 },
    lighting: { key_light: '#FFFFFF' },
    objects: object ? [object] : [], typography: [], animation: { stagger: 0 }
  });
  const object = {
    object_id: 'scale-opacity-proof', type: 'lottie', asset_id: 'lottie-icon-shield',
    position_x: 0.5, position_y: 0.45, scale: 1, opacity: 1, rotation: 0,
    start_time: 0, duration: 2.8, entry_animation: 'none', exit_animation: 'none',
    animation_duration: 0.1, playback_speed: 1, loop: true
  };
  const render = (candidate) => {
    const canvas = createCanvas(width, height);
    const ctx = canvas.getContext('2d');
    renderSceneFrame(ctx, width, height, sceneFor(candidate), 1.0, 3.0, 0, 1, 1.0, null, engine);
    return pixels(ctx, width, height);
  };
  const base = render(null);
  const invisible = render({ ...object, opacity: 0 });
  const full = render(object);
  const halfAlpha = render({ ...object, opacity: 0.4 });
  const halfScale = render({ ...object, scale: 0.5 });
  const diff = (a, b) => {
    let total = 0, changedPixels = 0;
    for (let i = 0; i < a.length; i += 4) {
      const delta = Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]);
      total += delta;
      if (delta > 0) changedPixels++;
    }
    return { total, changedPixels };
  };
  const fullDiff = diff(base, full);
  assert.equal(diff(base, invisible).total, 0, 'zero opacity should leave the rendered scene unchanged');
  assert.ok(diff(base, halfAlpha).total > 0 && diff(base, halfAlpha).total < fullDiff.total,
    'fractional opacity should reduce the actual Canvas pixel contribution');
  assert.ok(diff(base, halfScale).changedPixels < fullDiff.changedPixels,
    'smaller scale should affect fewer actual Canvas pixels');
  engine.dispose();
});

test('reports unsupported state-machine requests and rejects corrupt JSON', async () => {
  const engine = await readyEngine();
  await engine.preloadPlan({ scenes: [{ objects: [{ type: 'lottie', asset_id: 'lottie-icon-shield', object_id: 'stateful', state_machine: 'play' }] }] });
  assert.ok(engine.warnings.some((warning) => /unsupported feature 'state_machine'/.test(warning)));
  const bad = path.join(ASSETS, 'corrupt.test.json');
  const manifestPath = path.join(ROOT, 'assets', 'manifest.json');
  const originalManifest = fs.readFileSync(manifestPath, 'utf8');
  const badBytes = Buffer.from('{not json');
  fs.writeFileSync(bad, badBytes);
  try {
    const manifest = JSON.parse(originalManifest);
    manifest.assets.push({ id: 'corrupt-lottie-test', asset_type: 'lottie_animation', tags: ['test'],
      file_location: 'assets/lottie/corrupt.test.json', license: 'CC0-1.0',
      author: 'Mimic project contributors (test fixture)', source_url: 'https://github.com/Alleq2th/Mimic',
      attribution_required: false, sha256: crypto.createHash('sha256').update(badBytes).digest('hex') });
    fs.writeFileSync(manifestPath, JSON.stringify(manifest, null, 2) + '\n');
    assert.equal(await engine.loadAsset('corrupt-lottie-test'), null);
    assert.ok(engine.warnings.some((warning) => /Invalid JSON/.test(warning)));
  } finally {
    fs.writeFileSync(manifestPath, originalManifest);
    fs.rmSync(bad, { force: true });
    engine.dispose();
  }
});

test('enforces bounded cache and rejects oversized dotLottie decompression', async () => {
  const engine = new LottieEngine({ repoRoot: ROOT, maxCachedAssets: 1 });
  assert.ok(await engine.loadAsset('lottie-icon-shield'));
  assert.equal(await engine.loadAsset('lottie-tech-core'), null);
  assert.ok(engine.warnings.some((warning) => /cache limit/.test(warning)));
  const zipped = fs.readFileSync(path.join(ASSETS, 'icon_shield.lottie'));
  const hostile = Buffer.from(zipped);
  const cd = hostile.indexOf(Buffer.from([0x50, 0x4b, 0x01, 0x02]));
  assert.ok(cd >= 0);
  hostile.writeUInt32LE(21 * 1024 * 1024, cd + 24);
  assert.throws(() => validateDotLottieArchive(hostile), /expands beyond 20 MB/);
  engine.dispose();
});
