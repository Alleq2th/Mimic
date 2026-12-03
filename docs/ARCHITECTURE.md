# Mimic architecture and file map

One deployable service: a FastAPI app (`backend/main.py`) that serves the studio UI from `backend/static/` and the REST API under `/api`. Render builds it from the root `Dockerfile`.

## Request flow

1. UI (`backend/static/index.html`) → `POST /api/creative/directions` → `app/api/creative.py`
2. `app/creative/director.py` asks the active provider (`app/creative/providers/factory.py`) for directions, then a Production Plan.
3. `POST /api/jobs` → `app/services/job_service.py` queues a render on `app/jobs/worker.py`.
4. The worker picks a renderer from `app/rendering/__init__.py` (default `motion_canvas`):
   `motion_canvas_adapter.py` → `plan_adapter.py` converts the plan → `motion_engine/render_cli.js` draws every frame and pipes it to FFmpeg → `app/audio/*` adds voice, music and SFX.
5. `app/qc/inspector.py` checks the MP4; `app/storage/local.py` stores it; `GET /api/jobs/{id}/download` serves it.

## File map

### Root
| Path | What it is |
|---|---|
| `Dockerfile` | The only Dockerfile. Python 3.11 + FFmpeg + Node 20 + Tesseract |
| `render.yaml` | Render Blueprint |
| `.env.example` | Every environment variable, explained |
| `assets/` | Licensed sound effects (Kenney, CC0), Lottie animations, 3D model, `manifest.json` catalog |
| `THIRD_PARTY.md` | Asset and library licenses |
| `docs/` | This file, audio library notes, video-intelligence notes |

### `backend/app/api/` – HTTP endpoints
| File | Endpoints |
|---|---|
| `creative.py` | Directions, production plan, scene regenerate, quality evaluation (with built-in fallback) |
| `jobs.py` | Create render job, list, status, download, errors |
| `projects.py` | Project CRUD |
| `analysis.py` | Reference-video upload → Visual DNA |
| `health.py` | `/health`, `/api/ready` |
| `legacy.py` | `/api/voices`, `/api/preview-voice`, `/api/generate` (old studio workbench) |
| `router.py` | Mounts all of the above |

### `backend/app/creative/` – the "director" (script, scenes, metaphors)
| File | Role |
|---|---|
| `director.py` | Orchestrates directions → plan |
| `metaphor_engine.py` | Maps concepts in the script to concrete visual metaphors |
| `models_config.py` | Gemini/Grok model IDs and catalog verification (no silent model swaps) |
| `exceptions.py` | Provider error types |
| `providers/factory.py` | Picks the provider: Grok → Gemini+Grok → built-in |
| `providers/grok_client.py`, `grok_producer.py` | xAI Grok client and Grok-only provider |
| `providers/gemini_client.py`, `dual_ai.py` | Gemini client; Gemini-writes / Grok-reviews provider |
| `providers/deterministic.py` | Built-in engine, no external calls (the fallback) |
| `providers/llm_adapter.py` | Generic adapter used by provenance tests |
| `providers/base.py` | Provider interface |

### `backend/app/planning/` – plan building and fact safety
`planner.py` (compiles a plan), `validator.py` (structure and quality scoring), `claims.py` (detects factual claims so they are grounded, not invented).

### `backend/app/rendering/` – turning plans into video
| File | Role |
|---|---|
| `__init__.py` | Renderer registry: `motion_canvas` (main), `ffmpeg`, `legacy_pillow_ffmpeg` |
| `motion_canvas_adapter.py` | Main renderer: runs the Node motion engine, then the audio mix |
| `plan_adapter.py` | Production Plan → motion-engine scene JSON |
| `ffmpeg_renderer.py` | Scene concatenation and muxing; its own scene output is a plain colour card |
| `legacy_adapter.py` | Wraps the older Python renderer in `backend/engine/` |
| `base.py` | Renderer interface |

### `backend/motion_engine/` – Node.js frame renderer (Skia canvas)
`render_cli.js` (entry point), `scene_renderer.js` (composes a frame), `metaphors.js` (vector metaphors), `typography.js`, `shapes.js`, `camera.js`, `transitions.js`, `easing.js`, `animation_tracks.js`, `gsap_motion.js` (GSAP timelines), `lottie_engine.js` (Lottie), `three_engine.js` (3D), `verify_rendered_pixels.js` (test helper). `*.test.js` are Node tests.

### `backend/app/audio/` – sound
`library.py` (licensed SFX catalog), `events.py` (times SFX to scene moments), `music.py` (generates background music), `mixer.py` (FFmpeg mix with ducking under the voice). Voice comes from `app/integrations/voice_provider.py` (Edge-TTS, optional ElevenLabs).

### `backend/app/intelligence/` – reference-video analysis (Visual DNA)
`video_analyzer.py` coordinates `scene_detector.py`, `motion_analyzer.py`, `visual_analyzer.py`, `typography_analyzer.py`, `transitions_analyzer.py`, `audio_analyzer.py`; `media_validator.py` checks uploads; `visual_dna.py` builds the profile.

### Supporting packages
| Path | Role |
|---|---|
| `app/core/` | Settings, error types, logging with secret redaction |
| `app/db/` | SQLAlchemy session and models (projects, jobs) |
| `app/jobs/` | Job manager (DB-backed) and background worker |
| `app/services/` | Project and job business logic |
| `app/schemas/` | Pydantic models: production plan, scene, creative, visual DNA, claims |
| `app/storage/` | Local storage (S3/R2 is a stub that refuses to start) |
| `app/qc/inspector.py` | Post-render checks with ffprobe |
| `backend/engine/` | Older Python/Pillow renderer, kept as the `legacy_pillow_ffmpeg` engine |

### Frontend – `backend/static/`
`index.html` is the whole app (home, projects, history, storyboard, studio). `css/mimic-ui.css` is the design system and `components.html` its showcase. `engine.js`, `metaphors.js`, `sfx.js`, `music.js`, `tts.js`, `videogen.js`, `director.js`, `extractor.js` power the in-browser "Advanced Studio" preview only; final videos always render on the server.

### Tests – `backend/tests/`
Pytest suite; `fixtures/sample_render.mp4` is a small real render used by workflow tests.

## Removed in the cleanup (still in git history)
- Duplicate frontend copy at the repo root (GitHub Pages leftover); Render serves `backend/static/`.
- `backend/Dockerfile` (duplicate of the root one).
- Placeholder renderers that never rendered (`blender_adapter.py`, `remotion_adapter.py`) and stub providers (`integrations/llm_provider.py`, `video_provider.py`).
- Unused modules `app/audio/sfx.py`, `app/audio/voice.py`, `app/motion/`.
- `libs/registry.json`, `backend/motion_engine/demos/`, old demo MP4s in `backend/static/demos/`.
- `MIMIC_HANDOVER.md` (task-by-task log, superseded by this file).
