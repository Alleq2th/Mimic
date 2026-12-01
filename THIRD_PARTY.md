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
