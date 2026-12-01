'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const crypto = require('node:crypto');
const { createCanvas } = require('@napi-rs/canvas');
const { ThreeEngine } = require('./three_engine');
const { LottieEngine } = require('./lottie_engine');
const { createSceneTimeline } = require('./gsap_motion');
const { renderSceneFrame } = require('./scene_renderer');

const ROOT = path.resolve(__dirname, '../..');

function pixels(ctx, width, height) {
  return Buffer.from(ctx.getImageData(0, 0, width, height).data);
}

function visiblePixels(buf) {
  let count = 0;
  for (let i = 3; i < buf.length; i += 4) {
    if (buf[i] > 0) count++;
  }
  return count;
}

function hash(buf) {
  return crypto.createHash('sha256').update(buf).digest('hex');
}

// Share single engine instance across test suite to avoid repeated wgpu pipeline re-compilation
let sharedEngine = null;

test('initializes ThreeEngine and supports lifecycle contract', () => {
  sharedEngine = new ThreeEngine({ repoRoot: ROOT });
  assert.equal(sharedEngine.init(), sharedEngine);
  assert.ok(sharedEngine.ensureRenderer() != null);
});

test('loads GLB binary model and renders 3D geometry with PBR materials', async () => {
  const model = await sharedEngine.loadModel('model-3d-smart-device');
  assert.ok(model && model.scene);

  const canvas = createCanvas(200, 200);
  const ctx = canvas.getContext('2d');

  const obj = {
    type: '3d',
    asset_id: 'model-3d-smart-device',
    properties: {
      render_width: 150,
      render_height: 150,
      camera_3d: { type: 'perspective', fov: 45, position: [2, 2, 3] },
      lighting_3d: { key_light: '#ffffff', key_light_intensity: 2.0 }
    }
  };

  const ok = sharedEngine.render(ctx, obj, 0.0, 5.0, 200, 200, '#06b6d4');
  assert.equal(ok, true);

  const buf = pixels(ctx, 200, 200);
  const visible = visiblePixels(buf);
  assert.ok(visible > 500, `Expected visible rendered pixels, got ${visible}`);
});

test('supports procedural 3D primitives (box, sphere, cylinder, torus, smart_device)', () => {
  const shapes = ['box', 'sphere', 'cylinder', 'torus', 'smart_device'];

  for (const shape of shapes) {
    const canvas = createCanvas(120, 120);
    const ctx = canvas.getContext('2d');
    const obj = {
      type: '3d',
      shape_type: shape,
      properties: {
        render_width: 100,
        render_height: 100,
        geometry: shape,
        material: { roughness: 0.3, metalness: 0.8 }
      }
    };
    const rendered = sharedEngine.render(ctx, obj, 0.5, 4.0, 120, 120, '#3b82f6');
    assert.equal(rendered, true);
    assert.ok(visiblePixels(pixels(ctx, 120, 120)) > 100);
  }
});

test('supports perspective and orthographic cameras and camera animation', () => {
  const canvasPersp = createCanvas(120, 120);
  const ctxPersp = canvasPersp.getContext('2d');
  sharedEngine.render(ctxPersp, {
    type: '3d',
    shape_type: 'cylinder',
    properties: {
      render_width: 100,
      render_height: 100,
      camera_3d: { type: 'perspective', fov: 50, position: [0, 2, 4] }
    }
  }, 0.0);
  const perspHash = hash(pixels(ctxPersp, 120, 120));

  const canvasOrtho = createCanvas(120, 120);
  const ctxOrtho = canvasOrtho.getContext('2d');
  sharedEngine.render(ctxOrtho, {
    type: '3d',
    shape_type: 'cylinder',
    properties: {
      render_width: 100,
      render_height: 100,
      camera_3d: { type: 'orthographic', size: 3.5, position: [0, 2, 4] }
    }
  }, 0.0);
  const orthoHash = hash(pixels(ctxOrtho, 120, 120));

  assert.notEqual(perspHash, orthoHash, 'Perspective and Orthographic cameras should project differently');

  // Test camera orbit movement
  const canvasOrbit1 = createCanvas(120, 120);
  const canvasOrbit2 = createCanvas(120, 120);
  const orbitConfig = {
    type: '3d',
    shape_type: 'box',
    properties: {
      render_width: 100,
      render_height: 100,
      camera_3d: { orbit: { radius: 4.0, speed: 1.0, elevation: 1.5 } }
    }
  };
  sharedEngine.render(canvasOrbit1.getContext('2d'), orbitConfig, 0.0);
  sharedEngine.render(canvasOrbit2.getContext('2d'), orbitConfig, 1.5);
  assert.notEqual(hash(pixels(canvasOrbit1.getContext('2d'), 120, 120)), hash(pixels(canvasOrbit2.getContext('2d'), 120, 120)));
});

test('renders deterministically at exact timestamps', () => {
  const obj = {
    type: '3d',
    shape_type: 'smart_device',
    properties: {
      render_width: 120,
      render_height: 120,
      rotation_speed_y: 1.5,
      camera_3d: { position: [2, 1, 3] }
    }
  };

  const canvasA = createCanvas(120, 120);
  const canvasB = createCanvas(120, 120);
  const canvasC = createCanvas(120, 120);

  // t = 1.25 twice
  sharedEngine.render(canvasA.getContext('2d'), obj, 1.25);
  sharedEngine.render(canvasB.getContext('2d'), obj, 1.25);
  // t = 2.50 once
  sharedEngine.render(canvasC.getContext('2d'), obj, 2.50);

  const hashA = hash(pixels(canvasA.getContext('2d'), 120, 120));
  const hashB = hash(pixels(canvasB.getContext('2d'), 120, 120));
  const hashC = hash(pixels(canvasC.getContext('2d'), 120, 120));

  assert.equal(hashA, hashB, 'Identical timestamps must produce identical byte hashes');
  assert.notEqual(hashA, hashC, 'Different timestamps must produce different animation frames');
});

test('supports exploded product views separating sub-components', () => {
  const normalCanvas = createCanvas(150, 150);
  const explodedCanvas = createCanvas(150, 150);

  const normalObj = {
    type: '3d',
    shape_type: 'smart_device',
    properties: {
      render_width: 120,
      render_height: 120,
      exploded_view: false,
      camera_3d: { position: [3, 2, 4] }
    }
  };
  const explodedObj = {
    type: '3d',
    shape_type: 'smart_device',
    properties: {
      render_width: 120,
      render_height: 120,
      exploded_view: true,
      explode_factor: 1.5,
      camera_3d: { position: [3, 2, 4] }
    }
  };

  sharedEngine.render(normalCanvas.getContext('2d'), normalObj, 0.0);
  sharedEngine.render(explodedCanvas.getContext('2d'), explodedObj, 0.0);

  const normalHash = hash(pixels(normalCanvas.getContext('2d'), 150, 150));
  const explodedHash = hash(pixels(explodedCanvas.getContext('2d'), 150, 150));

  assert.notEqual(normalHash, explodedHash, 'Exploded view must render separated components');
});

test('renders transparent background for seamless compositing into Canvas', () => {
  const canvas = createCanvas(120, 120);
  const ctx = canvas.getContext('2d');

  const obj = {
    type: '3d',
    shape_type: 'box',
    properties: { render_width: 80, render_height: 80 }
  };
  sharedEngine.render(ctx, obj, 0.0);

  const buf = pixels(ctx, 120, 120);
  let transparentCount = 0;
  let opaqueCount = 0;
  for (let i = 3; i < buf.length; i += 4) {
    if (buf[i] === 0) transparentCount++;
    else opaqueCount++;
  }

  assert.ok(transparentCount > 500, `Expected transparent background pixels, got ${transparentCount}`);
  assert.ok(opaqueCount > 100, `Expected opaque 3D object pixels, got ${opaqueCount}`);
});

test('seamlessly interoperates with GSAP, Lottie, typography, and background in scene_renderer', async () => {
  const lottieEngine = new LottieEngine({ repoRoot: ROOT }).init();
  await lottieEngine.loadAsset('lottie-icon-shield');

  const width = 360;
  const height = 640;
  const canvas = createCanvas(width, height);
  const ctx = canvas.getContext('2d');

  const scene = {
    scene_id: 'test_composite_scene',
    duration: 5.0,
    background: { color_hex: '#080B10', grid_overlay: true },
    camera: { zoom: 1.0, pan_x: 0, pan_y: 0 },
    lighting: { key_light: '#06b6d4' },
    transitions: { transition_in: 'fade', transition_out: 'fade', duration: 0.3 },
    objects: [
      {
        object_id: 'prod_3d',
        type: '3d',
        shape_type: 'smart_device',
        position_x: 0.5,
        position_y: 0.45,
        scale: 1.0,
        layer: 'middleground',
        properties: {
          render_width: 200,
          render_height: 200,
          rotation_speed_y: 1.0,
          exploded_view: true,
          camera_3d: { position: [2, 1.5, 3] }
        }
      },
      {
        object_id: 'badge_lottie',
        type: 'lottie',
        asset_id: 'lottie-icon-shield',
        position_x: 0.5,
        position_y: 0.2,
        scale: 0.5,
        layer: 'foreground'
      }
    ],
    typography: [
      {
        text: 'NEXT-GEN HARDWARE',
        role: 'title',
        position_x: 0.5,
        position_y: 0.75,
        font_size: 24,
        color_hex: '#FFFFFF',
        layer: 'foreground'
      }
    ]
  };

  const timeline = createSceneTimeline(scene, 5.0);
  timeline.sample(1.0);

  renderSceneFrame(ctx, width, height, scene, 1.0, 5.0, 0, 1, 1.0, timeline, lottieEngine, sharedEngine);

  const buf = pixels(ctx, width, height);
  assert.ok(visiblePixels(buf) > 10000, 'Composite scene should render active pixels');

  timeline.dispose();
  lottieEngine.dispose();
});

test('rejects remote URLs and produces warnings for unsupported properties', () => {
  assert.throws(() => {
    sharedEngine.resolveModelAsset('https://malicious.invalid/model.glb');
  }, /Remote 3D model URLs are not supported/);

  const canvas = createCanvas(100, 100);
  sharedEngine.render(canvas.getContext('2d'), {
    type: '3d',
    shape_type: 'box',
    properties: {
      render_width: 80,
      render_height: 80,
      camera_3d: { type: 'fisheye_unsupported' }
    }
  }, 0.0);

  assert.ok(sharedEngine.warnings.some((w) => /Unsupported 3D camera type/.test(w)));
});

test('cleans up resources and disposes engine safely', () => {
  sharedEngine.dispose();
  assert.equal(sharedEngine.disposed, true);
  assert.equal(sharedEngine.renderer, null);
  assert.equal(sharedEngine.modelCache.size, 0);
  assert.equal(sharedEngine.canvasCache.size, 0);
});
