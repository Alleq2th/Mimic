// MIMIC Live Video Generation & Footage Compositor
// Bridges text/image prompts with live AI video generation models (Fal, Replicate, Runway, or custom endpoints).

const VideoGen = (() => {
  const cache = new Map();

  return {
    // Generate AI video footage for a scene
    async generateSceneFootage(prompt, options = {}) {
      const apiKey = options.apiKey || localStorage.getItem('mimic_videogen_key');
      const endpoint = options.endpoint || localStorage.getItem('mimic_videogen_endpoint') || 'https://api.fal.ai/v1/models/fal-ai/minimax-video';
      
      console.log(`[VideoGen] Generating footage for prompt: "${prompt}" via ${endpoint}`);
      
      // If no external key is provided, generate high-quality procedural background canvas video
      if (!apiKey) {
        return this.createProceduralBackground(prompt, options.duration || 4);
      }

      try {
        const response = await fetch(endpoint, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Key ${apiKey}`
          },
          body: JSON.stringify({
            prompt: `cinematic 9:16 vertical motion graphics b-roll, high production value, dramatic lighting: ${prompt}`,
            aspect_ratio: '9:16',
            duration: options.duration || 4
          })
        });

        if (!response.ok) {
          throw new Error(`Video API error: ${response.statusText}`);
        }

        const data = await response.json();
        const videoUrl = data.video?.url || data.output?.url || data.url;
        if (!videoUrl) throw new Error('No video URL returned by provider');

        return await this.loadVideoElement(videoUrl);
      } catch (err) {
        console.warn('[VideoGen] Fallback to procedural footage:', err.message);
        return this.createProceduralBackground(prompt, options.duration || 4);
      }
    },

    // Procedural animated video loop generator when offline or in browser sandbox
    createProceduralBackground(prompt, duration = 4) {
      const cv = document.createElement('canvas');
      cv.width = 540; cv.height = 960;
      const ctx = cv.getContext('2d');
      
      // Hash prompt for deterministic unique palette
      let hash = 0;
      for (let i = 0; i < prompt.length; i++) hash = (hash << 5) - hash + prompt.charCodeAt(i);
      const hue1 = Math.abs(hash % 360);
      const hue2 = (hue1 + 45) % 360;

      const stream = cv.captureStream(30);
      const recorder = new MediaRecorder(stream, { mimeType: 'video/webm' });
      const chunks = [];

      recorder.ondataavailable = e => chunks.push(e.data);

      return new Promise((resolve) => {
        let startTime = performance.now();
        const anim = (now) => {
          const t = (now - startTime) / 1000;
          if (t >= duration) {
            recorder.stop();
            return;
          }

          // Draw dramatic dynamic particle smoke / light rays
          const grad = ctx.createLinearGradient(0, 0, 540, 960);
          grad.addColorStop(0, `hsl(${hue1}, 70%, 8%)`);
          grad.addColorStop(1, `hsl(${hue2}, 80%, 4%)`);
          ctx.fillStyle = grad;
          ctx.fillRect(0, 0, 540, 960);

          // Atmospheric light orb
          const orbX = 270 + Math.sin(t * 1.5) * 120;
          const orbY = 400 + Math.cos(t * 1.2) * 160;
          const radial = ctx.createRadialGradient(orbX, orbY, 10, orbX, orbY, 320);
          radial.addColorStop(0, `hsla(${hue1}, 90%, 55%, 0.25)`);
          radial.addColorStop(1, 'transparent');
          ctx.fillStyle = radial;
          ctx.fillRect(0, 0, 540, 960);

          // Cinematic horizontal anamorphic bars
          ctx.fillStyle = 'rgba(255,255,255,0.06)';
          for (let b = 0; b < 5; b++) {
            const y = (b * 200 + t * 40) % 960;
            ctx.fillRect(0, y, 540, 2);
          }

          requestAnimationFrame(anim);
        };

        recorder.onstop = async () => {
          const blob = new Blob(chunks, { type: 'video/webm' });
          const url = URL.createObjectURL(blob);
          const el = await VideoGen.loadVideoElement(url);
          resolve({ url, el, blob });
        };

        recorder.start();
        requestAnimationFrame(anim);
      });
    },

    // Preload HTMLVideoElement for high-speed canvas drawing
    loadVideoElement(url) {
      if (cache.has(url)) return Promise.resolve(cache.get(url));
      return new Promise((resolve, reject) => {
        const v = document.createElement('video');
        v.crossOrigin = 'anonymous';
        v.playsInline = true;
        v.muted = true;
        v.loop = true;
        v.src = url;
        v.onloadedmetadata = () => {
          v.play();
          const obj = { url, el: v };
          cache.set(url, obj);
          resolve(obj);
        };
        v.onerror = (e) => reject(new Error('Failed to load video element: ' + e));
      });
    }
  };
})();
