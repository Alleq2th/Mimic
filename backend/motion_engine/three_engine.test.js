'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');
const crypto = require('node:crypto');
const { createCanvas } = require('@napi-rs/canvas');
const THREE = require('three');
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

  // Reject fractional dimensions that round to zero
  assert.throws(() => {
    sharedEngine.validateDimensions(0.4, 100);
  }, /positive non-zero integer/i);

  assert.throws(() => {
    sharedEngine.validateDimensions(100, 0.49);
  }, /positive non-zero integer/i);

  assert.throws(() => {
    sharedEngine.validateDimensions(0.001, 100);
  }, /positive non-zero integer/i);

  // Fractional dimensions rounding to positive integer
  const okFraction = sharedEngine.validateDimensions(99.6, 199.4);
  assert.equal(okFraction.width, 100);
  assert.equal(okFraction.height, 199);

  // Validate rounded dimensions against maximum limits
  const okMaxFraction = sharedEngine.validateDimensions(2047.6, 2048.4);
  assert.equal(okMaxFraction.width, 2048);
  assert.equal(okMaxFraction.height, 2048);

  assert.throws(() => {
    sharedEngine.validateDimensions(2048.5, 100);
  }, /exceed maximum allowed limit of 2048x2048/i);

  assert.throws(() => {
    sharedEngine.validateDimensions(100, 2048.6);
  }, /exceed maximum allowed limit of 2048x2048/i);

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

  assert.throws(() => {
    sharedEngine.render(ctx, {
      type: '3d',
      shape_type: 'box',
      properties: { render_width: 0.4, render_height: 100 }
    });
  }, /positive non-zero integer/i);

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

test('rendering limits: validates dimensions before renderer initialization without allocating renderer or GPU', () => {
  const freshEngine = new ThreeEngine({ repoRoot: ROOT });
  assert.equal(freshEngine.renderer, null, 'Fresh engine must not have an initialized renderer');

  const canvas = createCanvas(100, 100);
  const ctx = canvas.getContext('2d');

  // Negative dimension must throw before ensureRenderer()
  assert.throws(() => {
    freshEngine.render(ctx, {
      type: '3d',
      shape_type: 'box',
      properties: { render_width: -50, render_height: 100 }
    });
  }, /positive non-zero/i);
  assert.equal(freshEngine.renderer, null, 'Renderer must not be initialized after invalid negative width');

  // Fractional dimension rounding to zero must throw before ensureRenderer()
  assert.throws(() => {
    freshEngine.render(ctx, {
      type: '3d',
      shape_type: 'box',
      properties: { render_width: 0.4, render_height: 100 }
    });
  }, /positive non-zero integer/i);
  assert.equal(freshEngine.renderer, null, 'Renderer must not be initialized after fractional width rounding to zero');

  // Excessive dimension must throw before ensureRenderer()
  assert.throws(() => {
    freshEngine.render(ctx, {
      type: '3d',
      shape_type: 'box',
      properties: { render_width: 3000, render_height: 1000 }
    });
  }, /exceed maximum allowed limit of 2048x2048/i);
  assert.equal(freshEngine.renderer, null, 'Renderer must not be initialized after excessive width');

  // Surface exceeding 4-MP must throw before ensureRenderer()
  assert.throws(() => {
    freshEngine.render(ctx, {
      type: '3d',
      shape_type: 'box',
      properties: { render_width: 2048, render_height: 2049 }
    });
  }, /exceed maximum allowed limit of 2048x2048|exceeds maximum 4-megapixel limit/i);
  assert.equal(freshEngine.renderer, null, 'Renderer must not be initialized after surface limit exceeded');

  freshEngine.dispose();
});

test('memory management: guarantees genuine temporary resource cleanup after rendering errors', async () => {
  // 1. Ensure shared cached GLB model is loaded
  const cachedModel = await sharedEngine.loadModel('model-3d-smart-device');
  assert.ok(cachedModel && cachedModel.scene, 'Shared GLB model must be loaded in cache');
  assert.equal(sharedEngine.modelCache.has('model-3d-smart-device'), true);

  // 2. Instrument disposal on shared cached GLB resources to detect any wrongful disposal
  let cachedGeomDisposedCount = 0;
  let cachedMatDisposedCount = 0;
  let cachedTexDisposedCount = 0;

  cachedModel.scene.traverse((child) => {
    if (child.geometry) {
      const origGeomDispose = child.geometry.dispose.bind(child.geometry);
      child.geometry.dispose = () => {
        cachedGeomDisposedCount++;
        origGeomDispose();
      };
    }
    if (child.material) {
      const mats = Array.isArray(child.material) ? child.material : [child.material];
      for (const mat of mats) {
        const origMatDispose = mat.dispose.bind(mat);
        mat.dispose = () => {
          cachedMatDisposedCount++;
          origMatDispose();
        };
        for (const k of Object.keys(mat)) {
          const val = mat[k];
          if (val && typeof val === 'object' && val.isTexture) {
            const origTexDispose = val.dispose.bind(val);
            val.dispose = () => {
              cachedTexDisposedCount++;
              origTexDispose();
            };
          }
        }
      }
    }
  });

  // Attach a shared texture to one of the cached materials to verify cached textures stay intact
  const sharedTexture = new THREE.Texture();
  sharedTexture.userData.isSharedAsset = true;
  let sharedTexDisposedCount = 0;
  sharedTexture.dispose = () => {
    sharedTexDisposedCount++;
    THREE.Texture.prototype.dispose.call(sharedTexture);
  };
  const firstMesh = cachedModel.scene.children.find((c) => c.isMesh);
  if (firstMesh && firstMesh.material) {
    firstMesh.material.map = sharedTexture;
  }

  // 3. Instrument Three.js prototypes to count disposal of temporary resources
  const origBufferGeomDispose = THREE.BufferGeometry.prototype.dispose;
  const origMaterialDispose = THREE.Material.prototype.dispose;
  const origTextureDispose = THREE.Texture.prototype.dispose;

  let tempGeomDisposedCount = 0;
  let tempMatDisposedCount = 0;
  let tempTexDisposedCount = 0;

  THREE.BufferGeometry.prototype.dispose = function () {
    if (!this.userData?.isSharedAsset) {
      tempGeomDisposedCount++;
    }
    return origBufferGeomDispose.apply(this, arguments);
  };

  THREE.Material.prototype.dispose = function () {
    if (!this.userData?.isSharedAsset) {
      tempMatDisposedCount++;
    }
    return origMaterialDispose.apply(this, arguments);
  };

  THREE.Texture.prototype.dispose = function () {
    if (!this.userData?.isSharedAsset) {
      tempTexDisposedCount++;
    }
    return origTextureDispose.apply(this, arguments);
  };

  // 4. Create explicit temporary texture and verify its specific disposal as well
  const tempTexture = new THREE.Texture();
  let specificTempTexDisposed = false;
  tempTexture.dispose = function () {
    specificTempTexDisposed = true;
    return THREE.Texture.prototype.dispose.apply(this, arguments);
  };

  const canvas = createCanvas(120, 120);
  const ctx = canvas.getContext('2d');

  // Object with temporary geometry (BoxGeometry), temporary material (MeshStandardMaterial), and temporary texture
  const renderObj = {
    type: '3d',
    shape_type: 'box',
    properties: {
      render_width: 100,
      render_height: 100,
      material: {
        map: tempTexture,
        roughness: 0.4,
        metalness: 0.6
      }
    }
  };

  // 5. Deliberately force an exception AFTER temporary resources (scene, mesh, geometry, material, texture, lights, camera) are created
  const deliberateRenderError = new Error('Deliberate forced rendering failure for genuine cleanup testing');
  const origRendererRender = sharedEngine.renderer.render;

  let exceptionTriggered = false;
  sharedEngine.renderer.render = (scene, camera, options) => {
    // Confirm resources exist at the moment of failure
    assert.ok(scene, 'Scene must be created before render call');
    assert.ok(camera, 'Camera must be configured before render call');
    assert.ok(scene.children.length > 0, 'Scene must contain object and lights');
    exceptionTriggered = true;
    throw deliberateRenderError;
  };

  try {
    // 6. Verify original error is propagated
    assert.throws(
      () => {
        sharedEngine.render(ctx, renderObj, 0.0, 5.0, 120, 120, '#3b82f6');
      },
      (err) => {
        assert.equal(err, deliberateRenderError);
        assert.equal(err.message, 'Deliberate forced rendering failure for genuine cleanup testing');
        return true;
      }
    );

    assert.equal(exceptionTriggered, true, 'Deliberate exception must have been triggered');

    // 7. Verify temporary geometries, materials, and textures were disposed
    assert.ok(tempGeomDisposedCount >= 1, `Temporary geometry must be disposed (got ${tempGeomDisposedCount})`);
    assert.ok(tempMatDisposedCount >= 1, `Temporary material must be disposed (got ${tempMatDisposedCount})`);
    assert.ok(tempTexDisposedCount >= 1, `Temporary texture must be disposed (got ${tempTexDisposedCount})`);
    assert.equal(specificTempTexDisposed, true, 'Specific temporary texture passed to render must be disposed');

    // 8. Verify shared cached GLB resources remain intact
    assert.equal(cachedGeomDisposedCount, 0, 'Shared cached geometries must NOT be disposed during render failure');
    assert.equal(cachedMatDisposedCount, 0, 'Shared cached materials must NOT be disposed during render failure');
    assert.equal(cachedTexDisposedCount, 0, 'Shared cached textures must NOT be disposed during render failure');
    assert.equal(sharedTexDisposedCount, 0, 'Shared texture on cached model must NOT be disposed');
    assert.equal(sharedEngine.modelCache.has('model-3d-smart-device'), true, 'Model must remain in cache');
    assert.ok(cachedModel.scene.children.length > 0, 'Cached model scene must remain intact');

    // Also verify rendering cached model itself during forced failure keeps shared resources intact
    sharedEngine.renderer.render = () => {
      throw deliberateRenderError;
    };
    assert.throws(
      () => {
        sharedEngine.render(ctx, {
          type: '3d',
          asset_id: 'model-3d-smart-device',
          properties: { render_width: 100, render_height: 100 }
        });
      },
      (err) => {
        assert.equal(err, deliberateRenderError);
        return true;
      }
    );
    assert.equal(cachedGeomDisposedCount, 0, 'Cached geometries must remain intact after rendering cached model fails');
    assert.equal(cachedMatDisposedCount, 0, 'Cached materials must remain intact after rendering cached model fails');

    // 9. Restore renderer and verify shared cached model can still render successfully
    sharedEngine.renderer.render = origRendererRender;
    const okRender = sharedEngine.render(ctx, {
      type: '3d',
      asset_id: 'model-3d-smart-device',
      properties: { render_width: 100, render_height: 100 }
    });
    assert.equal(okRender, true, 'Cached model must still render successfully after error cleanup');
  } finally {
    // Always restore monkeypatches
    sharedEngine.renderer.render = origRendererRender;
    THREE.BufferGeometry.prototype.dispose = origBufferGeomDispose;
    THREE.Material.prototype.dispose = origMaterialDispose;
    THREE.Texture.prototype.dispose = origTextureDispose;
  }
});

test('cleans up resources and disposes engine safely', () => {
  sharedEngine.dispose();
  assert.equal(sharedEngine.disposed, true);
  assert.equal(sharedEngine.renderer, null);
  assert.equal(sharedEngine.modelCache.size, 0);
  assert.equal(sharedEngine.canvasCache.size, 0);
});
