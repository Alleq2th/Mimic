# MIMIC: AI Motion Graphics & Video Cloning Engine (v3.0)

> **Live In-Browser Studio:** [alleq2th.github.io/Mimic](https://alleq2th.github.io/Mimic/)  
> Zero-dependency, pure HTML5 Canvas + Web Audio API + Web MediaStream Pipeline. Runs 100% in the browser or on any static host.

---

## 🚀 What's New in v3.0

1. **Per-Scene Timeline Audio & SFX Controls:**
   - Visual SFX track on every scene card. Add, adjust timestamps, and delete tactile sound cues (`whoosh`, `creak`, `coin`, `clank`, `pop`, `type`, `ding`, `alarm`, `hit`).
   - Generative soundtrack beat selector: Sub-bass Tension, Cyber Arp, or Lo-Fi Pulse.

2. **Multi-Voice Narration Engine (`tts.js`):**
   - Independent voice actor selection per scene:
     - 🎙️ **Alex (Authoritative Lead)**
     - ⚡ **Marcus (Fast & Energetic)**
     - 🎬 **Morgan (Deep Cinematic)**
     - 💻 **Cyber Narrator**
   - Per-scene speech speed (rate), pitch, and start delay controls for dramatic pacing.

3. **Live AI Video Generation & Footage Compositor (`videogen.js`):**
   - Generate AI b-roll footage directly from each scene's script.
   - Canvas composites generated video footage as background layers underneath kinetic typography, metaphors, and progress docks.
   - Supports plug-and-play AI video endpoints (Fal / Replicate / Runway / Luma / Sora) with automatic procedural fallbacks.

4. **Frame-Accurate Video Render Pipeline (`engine.js`):**
   - **Per-Scene Clip Export:** One-click download of individual scene clips (`scene_01.webm`, `scene_02.webm`).
   - **Full Storyboard Render:** High-bitrate 6000 kbps export of the entire storyboard with real-time percentage progress bar.

---

## 🛠️ Monorepo Architecture

| File | Concern | Description |
| :--- | :--- | :--- |
| `index.html` | **Studio UI** | Dark-mode timeline editor, scene cards, audio rack, video preview, and progress bar. |
| `engine.js` | **Renderer & Timeline** | 60 FPS canvas loop, video footage layer, kinetic subtitles, progress dock, and offline render pipeline. |
| `tts.js` | **Multi-Voice Engine** | Per-scene voice actor sequencing, pitch/rate modulation, and turn-taking narration. |
| `videogen.js` | **AI Video Compositor** | Generates scene video footage and connects video elements to the canvas renderer. |
| `metaphors.js` | **Visual Metaphors** | 25+ animated SVG/Canvas vector graphics with keyword resolution rules and SFX hooks. |
| `director.js` | **Script & Scene Planner** | NLP parser translating prompts into timed scene objects with metric and metaphor detection. |
| `extractor.js` | **Brand & Video Ingestion**| Real-time color extraction from logos (PNG/SVG) and pacing analysis from reference videos. |
| `sfx.js` | **Procedural SFX** | Web Audio API synthesizer for tactile clicks, whooshes, coins, and mechanical impacts. |
| `music.js` | **Generative Scores** | Dynamic tension, cyber, and lo-fi background beats. |
| `MIMIC_HANDOVER.md` | **Master Architecture** | Comprehensive monorepo architecture and developer roadmap. |

---

## 🌐 Launch on GitHub Pages

1. In this repository, go to **Settings** → **Pages**.
2. Under **Build and deployment**, set Source to **Deploy from a branch**.
3. Choose branch `main` and folder `/ (root)`.
4. Click **Save**. Within 60 seconds, your studio is live at:  
   `https://alleq2th.github.io/Mimic/`

---
*Built for Greg Allen (Alleq2th). All rights reserved.*
