# ⚡ Mimic Studio v3.0

> Intelligent AI Video Replication & Motion Graphics Generation Studio.
> Recreates viral, high-production 9:16 vertical educational motion graphics bar-for-bar.

---

## 🏛 Architecture

Mimic is split into two coordinated layers:

1. **Frontend Studio (`index.html`)**: Interactive web editor hosted on GitHub Pages. Allows storyboard planning, visual metaphor selection, multi-voice narration configuration, SFX track placement, and offline WebM previewing.
2. **Backend Video Engine (`backend/`)**: High-performance FastAPI server running in a Docker container with **FFmpeg**, **Edge-TTS** (neural voice synthesis), and **Pillow** (procedural 720x1280 30fps vector animation). Mixes ducked synth audio, timed UI SFX, and encodes broadcast-ready H.264/AAC `.mp4` videos.

---

## 🚀 Deploying to Render.com (5-Minute Setup)

Deploying Mimic to [Render](https://render.com) turns your repository into a cloud rendering powerhouse.

### Option A: One-Click Blueprint (Recommended)
1. Sign in to your **[Render.com](https://render.com)** dashboard.
2. Click **New +** in the top right and select **Blueprint**.
3. Connect your GitHub repository: `Alleq2th/Mimic`.
4. Render will automatically read `render.yaml` and set up the `mimic-video-api` web service using Docker.
5. Click **Apply**. Render will build the container with FFmpeg, install dependencies, and launch.
6. Once deployed, copy your service URL (e.g., `https://mimic-video-api.onrender.com`).

### Option B: Manual Web Service
1. On Render, click **New +** -> **Web Service**.
2. Select your repository `Alleq2th/Mimic`.
3. Choose **Docker** as the Environment.
4. Set Dockerfile Path: `./backend/Dockerfile`
5. Set Docker Context: `./backend`
6. Set Port: `10000`
7. Click **Create Web Service**.

---

## 🔗 Connecting Frontend to Render

1. Open your live GitHub Pages site: **`https://alleq2th.github.io/Mimic/`**
2. In the right panel, find the **⚡ Render Backend Engine** card.
3. Paste your Render service URL (e.g. `https://mimic-video-api.onrender.com`) and click **Ping**.
4. The status badge will switch to **ONLINE**.
5. Click **🚀 Render Production Video (Render.com MP4)**.
6. Watch real-time progress as Render scripts, voices, composes SFX, renders vector motion graphics, and streams the finished 720x1280 `.mp4` into the player.

---

## 🛠 Local Backend Development

To run the backend locally on your computer:

```bash
cd backend

# Create virtualenv
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install requirements
pip install -r requirements.txt

# Run FastAPI dev server
uvicorn main:app --host 0.0.0.0 --port 10000 --reload
```

Then point your frontend or curl to `http://localhost:10000`.

---

## 📡 REST API Reference

### `GET /health`
Returns system status, active version, and voice count.

### `GET /api/voices`
Returns available neural voice models (`en-US-ChristopherNeural`, `en-US-GuyNeural`, `en-GB-RyanNeural`, etc.).

### `POST /api/generate`
Queues a video render job.

**Request Payload:**
```json
{
  "topic": "Zero Trust Security",
  "voice": "en-US-ChristopherNeural",
  "accent_color": "#00F0FF",
  "scenes": [
    {
      "badge": "CONCEPT 01",
      "title": "Default Deny",
      "narration": "Never trust any packet by default. Verify identity every single request.",
      "metaphor": "shield",
      "keyphrase": "VERIFY ALWAYS"
    }
  ]
}
```

**Response:**
```json
{
  "job_id": "8f3e2b1a-...",
  "status": "queued",
  "check_status_url": "/api/jobs/8f3e2b1a-..."
}
```

### `GET /api/jobs/{job_id}`
Returns job status, percentage progress, and download link upon completion.

### `GET /api/jobs/{job_id}/download`
Streams the rendered H.264 MP4 file.

### Video Intelligence / Visual DNA

- `POST /api/analysis/upload` accepts a validated reference video and creates an analysis job.
- `GET /api/analysis/jobs/{job_id}` reports analysis status.
- `GET /api/analysis/jobs/{job_id}/dna` returns the completed versioned Visual DNA JSON profile.

See [`backend/VIDEO_INTELLIGENCE.md`](backend/VIDEO_INTELLIGENCE.md) for supported measurements, environment settings, limitations, and tests.
