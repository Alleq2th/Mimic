/**
 * Lottie Animation Adapter for Mimic Node.js Canvas Rendering Engine.
 *
 * Provides deterministic, frame-sampled vector animation compositing into
 * @napi-rs/canvas 2D contexts, supporting both .json and .lottie assets.
 */
'use strict';

const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { DotLottie } = require('@lottiefiles/dotlottie-web');
const { createCanvas } = require('@napi-rs/canvas');
const { clamp, easeOutCubic, easeInCubic, easeOutBack, lerp } = require('./easing');

const MAX_FILE_SIZE = 10 * 1024 * 1024; // 10 MB compressed/input limit
const MAX_UNCOMPRESSED_ZIP_BYTES = 20 * 1024 * 1024;
const MAX_ASSET_DIMENSION = 2048;
const MAX_ASSET_PIXELS = 4 * 1024 * 1024;
const DEFAULT_CACHE_LIMIT = 8;
const DOTLOTTIE_MAGIC = [0x50, 0x4B, 0x03, 0x04]; // PK zip header


function validateDotLottieArchive(buffer) {
  const minEocd = 22;
  const maxComment = 0xFFFF;
  const searchStart = Math.max(0, buffer.length - minEocd - maxComment);
  let eocd = -1;
  for (let i = buffer.length - minEocd; i >= searchStart; i--) {
    if (buffer.readUInt32LE(i) === 0x06054B50) { eocd = i; break; }
  }
  if (eocd < 0 || eocd + minEocd > buffer.length) throw new Error('Missing ZIP directory footer.');
  const entries = buffer.readUInt16LE(eocd + 10);
  const directorySize = buffer.readUInt32LE(eocd + 12);
  const directoryOffset = buffer.readUInt32LE(eocd + 16);
  if (entries < 1 || entries > 64 || directoryOffset + directorySize > eocd) {
    throw new Error('Invalid or overlarge dotLottie ZIP directory.');
  }
  let offset = directoryOffset;
  let totalUncompressed = 0;
  const names = [];
  for (let i = 0; i < entries; i++) {
    if (offset + 46 > buffer.length || buffer.readUInt32LE(offset) !== 0x02014B50) {
      throw new Error('Invalid dotLottie ZIP entry.');
    }
    const flags = buffer.readUInt16LE(offset + 8);
    const method = buffer.readUInt16LE(offset + 10);
    const uncompressed = buffer.readUInt32LE(offset + 24);
    const nameLen = buffer.readUInt16LE(offset + 28);
    const extraLen = buffer.readUInt16LE(offset + 30);
    const commentLen = buffer.readUInt16LE(offset + 32);
    if ((flags & 1) !== 0 || ![0, 8].includes(method)) throw new Error('Encrypted or unsupported ZIP entry.');
    if (offset + 46 + nameLen + extraLen + commentLen > buffer.length) throw new Error('Truncated dotLottie ZIP entry.');
    const name = buffer.toString('utf8', offset + 46, offset + 46 + nameLen).replace(/\\/g, '/');
    if (name.startsWith('/') || name.split('/').includes('..')) throw new Error('Unsafe path in dotLottie archive.');
    names.push(name);
    totalUncompressed += uncompressed;
    if (totalUncompressed > MAX_UNCOMPRESSED_ZIP_BYTES) throw new Error('dotLottie archive expands beyond 20 MB.');
    offset += 46 + nameLen + extraLen + commentLen;
  }
  if (!names.includes('manifest.json') || !names.some((name) => /^animations\/[^/]+\.json$/i.test(name))) {
    throw new Error('dotLottie archive lacks a manifest or animation JSON.');
  }
  return true;
}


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
  return path.resolve(__dirname, "..", "..");
}

function resolveAssetPath(sourceOrId, repoRoot) {
  if (!sourceOrId || typeof sourceOrId !== 'string') return null;
  if (/^https?:\/\//i.test(sourceOrId)) {
    throw new Error(`Remote Lottie URLs are not supported for offline rendering security: '${sourceOrId}'`);
  }
  const root = repoRoot || findRepoRoot();
  const manifestPath = path.join(root, 'assets', 'manifest.json');
  let manifest;
  try { manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8')); }
  catch (err) { throw new Error(`Unable to read asset license manifest: ${err.message}`); }
  if (!Array.isArray(manifest.assets)) throw new Error('Asset license manifest has no assets array.');
  const normalizedSource = sourceOrId.replace(/\\/g, '/');
  const record = manifest.assets.find((asset) => asset.id === sourceOrId || asset.file_location === normalizedSource);
  if (!record) throw new Error(`Lottie source '${sourceOrId}' is not registered in assets/manifest.json.`);
  if (record.asset_type !== 'lottie_animation') throw new Error(`Manifest record '${sourceOrId}' is not a Lottie animation.`);
  if (!record.file_location || !['.json', '.lottie'].includes(path.extname(record.file_location).toLowerCase())) {
    throw new Error(`Manifest record '${sourceOrId}' has an unsupported Lottie path.`);
  }
  const approvedLicenses = new Set(['CC0-1.0', 'CC-BY-4.0', 'CC-BY-3.0', 'CC-BY-2.0', 'MIT', 'Apache-2.0', 'BSD-3-Clause', 'Public-Domain']);
  if (!approvedLicenses.has(record.license) || /NC/i.test(String(record.license || ''))) {
    throw new Error(`Lottie asset '${sourceOrId}' has an unknown or non-commercial license: '${record.license || 'missing'}'.`);
  }
  if (!String(record.author || '').trim() || !String(record.source_url || '').startsWith('https://') || typeof record.attribution_required !== 'boolean') {
    throw new Error(`Lottie asset '${sourceOrId}' is missing author, HTTPS source, or attribution metadata.`);
  }
  const candidate = path.resolve(root, record.file_location);
  const lottieRoot = path.resolve(root, 'assets', 'lottie');
  const rel = path.relative(lottieRoot, candidate);
  if (rel === '..' || rel.startsWith(`..${path.sep}`) || path.isAbsolute(rel)) {
    throw new Error(`Manifest path escapes assets/lottie for '${sourceOrId}'.`);
  }
  if (fs.existsSync(candidate)) {
    const realRoot = fs.realpathSync(lottieRoot);
    const realCandidate = fs.realpathSync(candidate);
    const realRel = path.relative(realRoot, realCandidate);
    if (realRel === '..' || realRel.startsWith(`..${path.sep}`) || path.isAbsolute(realRel)) {
      throw new Error(`Lottie symlink escapes assets/lottie for '${sourceOrId}'.`);
    }
  }
  return candidate;
}

class LottieEngine {
  constructor(options = {}) {
    this.repoRoot = options.repoRoot || findRepoRoot();
    this.manifestPath = options.manifestPath || path.join(this.repoRoot, 'assets', 'manifest.json');
    this.maxCachedAssets = Math.min(24, Math.max(1, Number(options.maxCachedAssets) || DEFAULT_CACHE_LIMIT));
    this.cache = new Map(); // key -> { instance, canvas, ctx, totalFrames, duration, width, height, fps }
    this.warnings = [];
    this.disposed = false;
    this.currentTime = 0;
  }

  init() {
    if (this.disposed) throw new Error('Cannot initialize a disposed LottieEngine.');
    return this;
  }

  play(t) {
    if (this.disposed) throw new Error('Cannot advance a disposed LottieEngine.');
    const time = Number(t);
    if (!Number.isFinite(time) || time < 0) {
      this.warn(`Invalid play timestamp '${t}'; retaining the previous deterministic time.`);
      return this.currentTime;
    }
    this.currentTime = time;
    return this.currentTime;
  }

  warn(message) {
    this.warnings.push(message);
    if (process.env.DEBUG_LOTTIE) {
      console.warn(`[LottieEngine] ${message}`);
    }
  }

  async loadAsset(sourceOrId, inlineData = null) {
    if (this.disposed) throw new Error('Cannot load asset on a disposed LottieEngine.');
    if (inlineData) {
      this.warn(`Inline Lottie data is unsupported; register a locally licensed asset instead.`);
      return null;
    }
    const cacheKey = sourceOrId;
    if (this.cache.has(cacheKey)) {
      return this.cache.get(cacheKey);
    }
    if (this.cache.size >= this.maxCachedAssets) {
      this.warn(`Lottie cache limit (${this.maxCachedAssets} assets) reached; '${cacheKey}' was not loaded.`);
      return null;
    }

    let rawData = null;
    let isDotLottie = false;
    let assetWidth = 400;
    let assetHeight = 400;

    if (!rawData) {
      let filePath;
      try {
        filePath = resolveAssetPath(sourceOrId, this.repoRoot);
      } catch (err) {
        this.warn(err.message);
        return null;
      }

      if (!filePath || !fs.existsSync(filePath)) {
        this.warn(`Lottie asset file not found: '${sourceOrId}'`);
        return null;
      }

      const stat = fs.statSync(filePath);
      if (stat.size > MAX_FILE_SIZE) {
        this.warn(`Lottie asset exceeds max file size of 10MB: '${sourceOrId}' (${stat.size} bytes)`);
        return null;
      }

      const fileBuf = fs.readFileSync(filePath);
      const manifestPath = this.manifestPath || path.join(this.repoRoot, 'assets', 'manifest.json');
      try {
        const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
        const normalizedSource = String(sourceOrId || '').replace(/\\/g, '/');
        const record = (manifest.assets || []).find((entry) => entry.id === sourceOrId || entry.file_location === normalizedSource);
        if (!record || !record.sha256) {
          this.warn(`Lottie asset '${sourceOrId}' has no registered SHA-256 integrity value.`);
          return null;
        }
        const actual = crypto.createHash('sha256').update(fileBuf).digest('hex');
        if (actual !== record.sha256) {
          this.warn(`Lottie asset '${sourceOrId}' failed its manifest SHA-256 integrity check.`);
          return null;
        }
      } catch (err) {
        this.warn(`Unable to verify Lottie asset manifest integrity: ${err.message}`);
        return null;
      }
      const extension = path.extname(filePath).toLowerCase();
      if (extension === '.lottie') {
        if (!(fileBuf.length >= 4 && fileBuf[0] === 0x50 && fileBuf[1] === 0x4B)) {
          this.warn(`Invalid dotLottie archive signature: '${sourceOrId}'`);
          return null;
        }
        try { validateDotLottieArchive(fileBuf); } catch (zipError) {
          this.warn(`Unsafe or invalid dotLottie archive '${sourceOrId}': ${zipError.message}`);
          return null;
        }
      }
      if (fileBuf.length >= 4 &&
          fileBuf[0] === DOTLOTTIE_MAGIC[0] &&
          fileBuf[1] === DOTLOTTIE_MAGIC[1] &&
          fileBuf[2] === DOTLOTTIE_MAGIC[2] &&
          fileBuf[3] === DOTLOTTIE_MAGIC[3]) {
        isDotLottie = true;
        rawData = fileBuf.buffer.slice(fileBuf.byteOffset, fileBuf.byteOffset + fileBuf.byteLength);
      } else {
        try {
          const jsonStr = fileBuf.toString('utf8');
          rawData = JSON.parse(jsonStr);
        } catch (jsonErr) {
          this.warn(`Invalid JSON in Lottie asset '${sourceOrId}': ${jsonErr.message}`);
          return null;
        }
      }
    }

    if (!isDotLottie && typeof rawData === 'object' && rawData !== null) {
      if (!rawData.v || !Array.isArray(rawData.layers) || rawData.layers.length > 500) {
        this.warn(`Lottie asset '${sourceOrId}' has invalid structure or more than 500 layers.`);
        return null;
      }
      if (!Number.isFinite(Number(rawData.w)) || !Number.isFinite(Number(rawData.h)) || Number(rawData.w) <= 0 || Number(rawData.h) <= 0) {
        this.warn(`Lottie asset '${sourceOrId}' has invalid dimensions.`);
        return null;
      }
      assetWidth = Math.max(32, Math.min(MAX_ASSET_DIMENSION, Number(rawData.w)));
      assetHeight = Math.max(32, Math.min(MAX_ASSET_DIMENSION, Number(rawData.h)));
      if (assetWidth * assetHeight > MAX_ASSET_PIXELS) {
        this.warn(`Lottie asset '${sourceOrId}' exceeds the 4-megapixel surface limit.`);
        return null;
      }
    }

    const canvas = createCanvas(assetWidth, assetHeight);
    let dotLottieInstance;

    try {
      dotLottieInstance = new DotLottie({
        canvas,
        data: rawData,
        autoplay: false,
        loop: false
      });

      await new Promise((resolve, reject) => {
        const timer = setTimeout(() => {
          reject(new Error(`Timeout loading Lottie asset '${sourceOrId}'`));
        }, 4000);

        dotLottieInstance.addEventListener('load', () => {
          clearTimeout(timer);
          resolve();
        });
        dotLottieInstance.addEventListener('loadError', (err) => {
          clearTimeout(timer);
          reject(new Error(`DotLottie loadError: ${err && err.message ? err.message : 'Unknown load error'}`));
        });
      });
    } catch (loadErr) {
      this.warn(`Failed to initialize Lottie asset '${sourceOrId}': ${loadErr.message}`);
      if (dotLottieInstance) {
        try { dotLottieInstance.destroy(); } catch (_) {}
      }
      return null;
    }

    let reportedSize = null;
    try { reportedSize = typeof dotLottieInstance.animationSize === 'function' ? dotLottieInstance.animationSize() : null; } catch (_) {}
    if (reportedSize && Number.isFinite(reportedSize.width) && Number.isFinite(reportedSize.height)) {
      const targetWidth = Math.max(32, Math.min(MAX_ASSET_DIMENSION, Math.round(reportedSize.width)));
      const targetHeight = Math.max(32, Math.min(MAX_ASSET_DIMENSION, Math.round(reportedSize.height)));
      if (targetWidth * targetHeight > MAX_ASSET_PIXELS) {
        this.warn(`Lottie asset '${sourceOrId}' exceeds the 4-megapixel surface limit.`);
        try { dotLottieInstance.destroy(); } catch (_) {}
        return null;
      }
      if (targetWidth !== canvas.width || targetHeight !== canvas.height) {
        canvas.width = targetWidth;
        canvas.height = targetHeight;
        try { dotLottieInstance.resize(); } catch (_) {}
        try { dotLottieInstance.setFrame(0); } catch (_) {}
        assetWidth = targetWidth;
        assetHeight = targetHeight;
      }
    }
    const totalFrames = Math.max(1, Math.round(dotLottieInstance.totalFrames || 60));
    const duration = Math.max(0.01, Number(dotLottieInstance.duration) || 2.0);
    const fps = totalFrames / duration;

    const record = {
      instance: dotLottieInstance,
      canvas,
      ctx: canvas.getContext('2d'),
      totalFrames,
      duration,
      width: assetWidth,
      height: assetHeight,
      fps
    };

    this.cache.set(cacheKey, record);
    return record;
  }

  async preloadPlan(plan) {
    const scenes = plan.storyboard || plan.scenes || [];
    const loadPromises = [];

    for (const scene of scenes) {
      const objects = scene.objects || [];
      for (const obj of objects) {
        if ((obj.type || '').toLowerCase() === 'lottie') {
          for (const feature of ['state_machine', 'theme', 'animation_index', 'animation_name', 'audio']) {
            if (obj[feature] !== undefined && obj[feature] !== null) {
              this.warn(`Lottie object '${obj.object_id || 'unknown'}' requests unsupported feature '${feature}'.`);
            }
          }
          const key = obj.source || obj.asset_id;
          if (obj.data) this.warn(`Lottie object '${obj.object_id || 'unknown'}' uses unsupported inline data; register a local manifest asset.`);
          if (key && !this.cache.has(key)) {
            loadPromises.push(this.loadAsset(key));
          } else if (!key) {
            this.warn(`Lottie object '${obj.object_id || 'unknown'}' has no local asset_id/source.`);
          }
        }
      }
      const lottieAnims = scene.lottie_animations || [];
      for (const anim of lottieAnims) {
        const key = anim.source || anim.asset_id;
        if (anim.data) this.warn('Lottie animation instruction uses unsupported inline data; register a local manifest asset.');
        if (key && !this.cache.has(key)) {
          loadPromises.push(this.loadAsset(key));
        } else if (!key) {
          this.warn('Lottie animation instruction has no local asset_id/source.');
        }
      }
    }

    await Promise.all(loadPromises);
  }

  sample(obj, sceneTime) {
    if (this.disposed) return null;
    const assetKey = obj.source || obj.asset_id;
    if (!assetKey) return null;

    const asset = this.cache.get(assetKey);
    if (!asset) {
      return null;
    }

    const startTime = Math.max(0, Number(obj.start_time) || 0);
    if (sceneTime < startTime) return null;

    const naturalDur = obj.duration !== null && obj.duration !== undefined
      ? Number(obj.duration)
      : (obj.end_time !== null && obj.end_time !== undefined ? Number(obj.end_time) - startTime : null);

    if (naturalDur !== null && naturalDur <= 0) return null;
    if (naturalDur !== null && sceneTime > startTime + naturalDur) return null;

    let speed = Number(obj.playback_speed);
    if (isNaN(speed) || speed === 0) speed = 1.0;
    if (speed < 0) {
      this.warn(`Negative playback speed (${speed}) not supported; using positive.`);
      speed = Math.abs(speed);
    }

    const localTime = sceneTime - startTime;
    const animElapsed = localTime * speed;
    const isLoop = Boolean(obj.loop);

    let fStart = 0;
    let fEnd = asset.totalFrames - 1;
    if (Array.isArray(obj.segment) && obj.segment.length === 2) {
      const s0 = Math.max(0, Math.min(asset.totalFrames - 1, Number(obj.segment[0]) || 0));
      const s1 = Math.max(s0, Math.min(asset.totalFrames - 1, Number(obj.segment[1]) || (asset.totalFrames - 1)));
      if (s0 === s1) {
        this.warn(`Invalid segment [${obj.segment[0]}, ${obj.segment[1]}]; using full frame range.`);
      } else {
        fStart = s0;
        fEnd = s1;
      }
    }

    const segmentFrames = Math.max(1, fEnd - fStart);
    const segmentDuration = segmentFrames / (asset.fps || 30);

    let targetFrame;
    if (isLoop) {
      const modTime = animElapsed % segmentDuration;
      targetFrame = fStart + Math.floor(modTime * (asset.fps || 30));
    } else {
      if (animElapsed >= segmentDuration) {
        targetFrame = fEnd;
      } else {
        targetFrame = fStart + Math.floor(animElapsed * (asset.fps || 30));
      }
    }
    targetFrame = Math.max(0, Math.min(asset.totalFrames - 1, targetFrame));

    asset.instance.setFrame(targetFrame);
    asset.sampledFrame = targetFrame;
    return asset;
  }

  render(ctx, obj, sceneTime = this.currentTime) {
    if (this.disposed || !ctx) return false;
    const asset = this.sample(obj, sceneTime);
    if (!asset) return false;
    // Parent scene renderer applies camera, position, scale, rotation, alpha, and layer ordering.
    ctx.drawImage(asset.canvas, -asset.width / 2, -asset.height / 2);
    return true;
  }

  dispose() {
    if (this.disposed) return;
    this.disposed = true;
    for (const [key, record] of this.cache.entries()) {
      try {
        if (record.instance && typeof record.instance.destroy === 'function') {
          record.instance.destroy();
        }
      } catch (_) {}
    }
    this.cache.clear();
  }
}

module.exports = {
  LottieEngine,
  resolveAssetPath,
  validateDotLottieArchive,
  findRepoRoot
};
