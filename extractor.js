// MIMIC Ingestion Engine: Reverse-Engineers Video Style OR Ingests Brand Logos & Colors
// Generates a tailored motion graphics theme preset from uploaded assets.

async function extractStyle(file) {
  if (file.type.startsWith('image/')) {
    return extractBrandFromImage(file);
  } else if (file.type.startsWith('video/')) {
    return extractStyleFromVideo(file);
  }
  return null;
}

// Extract brand identity and palette from an uploaded logo (SVG / PNG / JPG)
async function extractBrandFromImage(file) {
  return new Promise((resolve) => {
    const img = new Image();
    img.src = URL.createObjectURL(file);
    img.onload = () => {
      const c = document.createElement('canvas');
      const w = Math.min(100, img.width), h = Math.min(100, img.height);
      c.width = w; c.height = h;
      const ctx = c.getContext('2d');
      ctx.drawImage(img, 0, 0, w, h);
      const data = ctx.getImageData(0, 0, w, h).data;
      
      const pixels = [];
      for (let i = 0; i < data.length; i += 4) {
        if (data[i + 3] > 120) { // skip transparent pixels
          pixels.push([data[i], data[i + 1], data[i + 2]]);
        }
      }
      
      const lum = p => 0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2];
      const sat = p => Math.max(...p) - Math.min(...p);
      const hx = a => '#' + a.map(q => Math.round(q).toString(16).padStart(2, '0')).join('');
      
      // Dominant vibrant saturated brand accent
      const vibrant = pixels.filter(p => sat(p) > 50 && lum(p) > 60 && lum(p) < 220)
                            .sort((a, b) => sat(b) - sat(a));
      
      const primaryBrand = vibrant.length ? vibrant[0] : [255, 210, 63];
      const secondaryBrand = vibrant.length > 5 ? vibrant[Math.floor(vibrant.length / 2)] : [255, 77, 94];
      
      URL.revokeObjectURL(img.src);
      resolve({
        name: 'Brand Theme',
        bg: '#08080c',
        fg: '#f5f5f7',
        ac: hx(primaryBrand),
        ac2: hx(secondaryBrand),
        glow: 1,
        pw: 0.35,
        vertical: true
      });
    };
  });
}

// Client-side quick preview deconstruction: color, cuts, pacing, orientation
async function extractStyleFromVideo(file) {
  const v = document.createElement('video');
  v.muted = true;
  v.src = URL.createObjectURL(file);
  await new Promise(r => v.onloadedmetadata = r);

  const W = 48, H = Math.max(8, Math.round(W * v.videoHeight / v.videoWidth));
  const c = document.createElement('canvas');
  c.width = W; c.height = H;
  const x = c.getContext('2d', { willReadFrequently: true });
  const N = Math.min(35, Math.max(8, Math.floor(v.duration * 1.5)));
  const px = [];
  let prev, cuts = 0;

  for (let i = 0; i < N; i++) {
    v.currentTime = Math.min(v.duration - 0.05, v.duration * i / N);
    await new Promise(r => v.onseeked = r);
    x.drawImage(v, 0, 0, W, H);
    const d = x.getImageData(0, 0, W, H).data;
    if (prev) {
      let diff = 0;
      for (let j = 0; j < d.length; j += 4) {
        diff += Math.abs(d[j] - prev[j]) + Math.abs(d[j + 1] - prev[j + 1]) + Math.abs(d[j + 2] - prev[j + 2]);
      }
      if (diff / (d.length / 4) > 85) cuts++;
    }
    prev = d;
    for (let j = 0; j < d.length; j += 12) px.push([d[j], d[j + 1], d[j + 2]]);
  }

  const lum = p => 0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2];
  const sat = p => Math.max(...p) - Math.min(...p);
  const avg = a => [0, 1, 2].map(i => a.reduce((s, p) => s + p[i], 0) / a.length);
  const hx = a => '#' + a.map(q => Math.round(q).toString(16).padStart(2, '0')).join('');

  const m = px.reduce((s, p) => s + lum(p), 0) / px.length;
  const dark = m < 128;
  const sorted = [...px].sort((a, b) => dark ? lum(a) - lum(b) : lum(b) - lum(a));
  const bg = avg(sorted.slice(0, Math.ceil(px.length * 0.4)));

  const cand = px.filter(p => lum(p) > 80 && sat(p) > 70).sort((a, b) => sat(b) - sat(a));
  let ac = dark ? [255, 210, 63] : [10, 132, 255], ac2 = [255, 77, 94];
  if (cand.length) {
    ac = avg(cand.slice(0, Math.max(3, Math.floor(cand.length / 10))));
  }
  const sceneSec = cuts > 0 ? v.duration / (cuts + 1) : 3.5;
  URL.revokeObjectURL(v.src);

  return {
    name: 'Extracted Reference',
    bg: hx(bg),
    fg: dark ? '#ffffff' : '#111111',
    ac: hx(ac),
    ac2: hx(ac2),
    glow: dark ? 1 : 0,
    pw: Math.min(0.42, Math.max(0.28, sceneSec / 10)),
    vertical: v.videoHeight >= v.videoWidth
  };
}

// -------------------------------------------------------------
// Backend Deep Video Intelligence & Visual DNA Pipeline
// -------------------------------------------------------------

async function uploadReferenceVideoForAnalysis(file, options = {}) {
  const {
    baseUrl = '',
    projectId = null,
    profileName = null,
    onProgress = () => {},
    onStage = () => {},
    onComplete = () => {},
    onError = () => {}
  } = options;

  try {
    const formData = new FormData();
    formData.append('file', file);
    if (projectId) formData.append('project_id', projectId);
    if (profileName) formData.append('name', profileName);

    onStage('uploading', 'Uploading reference video to engine...', 5);

    const uploadUrl = `${baseUrl.replace(/\/$/, '')}/api/analysis/upload`;
    const job = await new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open('POST', uploadUrl);
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable) {
          const pct = Math.round((event.loaded / event.total) * 100);
          onProgress(pct);
          onStage('uploading', `Uploading reference video... ${pct}%`, Math.round(5 + pct * 0.05));
        }
      };
      xhr.onerror = () => reject(new Error('Network error while uploading the reference video'));
      xhr.onload = () => {
        let payload = {};
        try { payload = JSON.parse(xhr.responseText || '{}'); } catch (e) {}
        if (xhr.status < 200 || xhr.status >= 300) {
          reject(new Error(payload.detail || (payload.error && payload.error.message) || `Upload failed (${xhr.status})`));
          return;
        }
        resolve(payload);
      };
      xhr.send(formData);
    });
    onStage('queued', 'Analysis job enqueued in worker', 10);

    // Poll for job completion
    return pollAnalysisJob(job.id, {
      baseUrl,
      onProgress,
      onStage,
      onComplete,
      onError
    });
  } catch (err) {
    onError(err);
    throw err;
  }
}

async function pollAnalysisJob(jobId, options = {}) {
  const {
    baseUrl = '',
    onProgress = () => {},
    onStage = () => {},
    onComplete = () => {},
    onError = () => {}
  } = options;

  const statusUrl = `${baseUrl.replace(/\/$/, '')}/api/analysis/jobs/${jobId}`;
  const dnaUrl = `${baseUrl.replace(/\/$/, '')}/api/analysis/jobs/${jobId}/dna`;

  const pollIntervalMs = 1000;
  const maxAttempts = 1800; // 30 minutes for longer clips and constrained instances

  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    await new Promise(r => setTimeout(r, pollIntervalMs));

    try {
      const res = await fetch(statusUrl);
      if (!res.ok) continue;

      const job = await res.json();
      const pct = Math.round(job.progress || 0);
      const stage = job.stage || 'processing';
      const msg = (job.metadata && job.metadata.status_message) || `Stage: ${stage}`;

      onProgress(pct);
      onStage(stage, msg, pct);

      if (job.status === 'completed') {
        const dnaRes = await fetch(dnaUrl);
        if (!dnaRes.ok) {
          throw new Error('Failed to retrieve completed Visual DNA profile');
        }
        const profile = await dnaRes.json();
        onComplete(profile, job);
        return profile;
      }

      if (job.status === 'failed') {
        const err = new Error(job.error_message || 'Video intelligence analysis failed');
        onError(err);
        throw err;
      }
    } catch (err) {
      if (attempt >= maxAttempts - 1) {
        onError(err);
        throw err;
      }
    }
  }

  const timeoutErr = new Error('Analysis timed out after 30 minutes');
  onError(timeoutErr);
  throw timeoutErr;
}

// Copy to root extractor.js for consistency
if (typeof module !== 'undefined' && module.exports) {
  module.exports = {
    extractStyle,
    extractBrandFromImage,
    extractStyleFromVideo,
    uploadReferenceVideoForAnalysis,
    pollAnalysisJob
  };
}
