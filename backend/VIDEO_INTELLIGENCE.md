# Video Intelligence and Visual DNA (schema 2.0.0)

Mimic's analysis pipeline accepts an uploaded reference clip, stores a persistent job record, and returns a versioned JSON Visual DNA profile. It uses FFmpeg/ffprobe and CPU-only Python libraries; it does not call paid APIs or download AI models.

## Runtime requirements

- Python dependencies from `backend/requirements.txt`, including `opencv-python-headless`, `numpy`, Pillow, and optional `pytesseract`.
- `ffmpeg` and `ffprobe` on `PATH` are required for media validation, scene detection, keyframes, and audio measurements.
- `tesseract-ocr` is optional. When installed and `ENABLE_OCR=true`, OCR runs on scene keyframes.
- Both Dockerfiles install FFmpeg and Tesseract. Local setup must install FFmpeg separately; Tesseract can be omitted.

## API

- `POST /api/analysis/upload` — multipart upload (`file`, optional `project_id`, optional `name`). The server validates the extension, upload size, actual media container, duration, resolution, and FPS before creating a job. Returns `202` with the job response.
- `GET /api/analysis/jobs/{job_id}` — job status and progress.
- `GET /api/analysis/jobs/{job_id}/dna` — completed Visual DNA profile, with profile JSON in the job metadata and a stored JSON file fallback.
- `GET /api/analysis/jobs/{job_id}/keyframes/{filename}` — serves only keyframes listed in that completed job's profile. Uploaded originals are never exposed by this route and are removed after the job finishes.

## Configuration

The settings below are optional environment variables; defaults are conservative.

| Variable | Default | Meaning |
| --- | ---: | --- |
| `MAX_UPLOAD_SIZE_MB` | `250` | Maximum streamed upload size |
| `MAX_VIDEO_DURATION_SECONDS` | `600` | Maximum measured video duration |
| `ANALYSIS_SUBPROCESS_TIMEOUT` | `60` | Per-command FFmpeg/ffprobe timeout in seconds |
| `MAX_SCENE_DETECTIONS` | `50` | Cap on scene-change boundaries |
| `ENABLE_OCR` | `true` | Enable optional Tesseract OCR when installed |

## What the engine measures

- ffprobe container and video/audio stream metadata (duration, dimensions, aspect ratio, frame rate, codecs, audio channels/sample rate where available).
- FFmpeg scene-change boundaries at a configured threshold, representative midpoint keyframes, and scene durations. FFmpeg scene scores above a threshold are labeled likely hard cuts with the raw score as a heuristic indicator, not a probability. If no boundary exceeds the threshold, the clip is represented as one scene rather than inventing time-based cuts.
- Keyframe color quantization, luminance/brightness, contrast, saturation, and edge-density-based composition cues. Role labels such as primary/background and lighting classifications are heuristics over measured pixels.
- OpenCV Farneback optical flow for frame-to-frame motion intensity and direction. Camera-versus-subject interpretation remains heuristic, low confidence, and explicitly caveated.
- FFmpeg sample loudness and silence intervals where the audio stream exposes a measurable duration.
- Optional Tesseract OCR regions, normalized boxes, OCR confidence, and approximate size/position. Exact typeface and reliable text visibility duration are not identified.
- Scene pacing and cuts per minute from detected boundaries and measured clip duration.

The profile includes `observation_provenance`, analysis methods, warnings, unsupported capabilities, and conservative uncalibrated confidence indicators. Confidence values are not statistical probabilities.

## Known limits

No speech transcription, speech-rate estimation, music/SFX classification, reliable beat detection, cut-to-beat synchronization, fade/dissolve classification, text visibility duration or text contrast estimation, exact font identification, 3D depth tracking, or reliable camera-versus-subject motion separation is implemented. These are returned as unavailable/unsupported, never as fabricated observations. OCR only inspects representative keyframes and may miss brief text.

The worker is the existing in-process FastAPI `BackgroundTasks` implementation. Job status and profiles are persisted in the existing SQLAlchemy jobs/projects JSON fields, but a process restart interrupts an active analysis job; this is not a durable distributed queue. No database migration is required.

Local storage keeps keyframes and profile JSON in `STORAGE_LOCAL_DIR`; uploaded originals use `TEMP_DIR` and are removed after analysis. On Render, local files may be ephemeral across instance replacement. The profile remains available in PostgreSQL job metadata, but keyframe images need persistent storage if they must survive a restart. No paid storage or queue is added by this task.

## Tests

Run the backend suite from the repository root:

```bash
PYTHONPATH=. pytest backend/tests
```

Media integration tests create small synthetic MP4 clips and skip when FFmpeg/ffprobe are unavailable.
