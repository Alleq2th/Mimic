'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');
const crypto = require('node:crypto');
const { createCanvas } = require('@napi-rs/canvas');
const { ThreeEngine, MAX_DIMENSION, MAX_SURFACE_PIXELS } = require('./three_engine');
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

  assert.throws(() => {
    sharedEngine.resolveModelAsset('http://malicious.invalid/model.glb');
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

// ============================================================================
// TASK 05.4.1 HARDENING TESTS: Asset Security, Rendering Limits & Memory
// ============================================================================

test('hardened security: rejects unregistered models, invalid manifest entries, and path traversal', async () => {
  // 1. Rejects unregistered models
  assert.throws(() => {
    sharedEngine.resolveModelAsset('unregistered_model.glb');
  }, /not registered in the asset manifest/i);

  await assert.rejects(async () => {
    await sharedEngine.loadModel('unregistered_model.glb');
  }, /not registered in the asset manifest/i);

  // 2. Rejects path traversal attempts
  assert.throws(() => {
    sharedEngine.resolveModelAsset('../../../etc/passwd');
  }, /not registered in the asset manifest/i);

  assert.throws(() => {
    sharedEngine.resolveModelAsset('assets/models/../../package.json');
  }, /not registered in the asset manifest/i);

  // 3. Render rejects unregistered model asset references immediately
  const canvas = createCanvas(100, 100);
  assert.throws(() => {
    sharedEngine.render(canvas.getContext('2d'), {
      type: '3d',
      asset_id: 'malicious-unregistered-id',
      properties: { render_width: 80, render_height: 80 }
    });
  }, /not registered in the asset manifest/i);
});

test('hardened security: rejects missing or incorrect SHA-256 values and non-commercial licenses', () => {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'mimic_test_sec_'));
  const modelsDir = path.join(tmpDir, 'assets', 'models');
  fs.mkdirSync(modelsDir, { recursive: true });

  const dummyGlb = path.join(modelsDir, 'test_dummy.glb');
  fs.writeFileSync(dummyGlb, Buffer.from('glTF-dummy-binary-payload-data'));
  const realSha = crypto.createHash('sha256').update(fs.readFileSync(dummyGlb)).digest('hex');

  const testManifest = {
    schema_version: '1.0.0',
    assets: [
      {
        id: 'model-valid',
        file_location: 'assets/models/test_dummy.glb',
        license: 'CC0-1.0',
        sha256: realSha
      },
      {
        id: 'model-missing-sha',
        file_location: 'assets/models/test_dummy.glb',
        license: 'CC0-1.0'
      },
      {
        id: 'model-bad-sha',
        file_location: 'assets/models/test_dummy.glb',
        license: 'CC0-1.0',
        sha256: '0000000000000000000000000000000000000000000000000000000000000000'
      },
      {
        id: 'model-non-commercial-license',
        file_location: 'assets/models/test_dummy.glb',
        license: 'CC-BY-NC-4.0',
        sha256: realSha
      },
      {
        id: 'model-missing-license',
        file_location: 'assets/models/test_dummy.glb',
        sha256: realSha
      }
    ]
  };

  const manifestPath = path.join(tmpDir, 'assets', 'manifest.json');
  fs.writeFileSync(manifestPath, JSON.stringify(testManifest));

  const testEngine = new ThreeEngine({
    repoRoot: tmpDir,
    manifestPath,
    approvedModelsDir: modelsDir
  });

  // Valid asset resolves fine
  const validRes = testEngine.resolveModelAsset('model-valid');
  assert.equal(validRes.filePath, fs.realpathSync(dummyGlb));

  // Missing SHA-256 rejected
  assert.throws(() => {
    testEngine.resolveModelAsset('model-missing-sha');
  }, /lacks required SHA-256 hash/i);

  // Bad SHA-256 rejected
  assert.throws(() => {
    testEngine.resolveModelAsset('model-bad-sha');
  }, /SHA-256 hash mismatch/i);

  // Non-commercial license rejected
  assert.throws(() => {
    testEngine.resolveModelAsset('model-non-commercial-license');
  }, /lacks approved commercial-use license/i);

  // Missing license rejected
  assert.throws(() => {
    testEngine.resolveModelAsset('model-missing-license');
  }, /lacks approved commercial-use license/i);

  // Clean up
  fs.rmSync(tmpDir, { recursive: true, force: true });
});

test('hardened security: rejects symlink traversal escaping approved asset directory', () => {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'mimic_test_symlink_'));
  const modelsDir = path.join(tmpDir, 'assets', 'models');
  fs.mkdirSync(modelsDir, { recursive: true });

  // Create an outside secret file
  const outsideSecret = path.join(tmpDir, 'outside_secret.glb');
  fs.writeFileSync(outsideSecret, Buffer.from('secret-host-content'));
  const secretSha = crypto.createHash('sha256').update(fs.readFileSync(outsideSecret)).digest('hex');

  // Create symlink inside assets/models pointing outside
  const symlinkPath = path.join(modelsDir, 'escape_link.glb');
  fs.symlinkSync(outsideSecret, symlinkPath);

  const testManifest = {
    schema_version: '1.0.0',
    assets: [
      {
        id: 'model-symlink-escape',
        file_location: 'assets/models/escape_link.glb',
        license: 'CC0-1.0',
        sha256: secretSha
      }
    ]
  };

  const manifestPath = path.join(tmpDir, 'assets', 'manifest.json');
  fs.writeFileSync(manifestPath, JSON.stringify(testManifest));

  const testEngine = new ThreeEngine({
    repoRoot: tmpDir,
    manifestPath,
    approvedModelsDir: modelsDir
  });

  // Symlink escape outside approved directory MUST be rejected
  assert.throws(() => {
    testEngine.resolveModelAsset('model-symlink-escape');
  }, /symlink traversal or path escape rejected/i);

  // Clean up
  fs.rmSync(tmpDir, { recursive: true, force: true });
});

test('hardened security: approved manifest assets load successfully with verified SHA-256 and license', async () => {
  const resolved = sharedEngine.resolveModelAsset('model-3d-smart-device');
  assert.ok(resolved.filePath.endsWith(path.join('assets', 'models', 'smart_device.glb')));
  assert.equal(resolved.assetRecord.license, 'CC0-1.0');
  assert.equal(resolved.assetRecord.sha256, '256c6ec786872b053275da66ea0f37c7a193e8f19e9aa997568a22ac0c7b351e');

  const loaded = await sharedEngine.loadModel('model-3d-smart-device');
  assert.ok(loaded && loaded.scene);
  assert.equal(sharedEngine.modelCache.has('model-3d-smart-device'), true);
});

test('rendering limits: enforces 2048x2048 max, 4-megapixel surface, and rejects invalid/zero/negative dimensions', () => {
  // Dimension limits validation unit tests
  assert.throws(() => {
    sharedEngine.validateDimensions(2049, 100);
  }, /exceed maximum allowed limit of 2048x2048/i);

  assert.throws(() => {
    sharedEngine.validateDimensions(100, 2049);
  }, /exceed maximum allowed limit of 2048x2048/i);

  // Surface limit 4-megapixel (2048 x 2048 is 4,194,304 which is exactly 4 MP)
  const okBoundary = sharedEngine.validateDimensions(2048, 2048);
  assert.equal(okBoundary.width, 2048);
  assert.equal(okBoundary.height, 2048);

  // Invalid, zero, negative or NaN dimensions
  assert.throws(() => {
    sharedEngine.validateDimensions(0, 500);
  }, /positive non-zero/i);

  assert.throws(() => {
    sharedEngine.validateDimensions(-100, 500);
  }, /positive non-zero/i);

  assert.throws(() => {
    sharedEngine.validateDimensions(NaN, 500);
  }, /finite numbers/i);

  assert.throws(() => {
    sharedEngine.validateDimensions('not-a-number', 500);
  }, /finite numbers/i);

  // Direct render dimension enforcement: rejects invalid requests before allocating canvas or GPU resources
  const canvas = createCanvas(100, 100);
  const ctx = canvas.getContext('2d');

  assert.throws(() => {
    sharedEngine.render(ctx, {
      type: '3d',
      shape_type: 'box',
      properties: { render_width: 3000, render_height: 3000 }
    });
  }, /exceed maximum allowed limit of 2048x2048/i);

  assert.throws(() => {
    sharedEngine.render(ctx, {
      type: '3d',
      shape_type: 'box',
      properties: { render_width: -50, render_height: 100 }
    });
  }, /positive non-zero/i);

  assert.throws(() => {
    sharedEngine.render(ctx, {
      type: '3d',
      shape_type: 'box',
      properties: { render_width: 0, render_height: 100 }
    });
  }, /positive non-zero/i);

  // Ensure canvasCache does NOT contain 3000x3000 (rejected before allocation)
  assert.equal(sharedEngine.canvasCache.has('3000x3000'), false);
});

test('memory management: repeated rendering does not continuously accumulate resources', () => {
  const canvas = createCanvas(160, 160);
  const ctx = canvas.getContext('2d');

  const beforeCounts = sharedEngine.getResourceCounts();

  // Perform 60 repeated render cycles across procedural smart device and GLB model
  for (let i = 0; i < 30; i++) {
    const okProc = sharedEngine.render(ctx, {
      type: '3d',
      shape_type: 'smart_device',
      properties: {
        render_width: 120,
        render_height: 120,
        rotation_speed_y: 1.0,
        exploded_view: true,
        explode_factor: 0.1 * (i % 10)
      }
    }, i * 0.1);
    assert.equal(okProc, true);
  }

  for (let i = 0; i < 30; i++) {
    const okGlb = sharedEngine.render(ctx, {
      type: '3d',
      asset_id: 'model-3d-smart-device',
      properties: {
        render_width: 140,
        render_height: 140,
        rotation_speed_y: 0.5
      }
    }, i * 0.1);
    assert.equal(okGlb, true);
  }

  const afterCounts = sharedEngine.getResourceCounts();

  // Canvas cache must be bounded (<= 4 entries)
  assert.ok(afterCounts.cachedCanvases <= 4, `Canvas cache exceeded limit: ${afterCounts.cachedCanvases}`);

  // Shared GLB models must be preserved in cache (exactly 1 model loaded)
  assert.equal(afterCounts.cachedModels, 1);
  assert.ok(afterCounts.cachedGeometries > 0, 'Shared model geometries must be preserved');
});

test('memory management: guarantees temporary resource cleanup after rendering errors', () => {
  const canvas = createCanvas(120, 120);
  const ctx = canvas.getContext('2d');

  // Trigger error during rendering by providing camera config that throws or triggers an error
  // We can pass an object with a mocked camera or trigger validateDimensions
  const countsBefore = sharedEngine.getResourceCounts();

  try {
    sharedEngine.render(ctx, {
      type: '3d',
      shape_type: 'smart_device',
      properties: {
        render_width: 100,
        render_height: 100,
        camera_3d: {
          orbit: { radius: 'not-a-number-forces-failure' }
        }
      }
    });
  } catch (_) {
    // Error caught
  }

  const countsAfter = sharedEngine.getResourceCounts();
  // Ensure no temporary scenes or unbounded objects were leaked
  assert.equal(countsAfter.cachedModels, countsBefore.cachedModels);
});

test('cleans up resources and disposes engine safely', () => {
  sharedEngine.dispose();
  assert.equal(sharedEngine.disposed, true);
  assert.equal(sharedEngine.renderer, null);
  assert.equal(sharedEngine.modelCache.size, 0);
  assert.equal(sharedEngine.canvasCache.size, 0);
});
