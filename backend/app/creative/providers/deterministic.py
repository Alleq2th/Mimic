import math
import uuid
from typing import List, Dict, Any, Optional
from .base import CreativeGenerationProvider
from ...schemas.creative import (
    CreativeBrief, CreativeDirection, SceneRegenerateRequest, VisualMetaphorDetail
)
from ...schemas.production_plan import (
    ProductionPlanSchema, ProjectSettingsSummary, CreativeDirectionSummary,
    ProductionScript, ScriptBeat, AssetReference, AudioInstructions, RenderingSettings
)
from ...schemas.scene import (
    SceneSchema, SceneBackground, SceneObject, SceneTypography, SceneCamera,
    SceneLighting, SceneAnimation, SceneTransition, SceneAudioCue
)
from ...schemas.visual_dna import VisualDNAProfile
from ...schemas.common import ProductionMode
from ..metaphor_engine import MetaphorEngine
from ...planning.validator import CreativePlanValidator


class DeterministicCreativeProvider(CreativeGenerationProvider):
    """
    Robust local creative generation engine that requires zero external API keys or paid services.
    Employs structured creative taxonomies, semantic metaphor extraction, and strict timing calibration.
    """

    async def generate_directions(
        self,
        brief: CreativeBrief,
        dna: Optional[VisualDNAProfile] = None
    ) -> List[CreativeDirection]:
        """
        Generates 2-3 meaningfully distinct creative directions tailored to the brief and mode.
        """
        topic = brief.topic
        obj = brief.objective.lower()
        is_mode_b = brief.creation_mode == ProductionMode.reference_reconstruction and dna is not None

        if is_mode_b:
            # Mode B: Reference Reconstruction directions preserving DNA techniques
            palette_note = f"Primary {dna.color_palette.primary}, Accent {dna.color_palette.accent}"
            tempo = getattr(dna.editing_rhythm, "rhythm_curve", "dynamic") if getattr(dna, "editing_rhythm", None) else "dynamic"
            camera_style = getattr(dna.camera_movement, "panning_style", "static_with_micro_zooms") if getattr(dna, "camera_movement", None) else "static_with_micro_zooms"

            d1 = CreativeDirection(
                direction_id="dir_dna_faithful_reconstruction",
                title="Faithful Reference Reconstruction",
                concept=f"Direct structural and visual reconstruction of the reference DNA applied to '{topic}'.",
                main_visual_approach=f"Replicates the reference's composition density ({dna.composition.visual_density.value if hasattr(dna.composition.visual_density, 'value') else dna.composition.visual_density}) and palette ({palette_note}) with dark backdrop.",
                narrative_approach=f"Matches the reference scene pacing ({len(dna.scenes) if getattr(dna, "scenes", None) else 5} scenes, avg {getattr(dna.scene_durations, "average_scene_duration", 6.0):.1f}s) for '{topic}'.",
                hook_strategy="High-contrast opening question with immediate punch-in focal zoom matching reference tempo.",
                tone=brief.tone or "authoritative_precise",
                color_and_typography_direction=f"Employs reference palette ({palette_note}) with {getattr(getattr(dna, 'typography_characteristics', None), 'font_family', 'system') or 'system'} headers.",
                motion_language=f"Recreates reference animation ({getattr(getattr(dna, 'animation_characteristics', None), 'motion_speed', 'fast')}) and camera ({camera_style}).",
                suggested_scene_structure=["hook_punch_in", "problem_statement", "core_mechanism", "proof_point", "call_to_action"],
                why_it_fits="Clones the proven retention characteristics and visual hierarchy of the reference video.",
                archetype="reference_dna_clone",
                pacing_wpm=int(dna.audio_characteristics.pacing_wpm) if getattr(dna, 'audio_characteristics', None) and getattr(dna.audio_characteristics, 'pacing_wpm', None) else 150,
                estimated_scenes=max(3, min(7, len(dna.scenes) if getattr(dna, "scenes", None) else 5 or 5))
            )

            d2 = CreativeDirection(
                direction_id="dir_dna_accelerated_kinetic",
                title="Accelerated Kinetic Typography Hybrid",
                concept=f"Adapts the reference's color palette and transitions to a high-speed kinetic typography delivery.",
                main_visual_approach="Enlarged center-aligned kinetic text with perimeter vector HUD brackets and rapid line reveals.",
                narrative_approach="Rapid-fire thesis statements with micro-scenes designed for short-form retention loops.",
                hook_strategy="Bold single-word counter-intuitive assertion flashing in accent color.",
                tone="urgent_high_energy",
                color_and_typography_direction=f"Monochrome background with intense {dna.color_palette.accent} typography highlights.",
                motion_language="Snappy spring ease-outs on every text line with rhythmic micro-whip transitions.",
                suggested_scene_structure=["bold_thesis_hook", "friction_reveal", "system_breakdown", "acceleration_proof", "follow_loop"],
                why_it_fits="Capitalizes on reference typography rules while maximizing short-form completion rate.",
                archetype="kinetic_typography_hybrid",
                pacing_wpm=165,
                estimated_scenes=5
            )

            d3 = CreativeDirection(
                direction_id="dir_dna_isometric_reveal",
                title="Isometric System Deconstruction",
                concept=f"Translates reference styling into an isometric 3D architectural breakdown of '{topic}'.",
                main_visual_approach="Isometric grid plane with dimensional physical hardware objects and illuminated connection lines.",
                narrative_approach="Engineering teardown walking the viewer through the internal mechanics step-by-step.",
                hook_strategy="Camera sweeps down into an exploded isometric assembly showing all internal parts.",
                tone="analytical_deep_dive",
                color_and_typography_direction=f"Deep midnight canvas with {dna.color_palette.primary} primary lines and {dna.color_palette.accent} callout badges.",
                motion_language="Smooth 3D orbit camera with sequential component drop-ins.",
                suggested_scene_structure=["isometric_overview", "subsystem_breakdown", "traffic_conduit", "resilience_check", "architecture_cta"],
                why_it_fits="Gives technical authority and physical weight to complex architectural concepts.",
                archetype="isometric_system_deconstruction",
                pacing_wpm=140,
                estimated_scenes=5
            )

            return [d1, d2, d3]

        # Mode A: Commercial / Original Prompt-to-Video Directions
        d_commercial = CreativeDirection(
            direction_id="dir_commercial_product_reveal",
            title="Cinematic Product & Commercial Reveal",
            concept=f"A premium high-impact commercial reveal showcasing '{topic}' with tangible physical metaphors.",
            main_visual_approach="Dark luxury aesthetic, high-contrast spotlighting, clean product silhouettes, and precise macro crosshairs.",
            narrative_approach="Problem agitation followed by an effortless, transformative solution and definitive proof.",
            hook_strategy="Disruptive problem statement showing the immense cost of traditional methods in the first 2 seconds.",
            tone="sophisticated_authoritative",
            color_and_typography_direction="Monochrome dark graphite canvas (#080B10) with sharp metallic or gold key lights.",
            motion_language="Slow controlled cinematic camera push-ins paired with decisive explosive object reveals.",
            suggested_scene_structure=["costly_problem_hook", "failed_alternatives", "product_architecture_reveal", "real_world_metric", "decisive_cta"],
            why_it_fits=f"Perfect for commercial credibility and driving conversion for '{topic}'.",
            archetype="cinematic_commercial",
            pacing_wpm=140,
            estimated_scenes=5
        )

        d_edutainment = CreativeDirection(
            direction_id="dir_minimalist_edutainment_vector",
            title="Minimalist Edutainment Vector",
            concept=f"High-retention viral educational breakdown explaining how '{topic}' works from first principles.",
            main_visual_approach="Crisp 2D vector diagrams, dock navigation badges, bracketed focal targets, and clean line-art metaphors.",
            narrative_approach="First-principles tutorial eliminating industry jargon: 'Day 1 From Zero' mental model.",
            hook_strategy="Counter-intuitive truth: debunking the biggest misconception industry professionals still make.",
            tone="confident_mentorship",
            color_and_typography_direction="Deep slate background (#0A0E17) with radiant amber highlights (#FFB800) and bold sans headers.",
            motion_language="Punchy spring animations, rhythmic cuts on syllables, and clean horizontal conduit wipes.",
            suggested_scene_structure=["myth_buster_hook", "core_mental_model", "hidden_mechanism", "practical_protocol", "viral_follow_cta"],
            why_it_fits="Proven high-retention format on TikTok and Reels for tech, business, and finance topics.",
            archetype="minimalist_edutainment",
            pacing_wpm=150,
            estimated_scenes=5
        )

        d_kinetic_saas = CreativeDirection(
            direction_id="dir_high_contrast_saas_kinetic",
            title="High-Contrast Tech & SaaS Kinetic",
            concept=f"A modern fast-paced software teardown showcasing the speed and leverage of '{topic}'.",
            main_visual_approach="Floating glassmorphism code panels, simulated live terminal feeds, interactive toggles, and live metric streams.",
            narrative_approach="High-velocity demonstration of automated workflow: zero fluff, pure execution leverage.",
            hook_strategy="Rapid 0.5s visual glitch showing manual friction versus 1-click automated execution.",
            tone="urgent_cutting_edge",
            color_and_typography_direction="Pure black background (#000000) with neon emerald (#10B981) or electric cyan accents.",
            motion_language="Rapid snap-zooms, continuous forward momentum, and instant typewriter text feeds.",
            suggested_scene_structure=["friction_vs_speed_hook", "terminal_command_input", "instant_execution_stream", "growth_multiplier", "deploy_now_cta"],
            why_it_fits="Resonates deeply with developers, founders, and modern digital consumers who value immediate utility.",
            archetype="high_contrast_saas_kinetic",
            pacing_wpm=160,
            estimated_scenes=5
        )

        return [d_edutainment, d_commercial, d_kinetic_saas]

    async def generate_production_plan(
        self,
        brief: CreativeBrief,
        direction: CreativeDirection,
        dna: Optional[VisualDNAProfile] = None,
        project_id: Optional[str] = None
    ) -> ProductionPlanSchema:
        """
        Generates a complete, detailed, validated ProductionPlanSchema matching the brief and direction.
        """
        target_duration = brief.target_duration_seconds or 30.0
        pacing_wpm = direction.pacing_wpm or 150
        words_per_second = pacing_wpm / 60.0

        # Determine optimal scene count based on duration and direction archetype
        if target_duration <= 16.0:
            scene_count = 3
        elif target_duration <= 25.0:
            scene_count = 4
        elif target_duration <= 40.0:
            scene_count = 5
        elif target_duration <= 60.0:
            scene_count = 6
        else:
            scene_count = min(8, max(5, int(target_duration / 8.0)))

        # Calculate exact per-scene durations so they sum to target_duration exactly
        base_dur = round(target_duration / scene_count, 2)
        durations = [base_dur] * scene_count
        diff = round(target_duration - sum(durations), 2)
        durations[-1] = round(durations[-1] + diff, 2)

        # Brand or DNA color integration
        primary_color = "#FFB800"
        accent_color = "#00F0FF"
        bg_color = "#080B10"

        if brief.brand_identity:
            primary_color = brief.brand_identity.primary_color or primary_color
            accent_color = brief.brand_identity.accent_color or accent_color
            bg_color = brief.brand_identity.background_color or bg_color
        elif dna:
            primary_color = dna.color_palette.primary or primary_color
            accent_color = dna.color_palette.accent or accent_color
            bg_color = dna.color_palette.background or bg_color

        # Narrative beat templates
        beat_roles = [
            ("hook", "DAY 1 FROM ZERO", f"The Real Secret of {brief.topic}"),
            ("problem_statement", "THE BOTTLENECK", "Why Most Systems Fail"),
            ("core_mechanism", "THE CORE ENGINE", "The Fundamental Protocol"),
            ("proof_point", "VERIFIED METRIC", "Predictable Execution"),
            ("call_to_action", "NEXT ACTION", "Take the Next Step")
        ]

        if scene_count == 3:
            beat_roles = [
                ("hook", "THE HOOK", f"Mastering {brief.topic}"),
                ("core_mechanism", "THE SYSTEM", "How It Actually Works"),
                ("call_to_action", "NEXT STEP", "Deploy Today")
            ]
        elif scene_count == 4:
            beat_roles = [
                ("hook", "DAY 1", f"Mastering {brief.topic}"),
                ("problem_statement", "THE TRAP", "Where People Fail"),
                ("core_mechanism", "THE ENGINE", "The Clean Solution"),
                ("call_to_action", "ACTION", "Follow for Day 2")
            ]
        elif scene_count > 5:
            beat_roles = [
                ("hook", "THE HOOK", f"The Truth About {brief.topic}"),
                ("problem_statement", "THE TRAP", "The Invisible Obstacle"),
                ("core_mechanism", "ARCHITECTURE", "The Core Engine"),
                ("deep_dive", "DEEP DIVE", "Protocol Breakdown"),
                ("proof_point", "BENCHMARK", "Proven Results"),
                ("call_to_action", "ACTION", "Follow for Next Step")
            ]
            while len(beat_roles) < scene_count:
                idx = len(beat_roles)
                beat_roles.insert(-1, ("detail_step", f"STEP {idx}", f"Execution Phase {idx}"))

        # Generate Script & Storyboard
        storyboard_scenes: List[SceneSchema] = []
        script_beats: List[ScriptBeat] = []
        full_narration_parts: List[str] = []
        current_time = 0.0

        for i in range(scene_count):
            dur = durations[i]
            role, badge, title_template = beat_roles[i]
            target_word_count = max(4, int(dur * words_per_second))

            # Compose narration tailored to role and word count
            if role == "hook":
                narration = f"Here is how you actually master {brief.topic} starting from zero with zero fluff."
                if target_word_count > 16:
                    narration += " Most people get this completely backwards."
            elif role == "problem_statement":
                narration = f"Most builders focus on superficial fixes instead of inspecting the real bottleneck where failure occurs."
            elif role == "core_mechanism":
                narration = f"The actual architecture relies on a deterministic protocol that routes every request directly through verified nodes."
            elif role == "proof_point":
                narration = f"When you benchmark this structure against traditional methods, throughput multiplies while error rates drop to zero."
            elif role == "call_to_action":
                cta_text = brief.call_to_action or "Follow for part two where we implement this live."
                narration = f"{cta_text} Tap follow now so you never miss the next architectural breakdown."
            else:
                narration = f"Step {i} isolates the operational parameters to maintain continuous stability and scale."

            full_narration_parts.append(narration)
            script_beats.append(ScriptBeat(
                beat_id=f"beat_{i+1:02d}",
                title=title_template,
                narration=narration,
                estimated_seconds=dur
            ))

            # Select concrete visual metaphor
            metaphor_detail = MetaphorEngine.select_metaphor(
                text=narration,
                topic=brief.topic,
                narrative_beat=role
            )
            legacy_metaphor = MetaphorEngine.get_legacy_metaphor_keyword(metaphor_detail)

            # Build Scene Objects
            scene_objects = [
                SceneObject(
                    object_id=f"obj_{i+1}_main",
                    type="metaphor",
                    metaphor=legacy_metaphor,
                    position_x=0.5,
                    position_y=0.45,
                    scale=1.0,
                    opacity=1.0,
                    color_hex=primary_color,
                    properties={
                        "detailed_object": metaphor_detail.visual_object,
                        "concept": metaphor_detail.concept,
                        "animation_note": metaphor_detail.suggested_animation
                    }
                )
            ]

            # Build Typography
            typography = [
                SceneTypography(
                    text=badge,
                    role="badge",
                    position_x=0.5,
                    position_y=0.12,
                    font_size=18,
                    color_hex=accent_color,
                    anchor="center",
                    start_time=0.0,
                    end_time=dur
                ),
                SceneTypography(
                    text=title_template,
                    role="title",
                    position_x=0.5,
                    position_y=0.18,
                    font_size=28,
                    color_hex="#FFFFFF",
                    anchor="center",
                    start_time=0.0,
                    end_time=dur
                ),
                SceneTypography(
                    text=badge.split()[-1] if len(badge.split()) > 0 else "CONCEPT",
                    role="keyphrase",
                    position_x=0.5,
                    position_y=0.82,
                    font_size=20,
                    color_hex=primary_color,
                    anchor="center",
                    start_time=0.0,
                    end_time=dur
                )
            ]

            # Scene Audio Cues
            audio_cues = [
                SceneAudioCue(
                    cue_id=f"cue_{i+1}_entry",
                    type="sfx",
                    timestamp_offset=0.1,
                    sound_name="whoosh_snap" if i == 0 else "blip",
                    volume=0.4
                )
            ]

            scene_schema = SceneSchema(
                scene_id=f"sc_{i+1:02d}",
                index=i,
                duration=dur,
                start_time=round(current_time, 2),
                end_time=round(current_time + dur, 2),
                purpose=f"Deliver narrative beat '{role}' for '{brief.topic}'",
                narrative_beat=role,
                badge=badge,
                title=title_template,
                narration=narration,
                keyphrase=badge.split()[-1] if len(badge.split()) > 0 else "CORE",
                metaphor=legacy_metaphor,
                metaphor_detail=metaphor_detail,
                background=SceneBackground(
                    type="solid",
                    color_hex=bg_color,
                    grid_overlay=True
                ),
                objects=scene_objects,
                typography=typography,
                camera=SceneCamera(
                    zoom=1.05 if role == "hook" else 1.0,
                    pan_x=0.0,
                    pan_y=0.0,
                    tilt=0.0
                ),
                lighting=SceneLighting(
                    style="dark_studio",
                    ambient_color="#101822",
                    intensity=0.85,
                    key_light=primary_color
                ),
                animation=SceneAnimation(
                    entry_type="spring_in" if role == "hook" else "fade_slide_up",
                    exit_type="fade_out",
                    loop_type="pulse",
                    duration=0.4
                ),
                transitions=SceneTransition(
                    transition_in="cut" if i == 0 else "wipe",
                    transition_out="cut",
                    duration=0.2
                ),
                audio_cues=audio_cues,
                style_instructions=direction.motion_language
            )

            storyboard_scenes.append(scene_schema)
            current_time += dur

        # Assemble Full Plan
        plan_id = f"plan_{uuid.uuid4().hex[:10]}"
        proj_id = project_id or f"proj_{uuid.uuid4().hex[:8]}"

        width, height = 720, 1280
        if brief.aspect_ratio == brief.aspect_ratio.ratio_16_9:
            width, height = 1280, 720
        elif brief.aspect_ratio == brief.aspect_ratio.ratio_1_1:
            width, height = 1080, 1080
        elif brief.aspect_ratio == brief.aspect_ratio.ratio_4_5:
            width, height = 1080, 1350

        production_script = ProductionScript(
            title=f"Mastering {brief.topic}",
            hook=storyboard_scenes[0].narration,
            beats=script_beats,
            cta=brief.call_to_action or "Follow for Part 2",
            full_narration=" ".join(full_narration_parts)
        )

        plan = ProductionPlanSchema(
            plan_id=plan_id,
            project_id=proj_id,
            project_settings=ProjectSettingsSummary(
                aspect_ratio=brief.aspect_ratio.value,
                resolution="720p",
                width=width,
                height=height,
                fps=30
            ),
            creative_direction=CreativeDirectionSummary(
                topic=brief.topic,
                target_audience=brief.target_audience,
                tone=brief.tone,
                hook_strategy=direction.hook_strategy,
                visual_style=direction.main_visual_approach,
                direction_id=direction.direction_id,
                title=direction.title,
                concept=direction.concept,
                why_it_fits=direction.why_it_fits
            ),
            script=production_script,
            storyboard=storyboard_scenes,
            scene_sequence=[sc.scene_id for sc in storyboard_scenes],
            asset_references=brief.asset_references,
            audio_instructions=AudioInstructions(
                voice_id="en-US-ChristopherNeural",
                voice_provider="edge",
                bgm_track="procedural_synth_pulse",
                bgm_volume=0.18,
                sfx_enabled=True,
                ducking_db=-14.0
            ),
            rendering_settings=RenderingSettings(
                engine_type="legacy_pillow_ffmpeg",
                codec="libx264",
                audio_codec="aac",
                crf=22,
                preset="fast",
                output_format="mp4"
            ),
            creative_brief=brief,
            selected_direction=direction,
            creation_mode=brief.creation_mode.value,
            version=1,
            target_duration_seconds=target_duration,
            actual_duration_seconds=round(current_time, 2),
            provenance={
                "provider": "deterministic_local_engine",
                "model": "rule_based_taxonomy_v3",
                "creation_mode": brief.creation_mode.value,
                "notes": "Generated deterministically without external API costs or data transmission."
            }
        )

        # Validate structure and evaluate creative quality
        CreativePlanValidator.validate_plan_structure(plan, target_duration=target_duration)
        quality_score = CreativePlanValidator.evaluate_quality(plan, brief=brief)
        plan.quality_report = quality_score

        return plan

    async def regenerate_scene(
        self,
        scene_id: str,
        plan: ProductionPlanSchema,
        request: SceneRegenerateRequest,
        brief: Optional[CreativeBrief] = None
    ) -> SceneSchema:
        """
        Regenerates an individual scene in-place while keeping timing and neighboring scenes intact.
        """
        # Find scene
        target_scene: Optional[SceneSchema] = None
        target_idx = -1
        for idx, sc in enumerate(plan.storyboard):
            if sc.scene_id == scene_id:
                target_scene = sc
                target_idx = idx
                break

        if not target_scene:
            raise ValueError(f"Scene with ID '{scene_id}' not found in production plan.")

        # Apply overrides
        topic = plan.creative_direction.topic
        narration = request.narration_override or target_scene.narration
        title = request.title_override or target_scene.title
        instructions = request.instructions or ""

        if instructions and not request.narration_override:
            # Augment narration with instructions guidance
            narration = f"{narration.rstrip('.')} specifically addressing: {instructions}."

        # Select new or overridden metaphor
        if request.metaphor_override:
            metaphor_detail = VisualMetaphorDetail(
                concept="Manual Override",
                visual_object=request.metaphor_override,
                rationale=f"Direct user requested visual object: {request.metaphor_override}",
                suggested_animation="Dynamic 3D reveal with spring entrance and illumination pulse.",
                confidence=1.0,
                renderer_notes="Directly specified by user instruction"
            )
            legacy_meta = MetaphorEngine.get_legacy_metaphor_keyword(metaphor_detail)
        else:
            metaphor_detail = MetaphorEngine.select_metaphor(
                text=f"{instructions} {narration}",
                topic=topic,
                narrative_beat=target_scene.narrative_beat
            )
            legacy_meta = MetaphorEngine.get_legacy_metaphor_keyword(metaphor_detail)

        # Update scene
        target_scene.title = title
        target_scene.narration = narration
        target_scene.metaphor = legacy_meta
        target_scene.metaphor_detail = metaphor_detail
        if target_scene.objects:
            target_scene.objects[0].metaphor = legacy_meta
            target_scene.objects[0].properties["detailed_object"] = metaphor_detail.visual_object
            target_scene.objects[0].properties["animation_note"] = metaphor_detail.suggested_animation

        # Re-evaluate quality of overall plan
        quality = CreativePlanValidator.evaluate_quality(plan, brief=brief)
        plan.quality_report = quality

        return target_scene
