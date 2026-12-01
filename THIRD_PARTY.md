# Third-party assets and license verification

Mimic ships a **small, explicitly curated subset** of Kenney's audio assets. It does not bulk-scrape or bundle complete packs. The original `LICENSE.txt` for each included pack is retained beside the selected files under `assets/kenney/`.

## Kenney audio

The selected UI Audio, Digital Audio, Impact Sounds, and Sci-fi Sounds pages were checked on 2026-12-01. Their live Kenney asset pages identify each downloadable package as CC0 licensed; each downloaded package's preserved `LICENSE.txt` also states Creative Commons Zero and permits commercial use. Kenney's support page says attribution is not required. Records include the source pack URL, pack archive SHA-256, per-file SHA-256, author, license, and verification date in `assets/manifest.json`. Archive hashes and file hashes pin the exact bytes used, even if a future upstream download changes.

- UI Audio: https://kenney.nl/assets/ui-audio
- Digital Audio: https://kenney.nl/assets/digital-audio
- Impact Sounds: https://kenney.nl/assets/impact-sounds
- Sci-fi Sounds: https://kenney.nl/assets/sci-fi-sounds
- License FAQ: https://kenney.nl/support

Only the individual files listed in `assets/manifest.json` are distributed. No `Kenney` logo or branded artwork is included. Attribution is marked `false` for these CC0 files. The library adapter can generate an `attribution.txt` automatically for any future manifest records whose `attribution_required` is `true`.

## FreePD background music

No FreePD music is bundled. On the verification date, the current FreePD homepage stated that the service was permanently closed and that hosting and maintenance had ceased. Without accessible original track files and verifiable per-track license/source evidence, integrating a mirror would violate Mimic's rule that unknown-license assets must not be used. Procedural tracks are generated locally by Mimic instead. Reconsider FreePD only if verifiable source files and licenses become available from an authorized source.

## Policy

- Unknown or non-commercial license: do not add the asset.
- No CC-BY-NC assets.
- Do not infer a license from a search result or from the word “free”; inspect the source page and retained license file.
- Update this record and the manifest's verification date whenever assets are added or their source package changes.

## GSAP animation engine

- **Package/version:** `gsap@3.15.1` (exactly pinned in `backend/motion_engine/package.json` and `package-lock.json`). The core GSAP runtime is used for paused, frame-sampled timelines. Motion paths are interpolated locally as Catmull–Rom paths and do not load an extra GSAP plugin.
- **License reviewed:** GSAP Standard “No Charge” License, official source: https://gsap.com/community/standard-license/ (reviewed 2026-12-01).
- **Scope assessment, not legal advice:** the license grants use in websites, web applications, and digital interfaces, and restricts tools that let users build visual animations without code where the tool competes with Webflow's visual animation-building capability. Mimic currently uses GSAP internally in its server-side Canvas-to-video renderer; the current product flow is prompt/production-plan driven and does not expose a Webflow-style visual animation timeline or no-code web-animation builder. On that limited description, the current rendering integration does not appear to fall within the stated competitive-builder restriction. The license does not expressly resolve every AI video-generation SaaS scenario, so this is not legal approval or a guarantee. Reassess and obtain legal advice or written permission before adding a user-facing visual timeline/keyframe animation builder or materially changing the product into a competing visual animation authoring tool.
- The package is not redistributed as a standalone product. Preserve GSAP notices and follow the license terms when distributing the application. Do not remove proprietary notices or branding.

## Lottie renderer and bundled vector assets

- **Runtime package:** `@lottiefiles/dotlottie-web@0.83.2`, exact-pinned in `backend/motion_engine/package.json` and `package-lock.json`. The package metadata declares MIT and Node `>=18.17.0` / npm `>=9.5.0`; its official license and project sources are https://github.com/LottieFiles/dotlottie-web/blob/main/LICENSE and https://github.com/LottieFiles/dotlottie-web. The package is used only as a local Node/WASM Canvas renderer; it does not call LottieFiles services. Its MIT terms apply to the player package, **not** to animation files.
- **Compatibility verification:** exercised in the repository's Node `v22.23.5` runtime with the existing `@napi-rs/canvas` 2D context. Tests load actual `.json` and `.lottie` files, sample frame timestamps and compare rendered pixels after repeat seeks. The package's advertised Node support alone was not treated as proof; see `backend/motion_engine/lottie_engine.test.js`.
- **Bundled animations:** `assets/lottie/` contains four original, task-authored vector assets (three JSON files and one `.lottie` package). They are recorded as CC0-1.0, authored by Mimic project contributors, with the repository as source and SHA-256 integrity values in `assets/manifest.json`. No third-party animation was downloaded; the .lottie container does not grant rights to the animation it contains. These records describe original project assets and do not constitute legal advice.
- **Safety/runtime:** the renderer loads only manifest-registered assets with an approved commercial-compatible license, required author/source/attribution metadata and matching SHA-256; it rejects remote URLs, paths outside `assets/lottie`, symlink escapes, oversized JSON/layers, unsafe ZIP members and expansion bombs. The per-engine cache defaults to eight assets and is disposed after a render job. Canvas surfaces are capped at 2048 pixels per side and 4 megapixels per asset.
- **Supported scope:** standard local Lottie JSON and dotLottie archives, deterministic frame seeking, scene-local playback speed/loop/segment/timing, transparent Canvas compositing and parent-renderer position/scale/rotation/opacity/layer order. The demo assets are original and intentionally modest in vector complexity.
- **Unsupported/limited:** state machines, expression evaluation, embedded audio, theme switching, animation selection by name/index, remote URLs, arbitrary inline animation data, 3D rendering, and non-Lottie assets are not implemented. Unsupported plan features generate warnings; they are not silently represented as working. Complex unsupported Lottie features may render incompletely in the underlying runtime.

## Three.js 3D rendering engine and WebGPU headless rasterizer

- **Three.js package/version:** `three@0.183.0`, exactly pinned in `backend/motion_engine/package.json` and `package-lock.json`. The package declares MIT license; official repository source: https://github.com/mrdoob/three.js/blob/dev/LICENSE. Three.js provides scene graph management, 3D procedural primitives, camera abstractions (perspective and orthographic), lighting (directional, ambient, point, hemisphere), standard PBR materials (`MeshStandardMaterial`, `MeshPhysicalMaterial`), and official GLTF/GLB binary parser (`GLTFLoader`).
- **Headless rasterizer package/version:** `@headless-three/renderer@0.4.5`, exactly pinned in `backend/motion_engine/package.json` and `package-lock.json`. The package declares MIT license; official source: https://github.com/lucas-schuermann/headless-three. It provides a native `wgpu` Rust-backed WebGPU device rasterizer that renders Three.js scenes headlessly in Node.js without requiring a browser, display server (X11/Wayland), or dedicated hardware GPU. It executes on standard Linux CPU via Mesa Lavapipe software Vulkan driver (`mesa-vulkan-drivers`).
- **Compatibility verification:** tested in Node.js `v22.x` and `v20.x` on Linux with Lavapipe. Renders 3D geometry with transparent clear color (`setClearColor(0, 0)`), exports raw RGBA byte buffers, and composites onto `@napi-rs/canvas` offscreen buffers. Determinism verified across repeated timestamp samples. See `backend/motion_engine/three_engine.test.js`.
- **Bundled 3D models:** `assets/models/smart_device.glb` is an original multi-component hardware device model (85,516 bytes) authored specifically for Mimic by project contributors. Recorded as CC0-1.0 in `assets/manifest.json` with SHA-256 `256c6ec786872b053275da66ea0f37c7a193e8f19e9aa997568a22ac0c7b351e`. No proprietary or branded CAD models or third-party 3D scans are used.
- **Safety/runtime:** the 3D engine strictly loads models registered in `assets/manifest.json` or local relative paths within `assets/models/`, verifying file existence, maximum file size (25 MB limit), and SHA-256 integrity. Remote model URLs (`http://`, `https://`) and path traversal attempts outside the repository root are strictly blocked.
- **Supported scope:** procedural primitives (box, cube, sphere, cylinder, torus, cone, plane, smart_device), PBR standard materials, perspective and orthographic cameras, orbit/pan/zoom animations, directional/fill/ambient lighting, exploded view sub-assembly separation, and transparent Canvas compositing.
- **Unsupported/limited:** custom GLSL/WGSL shaders, post-processing passes (bloom, depth-of-field, motion blur), morph targets, and complex skeletal skinning rigs are unsupported and produce explicit warnings.
