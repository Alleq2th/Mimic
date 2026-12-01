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
