import uuid
from typing import List, Dict, Any, Optional
from ..schemas.production_plan import (
    ProductionPlanSchema, ProjectSettingsSummary, CreativeDirectionSummary,
    ProductionScript, ScriptBeat, AudioInstructions, RenderingSettings
)
from ..schemas.scene import SceneSchema, SceneBackground, SceneObject, SceneTypography, SceneAudioCue
from ..schemas.visual_dna import VisualDNAProfile
from ..creative.director import CreativeDirector


class ProductionPlanner:
    """Compiles project inputs and creative requirements into an executable ProductionPlanSchema."""

    @classmethod
    def compile_plan(
        cls,
        project_id: str,
        topic: str,
        scenes_input: Optional[List[Dict[str, Any]]] = None,
        dna_profile: Optional[VisualDNAProfile] = None,
        voice_id: str = "en-US-ChristopherNeural",
        accent_color: str = "#FFB800"
    ) -> ProductionPlanSchema:
        plan_id = str(uuid.uuid4())
        raw_beats = scenes_input if scenes_input else CreativeDirector.generate_beat_sheet(topic)

        storyboard: List[SceneSchema] = []
        script_beats: List[ScriptBeat] = []
        full_narration_parts = []
        scene_ids = []

        for idx, item in enumerate(raw_beats):
            sc_id = str(item.get("id", idx + 1))
            title = item.get("title", f"Beat {idx+1}")
            narration = item.get("narration", "")
            metaphor = item.get("metaphor") or CreativeDirector.detect_metaphor(narration + " " + title)
            badge = item.get("badge", f"CONCEPT {idx+1}")
            keyphrase = item.get("keyphrase", "")

            full_narration_parts.append(narration)
            scene_ids.append(sc_id)

            script_beats.append(ScriptBeat(
                beat_id=sc_id,
                title=title,
                narration=narration,
                estimated_seconds=8.0
            ))

            scene = SceneSchema(
                scene_id=sc_id,
                index=idx,
                duration=6.0,
                badge=badge,
                title=title,
                narration=narration,
                keyphrase=keyphrase,
                metaphor=metaphor,
                background=SceneBackground(color_hex="#080B10", grid_overlay=True),
                objects=[
                    SceneObject(
                        object_id=f"obj_{sc_id}",
                        type="metaphor",
                        metaphor=metaphor,
                        color_hex=accent_color
                    )
                ],
                typography=[
                    SceneTypography(text=badge, role="badge", font_size=18, color_hex="#00F0FF", position_y=0.18),
                    SceneTypography(text=title, role="title", font_size=32, color_hex="#FFFFFF", position_y=0.24),
                    SceneTypography(text=keyphrase, role="callout", font_size=24, color_hex=accent_color, position_y=0.75)
                ],
                audio_cues=[
                    SceneAudioCue(cue_id=f"cue_enter_{sc_id}", type="sfx", sound_name="whoosh", volume=0.4),
                    SceneAudioCue(cue_id=f"cue_beat_{sc_id}", type="sfx", sound_name="blip", timestamp_offset=1.5, volume=0.5)
                ]
            )
            storyboard.append(scene)

        return ProductionPlanSchema(
            plan_id=plan_id,
            project_id=project_id,
            project_settings=ProjectSettingsSummary(aspect_ratio="9:16", resolution="720p", width=720, height=1280, fps=30),
            creative_direction=CreativeDirectionSummary(topic=topic),
            script=ProductionScript(
                title=f"Mastering {topic}",
                hook=raw_beats[0].get("narration", "") if raw_beats else "",
                beats=script_beats,
                cta=raw_beats[-1].get("narration", "") if raw_beats else "",
                full_narration=" ".join(full_narration_parts)
            ),
            storyboard=storyboard,
            scene_sequence=scene_ids,
            audio_instructions=AudioInstructions(voice_id=voice_id, bgm_track="ambient_synth_loop"),
            rendering_settings=RenderingSettings(engine_type="legacy_pillow_ffmpeg")
        )
