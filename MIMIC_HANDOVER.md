# MIMIC: AI Motion Graphics & Video Cloning Engine
## Repository Handover & Master Engineering Specification
**Target Repository:** `Mimic` (GitHub)  
**Supersedes:** `FrameForge Studio` (Merged into Mimic)  
**Document Purpose:** Complete architectural handover, codebase blueprint, video style analysis, visual metaphor engine specifications, and immediate developer tasks for the next engineer/agent.

---

## 1. Executive Summary & Strategic Directive

### The Core Problem Mimic Solves
Most AI video generation produces abstract, generic, or low-retention clips with disconnected visuals and bland text overlays. **Mimic** is engineered to build high-converting, high-retention short-form motion graphics videos (9:16 vertical) that match or exceed top-tier creators bar-for-bar.

### Primary Directives
1. **Visual Metaphors are Non-Negotiable:**
   - If the script mentions a **"door"** (e.g., explaining an open network port), an actual animated door graphic must appear and swing open.
   - If the script mentions **"chains"**, interlocking metal links must animate and shatter.
   - If the script mentions **"money"** or **"billionaires"**, stacked cash or fluctuating financial meters must animate in real-time.
   - Abstract circles, floating generic cards, and plain text bullet points are strictly prohibited for concrete concepts.
2. **Dual Creation Workflows:**
   - **Mode A (Video Clone / Reverse-Engineer):** Ingest any reference video, deconstruct its visual pacing, typography, layout, sound effects, and voice cadence, and generate a new video in that exact style on a new topic.
   - **Mode B (Prompt + Brand Ingestion):** Ingest just a prompt/idea + a brand logo. Mimic auto-extracts brand colors, typography weights, and brand aesthetic, generating a tailored motion graphics video from scratch without requiring a reference video.
3. **Stand-Alone & Overlay Capabilities:**
   - **Full Canvas Motion Graphics:** 100% vector/SVG/3D motion graphics on minimalist dark-mode backgrounds.
   - **Foreground Overlay Motion Graphics:** Dynamic HUDs, kinetic subtitles, floating icons, and visual metaphors composited over live human footage or background clips.
4. **Tight Sound-Visual Synchronization:**
   - Every on-screen motion cue has a dedicated, frame-accurate sound effect (whoosh, mechanical snap, UI pop, cash register chime, digital glitch).
   - Voiceover is ducked automatically against subtle, tension-building background scores.

---

## 2. Reverse-Engineered Blueprint of Uploaded Video Styles

Mimic incorporates six distinct visual engines based on the reference files analyzed in production:

| Video Reference | Style Category | Visual Identity | Voice & Audio Blueprint | Best Use Case |
| :--- | :--- | :--- | :--- | :--- |
| **`007febe8`** | **Minimalist Edutainment Vector** | Pitch-black/charcoal canvas (`#0A0A0A`), crisp gold accents (`#EAB308`), clean white vector line art, centered concept diagrams, bottom 5-stage progress dock. | Calm, methodical narrator (140 WPM), tactile mechanical clicks, paper rustles, subtle sub-bass score. | Technical deep dives, "Day 1 from zero" series, educational explainers. |
| **`2bfebd0a`** | **High-Contrast Tech & SaaS UI** | Crisp white rounded search bars, interactive toggles, live typing simulations, mouse pointer interactions, floating notification cards. | Energetic, modern tech voice (160 WPM), UI pop sounds, keyboard clatter, soft digital chimes. | Software demos, digital tools, productivity workflows, internet search concepts. |
| **`19dee3ff`** | **Stylized 2D Persona / Character** | Minimalist silhouette character with glowing neon borders, vibrant hoodie accents (magenta/cyan), animated eye blinks, expressive head tilts. | Conversational, relatable, podcast/storyteller tone, subtle cloth swishes, lo-fi chillhop background beat. | Personal branding, creator narratives, mindset/productivity stories. |
| **`9d56b1fc`** | **Isometric 3D Neon Tech** | 3D wireframe isometric diagrams on reflective glossy dark floors, glowing neon edge highlights (cyan/violet/amber), skyscraper background depth. | Fast-paced, high-conviction delivery (170 WPM), futuristic laser risers, metallic impacts, heavy synth pulses. | Web3, cybersecurity, finance systems, high-tech enterprise products. |
| **`63bc632e`** | **Retro-Futuristic Wireframe & Grid** | Perspective grid corridors, zooming vector arches, bold gold impact typography, high-contrast money & power imagery. | Dramatic, hook-heavy documentary voice, cinematic risers, tension string swells, dramatic pause-to-reveal beats. | Business breakdowns, billionaire biographies, luxury & wealth analysis. |
| **`47e81dd7`** | **Dynamic Brand Kinetic Motion** | Fluid brand typography, logo-to-interface morphs, multi-color palette switching, rapid-fire kinetic title sequences. | Upbeat commercial voice, crisp whoosh transitions, bright percussive beats. | Agency client deliverables, B2B brand campaigns, product launches. |

---

## 3. GitHub Repository Architecture (`Mimic`)

To merge `FrameForge` cleanly and establish `Mimic` as a production-grade engine, the repository is structured as a high-performance monorepo using **pnpm workspaces**:

```
mimic/
├── apps/
│   ├── studio/                      # Next.js / React 18 / Tailwind Web Studio
│   │   ├── src/
│   │   │   ├── app/                 # Studio dashboard, creator studio, asset shelf
│   │   │   ├── components/
│   │   │   │   ├── studio/
│   │   │   │   │   ├── reference-uploader.tsx    # Drag-and-drop reference video analysis
│   │   │   │   │   ├── brand-ingestion.tsx       # Logo upload, palette extractor, font picker
│   │   │   │   │   ├── prompt-creator.tsx        # Topic prompt, target duration, voice selector
│   │   │   │   │   ├── storyboard-timeline.tsx   # Visual scene editor with timing & SFX triggers
│   │   │   │   │   └── video-previewer.tsx       # Real-time WebGL/Remotion canvas player
│   │   │   │   └── ui/              # Radix UI + Lucide iconography
│   │   │   └── lib/
│   │   │       ├── api.ts           # Client connectors to analysis & rendering backend
│   │   │       └── state.ts         # Studio state store (Zustand)
│   │   ├── package.json
│   │   └── tsconfig.json
│   │
│   └── api-server/                  # Node.js / Express or FastAPI Backend Services
│       ├── src/
│       │   ├── routes/
│       │   │   ├── analyze.ts       # Video decomposition (scenes, colors, voice, SFX)
│       │   │   ├── generate.ts      # LLM Script + Visual Metaphor mapping pipeline
│       │   │   ├── voice.ts         # TTS synthesis & voice cloning endpoints
│       │   │   ├── render.ts        # Remotion batch renderer dispatcher
│       │   │   └── publish.ts       # Social auto-posting endpoints
│       │   └── index.ts
│       └── package.json
│
├── packages/
│   ├── motion-engine/               # Remotion Engine for Video Synthesis (9:16 Vertical)
│   │   ├── src/
│   │   │   ├── compositions/
│   │   │   │   ├── MinimalistEdutainment.tsx  # 007febe8 style composition
│   │   │   │   ├── TechUiExplainer.tsx        # 2bfebd0a style composition
│   │   │   │   ├── PersonaStory.tsx           # 19dee3ff style composition
│   │   │   │   ├── IsometricNeon.tsx          # 9d56b1fc style composition
│   │   │   │   └── WireframeFinance.tsx       # 63bc632e style composition
│   │   │   ├── layers/
│   │   │   │   ├── ProgressDock.tsx           # Floating concept dock with active indicator
│   │   │   │   ├── KineticSubtitles.tsx       # Word-by-word highlighted captions
│   │   │   │   ├── BackgroundLayer.tsx        # Grids, isometric planes, particle fields
│   │   │   │   └── VisualMetaphorContainer.tsx # Dynamic container rendering literal metaphors
│   │   │   └── remotion.config.ts
│   │   └── package.json
│   │
│   ├── visual-metaphors/            # Polished Vector/SVG Animation Library
│   │   ├── src/
│   │   │   ├── security/            # Door, Lock, Key, Firewall, Packet, Shield, Terminal
│   │   │   ├── business/            # MoneyStack, CoinDrop, GrowthGraph, Handshake, ChainLink
│   │   │   ├── tech/                # SearchBar, PhoneMockup, ServerRack, CloudNode, Database
│   │   │   ├── concepts/            # Lightbulb, BrainSynapse, Hourglass, TargetCrosshair
│   │   │   └── MetaphorRegistry.ts  # NLP Keyword-to-Component resolver
│   │   └── package.json
│   │
│   └── audio-engine/                # Sound Design & Voiceover Engine
│       ├── assets/
│       │   ├── sfx/                 # Curated, tagged SFX (.wav / .mp3)
│       │   │   ├── whoosh/          # fast_whoosh.wav, sub_whoosh.wav, snap_whoosh.wav
│       │   │   ├── ui/              # pop_clean.wav, toggle_click.wav, type_click.wav
│       │   │   ├── impact/          # metal_clink.wav, door_slam.wav, cash_ding.wav
│       │   │   └── ambient/         # digital_hum.wav, riser_tension.wav
│       │   └── bgm/                 # Royalty-free tension, synthwave, lo-fi stems
│       ├── src/
│       │   ├── sound-matrix.ts      # Mapping visual actions -> precise SFX timing
│       │   ├── audio-ducking.ts     # Automated sidechain ducking (-14dB under voice)
│       │   └── voice-cloner.ts      # ElevenLabs & Edge-TTS synthesis wrappers
│       └── package.json
│
├── workflows/
│   ├── github-actions.yml           # CI/CD pipeline
│   └── render-docker/               # Dockerized headless Chromium for cloud rendering
│
├── README.md
└── MIMIC_HANDOVER.md
```

---

## 4. The Visual Metaphor Engine (Deep Dive)

### Core Philosophy
Every visual element must be **functional, metaphorical, and kinetic**. When a word is spoken, the brain processes the auditory trigger within 150ms; seeing the literal physical metaphor on screen between 0ms and +50ms creates dopamine-driven retention.

### Metaphor Lookup Matrix (`MetaphorRegistry.ts`)
| Spoken Keyword / Phrase | Generated Visual Metaphor Component | Animation Choreography | Triggered SFX Cue |
| :--- | :--- | :--- | :--- |
| **"Open port" / "Access point"** | `<AnimatedDoor open={true} />` | Door swings inward with light spill from inside; port number badge `#80` appears on doorplate. | `creak_open.wav` + `light_hum.wav` |
| **"Firewall" / "Blocked"** | `<FortifiedWall state="impact" />` | Glowing brick wall deploys vertically from bottom; packet bounces off with spark particle burst. | `wall_thud.wav` + `spark_zap.wav` |
| **"Packet" / "Data stream"** | `<DataPacket pulsing={true} />` | Hexagonal glowing packet traveling along dashed vector line at 60 FPS. | `digital_chirp.wav` |
| **"Money" / "Revenue" / "Cost"** | `<CashCounter amount={value} />` | Isometric stack of bills with top bills counting upward; currency symbol flips into view. | `cash_shatter.wav` + `register_bell.wav` |
| **"Broken" / "Constraint"** | `<ChainBreak links={5} />` | Interlocking steel chain pulled taut from left and right; center link snaps with metal shards flying. | `metal_stress.wav` + `chain_snap.wav` |
| **"Search" / "Query"** | `<InteractiveSearchBar text={query} />` | Pill-shaped white bar expands; text types character-by-character; magnifying glass pulses. | `subtle_key_tap.wav` + `click_confirm.wav` |
| **"Server" / "Host" / "Cloud"** | `<ServerRack blinkingLEDs={true} />` | Dark server chassis slides up; cascading green/amber LED status lights flicker down the rack. | `relay_switch.wav` + `server_whir.wav` |
| **"Phone" / "Mobile App"** | `<PhoneFrame screenContent={app} />` | Bezel-less mobile device angles into frame with 3D gyroscopic tilt; interface scrolls fluidly. | `glass_slide.wav` |

### Brand Ingestion Engine
When a brand logo is provided:
1. **Palette Extraction:** Analyzes logo pixels to identify:
   - `primaryBrand`: Dominant hue (used for main callouts and gold-style accents)
   - `surfaceDark`: Derived 95% dark contrast background (`#08080A` to `#121218`)
   - `accentGlow`: Saturated high-contrast tint for active progress states and light glows
2. **Typography Matching:** Selects between modern grotesk (`Inter`, `Cabinet Grotesk`), technical mono (`JetBrains Mono`), or high-impact condensed (`Bebas Neue`, `Clash Display`).
3. **Watermark & End-Card Integration:** Embeds non-distracting corner brand watermarks and a 2.5-second kinetic animated call-to-action outro.

---

## 5. Voiceover & Audio Engine Specifications

### 1. Voice Profiles (Multi-Voice Matrix)
Mimic integrates with **ElevenLabs**, **OpenAI Audio**, and **Edge-TTS** (free local execution):
- **Profile A ("The Technical Architect"):** Calm, authoritative, medium-low pitch, crisp enunciation. Perfect for cybersecurity, coding, and engineering tutorials.
- **Profile B ("The High-Energy Disruptor"):** Upbeat, conversational, rhythmic pacing (165 WPM). Perfect for tech news, productivity tools, and SaaS comparisons.
- **Profile C ("The Deep Storyteller"):** Cinematic, resonant, rich low frequencies, deliberate pauses. Perfect for billionaire breakdowns, history of tech, and motivational shorts.
- **Profile D ("The Direct Coach"):** Warm, approachable, engaging inflection. Perfect for step-by-step guides and business strategy.

### 2. Audio Layering Architecture
Every exported video has a multi-track audio bus:
- **Track 1 (Voiceover):** Normalized to -1.0 dB True Peak, high-pass filtered at 80 Hz, lightly compressed (3:1 ratio).
- **Track 2 (Sound Effects - SFX):** Placed exactly on trigger frames; mixed at -8 dB to -12 dB relative to voiceover.
- **Track 3 (Background Music - BGM):** Master volume at -20 dB; automated sidechain compressor ducks BGM by -12 dB whenever speech activity is detected, releasing smoothly over 250ms.

---

## 6. Handover Checklist for the Incoming Developer / Agent

The incoming engineer should execute the following steps in sequence to launch and expand the GitHub repository:

### Phase 1: Environment & Repository Verification
- [ ] Clone the `Mimic` repository from GitHub.
- [ ] Verify `pnpm install` succeeds across all workspaces (`apps/studio`, `packages/motion-engine`, `packages/visual-metaphors`, `packages/audio-engine`).
- [ ] Configure environment variables in `.env`:
  ```bash
  OPENAI_API_KEY=sk-...
  GEMINI_API_KEY=AIza...
  ELEVENLABS_API_KEY=...
  REMOTION_AWS_BUCKET=... # optional for cloud render
  ```

### Phase 2: FrameForge Assets & Components Integration
- [ ] Port the interactive prototype components from FrameForge into `apps/studio/src/components/studio/`.
- [ ] Connect the `MetaphorRegistry` to the storyboard editor so that typing keywords automatically highlights available visual metaphors in the UI.
- [ ] Bundle the included sound effect files into `packages/audio-engine/assets/sfx/`.

### Phase 3: Remotion Render Pipeline Implementation
- [ ] Set up the Remotion root component in `packages/motion-engine/src/Root.tsx` with compositions for 1080x1920 (9:16) at 30 FPS.
- [ ] Implement the word-by-word kinetic caption component using Whisper JSON timestamps (`word_timestamps: true`).
- [ ] Connect `npx remotion render` CLI command to allow rendering via terminal or API webhook.

### Phase 4: Auto-Posting Integration
- [ ] Add API integration stubs in `apps/api-server/src/routes/publish.ts` for:
  - **YouTube Shorts API** (OAuth2 token + video insert endpoint)
  - **TikTok Content Posting API** (`/v2/post/publish/video/init/`)
  - **Instagram Graph API** (Reels container upload & publish)

---

## 7. Immediate Next Steps & Priority Queue

1. **Test Visual Metaphors with Remotion:**
   Render a 15-second test clip featuring `<AnimatedDoor />` and `<FortifiedWall />` with matched sound effects to confirm visual fidelity.
2. **Implement Brand Color Injector:**
   Add a color-thief utility to `brand-ingestion.tsx` so users can drop in an SVG/PNG logo and see the entire preview theme update in real time.
3. **Deploy Docker Render Worker:**
   Set up `render-docker` with FFmpeg and Chromium for headless, zero-cost local rendering on any server or workstation.

---
*Document prepared for the Mimic Engineering Team. All rights reserved.*


---

## 🚀 UPDATE: Render.com Backend Integration & Python Engine (v3.0)

### 1. What Was Added
- **`backend/Dockerfile`**: Production-ready Debian-slim image with FFmpeg, Liberation/DejaVu system fonts, and Python 3.11.
- **`backend/requirements.txt`**: FastAPI, Uvicorn, Pillow, Edge-TTS, NumPy.
- **`backend/main.py`**: Asynchronous job queue API with CORS enabled for all origins, live job polling (`/api/jobs/{id}`), healthcheck, and direct MP4 download.
- **`backend/engine/`**:
  - `director.py`: Automatic 5-beat viral script formatting and keyword-to-metaphor mapper.
  - `tts.py`: Microsoft Neural speech synthesis via Edge-TTS with sub-millisecond audio duration measuring.
  - `sfx_generator.py`: Algorithmic synth beats and UI audio effects (blips, whooshes, ambient lo-fi pulses).
  - `renderer.py`: Frame-by-frame 720x1280 30fps PIL vector renderer (animated doors, shields, servers, radars, terminal windows, progress docks).
  - `pipeline.py`: FFmpeg multiplexing with ducked ambient audio, timed visual transitions, and H.264/AAC MP4 encoding.
- **`render.yaml`**: One-click Render Blueprint definition.
- **`index.html`**: Integrated Render Backend card with health pinging, real-time job progress bar, and built-in MP4 player with one-click download.

### 2. How the Next Developer Deploys to Render
1. Go to [Render.com](https://render.com) -> New -> Blueprint.
2. Select repo `Alleq2th/Mimic`.
3. Click Apply. Render will automatically build the Docker container and expose the API.
4. Copy the service URL into the Mimic web frontend to immediately render videos from the browser.

---

## 🛡️ UPDATE: Production Engineering Foundation Reliability & Security (v3.1.0)

### 1. Architectural Upgrades Implemented
- **Enforced Production Database Persistence**:
  - In `production`, startup strictly validates that `DATABASE_URL` is set to a PostgreSQL database (`postgresql://...`). If missing or misconfigured, startup halts safely with `ConfigurationError(error_code="DATABASE_PERSISTENCE_REQUIRED")` instead of silently storing data in ephemeral container memory.
  - In `development` and `test` environments, automatic SQLite persistence (`mimic_dev.db`) is retained for zero-friction local workflows.
- **Durable Job Execution & Interruption Recovery**:
  - Job execution is decoupled from HTTP handlers via `JobWorkerInterface` (`InProcessBackgroundWorker` with future `CeleryJobWorker` pluggability).
  - On application startup, a database recovery sweep (`recover_stale_or_interrupted_jobs()`) queries any orphaned jobs stuck in `queued` or `processing` state from a server restart or deployment and transitions them safely to `failed` with `error_code="INTERRUPTED_BY_RESTART"`.
- **Complete Elimination of Client-Supplied Provider Credentials**:
  - Removed `elevenlabs_key` from all Pydantic request models (`JobCreate`, `LegacyGenerateRequest`, `LegacyPreviewVoiceRequest`) and enabled `extra="forbid"`.
  - Removed API key input fields and `localStorage` caching from `index.html` and `tts.js`. Provider credentials are strictly managed server-side via environment variables.
  - Edge-TTS remains fully active, free, and built-in as the default high-fidelity neural voice engine.
- **S3 / Cloudflare R2 Storage Adapter Hardening**:
  - `S3CompatibleStorageAdapter` is explicitly marked as an unimplemented integration boundary. Selecting `STORAGE_PROVIDER=s3` or `r2` raises `ConfigurationError(error_code="STORAGE_PROVIDER_NOT_IMPLEMENTED")` at startup rather than silently falling back to local disk.
- **Hardened Readiness Probe & Observability**:
  - `/api/ready` returns a genuine HTTP 503 status code when the database or storage is unavailable.
  - Error messages are strictly sanitized: raw exceptions, database passwords, and internal hostnames are suppressed from public responses while being logged securely server-side.
  - Lightweight `/health` and `/api/health` endpoints remain fast for load balancer liveness probes.
- **Production Security & CORS Hardening**:
  - Startup validates `SECRET_KEY`: default and insecure keys (< 16 chars) halt startup in production.
  - CORS middleware disallows credentials when `CORS_ORIGINS` is set to wildcard `["*"]`.

### 2. Render Environment Variables Reference
| Variable | Required in Production | Default / Description |
| :--- | :--- | :--- |
| `ENVIRONMENT` | Yes | Set to `production`. |
| `PORT` | Yes | Set to `10000` (Render default). |
| `DATABASE_URL` | **Yes (PostgreSQL)** | Persistent PostgreSQL connection string (e.g. from Render PostgreSQL or Supabase). |
| `SECRET_KEY` | **Yes** | Cryptographically secure secret string (min 16 chars; Render generates automatically via Blueprint). |
| `STORAGE_PROVIDER` | No | Defaults to `local` (`/app/outputs`). |
| `ELEVENLABS_API_KEY` | No (Optional) | Server-side key for cloned ElevenLabs voices. Edge-TTS is active by default. |
| `LOG_LEVEL` | No | Defaults to `INFO`. |

---

## 🔒 UPDATE: Task 02 Security Hardening (Visual DNA & Analysis Endpoints)

### 1. Key Changes Implemented
- **Relative Keyframe Storage References**:
  - Modified `LocalStorageAdapter.save_frame()` to return portable relative keys (`frames/frame_{job_id}_{index:05d}.png`) instead of absolute filesystem paths.
  - Updated `StorageInterface.save_frame()` and `LocalStorageAdapter.get_file_path()` to transparently resolve relative storage keys to local disk paths for downstream analyzers (`VisualAnalyzer`, `TypographyAnalyzer`).
  - Guaranteed that Visual DNA profiles returned via `GET /api/analysis/jobs/{job_id}/dna` and job status responses never expose `/app/outputs` or internal filesystem paths.
- **Access Control & Relational Boundary Enforcement**:
  - `POST /api/analysis/upload`: Validates that `project_id` (if supplied) exists in the database, rejecting non-existent projects with HTTP 404.
  - `GET /api/analysis/jobs/{job_id}`, `GET /api/analysis/jobs/{job_id}/dna`, and `GET /api/analysis/jobs/{job_id}/keyframes/{filename}`: Accept optional `project_id` parameter and reject cross-project access attempts with HTTP 403 Forbidden.
  - `GET /api/analysis/jobs/{job_id}/keyframes/{filename}`: Enforces strict filename regex format validation (`^frame_[a-zA-Z0-9_\-]+\.png$`), job ID prefix matching, and verification against the job's registered Visual DNA scenes, completely preventing path traversal and cross-job asset leakage.
- **Authentication Architecture Documentation**:
  - Documented explicitly across API modules and specifications that Mimic currently operates without an end-user authentication or session identity system. Endpoints enforce relational project boundaries but are explicitly designated as **not production multi-user secure** until an external or upstream authentication layer is integrated.

---

## 🎬 UPDATE: Task 03 AI Creative Director (Creative Intelligence & Production Planning)

### 1. Overview & Architecture
Task 03 upgrades Mimic's creative intelligence from a rudimentary 5-beat storyboard template and 8-keyword lookup table into an intelligent, multi-mode AI Creative Director. The system transforms unstructured user briefs or ingested reference video DNA into professional, renderer-independent video production plans.

Key architectural pillars:
- **Two Creation Modes**:
  - **Mode A (Prompt-to-Video / Commercial Creation)**: Generates original, commercially viable motion graphics production plans from a creative brief (topic, objective, target audience, platform, duration, brand assets, CTA).
  - **Mode B (Reference Video Reconstruction)**: Preserves the production techniques of a Task 02 Visual DNA profile (color palette relationships, typography hierarchy, visual density, pacing, camera movement, and audio rhythm) while generating 100% original content without copying protected creative expression or copyrighted footage.
- **Direction-First Workflow**: Generates 2–3 meaningfully distinct creative directions (e.g., *Cinematic Product Commercial*, *Minimalist Edutainment Vector*, *High-Contrast Tech & SaaS Kinetic*, *Isometric System Deconstruction*) before locking into a production plan.
- **Visual Metaphor Intelligence Engine**: Replaces hardcoded string maps with a semantic concept taxonomy spanning 10 high-value conceptual domains (finance, security, scaling, infrastructure, networks, partnerships, time pressure, precision hardware, AI cognition, developer tooling). Maps concepts to concrete physical visual objects with explainable rationale and motion choreography.
- **Strict Timing & Speaking Pacing Calibration**: Automatically allocates per-scene durations that precisely sum to the user's requested target duration (within 0.05s). Calibrates voiceover script lengths against a realistic speaking rate (130–160 WPM).
- **Brand Intelligence**: Infuses project brand colors and typography settings across scene lighting, typography accents, and foreground object properties.
- **Zero Paid AI Requirement & Safe Provider Architecture**:
  - Built on `CreativeGenerationProvider` with a primary `DeterministicCreativeProvider` that runs completely locally without external API keys or recurring subscription costs.
  - Future LLMs are plugged in via `LLMCreativeProvider`, which performs strict Pydantic validation and transparently falls back to the deterministic engine on network failure, timeout, or schema mismatch.
- **Quality & Validation Engine**:
  - Validates hard structural constraints (durations, stable non-duplicate scene IDs, aspect ratios).
  - Evaluates creative quality across 8 explainable dimensions: narrative coherence, hook strength, scene progression, visual relevance, metaphor quality, brand consistency, timing accuracy, and CTA relevance.
- **Selective Scene Regeneration**: Allows users to regenerate or update an individual scene in place without disturbing surrounding scenes or breaking total plan timing.

### 2. API Endpoints Reference
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/creative/directions` | Generates 2–3 distinct creative directions for a standalone creative brief. |
| `POST` | `/api/creative/plan` | Generates a full, validated production plan from brief + direction. |
| `POST` | `/api/creative/evaluate` | Evaluates plan quality across 8 dimensions and returns rubric scores. |
| `POST` | `/api/projects/{project_id}/creative/directions` | Generates creative directions inheriting project brand and Visual DNA. |
| `POST` | `/api/projects/{project_id}/creative/plan` | Compiles and persists a full production plan in `ProjectModel.production_plan`. |
| `GET` | `/api/projects/{project_id}/creative/plan` | Retrieves the saved production plan for a project. |
| `PUT` | `/api/projects/{project_id}/creative/plan` | Updates the saved production plan with modified storyboard edits. |
| `POST` | `/api/projects/{project_id}/creative/plan/scenes/{scene_id}/regenerate` | Selectively regenerates an individual scene while preserving the rest of the plan. |
| `POST` | `/api/projects/{project_id}/creative/plan/evaluate` | Evaluates quality metrics for the project's current saved plan. |

### 3. Rendering Compatibility
The production plan structure is renderer-independent. While the creative plan describes rich 3D and Remotion capabilities for future engines, each scene maintains 100% backward compatibility with `LegacyPillowFFmpegAdapter` and the current Edge-TTS + Pillow + FFmpeg pipeline.

---

## 11. Task 04.1: 2D Motion Graphics Engine Implementation

### Architecture Overview
- **Engine Core:** Node.js Skia Canvas frame synthesizer (`backend/motion_engine/`) with mathematical easing (`easeOutCubic`, `easeOutBack`, `easeInOutQuad`), vector shape rendering, kinetic typography, camera zoom/pan, and seamless scene transitions.
- **Pipeline:** Renders raw RGBA pixel buffers and pipes them directly to FFmpeg `stdin` (`rawvideo` / `rgba`), encoding to H.264 at up to 110+ FPS without saving intermediate PNG files to disk.
- **Plan Adapter:** `PlanToMotionInstructionAdapter` translates versioned Pydantic `ProductionPlanSchema` and `SceneSchema` into validated rendering instructions, auto-resolving aspect ratios (9:16 portrait, 16:9 landscape) and frame rates (24/30 FPS) while reporting unsupported fields.
- **Backend Adapter:** `MotionCanvasRendererAdapter` implements `RendererInterface` and integrates with `JobService`, `QualityControlInspector`, and `LocalStorageAdapter`.
- **Validation:** Every generated MP4 is strictly inspected with `ffprobe` for codec (`h264`), duration, stream counts, and exact target resolution.

---

## 12. Task 04.2: Advanced Scene Composition Engine

### Architecture Overview
- **Multi-Object Scene Compositor:** Upgraded `backend/motion_engine/scene_renderer.js` to execute multiple independent visual objects and typography layers within each scene, compositing in strict Z-order (`background` -> `middleground` -> `foreground` -> `overlay`).
- **2.5D Parallax & Camera Engine:** `backend/motion_engine/camera.js` computes depth-based motion separation: foreground elements (`depth > 1.0`) move faster with amplified pan/zoom, background elements (`depth < 1.0`) move slower, and overlay elements (`depth = 0.0`) remain fixed.
- **Complete Typography Pipeline:** `backend/motion_engine/typography.js` renders all Production Plan typography roles (`headline`, `subheading`, `supporting`, `badge`, `label`, `caption`, `numerical`/`callout`), executing word-level/char-level kinetic reveals, letter tracking, multiline wrapping, and independent entrance/exit animations.
- **Advanced Coordinated Metaphors:** `backend/motion_engine/metaphors.js` implements 6 reusable, multi-object visual systems:
  1. *Money / Finance:* 3D rotating gold coins, upward currency beam flows, and transaction notification cards.
  2. *Security / Protection:* Pulsing hexagonal perimeter shields, metallic energy shields, and snapping vault lock mechanisms.
  3. *Communication / Network:* Central transmitter hubs, expanding signal waves, orbital satellite nodes, and traveling packet bursts.
  4. *Technology / Systems:* Central CPU microchips with radiating circuit buses, and typing cyber terminal windows.
  5. *Growth / Analytics:* 5-bar sequential rising charts, ascending peak trendlines, and apex surge badges.
  6. *Business / Operations:* Operational dashboard cards, radial metric gauge rings, and sequential workflow pipeline stages.
- **Schema & Plan Adapter:** Versioned, backward-compatible fields added to `SceneObject`, `SceneTypography`, and `SceneCamera` in `backend/app/schemas/scene.py`. `PlanToMotionInstructionAdapter` translates scenes into verified instructions while logging and capturing unsupported fields without silent failure.
- **Automated Verification:** 195 automated tests passing across the backend suite (`backend/tests/test_advanced_scene_composition.py`). Validated with ffprobe against real 720x1280 30 FPS demonstration video with H.264 video and AAC audio.

---

## 13. Task 04.2.1: Rendering Accuracy Correction

### Architecture & Engine Corrections
- **Per-Object Depth & Parallax Separation:**
  - Removed uniform layer-level camera transforms in `backend/motion_engine/scene_renderer.js`.
  - Every individual `SceneObject` and `SceneTypography` now receives its own deterministic camera transform computed from its explicit `depth` property via `Camera2D.applyTransform()`.
  - Objects sharing the exact same layer (e.g. `middleground`) with different depth values visibly separate and move at distinct rates during camera pan and zoom (verified by pixel tests: depth 1.5 moves 3x further than depth 0.5).
  - Overlay elements (`layer: 'overlay'` or `ignore_camera: true`) remain completely fixed with exactly 0.00px camera drift.
- **Independent Animation Tracks (`backend/motion_engine/animation_tracks.js`):**
  - Added dedicated track evaluation engine supporting independent tracks for `position`, `scale`, `rotation`, and `opacity`.
  - Supports `from`/`to` transitions, multi-point `keyframes: [{time, value, easing}]`, segment-level easing (`linear`, `easeOutCubic`, `easeInCubic`, `easeInOutCubic`, `easeOutBack`), and independent `start_time` / `end_time` / `duration`.
  - Integrated into both visual objects and typography layers while preserving existing entrance/exit animations.
- **Complete Typography Timing & Lifecycle:**
  - `backend/motion_engine/typography.js` updated to enforce `start_time`, `duration`, `end_time`, independent animation tracks, entrance effects (`spring_in`, `zoom_in`, `slide_up`, `slide_down`, `slide_left`, `slide_right`, `fade_in`, `none`), and exit effects (`fade_out`, `zoom_out`, `slide_down`, `slide_up`, `none`).
  - Added `duration` and `ignore_camera` to `SceneTypography` schema in `backend/app/schemas/scene.py`.
- **Explicit Warnings for Unsupported Instructions:**
  - `PlanToMotionInstructionAdapter` records explicit warnings for unsupported typography reveal types, unsupported entry/exit animations, and unsupported layer names instead of silent fallbacks.
- **Rendered-Frame Pixel Verification (`backend/motion_engine/verify_rendered_pixels.js`):**
  - Renders actual Canvas frames and analyzes raw RGBA pixel data.
  - Proves:
    1. Distinct pixel movement between objects on the same layer with different depths (40px vs 120px under 80px pan).
    2. Overlay objects experience 0.00px drift under camera pan and zoom.
    3. Independent tracks animate position and scale while companion objects fade out opacity or stay stationary.
    4. Typography renders 0 pixels before start_time, visible pixels during active interval with depth camera displacement, and 0 pixels after end_time.
- **Verification & Test Suite:**
  - 199 automated tests passing across the entire backend suite (30.99s runtime).
  - New dedicated test suite in `backend/tests/test_rendering_accuracy_correction.py`.
  - Real demonstration video generated at `backend/static/demos/task_04_2_1_accuracy_demonstration.mp4` (9.0 seconds, 720x1280 @ 30 FPS, H.264/AAC, 1.35 MB), validated with `ffprobe`.

---

## 14. Task 05.1: Library Foundation & Audio Integration

### Library and licensing
- Added `assets/manifest.json` with 16 curated Kenney sound effects (UI clicks, notification, digital transition/riser/whoosh, impacts, mechanical/door/force-field sounds) and `libs/registry.json` with pinned adapter interfaces.
- Retained each downloaded Kenney pack's original `LICENSE.txt` beside its selected files in `assets/kenney/`. Current source pages and package license files were verified on 2026-12-01 as CC0-1.0; manifests include file and source archive SHA-256 values, source URLs, author, and attribution policy.
- No complete pack was bundled. Runtime catalog loading rejects noncommercial or unrecognized licenses, verifies paths and hashes, supports tag-based search, and automatically creates attribution text when a future asset requires attribution.
- FreePD is permanently closed per its current canonical homepage. No FreePD files were bundled because per-track source and license could not be verified; procedural music is used instead.

### Audio implementation
- Added `backend/app/audio/library.py`, `events.py`, and `mixer.py`; expanded `backend/app/audio/music.py` with deterministic original procedural music in cinematic, technology, documentary, corporate, suspense, and lo-fi moods.
- Extended `AudioInstructions` with mood, volume, fade-in/out, ducking enablement, and bounded ducking strength. `PlanToMotionInstructionAdapter` now preserves the existing per-scene audio cues.
- Updated `MotionCanvasRendererAdapter` to produce the silent Motion Canvas video first, then mix existing edge-tts voiceover, procedural BGM, and scene-timed sound effects into the final AAC stream with FFmpeg. Voice stays at unity; speech is the sidechain detector for BGM compression. Scene cues use declared offsets; scenes without explicit cues use a stable, deterministic effect selected by their metaphor or a scene-boundary transition.
- Added `backend/AUDIO_LIBRARY.md` and `THIRD_PARTY.md`. No database migration or new dependency is required; FFmpeg/ffprobe, existing NumPy, and the existing Node renderer are reused.

### Verification and limitations
- `backend/tests/test_audio_library_task_05_1.py` covers manifest/hash validation, license enforcement, tag search, missing assets, exact deterministic cue timing, all six local music moods, Pydantic audio controls, attribution generation, sidechain attenuation, music fades, AAC mux, and timestamped effect audibility.
- Full backend verification: `PYTHONPATH=. /tmp/venv/bin/pytest -q backend/tests` → **210 passed, 2 existing deprecation warnings, in 55.61s**.
- Generated demonstration: `backend/static/demos/task_05_1_audio_integration_demonstration.mp4` (6.0 seconds, 720×1280, 30 fps H.264 + 44.1 kHz AAC, 143,666 bytes). FFprobe confirmed both streams and exact 6.0-second container duration. The track contains locally generated spoken narration, procedural technology music, and the CC0 click, transition, and impact events at 0.6s, 2.8s, and 4.4s; the automated mixer tests verify audible event timing and sidechain/fade behavior.
- Three existing real-render integration tests also passed: Motion Canvas MP4 generation, advanced composition demo, and Task 04.2.1 accuracy demo. No schema migration or new dependency is required; Render needs the same existing FFmpeg/ffprobe and Node renderer prerequisites.
- Limits: no FreePD track is included; procedural music is intentionally simple oscillator-based underscore, not a sampled music library. Speech-aware ducking uses FFmpeg level compression (not speech recognition); it does not claim beat sync or scene-specific score composition.

---

## 15. Task 05.2: GSAP Motion Integration

### License review
- Reviewed the official GSAP Standard “No Charge” License on 2026-12-01: https://gsap.com/community/standard-license/.
- GSAP is exactly pinned at `3.15.1`. It is used in the existing server-side Node.js/Canvas renderer; it is not exposed as a visual timeline/keyframe editor. The current prompt/production-plan driven video flow does not appear to be a competing Webflow-style no-code visual animation builder under the stated restriction. This is a reasoned scope assessment, **not legal advice or legal approval**; the license does not explicitly settle all AI video SaaS uses. Reassess and seek written permission/legal advice before adding a user-facing visual animation-authoring builder. See `THIRD_PARTY.md` for the fuller qualification.

### Engine integration
- Added `backend/motion_engine/gsap_motion.js`: per-scene paused GSAP timelines, sampled explicitly at the exact requested frame timestamp. Timelines are isolated per scene, disposed after rendering, and never rely on the GSAP ticker. Existing animation tracks remain the fallback for older direct renderer calls and legacy plans.
- Integrated deterministic sampling into `render_cli.js` and `scene_renderer.js`; existing object, typography, camera, parallax, and transition rendering are preserved. `SceneAnimation.stagger` and `SceneCamera.easing`/`animations` flow through the Pydantic schema and `PlanToMotionInstructionAdapter`.
- Supported instructions include independent position/scale/rotation/opacity tracks, from/to and keyframe tracks, overlapping sequenced tweens, ordered stagger reveals, typography tracks, GSAP easing strings (including back/elastic/bounce families), Catmull–Rom path motion, camera pan/zoom animation, and GSAP-eased scene entrance/exit timing. Unsupported properties, malformed paths, and invalid ease names produce explicit warnings and safe fallbacks.
- `MotionCanvasRendererAdapter` logs runtime animation warnings. No Lottie or Kokoro work was started.

### Demonstration and verification
- Generated through the existing production-plan adapter and renderer: `backend/static/demos/task_05_2_gsap_motion_demonstration.mp4`.
- The four scenes demonstrate a cinematic product reveal, kinetic typography, staggered infographic bars, camera movement with layered parallax, curved object paths, and multiple scene transitions. FFprobe reports H.264, 720×1280, 30 fps, 9.6 seconds; this visual-only demonstration has no audio stream.
- Dedicated Node tests: `backend/motion_engine/gsap_motion.test.js`; Python integration tests: `backend/tests/test_gsap_motion_engine.py`. Final full-suite results are recorded after completion.
- No Python dependency, database migration, external service, or new paid infrastructure is required. Render needs the existing Node.js runtime and FFmpeg/libx264 setup; npm installation uses the checked-in lockfile.

---

## 16. Task 05.3: Lottie Animation Integration

### Runtime and license assessment
- Evaluated `@lottiefiles/dotlottie-web@0.83.2` first. The official package declares the MIT license and Node `>=18.17.0` (npm `>=9.5.0`); the repository runtime used for this implementation is Node `v22.23.5`. Official license: https://github.com/LottieFiles/dotlottie-web/blob/main/LICENSE. Official project: https://github.com/LottieFiles/dotlottie-web.
- Proved real frame loading/rendering for both Lottie JSON and `.lottie` in Node against Mimic's existing `@napi-rs/canvas` surface. The actual tests seek timestamps, compare pixels across frames, repeat a timestamp, and verify identical rendered pixels.
- The MIT package license covers the player package, not animation files. Four original task-authored assets were created for Mimic and registered as CC0-1.0 with author, repository source URL, attribution flag, and SHA-256 in `assets/manifest.json`. No third-party animation was downloaded. See `THIRD_PARTY.md`; this record is not legal advice.

### Engine and production-plan integration
- Added `backend/motion_engine/lottie_engine.js` with the library lifecycle (`init()`, deterministic `play(t)`, `preloadPlan(plan)`, `render(ctx, object, sceneTime)`, `dispose()`). It loads local `.json` and `.lottie`, caches one player per registered asset for a render, uses exact frame sampling (no autoplay/ticker), supports scene-local start/duration/end, playback speed, segment and explicit looping, and composites transparent frames into the existing Canvas renderer.
- Lottie objects reuse the current scene renderer's position/scale/rotation/opacity, layer ordering, camera/parallax, and GSAP object transforms. Per-job preload and `finally` cleanup are connected in `backend/motion_engine/render_cli.js`; older plans and non-Lottie objects keep their existing path.
- Extended `SceneObject` and `PlanToMotionInstructionAdapter` for local Lottie asset IDs/paths, playback speed, loop, and segment controls. Remote URLs are explicitly warned and removed. The shared Kenney audio catalog continues to expose only sound-effect records from the combined manifest.
- Added `lottie-vector-engine` to `libs/registry.json`. Asset loading requires a manifest record with an approved commercial-compatible license, author/source/attribution metadata and matching SHA-256. Paths are confined to `assets/lottie` and symlink escapes, unregistered assets, oversized files/layers/surfaces, unsafe ZIP entries, and dotLottie decompression beyond 20 MB are rejected. Default cache limit: eight assets per render; cache cleanup destroys player instances.

### Demonstration and verification
- Added `backend/motion_engine/demos/task_05_3_lottie_render_demo.json` and generated `backend/static/demos/task_05_3_lottie_animation_demonstration.mp4` through Mimic's existing Canvas/FFmpeg CLI. Four scenes demonstrate the shield vector, layered orbital illustration, animated infographic, multiple timed Lottie elements over GSAP-driven typography/object movement, transparency, and scene transitions.
- The MP4 was inspected as representative extracted frames and FFprobe-verified: H.264, 720×1280, 30/1 fps, 13.2 seconds, 1,043,494 bytes; the renderer reported 396 frames and no animation warnings. This is a real render, not a mocked frame export.
- Node rendering tests: `npm test` in `backend/motion_engine` → 17 passed, including actual Canvas pixels, deterministic repeat seeks, timing/speed/segments/looping, JSON and `.lottie` loading, cache limits, unsafe archive and path handling, transparent compositing with GSAP, warnings and disposal.
- Python adapter/schema and shared library tests: `PYTHONPATH=. /tmp/mimic-venv/bin/pytest -q backend/tests/test_gsap_motion_engine.py backend/tests/test_audio_library_task_05_1.py` → 15 passed, 1 existing Starlette deprecation warning. Full backend suite: `PYTHONPATH=. /tmp/mimic-venv/bin/pytest -q backend/tests` → **214 passed, 2 existing deprecation warnings, in 78.36s**.

### Limitations and deployment
- Unsupported: state machines, theme switching, selection of alternate animation names/indices, expression evaluation, embedded audio, 3D rendering, remote sources, arbitrary inline animation JSON, and non-Lottie formats. The adapter reports unsupported requests; it does not claim these features work.
- Requires the existing Node.js + Canvas + FFmpeg rendering setup and checked-in npm lockfile; package minimum is Node 18.17, validated here on 22.23.5. No Python dependency, database migration, hosted service, API key, or GPU is required.

---

## 17. Task 05.4: 3D Rendering Engine Integration

### Feasibility and runtime assessment
- Evaluated headless 3D rendering in Node.js using Three.js (`three@0.183.0`, MIT) and the native WebGPU headless rasterizer `@headless-three/renderer@0.4.5` (MIT).
- Verified that `@headless-three/renderer` runs without a display server or physical GPU by targeting Mesa's CPU-based Vulkan software rasterizer (Lavapipe / `libvulkan_lvp.so`).
- Verified exact deterministic frame sampling at arbitrary timestamps `t`, perspective and orthographic camera projections, directional/fill/ambient lighting, PBR standard materials, transparent background rendering (`setClearColor(0, 0)`), and direct RGBA pixel compositing onto `@napi-rs/canvas` offscreen buffers.
- Verified GLB binary model loading via official GLTF loader and procedural geometry generation (box, sphere, cylinder, torus, smart_device).

### 3D engine and production-plan integration
- Created `backend/motion_engine/three_engine.js` implementing the standard engine lifecycle (`init()`, `ensureRenderer()`, `preloadPlan(plan)`, `render(ctx, object, sceneTime, sceneDuration, width, height, accentColor)`, `dispose()`).
- Added support for 3D object properties: `camera_3d` (perspective/orthographic, fov, position, target, orbit controls), `lighting_3d` (key/fill/ambient light colors and intensities), `exploded_view` and `animation_3d` (sub-assembly component separation), and 3D Euler rotations.
- Integrated `ThreeEngine` into `scene_renderer.js` and `render_cli.js`. 3D objects (types `3d`, `model_3d`, `three_d`) render to transparent offscreen buffers and composite into the existing 2D/2.5D Canvas pipeline, respecting layering, GSAP transforms, Lottie overlays, and typography.
- Extended `PlanToMotionInstructionAdapter` to preserve 3D object properties while issuing explicit warnings for remote model URLs, unsupported geometry primitives, camera types, or material shaders.
- Asset security and integrity: model assets are validated against `assets/manifest.json`, verified for approved commercial license, enforced under 25 MB max size, checked for SHA-256 hash match, and strictly protected against path traversal outside the repository root.

### Demonstration and verification
- Authoring: Created original multi-component procedural GLB `assets/models/smart_device.glb` (85,516 bytes, CC0-1.0) and registered it in `assets/manifest.json`.
- Generated 3-scene commercial demonstration MP4: `backend/static/demos/task_05_4_3d_commercial_demonstration.mp4` (11.0 seconds, 720×1280, 30 fps H.264, 1,309,410 bytes, 330 frames).
  - Scene 1 (3.5s): Cinematic product reveal with perspective camera orbit and rim lighting.
  - Scene 2 (4.0s): Exploded product view separating five precision sub-assemblies (chassis, bezel, display, optical sensor, crown) with Lottie badge and technical typography.
  - Scene 3 (3.5s): Closing brand lockup with dramatic lighting and call-to-action typography.
- Extracted and visually inspected representative frames at `t=1.5s`, `t=5.5s`, and `t=9.5s` confirming 3D metallic shading, specular highlights, clean exploded separation, and crisp Canvas compositing.
- FFprobe confirmed container validity: H.264 video (`720x1280`, 30 fps, 330 frames, duration 11.0s).
- Tests:
  - Node engine suite: `npm test` in `backend/motion_engine/` → **27 passed, 0 failed** (10 Three.js tests + 9 Lottie tests + 8 GSAP tests).
  - Python suite: `backend/tests/test_three_rendering_engine.py` → **4 passed, 0 failed**.
  - Full backend test suite: `PYTHONPATH=. /tmp/venv/bin/pytest backend/tests/` → **218 passed, 0 failed, 2 existing deprecation warnings in 71s**.

### Deployment and limitations
- **Docker/Render requirements:** Added `libvulkan1` and `mesa-vulkan-drivers` to `Dockerfile`, copied `assets/` into `/app/assets/`, and set `ENV VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.json`. This provides Lavapipe software rendering in Render's Debian container without requiring GPU instances.
- **Limitations:** Custom GLSL/WGSL shaders, post-processing bloom/depth-of-field passes, dynamic shadow map cascades, skeletal skinning, and remote model URLs are unsupported and produce explicit warnings.
