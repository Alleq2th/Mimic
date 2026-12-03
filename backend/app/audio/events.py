"""Translate visual scene boundaries and declared audio cues into exact-time SFX."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .library import KenneyAudioAdapter, ScheduledSound
from .mixer import AudioEvent


ALIASES = {
    "blip": "kenney-ui-audio-click1", "click": "kenney-ui-audio-click1", "ui_click": "kenney-ui-audio-click1",
    "notification": "kenney-digital-audio-threetone1", "riser": "kenney-digital-audio-highup",
    "whoosh": "kenney-digital-audio-phasejump1", "transition": "kenney-digital-audio-phasejump1",
    "impact": "kenney-impact-sounds-impactgeneric-light-000", "metal": "kenney-sci-fi-sounds-impactmetal-000",
    "mechanical": "kenney-sci-fi-sounds-dooropen-000", "digital": "kenney-sci-fi-sounds-laserlarge-000",
    "laser": "kenney-sci-fi-sounds-laserlarge-000",
    # Story-engine cue names, mapped to the closest real file in the local library.
    "whoosh_snap": "kenney-digital-audio-phasejump1", "swoosh": "kenney-digital-audio-phasejump1",
    "sub_boom": "kenney-impact-sounds-impactmetal-heavy-000", "boom": "kenney-impact-sounds-impactmetal-heavy-000",
    "hit": "kenney-impact-sounds-impactmetal-heavy-000", "bass_hit": "kenney-impact-sounds-impactmetal-heavy-000",
    "heartbeat": "kenney-impact-sounds-impactgeneric-light-000", "thud": "kenney-impact-sounds-impactgeneric-light-000",
    "shimmer": "kenney-digital-audio-threetone1", "chime": "kenney-digital-audio-threetone1",
    "sparkle": "kenney-ui-audio-rollover1", "tick": "kenney-ui-audio-switch1",
    "glass": "kenney-impact-sounds-impactglass-medium-000", "drop": "kenney-digital-audio-lowdown",
    "rise": "kenney-digital-audio-highup",
}

METAPHOR_ASSET = {
    "money": "kenney-impact-sounds-impactmetal-heavy-000", "coins": "kenney-impact-sounds-impactmetal-heavy-000",
    "finance": "kenney-impact-sounds-impactmetal-heavy-000", "payment": "kenney-impact-sounds-impactmetal-heavy-000",
    "shield": "kenney-sci-fi-sounds-forcefield-000", "security": "kenney-sci-fi-sounds-forcefield-000",
    "door": "kenney-sci-fi-sounds-dooropen-000", "portal": "kenney-sci-fi-sounds-dooropen-000",
    "server": "kenney-sci-fi-sounds-computernoise-000", "database": "kenney-sci-fi-sounds-computernoise-000",
    "code": "kenney-sci-fi-sounds-computernoise-000", "network": "kenney-digital-audio-laser1",
    "data_packet": "kenney-digital-audio-laser1", "growth": "kenney-digital-audio-threetone1",
    "chart": "kenney-digital-audio-threetone1", "workflow": "kenney-ui-audio-switch1",
}


@dataclass(frozen=True)
class EventBuildResult:
    events: tuple[AudioEvent, ...]
    warnings: tuple[str, ...]


def build_audio_events(scenes: list[dict[str, Any]], library: KenneyAudioAdapter, *, enabled: bool = True) -> EventBuildResult:
    """Use explicit cues where supplied; otherwise cue a stable SFX at scene start.

    This is deterministic: the scene's declared cue or its literal metaphor selects one
    fixed asset. No random variant selection is used.
    """
    if not enabled:
        return EventBuildResult((), ())
    start = 0.0
    scheduled: list[AudioEvent] = []
    warnings: list[str] = []
    for index, scene in enumerate(scenes):
        scene_duration = max(0.0, float(scene.get("duration", 0.0)))
        cues = scene.get("audio_cues") or []
        if cues:
            for cue_index, cue in enumerate(cues):
                requested = str(cue.get("sound_name", "")).strip()
                asset_id = requested if requested in library.assets else ALIASES.get(requested.lower())
                asset = library.assets.get(asset_id) if asset_id else library.resolve(requested)
                timestamp = start + max(0.0, float(cue.get("timestamp_offset", 0.0)))
                if asset is None:
                    warnings.append(f"Scene {index + 1} cue '{requested or 'unknown'}' has no available library asset; skipped.")
                    continue
                path = library.asset_path(asset)
                if path is None:
                    warnings.append(f"Audio asset '{asset.id}' is missing; cue skipped.")
                    continue
                scheduled.append(AudioEvent(asset.id, timestamp, float(cue.get("volume", 0.5)), str(cue.get("cue_id", f"scene-{index}-cue-{cue_index}")), str(path)))
        else:
            metaphor = str(scene.get("metaphor", "")).strip().lower().replace(" ", "_")
            asset_id = METAPHOR_ASSET.get(metaphor, "kenney-digital-audio-phasejump1")
            asset = library.assets.get(asset_id)
            if asset is not None:
                path = library.asset_path(asset)
                if path is not None:
                    scheduled.append(AudioEvent(asset.id, start, 0.35, f"scene-{index}-visual-start", str(path)))
                else:
                    warnings.append(f"Audio asset '{asset.id}' is missing; scene-start cue skipped.")
        start += scene_duration
    return EventBuildResult(tuple(sorted(scheduled, key=lambda event: (event.timestamp, event.event_id))), tuple(warnings))
