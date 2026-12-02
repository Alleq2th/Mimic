/**
 * 3D Rendering Engine Adapter for Mimic (Task 05.4 / Task 05.4.1 Hardened).
 *
 * Provides deterministic, frame-sampled headless 3D rendering compositing into
 * @napi-rs/canvas 2D contexts, supporting both procedural 3D geometries and
 * GLB/GLTF binary models with full PBR materials, cameras, lighting, and exploded views.
 *
 * Task 05.4.1 Hardening:
 * - Strict asset security: manifest registration, approved commercial license, SHA-256 verification, realpath traversal checks.
 * - Rigorous memory management: per-frame disposal of temporary geometries, materials, textures, and shadow maps.
 * - Resource bounds: LRU canvas cache, bounded model cache, preservation of shared cached assets.
 * - Dimension limits: 2048x2048 max, 4-megapixel max surface, zero/negative/invalid dimension rejection.
 */
'use strict';

const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { createCanvas, ImageData } = require('@napi-rs/canvas');
const { clamp, easeOutCubic, easeInCubic, lerp } = require('./easing');

// Auto-configure Vulkan environment for headless Mesa / LavaPipe software rasterization
function setupVulkanEnvironment() {
  if (!process.env.VK_ICD_FILENAMES || !fs.existsSync(process.env.VK_ICD_FILENAMES)) {
    const defaultIcdPaths = [
      '/usr/share/vulkan/icd.d/lvp_icd.x86_64.json',
      '/usr/share/vulkan/icd.d/lvp_icd.json',
      '/etc/vulkan/icd.d/lvp_icd.json',
      '/usr/share/vulkan/icd.d/lvp_icd.i686.json',
      '/tmp/lavapipe_icd.json'
    ];
    for (const p of defaultIcdPaths) {
      if (fs.existsSync(p)) {
        process.env.VK_ICD_FILENAMES = p;
        break;
      }
    }
    if (!process.env.VK_ICD_FILENAMES || !fs.existsSync(process.env.VK_ICD_FILENAMES)) {
      const lvpLibPaths = [
        '/lib/libvulkan_lvp.so',
        '/usr/lib/x86_64-linux-gnu/libvulkan_lvp.so',
        '/usr/lib/libvulkan_lvp.so'
      ];
      for (const libPath of lvpLibPaths) {
        if (fs.existsSync(libPath)) {
          const icd = {
            file_format_version: '1.0.0',
            ICD: {
              library_path: libPath,
              api_version: '1.3.0'
            }
          };
          try {
            fs.writeFileSync('/tmp/lavapipe_icd.json', JSON.stringify(icd));
            process.env.VK_ICD_FILENAMES = '/tmp/lavapipe_icd.json';
          } catch (_) {}
          break;
        }
      }
    }
  }

  // Check for Nix or Debian vulkan loader and mesa library paths
  const candidateLdDirs = [
    '/nix/store/7c3l00g8sp15iqkxswis78c8qgcgabm1-vulkan-loader-1.4.341.0/lib',
    '/nix/store/smskpmw6v5nxd25kqdhi5sjjmxgs8qaz-mesa-26.1.8/lib',
    '/usr/lib/x86_64-linux-gnu',
    '/usr/lib',
    '/lib'
  ];
  let currentLd = process.env.LD_LIBRARY_PATH || '';
  for (const d of candidateLdDirs) {
    if (fs.existsSync(d) && !currentLd.includes(d)) {
      currentLd = currentLd ? `${d}:${currentLd}` : d;
    }
  }
  process.env.LD_LIBRARY_PATH = currentLd;
}

setupVulkanEnvironment();

const THREE = require('three');
const { Renderer, loadGltfFromFile } = require('@headless-three/renderer');

const MAX_MODEL_FILE_SIZE = 25 * 1024 * 1024; // 25 MB limit for 3D model assets
const DEFAULT_CACHE_LIMIT = 8;
const MAX_DIMENSION = 2048; // Maximum width or height
const MAX_SURFACE_PIXELS = 4 * 1024 * 1024; // 4 Megapixels surface limit (4,194,304 pixels)
const MAX_CANVAS_CACHE = 4; // Bound offscreen canvas allocations

const APPROVED_COMMERCIAL_LICENSES = new Set([
  'CC0-1.0',
  'MIT',
  'Apache-2.0',
  'BSD-2-Clause',
  'BSD-3-Clause'
]);

const SUPPORTED_PRIMITIVES = new Set([
  'box', 'cube', 'sphere', 'cylinder', 'torus', 'cone', 'plane', 'ring', 'capsule', 'smart_device', 'product'
]);
const SUPPORTED_MATERIALS = new Set([
  'standard', 'physical', 'phong', 'basic'
]);


function findRepoRoot(startDir) {
  if (process.env.MIMIC_REPO_ROOT) {
    const override = path.resolve(process.env.MIMIC_REPO_ROOT);
    if (fs.existsSync(path.join(override, "assets", "manifest.json"))) {
      return override;
    }
  }
  let current = path.resolve(startDir || __dirname);
  while (current && current !== path.dirname(current)) {
    if (fs.existsSync(path.join(current, "assets", "manifest.json"))) {
      return current;
    }
    current = path.dirname(current);
  }
  let cwd = path.resolve(process.cwd());
  while (cwd && cwd !== path.dirname(cwd)) {
    if (fs.existsSync(path.join(cwd, "assets", "manifest.json"))) {
      return cwd;
    }
    cwd = path.dirname(cwd);
  }
  if (fs.existsSync("/app/assets/manifest.json")) {
    return "/app";
  }
  return path.resolve(__dirname, "../..");
}

class ThreeEngine {
  constructor(options = {}) {
    this.repoRoot = options.repoRoot || findRepoRoot();
    this.manifestPath = options.manifestPath || path.join(this.repoRoot, 'assets', 'manifest.json');
    this.approvedModelsDir = options.approvedModelsDir || path.join(this.repoRoot, 'assets', 'models');
    this.cacheLimit = options.cacheLimit || DEFAULT_CACHE_LIMIT;
    this.warnings = [];
    this.modelCache = new Map();
    this.canvasCache = new Map();
    this.renderer = null;
    this.disposed = false;
  }

  init() {
    if (this.disposed) throw new Error('Cannot initialize a disposed ThreeEngine.');
    return this;
  }

  ensureRenderer() {
    if (this.disposed) return null;
    if (this.renderer) return this.renderer;
    try {
      this.renderer = new Renderer();
      this.renderer.setClearColor(0x000000, 0); // Transparent background by default
      return this.renderer;
    } catch (err) {
      this.warn(`Failed to initialize 3D headless graphics renderer: ${err.message}`);
      return null;
    }
  }

  warn(message) {
    if (!this.warnings.includes(message)) {
      this.warnings.push(message);
    }
  }

  /**
   * Validates render dimensions against 3D rendering limits.
   * Enforces 2048x2048 maximum, 4-megapixel surface maximum, positive non-zero, finite values.
   */
  validateDimensions(width, height) {
    const numW = Number(width);
    const numH = Number(height);

    if (!Number.isFinite(numW) || !Number.isFinite(numH)) {
      throw new Error(`Invalid 3D render dimensions: width and height must be finite numbers (received width=${width}, height=${height}).`);
    }

    if (numW <= 0 || numH <= 0) {
      throw new Error(`Invalid 3D render dimensions: width and height must be positive non-zero values (received ${numW}x${numH}).`);
    }

    const roundedW = Math.round(numW);
    const roundedH = Math.round(numH);

    // Reject fractional values that round to zero
    if (roundedW <= 0 || roundedH <= 0) {
      throw new Error(`Invalid 3D render dimensions: width and height after rounding must be positive non-zero integers (received ${width}x${height} which rounded to ${roundedW}x${roundedH}).`);
    }

    // Validate the final integer width and height after rounding
    if (roundedW > MAX_DIMENSION || roundedH > MAX_DIMENSION) {
      throw new Error(`3D render dimensions exceed maximum allowed limit of ${MAX_DIMENSION}x${MAX_DIMENSION} (received ${roundedW}x${roundedH}).`);
    }

    const surfacePixels = roundedW * roundedH;
    if (surfacePixels > MAX_SURFACE_PIXELS) {
      throw new Error(`3D render surface exceeds maximum 4-megapixel limit (${surfacePixels} > ${MAX_SURFACE_PIXELS} pixels).`);
    }

    return { width: roundedW, height: roundedH };
  }

  /**
   * Preloads any 3D models referenced in the production plan.
   */
  async preloadPlan(plan) {
    if (!plan || this.disposed) return;
    const scenes = plan.storyboard || plan.scenes || [];
    for (const scene of scenes) {
      const objects = scene.objects || [];
      for (const obj of objects) {
        const objType = (obj.type || '').toLowerCase();
        if (objType === '3d' || objType === 'model_3d' || objType === 'three_d') {
          const sourceOrId = obj.asset_id || obj.source || (obj.properties && (obj.properties.asset_id || obj.properties.source || obj.properties.model_path));
          if (sourceOrId) {
            try {
              await this.loadModel(sourceOrId);
            } catch (err) {
              this.warn(`Failed to preload 3D model '${sourceOrId}': ${err.message}`);
            }
          }
        }
      }
    }
  }

  /**
   * Resolves and validates a model asset from the asset manifest and filesystem.
   *
   * Hardened security requirements:
   * 1. Rejects remote URLs.
   * 2. Requires a valid asset manifest entry; rejects unregistered local assets.
   * 3. Requires an approved commercial-use license (CC0-1.0, MIT, Apache-2.0, BSD-2-Clause, BSD-3-Clause).
   * 4. Requires a valid 64-character SHA-256 hash in the manifest and verifies file bytes against it.
   * 5. Resolves filesystem paths using real paths (realpathSync), rejecting symlink escapes and paths outside approved directory.
   */
  resolveModelAsset(sourceOrId) {
    if (!sourceOrId || typeof sourceOrId !== 'string') {
      throw new Error(`Invalid 3D model identifier: expected non-empty string, received '${sourceOrId}'.`);
    }

    // 1. Reject remote URLs
    if (/^https?:\/\//i.test(sourceOrId) || /^[a-zA-Z][a-zA-Z0-9+.-]*:\/\//.test(sourceOrId)) {
      throw new Error(`Remote 3D model URLs are not supported for offline rendering security: '${sourceOrId}'`);
    }

    // 2. Read and parse asset manifest
    const manifestPath = this.manifestPath;
    if (!fs.existsSync(manifestPath)) {
      throw new Error(`Asset manifest not found at '${manifestPath}'; cannot verify 3D model assets.`);
    }

    let manifest;
    try {
      manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
    } catch (err) {
      throw new Error(`Failed to parse asset manifest at '${manifestPath}': ${err.message}`);
    }

    if (!Array.isArray(manifest.assets)) {
      throw new Error(`Asset manifest at '${manifestPath}' does not contain an 'assets' array.`);
    }

    // 3. Match against manifest entry
    const normalized = sourceOrId.replace(/\\/g, '/');
    const assetRecord = manifest.assets.find((a) => {
      if (!a) return false;
      const fileLoc = (a.file_location || '').replace(/\\/g, '/');
      return (
        a.id === sourceOrId ||
        fileLoc === normalized ||
        fileLoc === `assets/models/${normalized}` ||
        (path.basename(fileLoc) === normalized && !normalized.includes('/'))
      );
    });

    if (!assetRecord) {
      throw new Error(`3D model asset is not registered in the asset manifest: '${sourceOrId}'`);
    }

    // 4. Require approved commercial-use licensing
    if (!assetRecord.license || typeof assetRecord.license !== 'string' || !APPROVED_COMMERCIAL_LICENSES.has(assetRecord.license)) {
      throw new Error(
        `3D model asset '${sourceOrId}' lacks approved commercial-use license (found '${assetRecord.license || 'none'}'). Approved licenses: ${Array.from(APPROVED_COMMERCIAL_LICENSES).join(', ')}`
      );
    }

    // 5. Require valid SHA-256 hash in manifest
    if (!assetRecord.sha256 || typeof assetRecord.sha256 !== 'string' || !/^[a-fA-F0-9]{64}$/.test(assetRecord.sha256)) {
      throw new Error(`3D model asset '${sourceOrId}' lacks required SHA-256 hash in asset manifest.`);
    }

    // 6. Resolve and validate filesystem paths
    const approvedDir = path.resolve(this.approvedModelsDir);
    if (!fs.existsSync(approvedDir)) {
      throw new Error(`Approved 3D models directory not found on disk: '${approvedDir}'`);
    }
    const realApprovedDir = fs.realpathSync(approvedDir);

    const rawLocation = assetRecord.file_location;
    if (!rawLocation || typeof rawLocation !== 'string') {
      throw new Error(`3D model asset '${sourceOrId}' manifest entry missing 'file_location'.`);
    }

    const resolvedFilePath = path.resolve(this.repoRoot, rawLocation);

    // Lexical check: path must be inside approved models directory
    const relFromApproved = path.relative(approvedDir, resolvedFilePath);
    if (relFromApproved === '..' || relFromApproved.startsWith(`..${path.sep}`) || path.isAbsolute(relFromApproved)) {
      throw new Error(`3D model path outside approved asset directory: '${sourceOrId}'`);
    }

    // File existence check
    if (!fs.existsSync(resolvedFilePath)) {
      throw new Error(`3D model file not found on disk: '${resolvedFilePath}'`);
    }

    // Real path check: resolves symlinks and rejects escapes
    const realFilePath = fs.realpathSync(resolvedFilePath);
    const realRel = path.relative(realApprovedDir, realFilePath);
    if (realRel === '..' || realRel.startsWith(`..${path.sep}`) || path.isAbsolute(realRel)) {
      throw new Error(`3D model symlink traversal or path escape rejected: '${sourceOrId}'`);
    }

    // File size check
    const stat = fs.statSync(realFilePath);
    if (stat.size > MAX_MODEL_FILE_SIZE) {
      throw new Error(`3D model file exceeds maximum allowed size (${stat.size} > ${MAX_MODEL_FILE_SIZE} bytes).`);
    }

    // 7. Verify file SHA-256 against manifest
    const fileBytes = fs.readFileSync(realFilePath);
    const computedSha = crypto.createHash('sha256').update(fileBytes).digest('hex');
    if (computedSha.toLowerCase() !== assetRecord.sha256.toLowerCase()) {
      throw new Error(`Asset '${sourceOrId}' SHA-256 hash mismatch: expected ${assetRecord.sha256}, got ${computedSha}`);
    }

    return { filePath: realFilePath, assetRecord };
  }

  /**
   * Loads a GLB/GLTF model into memory and caches it.
   * Evicts and disposes oldest cache entries to keep memory bounded.
   * Preserves shared cached GLB resources until the owning engine is disposed.
   */
  async loadModel(sourceOrId) {
    if (this.disposed) throw new Error('Cannot load model on a disposed ThreeEngine.');
    if (this.modelCache.has(sourceOrId)) {
      return this.modelCache.get(sourceOrId);
    }

    const { filePath } = this.resolveModelAsset(sourceOrId);
    const gltf = await loadGltfFromFile(filePath);
    if (!gltf || !gltf.scene) {
      throw new Error(`Model file at '${filePath}' contains no valid 3D scene.`);
    }

    // Keep cache bounded with explicit disposal of evicted model
    if (this.modelCache.size >= this.cacheLimit) {
      const oldestKey = this.modelCache.keys().next().value;
      const evicted = this.modelCache.get(oldestKey);
      if (evicted && evicted.scene) {
        this.disposeSceneResources(evicted.scene, false);
      }
      this.modelCache.delete(oldestKey);
    }

    // Tag all geometries, materials, and textures in the loaded GLTF as shared assets
    gltf.scene.traverse((child) => {
      child.userData.isSharedAsset = true;
      if (child.isMesh) {
        child.userData.initialPosition = child.position.clone();
      }
      if (child.geometry) {
        child.geometry.userData.isSharedAsset = true;
      }
      if (child.material) {
        const mats = Array.isArray(child.material) ? child.material : [child.material];
        for (const mat of mats) {
          mat.userData.isSharedAsset = true;
          for (const key of Object.keys(mat)) {
            const val = mat[key];
            if (val && typeof val === 'object' && val.isTexture) {
              val.userData.isSharedAsset = true;
            }
          }
        }
      }
    });

    const record = {
      filePath,
      scene: gltf.scene,
      animations: gltf.animations || []
    };
    this.modelCache.set(sourceOrId, record);
    return record;
  }

  /**
   * Builds a procedural geometry mesh based on shape type and properties.
   */
  createProceduralMesh(shapeType, properties = {}, accentColor = '#3b82f6') {
    const shape = (shapeType || properties.geometry || 'box').toLowerCase();
    const matProps = properties.material || {};
    const colorHex = properties.color_hex || matProps.color || properties.color || accentColor;
    const metalness = Number.isFinite(Number(matProps.metalness)) ? Number(matProps.metalness) : 0.8;
    const roughness = Number.isFinite(Number(matProps.roughness)) ? Number(matProps.roughness) : 0.2;
    const wireframe = Boolean(matProps.wireframe);

    const material = new THREE.MeshStandardMaterial({
      color: new THREE.Color(colorHex),
      metalness,
      roughness,
      wireframe
    });

    if (matProps.emissive) {
      material.emissive = new THREE.Color(matProps.emissive);
      material.emissiveIntensity = Number.isFinite(Number(matProps.emissiveIntensity)) ? Number(matProps.emissiveIntensity) : 0.5;
    }

    const textureObj = matProps.map || matProps.texture || properties.map || properties.texture;
    if (textureObj && typeof textureObj === "object" && textureObj.isTexture) {
      material.map = textureObj;
    }

    let geometry;
    switch (shape) {
      case 'sphere':
        geometry = new THREE.SphereGeometry(1.0, 32, 32);
        break;
      case 'cylinder':
        geometry = new THREE.CylinderGeometry(1.0, 1.0, 1.5, 32);
        break;
      case 'torus':
        geometry = new THREE.TorusGeometry(1.0, 0.3, 24, 64);
        break;
      case 'cone':
        geometry = new THREE.ConeGeometry(1.0, 1.8, 32);
        break;
      case 'plane':
        geometry = new THREE.PlaneGeometry(2.0, 2.0);
        break;
      case 'ring':
        geometry = new THREE.RingGeometry(0.6, 1.2, 32);
        break;
      case 'capsule':
        geometry = new THREE.CapsuleGeometry(0.7, 1.2, 16, 32);
        break;
      case 'smart_device':
      case 'product':
        return this.createProceduralProduct(properties, accentColor);
      case 'box':
      case 'cube':
      default:
        geometry = new THREE.BoxGeometry(1.4, 1.4, 1.4);
        break;
    }

    const mesh = new THREE.Mesh(geometry, material);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    return mesh;
  }

  /**
   * Creates a multi-part precision commercial product model with named sub-components
   * (chassis, titanium bezel, sapphire crystal display, crown) allowing exploded views.
   */
  createProceduralProduct(properties = {}, accentColor = '#06b6d4') {
    const group = new THREE.Group();
    group.name = 'product_root';

    // 1. Chassis / Base Body
    const chassisGeom = new THREE.CylinderGeometry(1.2, 1.2, 0.35, 48);
    const chassisMat = new THREE.MeshStandardMaterial({
      color: 0x111827,
      metalness: 0.95,
      roughness: 0.15
    });
    const chassis = new THREE.Mesh(chassisGeom, chassisMat);
    chassis.name = 'chassis';
    chassis.castShadow = true;
    chassis.receiveShadow = true;
    group.add(chassis);

    // 2. Bezel / Exterior Ring
    const bezelGeom = new THREE.TorusGeometry(1.24, 0.08, 16, 64);
    const bezelMat = new THREE.MeshStandardMaterial({
      color: new THREE.Color(properties.accent_color || accentColor),
      metalness: 0.85,
      roughness: 0.25
    });
    const bezel = new THREE.Mesh(bezelGeom, bezelMat);
    bezel.name = 'bezel';
    bezel.rotation.x = Math.PI / 2;
    bezel.castShadow = true;
    group.add(bezel);

    // 3. Display / Screen with glow
    const displayGeom = new THREE.CylinderGeometry(1.12, 1.12, 0.04, 48);
    const displayMat = new THREE.MeshStandardMaterial({
      color: 0x0284c7,
      metalness: 0.1,
      roughness: 0.1,
      emissive: new THREE.Color(properties.accent_color || accentColor),
      emissiveIntensity: 0.4
    });
    const display = new THREE.Mesh(displayGeom, displayMat);
    display.name = 'display';
    display.position.y = 0.19;
    group.add(display);

    // 4. Optical Sensor / Core module
    const coreGeom = new THREE.CylinderGeometry(0.7, 0.7, 0.15, 32);
    const coreMat = new THREE.MeshStandardMaterial({
      color: 0x38bdf8,
      metalness: 0.9,
      roughness: 0.1,
      emissive: 0x0369a1,
      emissiveIntensity: 0.6
    });
    const core = new THREE.Mesh(coreGeom, coreMat);
    core.name = 'core';
    core.position.y = 0.24;
    group.add(core);

    // 5. Crown Button
    const crownGeom = new THREE.CylinderGeometry(0.12, 0.12, 0.3, 16);
    const crownMat = new THREE.MeshStandardMaterial({
      color: 0x94a3b8,
      metalness: 0.9,
      roughness: 0.2
    });
    const crown = new THREE.Mesh(crownGeom, crownMat);
    crown.name = 'crown';
    crown.rotation.z = Math.PI / 2;
    crown.position.set(1.3, 0.0, 0);
    group.add(crown);

    return group;
  }

  /**
   * Applies exploded view animation to a multi-part object hierarchy.
   */
  applyExplodedView(root, factor) {
    if (!root) return;
    root.traverse((child) => {
      if (child.isMesh) {
        if (!child.userData.initialPosition) {
          child.userData.initialPosition = child.position.clone();
        }
        child.position.copy(child.userData.initialPosition);
        if (factor > 0) {
          if (child.name === 'core') {
            child.position.y += factor * 1.2;
          } else if (child.name === 'display') {
            child.position.y += factor * 0.7;
          } else if (child.name === 'bezel') {
            child.position.y += factor * 0.35;
          } else if (child.name === 'chassis') {
            child.position.y -= factor * 0.4;
          } else if (child.name === 'crown') {
            child.position.x += factor * 0.5;
          } else {
            child.position.y += factor * 0.3;
          }
        }
      }
    });
  }

  /**
   * Configures 3D camera (Perspective or Orthographic).
   */
  setupCamera(cameraConfig, aspect = 1.0, sceneTime = 0.0) {
    const type = (cameraConfig.type || 'perspective').toLowerCase();
    const fov = Number.isFinite(Number(cameraConfig.fov)) ? Number(cameraConfig.fov) : 45;
    const near = Number.isFinite(Number(cameraConfig.near)) ? Number(cameraConfig.near) : 0.1;
    const far = Number.isFinite(Number(cameraConfig.far)) ? Number(cameraConfig.far) : 1000;

    let camera;
    if (type === 'orthographic') {
      const size = Number.isFinite(Number(cameraConfig.size)) ? Number(cameraConfig.size) : 4;
      const halfW = (size * aspect) / 2;
      const halfH = size / 2;
      camera = new THREE.OrthographicCamera(-halfW, halfW, halfH, -halfH, near, far);
    } else {
      if (type !== 'perspective') {
        this.warn(`Unsupported 3D camera type '${type}'; defaulted to perspective.`);
      }
      camera = new THREE.PerspectiveCamera(fov, aspect, near, far);
    }

    // Camera positioning & movement
    const basePos = Array.isArray(cameraConfig.position)
      ? cameraConfig.position
      : [0, 1.5, 4.0];
    const target = Array.isArray(cameraConfig.target || cameraConfig.look_at)
      ? (cameraConfig.target || cameraConfig.look_at)
      : [0, 0, 0];

    // Smooth continuous camera orbit if specified
    if (cameraConfig.orbit) {
      const orbit = cameraConfig.orbit;
      const radius = Number.isFinite(Number(orbit.radius)) ? Number(orbit.radius) : Math.hypot(basePos[0], basePos[2]) || 4.0;
      const speed = Number.isFinite(Number(orbit.speed)) ? Number(orbit.speed) : 0.5;
      const startAngle = Number.isFinite(Number(orbit.start_angle)) ? Number(orbit.start_angle) : Math.atan2(basePos[2], basePos[0]);
      const elevation = Number.isFinite(Number(orbit.elevation)) ? Number(orbit.elevation) : basePos[1];
      const angle = startAngle + sceneTime * speed;
      camera.position.set(Math.cos(angle) * radius, elevation, Math.sin(angle) * radius);
    } else if (cameraConfig.end_position && Array.isArray(cameraConfig.end_position)) {
      // Linear dolly / camera move across scene duration
      const duration = Math.max(0.1, Number(cameraConfig.duration) || 5.0);
      const prog = clamp(sceneTime / duration, 0, 1);
      const easedProg = easeOutCubic(prog);
      camera.position.set(
        lerp(basePos[0], cameraConfig.end_position[0], easedProg),
        lerp(basePos[1], cameraConfig.end_position[1], easedProg),
        lerp(basePos[2], cameraConfig.end_position[2], easedProg)
      );
    } else {
      camera.position.set(basePos[0], basePos[1], basePos[2]);
    }

    camera.lookAt(target[0], target[1], target[2]);
    return camera;
  }

  /**
   * Configures 3D scene lighting.
   */
  setupLighting(scene, lightingConfig, accentColor = '#3b82f6') {
    const keyColorHex = lightingConfig.key_light_color || lightingConfig.key_light || '#ffffff';
    const keyIntensity = Number.isFinite(Number(lightingConfig.key_light_intensity)) ? Number(lightingConfig.key_light_intensity) : 2.5;
    const keyPos = Array.isArray(lightingConfig.key_light_position) ? lightingConfig.key_light_position : [3, 5, 4];

    const keyLight = new THREE.DirectionalLight(new THREE.Color(keyColorHex), keyIntensity);
    keyLight.position.set(keyPos[0], keyPos[1], keyPos[2]);
    keyLight.castShadow = lightingConfig.shadows !== false;
    scene.add(keyLight);

    const fillColorHex = lightingConfig.fill_light_color || accentColor;
    const fillIntensity = Number.isFinite(Number(lightingConfig.fill_light_intensity)) ? Number(lightingConfig.fill_light_intensity) : 1.2;
    const fillPos = Array.isArray(lightingConfig.fill_light_position) ? lightingConfig.fill_light_position : [-3, -2, 2];

    const fillLight = new THREE.DirectionalLight(new THREE.Color(fillColorHex), fillIntensity);
    fillLight.position.set(fillPos[0], fillPos[1], fillPos[2]);
    scene.add(fillLight);

    const ambientColor = lightingConfig.ambient_color || '#1e293b';
    const ambientIntensity = Number.isFinite(Number(lightingConfig.ambient_intensity)) ? Number(lightingConfig.ambient_intensity) : 0.8;
    scene.add(new THREE.AmbientLight(new THREE.Color(ambientColor), ambientIntensity));
  }

  /**
   * Recursively disposes Three.js geometries, materials, textures, and lights in a scene or object tree.
   * If preserveShared is true, assets tagged with userData.isSharedAsset (such as cached GLB resources) are preserved.
   */
  disposeSceneResources(root, preserveShared = true) {
    if (!root) return;
    root.traverse((child) => {
      if (child.geometry) {
        if (!preserveShared || !child.geometry.userData?.isSharedAsset) {
          try {
            child.geometry.dispose();
          } catch (_) {}
        }
      }
      if (child.material) {
        const mats = Array.isArray(child.material) ? child.material : [child.material];
        for (const mat of mats) {
          if (!preserveShared || !mat.userData?.isSharedAsset) {
            for (const key of Object.keys(mat)) {
              const val = mat[key];
              if (val && typeof val === 'object' && val.isTexture) {
                if (!preserveShared || !val.userData?.isSharedAsset) {
                  try {
                    val.dispose();
                  } catch (_) {}
                }
              }
            }
            try {
              mat.dispose();
            } catch (_) {}
          }
        }
      }
      if (child.isLight && child.shadow && child.shadow.map) {
        try {
          child.shadow.map.dispose();
        } catch (_) {}
      }
      if (typeof child.dispose === 'function') {
        try {
          child.dispose();
        } catch (_) {}
      }
    });

    while (root.children && root.children.length > 0) {
      root.remove(root.children[0]);
    }
  }

  /**
   * Renders a 3D object directly into a 2D Canvas context at the given sceneTime.
   * Enforces dimension limits, memory bounds, and guaranteed cleanup in both success and failure states.
   */
  render(ctx, obj, sceneTime = 0.0, sceneDuration = 5.0, width = 720, height = 1280, accentColor = '#3b82f6') {
    if (this.disposed || !ctx) return false;

    const props = (obj && obj.properties) || {};
    let rawW;
    let rawH;

    if (props.render_width !== undefined && props.render_width !== null) {
      rawW = props.render_width;
    } else if (props.width !== undefined && props.width !== null) {
      rawW = props.width;
    } else {
      rawW = width * (props.viewport_scale || 0.65);
    }

    if (props.render_height !== undefined && props.render_height !== null) {
      rawH = props.render_height;
    } else if (props.height !== undefined && props.height !== null) {
      rawH = props.height;
    } else {
      rawH = rawW;
    }

    // 1. Enforce strict rendering limits BEFORE renderer initialization, canvas, or GPU allocation
    const { width: renderW, height: renderH } = this.validateDimensions(rawW, rawH);
    const aspect = renderW / renderH;

    const renderer = this.ensureRenderer();
    if (!renderer) return false;

    let scene3d = null;
    let object3d = null;

    try {
      scene3d = new THREE.Scene();
      scene3d.background = null;

      // Lighting setup
      this.setupLighting(scene3d, props.lighting_3d || {}, accentColor);

      // Object setup: load GLB model or create procedural mesh
      const sourceOrId = obj.asset_id || obj.source || props.asset_id || props.source || props.model_path;

      if (sourceOrId && this.modelCache.has(sourceOrId)) {
        const cached = this.modelCache.get(sourceOrId);
        object3d = cached.scene.clone(true);
      } else if (sourceOrId) {
        // Enforce asset security check even if preloading was missed
        const { filePath } = this.resolveModelAsset(sourceOrId);
        this.warn(`3D model '${sourceOrId}' was not preloaded; rendering procedural mesh fallback.`);
        object3d = this.createProceduralMesh(props.geometry || 'smart_device', props, accentColor);
      } else {
        object3d = this.createProceduralMesh(obj.shape_type || props.geometry || 'smart_device', props, accentColor);
      }

      // 3D Object Rotation & Animation
      const anim3d = props.animation_3d || {};
      const baseRotX = Number.isFinite(Number(props.rotation_x)) ? Number(props.rotation_x) : 0.2;
      const baseRotY = Number.isFinite(Number(props.rotation_y)) ? Number(props.rotation_y) : 0.0;
      const baseRotZ = Number.isFinite(Number(props.rotation_z)) ? Number(props.rotation_z) : 0.0;

      const speedX = Number.isFinite(Number(props.rotation_speed_x || anim3d.speed_x)) ? Number(props.rotation_speed_x || anim3d.speed_x) : 0.0;
      const speedY = Number.isFinite(Number(props.rotation_speed_y || anim3d.speed_y)) ? Number(props.rotation_speed_y || anim3d.speed_y) : 0.8;
      const speedZ = Number.isFinite(Number(props.rotation_speed_z || anim3d.speed_z)) ? Number(props.rotation_speed_z || anim3d.speed_z) : 0.0;

      object3d.rotation.x = baseRotX + sceneTime * speedX;
      object3d.rotation.y = baseRotY + sceneTime * speedY;
      object3d.rotation.z = baseRotZ + sceneTime * speedZ;

      // Exploded view
      if (props.exploded_view || anim3d.exploded_view) {
        const maxFactor = Number.isFinite(Number(props.explode_factor || anim3d.explode_factor))
          ? Number(props.explode_factor || anim3d.explode_factor)
          : 1.0;
        let factor = maxFactor;
        if (anim3d.exploded_view && !props.exploded_view) {
          const explodeStart = Number.isFinite(Number(anim3d.explode_start)) ? Number(anim3d.explode_start) : 0.0;
          const explodeDuration = Number.isFinite(Number(anim3d.explode_duration)) ? Number(anim3d.explode_duration) : sceneDuration;
          const prog = clamp((sceneTime - explodeStart) / Math.max(0.1, explodeDuration), 0, 1);
          factor = easeOutCubic(prog) * maxFactor;
        }
        this.applyExplodedView(object3d, factor);
      }

      scene3d.add(object3d);

      // Camera setup
      const camera = this.setupCamera(props.camera_3d || {}, aspect, sceneTime);

      // Render 3D frame via wgpu/LavaPipe to raw RGBA
      const rgbaBuffer = this.renderer.render(scene3d, camera, {
        width: renderW,
        height: renderH,
        format: 'rgba'
      });

      // Composite into Canvas context with bounded canvas cache
      const cacheKey = `${renderW}x${renderH}`;
      let offscreen = this.canvasCache.get(cacheKey);
      if (!offscreen) {
        if (this.canvasCache.size >= MAX_CANVAS_CACHE) {
          const oldestKey = this.canvasCache.keys().next().value;
          this.canvasCache.delete(oldestKey);
        }
        offscreen = createCanvas(renderW, renderH);
        this.canvasCache.set(cacheKey, offscreen);
      }
      const offCtx = offscreen.getContext('2d');
      const imgData = new ImageData(
        new Uint8ClampedArray(rgbaBuffer.buffer, rgbaBuffer.byteOffset, rgbaBuffer.byteLength),
        renderW,
        renderH
      );
      offCtx.putImageData(imgData, 0, 0);

      // Draw centered on 2D context
      ctx.drawImage(offscreen, -renderW / 2, -renderH / 2, renderW, renderH);
      return true;
    } finally {
      // Ensure all temporary Three.js resources are disposed after both successful and failed renders
      if (object3d && object3d.parent !== scene3d) {
        this.disposeSceneResources(object3d, true);
      }
      if (scene3d) {
        this.disposeSceneResources(scene3d, true);
      }
    }
  }

  /**
   * Returns resource counts for diagnostic and accumulation tracking.
   */
  getResourceCounts() {
    let cachedGeometries = 0;
    let cachedMaterials = 0;
    let cachedTextures = 0;
    for (const record of this.modelCache.values()) {
      if (record && record.scene) {
        record.scene.traverse((child) => {
          if (child.geometry) cachedGeometries++;
          if (child.material) {
            const mats = Array.isArray(child.material) ? child.material : [child.material];
            cachedMaterials += mats.length;
          }
        });
      }
    }
    return {
      cachedModels: this.modelCache.size,
      cachedCanvases: this.canvasCache.size,
      cachedGeometries,
      cachedMaterials,
      cachedTextures,
      warningsCount: this.warnings.length
    };
  }

  /**
   * Completely disposes engine, freeing all cached models, canvases, and headless renderer.
   */
  dispose() {
    if (this.disposed) return;
    this.disposed = true;

    // 1. Dispose all shared cached GLB models completely
    for (const record of this.modelCache.values()) {
      if (record && record.scene) {
        this.disposeSceneResources(record.scene, false);
      }
    }
    this.modelCache.clear();

    // 2. Clear canvas cache
    this.canvasCache.clear();

    // 3. Dispose headless renderer
    if (this.renderer && typeof this.renderer.dispose === 'function') {
      try {
        this.renderer.dispose();
      } catch (_) {}
    }
    this.renderer = null;
  }
}

module.exports = {
  ThreeEngine,
  findRepoRoot,
  setupVulkanEnvironment,
  SUPPORTED_PRIMITIVES,
  SUPPORTED_MATERIALS,
  APPROVED_COMMERCIAL_LICENSES,
  MAX_DIMENSION,
  MAX_SURFACE_PIXELS,
  MAX_CANVAS_CACHE,
  MAX_MODEL_FILE_SIZE
};
