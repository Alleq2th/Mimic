# MIMIC: AI Motion Graphics & Video Cloning Engine (v2)

> **Live In-Browser Studio:** [alleq2th.github.io/Mimic](https://alleq2th.github.io/Mimic/)  
> Zero-dependency, pure HTML5 Canvas + Web Audio API. Runs 100% in the browser or on any static host.

---

## 🚀 What is Mimic?

Mimic is an AI-powered motion graphics studio engineered to create high-converting, high-retention 9:16 vertical shorts (TikTok, YouTube Shorts, Instagram Reels) bar-for-bar.

### 🔑 Key Capabilities
1. **Literal Visual Metaphor Engine (`metaphors.js`):**
   - No generic circles or bland text. When the voiceover says **door**, an animated door swings open with light spill.
   - When it says **chain**, interlocking steel links pull taut and shatter with spark particles.
   - When it says **money** or **cash**, dollar stacks fan out and coin piles count up in real-time.
   - 25+ production-grade vector metaphors: `door`, `lock`, `unlock`, `shield`, `firewall`, `server`, `terminal`, `cash`, `coins`, `chain`, `chartup`, `chartdown`, `phone`, `magnify`, `globe`, `target`, `rocket`, `bulb`, `lightning`, `warn`, `clock`, `brain`, `hourglass`, `building`, `key`.
2. **Brand & Reference Video Ingestion (`extractor.js`):**
   - **Logo Dropzone:** Drop in any brand SVG or PNG logo to extract primary and accent colors, creating a customized brand theme in seconds.
   - **Video Deconstructor:** Drop in any reference video to reverse-engineer its visual palette, scene cut frequency, and pacing.
3. **Sound-Visual Synchronization (`sfx.js` & `music.js`):**
   - Frame-accurate procedural sound effects synthesized directly via the Web Audio API (`whoosh`, `creak`, `coin`, `clank`, `pop`, `type`, `ding`, `alarm`, `hit`).
   - Generative tension, cyber, and lo-fi soundtrack engine with automated ducking.
4. **Kinetic Typography & Progress Docks (`engine.js`):**
   - Word-by-word highlighted subtitles.
   - Floating 5-concept progress dock with active stage markers.
   - Built-in speech synthesis synchronization.
5. **Instant One-Click Export:**
   - Records canvas stream + Web Audio bus directly to high-quality `.webm` video for immediate download.

---

## 🛠️ Codebase Structure

| File | Concern | Description |
| :--- | :--- | :--- |
| `index.html` | **Studio UI** | Dark-mode interface with prompt prompter, brand asset uploader, audio rack, and canvas player. |
| `metaphors.js` | **Visual Metaphors** | 25+ animated SVG/Canvas vector graphics with keyword resolution rules and SFX hooks. |
| `engine.js` | **Renderer & Timeline** | Master 60 FPS canvas loop, kinetic subtitles, progress dock, and speech synthesis runner. |
| `director.js` | **Script & Scene Planner** | NLP parser translating prompts into timed scene objects with automatic metric and metaphor detection. |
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
