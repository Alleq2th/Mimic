import uuid
from typing import List, Dict, Any, Optional
from ..schemas.production_plan import (
    ProductionPlanSchema, ProjectSettingsSummary, CreativeDirectionSummary,
    ProductionScript, ScriptBeat, AudioInstructions, RenderingSettings
)
from ..schemas.scene import SceneSchema, SceneBackground, SceneObject, SceneTypography, SceneAudioCue
from ..schemas.visual_dna import VisualDNAProfile
from ..creative.director import CreativeDirector
from ..creative.metaphor_engine import MetaphorEngine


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

        # Inherit styling accents from Visual DNA if present
        if dna_profile and hasattr(dna_profile, 'color_palette') and dna_profile.color_palette:
            accent_color = dna_profile.color_palette.accent or accent_color

        storyboard: List[SceneSchema] = []
        script_beats: List[ScriptBeat] = []
        full_narration_parts = []
        scene_ids = []

        current_time = 0.0

        for idx, item in enumerate(raw_beats):
            sc_id = str(item.get("id", idx + 1))
            title = item.get("title", f"Beat {idx+1}")
            narration = item.get("narration", "")
            duration = float(item.get("duration", 6.0))
            
            # Select rich metaphor and legacy keyword
            metaphor_detail = CreativeDirector.select_visual_metaphor(
                text=narration + " " + title,
                topic=topic,
                narrative_beat="hook" if idx == 0 else ("cta" if idx == len(raw_beats) - 1 else "mechanism")
            )
            legacy_metaphor = item.get("metaphor") or MetaphorEngine.get_legacy_metaphor_keyword(metaphor_detail)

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
                duration=duration,
                start_time=round(current_time, 2),
                end_time=round(current_time + duration, 2),
                purpose=f"Execute beat {idx+1} for {topic}",
                narrative_beat="hook" if idx == 0 else ("call_to_action" if idx == len(raw_beats) - 1 else "core_concept"),
                badge=badge,
                title=title,
                narration=narration,
                keyphrase=keyphrase,
                metaphor=legacy_metaphor,
                metaphor_detail=metaphor_detail,
                background=SceneBackground(color_hex="#080B10", grid_overlay=True),
                objects=[
                    SceneObject(
                        object_id=f"obj_{sc_id}",
                        type="metaphor",
                        metaphor=legacy_metaphor,
                        color_hex=accent_color,
                        properties={
                            "detailed_object": metaphor_detail.visual_object,
                            "concept": metaphor_detail.concept
                        }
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
            current_time += duration

        total_duration = sum(sc.duration for sc in storyboard)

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
            rendering_settings=RenderingSettings(engine_type="motion_canvas", output_format="mp4"),
            target_duration_seconds=round(total_duration, 2),
            actual_duration_seconds=round(total_duration, 2)
        )
