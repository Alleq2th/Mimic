# Audio library and mix bus (Task 05.1)

## What runs

- `assets/manifest.json` is the versioned catalog. Every included file has a stable asset ID, type, tags, path, license, author, source, attribution flag, SHA-256, source-pack SHA-256, and verification date.
- `libs/registry.json` pins the library adapter interfaces.
- `backend/app/audio/library.py` validates catalog records, refuses unknown/non-commercial licenses, confines paths to the repository, verifies file hashes, supports tag search, and emits due events once through `play(t)`.
- `backend/app/audio/events.py` schedules explicit per-scene `audio_cues` or deterministic scene-start effects. There is no random asset choice. Unknown/missing sound names are skipped with a warning.
- `backend/app/audio/music.py` generates original deterministic instrumental loops locally for cinematic, technology, documentary, corporate, suspense, and lo-fi moods. It uses existing NumPy and standard-library WAV output.
- `backend/app/audio/mixer.py` builds an FFmpeg audio bus, retains the voice at unity, uses speech-sidechain compression for background music, applies global music fades, schedules effects in milliseconds, and AAC-muxes the result into the existing video. The motion renderer now renders silent video first and applies this mix bus after rendering.

## Use in a production plan

`AudioInstructions` provides `bgm_volume` (0..1), `music_mood`, `music_fade_in_seconds`, `music_fade_out_seconds`, `voiceover_ducking_enabled`, and `ducking_db` (-30..0). Scene `audio_cues` retain their existing fields. Cue `sound_name` may be a manifest ID or one of `blip`, `click`, `ui_click`, `notification`, `riser`, `whoosh`, `transition`, `impact`, `metal`, `mechanical`, `digital`, or `laser`. Cues play at cumulative scene start plus `timestamp_offset`. With no explicit cue, a deterministic asset is picked from the scene's exact metaphor; otherwise the scene receives a stable transition cue. `sfx_enabled=false` disables both explicit and generated cues.

## Requirements and limits

- Runtime requires the existing Python requirements, FFmpeg/ffprobe, and the existing Node Motion Canvas renderer. No new Python or Node dependency is added by Task 05.1.
- Music is synthesized locally, with no paid API, key, model download, or GPU. The oscillator profiles are original procedural material, not licensed third-party music.
- Four small Kenney CC0 packs were verified and their original license files are retained beside the selected sound files; the manifest lists only curated selections.
- FreePD is permanently closed according to its current canonical homepage; no FreePD audio is included because a currently accessible, verifiable track/license pair could not be established. See `THIRD_PARTY.md`.
- The current edge-tts speech path remains unchanged. This task does not add transcription, beat detection, music classification, or intelligent speech segmentation. Ducking is level-based sidechain compression, not transcript-aware.
- `attribution.txt` is generated during adapter initialization when at least one catalog entry requires attribution; none of the included CC0 records requires it.

## Checks

Run `PYTHONPATH=. pytest backend/tests`. Task 05.1 tests generate short synthetic streams locally and verify catalog integrity, license refusal, search, missing-file handling, exact event offsets, procedural moods, schema ranges, sidechain attenuation, fade edges, AAC mux, and timestamped SFX. No online provider is needed for tests.
