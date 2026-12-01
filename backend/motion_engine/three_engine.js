/**
 * 3D Rendering Engine Adapter for Mimic (Task 05.4).
 *
 * Provides deterministic, frame-sampled headless 3D rendering compositing into
 * @napi-rs/canvas 2D contexts, supporting both procedural 3D geometries and
 * GLB/GLTF binary models with full PBR materials, cameras, lighting, and exploded views.
 */
'use strict';

const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { createCanvas, ImageData } = require('@napi-rs/canvas');
const { clamp, easeOutCubic, easeInCubic, lerp } = require('./easing');

// Auto-configure Vulkan environment for headless Mesa / LavaPipe software rasterization
function setupVulkanEnvironment() {
  if (!process.env.VK_ICD_FILENAMES) {
    const defaultIcdPaths = [
      '/usr/share/vulkan/icd.d/lvp_icd.json',
      '/etc/vulkan/icd.d/lvp_icd.json',
      '/usr/share/vulkan/icd.d/lvp_icd.x86_64.json',
      '/usr/share/vulkan/icd.d/lvp_icd.i686.json',
      '/tmp/lavapipe_icd.json'
    ];
    for (const p of defaultIcdPaths) {
      if (fs.existsSync(p)) {
        process.env.VK_ICD_FILENAMES = p;
        break;
      }
    }
    if (!process.env.VK_ICD_FILENAMES) {
      // Check for libvulkan_lvp.so in common library paths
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

  // Check for Nix or Debian vulkan loader library paths
  if (!process.env.LD_LIBRARY_PATH || !process.env.LD_LIBRARY_PATH.includes('vulkan')) {
    const nixLoaderDir = '/nix/store/7c3l00g8sp15iqkxswis78c8qgcgabm1-vulkan-loader-1.4.341.0/lib';
    if (fs.existsSync(nixLoaderDir)) {
      process.env.LD_LIBRARY_PATH = nixLoaderDir + (process.env.LD_LIBRARY_PATH ? ':' + process.env.LD_LIBRARY_PATH : '');
    }
  }
}

setupVulkanEnvironment();

const THREE = require('three');
const { Renderer, loadGltfFromFile } = require('@headless-three/renderer');

const MAX_MODEL_FILE_SIZE = 25 * 1024 * 1024; // 25 MB limit for 3D model assets
const DEFAULT_CACHE_LIMIT = 8;
const SUPPORTED_PRIMITIVES = new Set([
  'box', 'cube', 'sphere', 'cylinder', 'torus', 'cone', 'plane', 'ring', 'capsule', 'smart_device', 'product'
]);
const SUPPORTED_MATERIALS = new Set([
  'standard', 'physical', 'phong', 'basic'
]);

class ThreeEngine {
  constructor(options = {}) {
    this.repoRoot = options.repoRoot || path.resolve(__dirname, '../..');
    this.cacheLimit = options.cacheLimit || DEFAULT_CACHE_LIMIT;
    this.warnings = [];
    this.modelCache = new Map();
    this.canvasCache = new Map();
    this.renderer = null;
    this.disposed = false;
  }

  init() {
    return this;
  }

  ensureRenderer() {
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
   * Preloads any 3D models referenced in the production plan.
   */
  async preloadPlan(plan) {
    if (!plan) return;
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
   * Resolves and validates a model asset from manifest or local filesystem.
   */
  resolveModelAsset(sourceOrId) {
    if (!sourceOrId || typeof sourceOrId !== 'string') return null;
    if (/^https?:\/\//i.test(sourceOrId)) {
      throw new Error(`Remote 3D model URLs are not supported for offline rendering security: '${sourceOrId}'`);
    }

    const manifestPath = path.join(this.repoRoot, 'assets', 'manifest.json');
    let assetRecord = null;
    if (fs.existsSync(manifestPath)) {
      try {
        const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
        if (Array.isArray(manifest.assets)) {
          const normalized = sourceOrId.replace(/\\/g, '/');
          assetRecord = manifest.assets.find(
            (a) => a.id === sourceOrId || a.file_location === normalized || a.file_location === `assets/models/${sourceOrId}`
          );
        }
      } catch (err) {
        this.warn(`Error reading asset manifest: ${err.message}`);
      }
    }

    let filePath;
    const resolvedRoot = path.resolve(this.repoRoot);

    if (assetRecord) {
      filePath = path.isAbsolute(assetRecord.file_location)
        ? assetRecord.file_location
        : path.join(this.repoRoot, assetRecord.file_location);
    } else {
      // Local fallback in assets/models or direct path relative to repoRoot
      const candidatePaths = [
        path.join(this.repoRoot, 'assets', 'models', sourceOrId),
        path.join(this.repoRoot, sourceOrId)
      ];
      filePath = candidatePaths.find((p) => {
        const resolved = path.resolve(p);
        if (!resolved.startsWith(resolvedRoot)) return false;
        return fs.existsSync(resolved);
      });
    }

    if (!filePath || !fs.existsSync(filePath)) {
      throw new Error(`3D model asset '${sourceOrId}' not found on disk.`);
    }

    const resolvedPath = path.resolve(filePath);
    if (!resolvedPath.startsWith(resolvedRoot)) {
      throw new Error(`Path traversal attempt rejected for 3D model: '${sourceOrId}'`);
    }

    const stat = fs.statSync(filePath);
    if (stat.size > MAX_MODEL_FILE_SIZE) {
      throw new Error(`3D model file exceeds maximum allowed size (${stat.size} > ${MAX_MODEL_FILE_SIZE} bytes).`);
    }

    if (assetRecord) {
      if (assetRecord.license && !['CC0-1.0', 'MIT', 'Apache-2.0', 'BSD-2-Clause', 'BSD-3-Clause'].includes(assetRecord.license)) {
        throw new Error(`Asset '${sourceOrId}' has non-commercial or unsupported license '${assetRecord.license}'.`);
      }
      if (assetRecord.sha256) {
        const fileBytes = fs.readFileSync(filePath);
        const computed = crypto.createHash('sha256').update(fileBytes).digest('hex');
        if (computed !== assetRecord.sha256) {
          throw new Error(`Asset '${sourceOrId}' SHA-256 hash mismatch: expected ${assetRecord.sha256}, got ${computed}`);
        }
      }
    }

    return { filePath, assetRecord };
  }

  /**
   * Loads a GLB/GLTF model into memory and caches it.
   */
  async loadModel(sourceOrId) {
    if (this.modelCache.has(sourceOrId)) {
      return this.modelCache.get(sourceOrId);
    }

    const { filePath } = this.resolveModelAsset(sourceOrId);
    const gltf = await loadGltfFromFile(filePath);
    if (!gltf || !gltf.scene) {
      throw new Error(`Model file at '${filePath}' contains no valid 3D scene.`);
    }

    // Keep cache bounded
    if (this.modelCache.size >= this.cacheLimit) {
      const oldestKey = this.modelCache.keys().next().value;
      this.modelCache.delete(oldestKey);
    }

    gltf.scene.traverse((child) => {
      if (child.isMesh) {
        child.userData.initialPosition = child.position.clone();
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
   * Renders a 3D object directly into a 2D Canvas context at the given sceneTime.
   */
  render(ctx, obj, sceneTime = 0.0, sceneDuration = 5.0, width = 720, height = 1280, accentColor = '#3b82f6') {
    if (this.disposed || !ctx) return false;
    const renderer = this.ensureRenderer();
    if (!renderer) return false;

    const props = obj.properties || {};
    const renderW = Math.max(64, Math.round(Number(props.render_width || props.width || width * (props.viewport_scale || 0.65))));
    const renderH = Math.max(64, Math.round(Number(props.render_height || props.height || renderW)));
    const aspect = renderW / renderH;

    const scene3d = new THREE.Scene();
    scene3d.background = null;

    // Lighting setup
    this.setupLighting(scene3d, props.lighting_3d || {}, accentColor);

    // Object setup: load GLB model or create procedural mesh
    let object3d;
    const sourceOrId = obj.asset_id || obj.source || props.asset_id || props.source || props.model_path;

    if (sourceOrId && this.modelCache.has(sourceOrId)) {
      const cached = this.modelCache.get(sourceOrId);
      object3d = cached.scene.clone(true);
    } else if (sourceOrId) {
      // Synchronous fallback or on-the-fly load attempt
      try {
        const { filePath } = this.resolveModelAsset(sourceOrId);
        // If not preloaded, log a warning and fall back to procedural product
        this.warn(`Model '${sourceOrId}' was not preloaded; rendering procedural mesh fallback.`);
        object3d = this.createProceduralMesh(props.geometry || 'smart_device', props, accentColor);
      } catch (err) {
        this.warn(`Cannot load 3D model '${sourceOrId}': ${err.message}; rendering procedural fallback.`);
        object3d = this.createProceduralMesh(props.geometry || 'smart_device', props, accentColor);
      }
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

    // Composite into Canvas context
    const cacheKey = `${renderW}x${renderH}`;
    let offscreen = this.canvasCache.get(cacheKey);
    if (!offscreen) {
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
  }

  dispose() {
    if (this.disposed) return;
    this.disposed = true;
    this.modelCache.clear();
    this.canvasCache.clear();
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
  setupVulkanEnvironment,
  SUPPORTED_PRIMITIVES,
  SUPPORTED_MATERIALS
};
