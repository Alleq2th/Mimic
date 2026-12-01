"""
Production Plan to Motion Engine Instruction Adapter (Task 04.2).
Translates versioned ProductionPlanSchema and SceneSchema into validated rendering instructions
with multi-object scene composition, typography layers, depth/parallax, and advanced metaphors.
Reports all unsupported properties explicitly.
"""

from typing import Dict, Any, List, Tuple
from ..schemas.production_plan import ProductionPlanSchema
from ..schemas.scene import SceneSchema, SceneObject, SceneTypography
from ..core.errors import RenderingError


SUPPORTED_ASPECT_RATIOS = {
    "9:16": {"720p": (720, 1280), "1080p": (1080, 1920)},
    "16:9": {"720p": (1280, 720), "1080p": (1920, 1080)},
}

SUPPORTED_FPS = (24, 30)

SUPPORTED_METAPHORS = {
    # Network & Communication
    "network", "nodes", "communication", "message_flow", "transmitter",
    # Security & Protection
    "shield", "security", "lock", "vault", "firewall", "barrier",
    # Technology & Systems
    "terminal", "code", "database", "server", "cpu", "data_packet", "technology",
    # Money & Finance
    "coins", "payment", "finance", "money", "financial_flow",
    # Growth & Analytics
    "metric", "diagram", "chart", "growth", "expanding_structure", "progress", "trend",
    # Business & Operations
    "business", "dashboard", "operational_system", "workflow", "pipeline",
    # Additional Vector Systems
    "chains", "blockchain", "target", "radar", "door", "portal"
}

SUPPORTED_TRANSITIONS = {
    "cut", "fade", "slide_left", "slide_right", "slide_up", "slide_down",
    "zoom", "scale", "wipe", "mask_circle"
}

SUPPORTED_ANIMATION_ENTRIES = {
    "spring_in", "spring", "char_reveal", "word_reveal", "scale_tracking",
    "fade_in", "zoom_in", "slide_up", "slide_down", "slide_left", "slide_right", "fade", "none"
}

SUPPORTED_ANIMATION_EXITS = {
    "fade_out", "fade", "zoom_out", "slide_down", "slide_up", "none"
}

SUPPORTED_REVEAL_TYPES = {
    "auto", "none", "word", "char", "word_reveal", "char_reveal",
    "scale_tracking", "fade", "spring_in", "slide_up"
}

SUPPORTED_TYPOGRAPHY_ROLES = {
    "headline", "title", "subheading", "subtitle", "supporting", "body",
    "label", "caption", "badge", "callout", "highlight", "numerical"
}

SUPPORTED_LAYERS = {
    "background", "middleground", "foreground", "overlay"
}

SUPPORTED_SHAPES = {
    "rect", "rounded_rect", "circle", "polygon", "card", "ring", "arrow", "line", "icon", "grid"
}


class PlanToMotionInstructionAdapter:
    """Converts a ProductionPlanSchema into strict, validated JSON instructions for the 2D motion engine."""

    @classmethod
    def resolve_dimensions(cls, aspect_ratio: str, resolution: str) -> Tuple[int, int]:
        ar = aspect_ratio if aspect_ratio in SUPPORTED_ASPECT_RATIOS else "9:16"
        res = resolution if resolution in ("720p", "1080p") else "720p"
        return SUPPORTED_ASPECT_RATIOS[ar][res]

    @classmethod
    def resolve_fps(cls, fps: int) -> int:
        return fps if fps in SUPPORTED_FPS else 30

    @classmethod
    def convert(cls, plan: ProductionPlanSchema) -> Tuple[Dict[str, Any], List[str]]:
        """
        Converts ProductionPlanSchema into execution instructions.
        Returns (instructions_dict, unsupported_fields_log).
        """
        unsupported: List[str] = []

        # 1. Project Dimensions and Framerate
        settings = plan.project_settings
        width, height = cls.resolve_dimensions(settings.aspect_ratio, settings.resolution)
        # Explicit non-default dimensions enable small, genuine render tests and custom canvases.
        # Keep resolution-derived dimensions for legacy plans that carry schema defaults.
        if (settings.width, settings.height) != (720, 1280):
            width, height = int(settings.width), int(settings.height)
            if width < 64 or height < 64 or width > 2048 or height > 2048 or width % 2 or height % 2:
                raise RenderingError("Custom render dimensions must be even integers between 64 and 2048 pixels.", "INVALID_DIMENSIONS")
        if settings.aspect_ratio not in SUPPORTED_ASPECT_RATIOS:
            unsupported.append(f"aspect_ratio '{settings.aspect_ratio}' defaulted to 9:16")
        if settings.resolution not in ("720p", "1080p"):
            unsupported.append(f"resolution '{settings.resolution}' defaulted to 720p")

        fps = cls.resolve_fps(settings.fps)
        if settings.fps not in SUPPORTED_FPS:
            unsupported.append(f"fps '{settings.fps}' defaulted to 30")

        # 2. Scenes & Storyboard
        scenes_data: List[Dict[str, Any]] = []
        scenes = plan.storyboard or []

        if not scenes:
            raise RenderingError("Production plan has no storyboard scenes to render.", "EMPTY_STORYBOARD")

        for idx, sc in enumerate(scenes):
            sc_dict, sc_unsupported = cls._convert_scene(sc, idx)
            scenes_data.append(sc_dict)
            unsupported.extend(sc_unsupported)

        instructions = {
            "plan_id": plan.plan_id,
            "project_id": plan.project_id,
            "topic": plan.creative_direction.topic,
            "width": width,
            "height": height,
            "fps": fps,
            "aspect_ratio": settings.aspect_ratio,
            "resolution": settings.resolution,
            "scenes": scenes_data,
            "audio_settings": {
                "voice_id": plan.audio_instructions.voice_id,
                "voice_provider": plan.audio_instructions.voice_provider,
                "bgm_track": plan.audio_instructions.bgm_track,
                "bgm_volume": plan.audio_instructions.bgm_volume,
                "music_mood": plan.audio_instructions.music_mood,
                "music_fade_in_seconds": plan.audio_instructions.music_fade_in_seconds,
                "music_fade_out_seconds": plan.audio_instructions.music_fade_out_seconds,
                "sfx_enabled": plan.audio_instructions.sfx_enabled,
                "voiceover_ducking_enabled": plan.audio_instructions.voiceover_ducking_enabled,
                "ducking_db": plan.audio_instructions.ducking_db
            },
            "unsupported_fields": unsupported
        }

        return instructions, unsupported

    @classmethod
    def _convert_scene(cls, scene: SceneSchema, index: int) -> Tuple[Dict[str, Any], List[str]]:
        unsupported: List[str] = []
        duration = max(0.5, float(scene.duration))

        # Metaphor validation
        metaphor = (scene.metaphor or "network").lower()
        if metaphor not in SUPPORTED_METAPHORS:
            unsupported.append(f"scene[{index}] metaphor '{metaphor}' mapped to default 'network'")
            metaphor = "network"

        # Transition validation
        trans_in = scene.transitions.transition_in.lower() if scene.transitions else "fade"
        if trans_in not in SUPPORTED_TRANSITIONS:
            unsupported.append(f"scene[{index}] transition_in '{trans_in}' defaulted to 'fade'")
            trans_in = "fade"

        trans_out = scene.transitions.transition_out.lower() if scene.transitions else "fade"
        if trans_out not in SUPPORTED_TRANSITIONS:
            unsupported.append(f"scene[{index}] transition_out '{trans_out}' defaulted to 'fade'")
            trans_out = "fade"

        entry_type = scene.animation.entry_type.lower() if scene.animation else "spring_in"
        if entry_type not in SUPPORTED_ANIMATION_ENTRIES:
            unsupported.append(f"scene[{index}] animation entry '{entry_type}' defaulted to 'spring_in'")
            entry_type = "spring_in"

        # Accent color resolution
        key_light = scene.lighting.key_light if scene.lighting else "#FFB800"

        # Background resolution
        bg_dict = {
            "color_hex": scene.background.color_hex if scene.background else "#080B10",
            "gradient_to_hex": scene.background.gradient_to_hex if scene.background else None,
            "grid_overlay": scene.background.grid_overlay if scene.background else True
        }

        # Multi-object conversion
        converted_objects: List[Dict[str, Any]] = []
        raw_objects = scene.objects or []

        if raw_objects:
            for o_idx, obj in enumerate(raw_objects):
                obj_meta = obj.metaphor.lower() if obj.metaphor else None
                if obj_meta and obj_meta not in SUPPORTED_METAPHORS:
                    unsupported.append(f"scene[{index}].objects[{o_idx}] metaphor '{obj_meta}' mapped to 'network'")
                    obj_meta = "network"

                obj_layer = (obj.layer or "middleground").lower()
                if obj_layer not in SUPPORTED_LAYERS:
                    unsupported.append(f"scene[{index}].objects[{o_idx}] layer '{obj_layer}' defaulted to 'middleground'")
                    obj_layer = "middleground"

                obj_entry = (obj.entry_animation or "fade_in").lower()
                if obj_entry not in SUPPORTED_ANIMATION_ENTRIES:
                    unsupported.append(f"scene[{index}].objects[{o_idx}] entry_animation '{obj.entry_animation}' defaulted to 'fade_in'")
                    obj_entry = "fade_in"

                obj_exit = (obj.exit_animation or "none").lower()
                if obj_exit not in SUPPORTED_ANIMATION_EXITS:
                    unsupported.append(f"scene[{index}].objects[{o_idx}] exit_animation '{obj.exit_animation}' defaulted to 'none'")
                    obj_exit = "none"

                obj_type = (obj.type or "metaphor").lower()
                if obj_type not in {"metaphor", "shape", "card", "icon", "badge", "container", "lottie", "3d", "model_3d", "three_d"}:
                    unsupported.append(f"scene[{index}].objects[{o_idx}] type '{obj_type}' is unsupported; mapped to 'metaphor'")
                    obj_type = "metaphor"
                if obj_type == "lottie" and not (obj.asset_id or obj.source):
                    unsupported.append(f"scene[{index}].objects[{o_idx}] Lottie needs asset_id or a local source path")
                if obj_type == "lottie" and obj.source and str(obj.source).lower().startswith(("http://", "https://")):
                    unsupported.append(f"scene[{index}].objects[{o_idx}] remote Lottie sources are not supported; source ignored")
                lottie_source = None if (obj.source and str(obj.source).lower().startswith(("http://", "https://"))) else obj.source
                segment = obj.segment
                if segment is not None and (len(segment) != 2 or float(segment[0]) < 0 or float(segment[1]) <= float(segment[0])):
                    unsupported.append(f"scene[{index}].objects[{o_idx}] invalid Lottie segment ignored")
                    segment = None

                # 3D object validation
                if obj_type in {"3d", "model_3d", "three_d"}:
                    if obj.source and str(obj.source).lower().startswith(("http://", "https://")):
                        unsupported.append(f"scene[{index}].objects[{o_idx}] remote 3D model sources are not supported; source ignored")
                    props = obj.properties or {}
                    geom = (props.get("geometry") or obj.shape_type or "").lower()
                    if geom and geom not in {"box", "cube", "sphere", "cylinder", "torus", "cone", "plane", "ring", "capsule", "smart_device", "product"}:
                        unsupported.append(f"scene[{index}].objects[{o_idx}] unsupported 3D geometry '{geom}'; defaulted to 'box'")
                    cam_3d = props.get("camera_3d")
                    if isinstance(cam_3d, dict):
                        cam_type = str(cam_3d.get("type", "perspective")).lower()
                        if cam_type not in {"perspective", "orthographic"}:
                            unsupported.append(f"scene[{index}].objects[{o_idx}] unsupported 3D camera type '{cam_type}'; defaulted to 'perspective'")
                    mat_3d = props.get("material")
                    if isinstance(mat_3d, dict):
                        mat_type = str(mat_3d.get("type", "standard")).lower()
                        if mat_type not in {"standard", "physical", "phong", "basic"}:
                            unsupported.append(f"scene[{index}].objects[{o_idx}] unsupported 3D material type '{mat_type}'; defaulted to 'standard'")
                    r_w = props.get("render_width") if props.get("render_width") is not None else props.get("width")
                    r_h = props.get("render_height") if props.get("render_height") is not None else props.get("height")
                    if r_w is not None or r_h is not None:
                        try:
                            rw_val = float(r_w) if r_w is not None else 468.0
                            rh_val = float(r_h) if r_h is not None else rw_val
                            if rw_val <= 0 or rh_val <= 0:
                                unsupported.append(f"scene[{index}].objects[{o_idx}] 3D render dimensions must be positive non-zero ({rw_val}x{rh_val})")
                            if rw_val > 2048 or rh_val > 2048:
                                unsupported.append(f"scene[{index}].objects[{o_idx}] 3D render dimensions exceed 2048x2048 limit ({rw_val}x{rh_val})")
                            if rw_val * rh_val > 4 * 1024 * 1024:
                                unsupported.append(f"scene[{index}].objects[{o_idx}] 3D render surface exceeds 4-megapixel limit ({rw_val * rh_val} px)")
                        except (ValueError, TypeError):
                            unsupported.append(f"scene[{index}].objects[{o_idx}] invalid 3D render dimensions; non-numeric values rejected")

                converted_objects.append({
                    "object_id": obj.object_id,
                    "type": obj_type,
                    "asset_id": obj.asset_id,
                    "source": None if (obj.source and str(obj.source).lower().startswith(("http://", "https://"))) else obj.source,
                    "playback_speed": float(obj.playback_speed),
                    "loop": bool(obj.loop),
                    "segment": segment,
                    "metaphor": obj_meta or (metaphor if obj.type == "metaphor" else None),
                    "shape_type": obj.shape_type,
                    "position_x": float(obj.position_x),
                    "position_y": float(obj.position_y),
                    "scale": float(obj.scale),
                    "rotation": float(obj.rotation),
                    "opacity": float(obj.opacity),
                    "depth": float(obj.depth),
                    "layer": obj_layer,
                    "order": int(obj.order),
                    "start_time": max(0.0, float(obj.start_time)),
                    "duration": float(obj.duration) if obj.duration is not None else None,
                    "end_time": float(obj.end_time) if obj.end_time is not None else None,
                    "ignore_camera": bool(obj.ignore_camera),
                    "entry_animation": obj_entry,
                    "exit_animation": obj_exit,
                    "animation_duration": float(obj.animation_duration),
                    "animations": getattr(obj, 'animations', None) or getattr(obj, 'animation_tracks', None),
                    "color_hex": obj.color_hex or key_light,
                    "stroke_color_hex": obj.stroke_color_hex,
                    "stroke_width": float(obj.stroke_width),
                    "group_id": obj.group_id,
                    "end_position_x": obj.end_position_x,
                    "end_position_y": obj.end_position_y,
                    "end_scale": obj.end_scale,
                    "end_rotation": obj.end_rotation,
                    "end_opacity": obj.end_opacity,
                    "properties": obj.properties or {}
                })
        else:
            # Backward-compatibility fallback: synthesize primary metaphor object
            converted_objects.append({
                "object_id": f"obj_{scene.scene_id}_primary",
                "type": "metaphor",
                "metaphor": metaphor,
                "shape_type": None,
                "position_x": 0.5,
                "position_y": 0.48,
                "scale": 1.0,
                "rotation": 0.0,
                "opacity": 1.0,
                "depth": 1.0,
                "layer": "middleground",
                "order": 0,
                "start_time": 0.0,
                "duration": None,
                "entry_animation": entry_type,
                "exit_animation": "none",
                "animation_duration": scene.animation.duration if scene.animation else 0.5,
                "color_hex": key_light,
                "stroke_color_hex": None,
                "stroke_width": 1.0,
                "group_id": None,
                "properties": scene.metaphor_detail.model_dump() if hasattr(scene.metaphor_detail, "model_dump") else {}
            })

        # Multi-typography layer conversion
        converted_typography: List[Dict[str, Any]] = []
        raw_typo = scene.typography or []

        if raw_typo:
            for t_idx, typo in enumerate(raw_typo):
                t_role = (typo.role or "supporting").lower()
                if t_role not in SUPPORTED_TYPOGRAPHY_ROLES:
                    unsupported.append(f"scene[{index}].typography[{t_idx}] role '{t_role}' defaulted to 'supporting'")
                    t_role = "supporting"

                t_layer = (typo.layer or "foreground").lower()
                if t_layer not in SUPPORTED_LAYERS:
                    unsupported.append(f"scene[{index}].typography[{t_idx}] layer '{t_layer}' defaulted to 'foreground'")
                    t_layer = "foreground"

                # Validate reveal_type
                t_reveal = typo.reveal_type or "auto"
                if t_reveal.lower() not in SUPPORTED_REVEAL_TYPES:
                    unsupported.append(f"scene[{index}].typography[{t_idx}] reveal_type '{typo.reveal_type}' is unsupported; defaulted to 'fade'")
                    t_reveal = "fade"

                # Validate entry_animation
                t_entry = typo.entry_animation
                if t_entry and t_entry.lower() not in SUPPORTED_ANIMATION_ENTRIES:
                    unsupported.append(f"scene[{index}].typography[{t_idx}] entry_animation '{typo.entry_animation}' is unsupported; defaulted to 'fade_in'")
                    t_entry = "fade_in"

                # Validate exit_animation
                t_exit = typo.exit_animation
                if t_exit and t_exit.lower() not in SUPPORTED_ANIMATION_EXITS:
                    unsupported.append(f"scene[{index}].typography[{t_idx}] exit_animation '{typo.exit_animation}' is unsupported; defaulted to 'fade_out'")
                    t_exit = "fade_out"

                converted_typography.append({
                    "text": typo.text,
                    "role": t_role,
                    "position_x": float(typo.position_x),
                    "position_y": float(typo.position_y),
                    "font_size": int(typo.font_size),
                    "color_hex": typo.color_hex,
                    "anchor": typo.anchor,
                    "weight": typo.weight,
                    "alignment": typo.alignment,
                    "tracking": float(typo.tracking),
                    "line_spacing": float(typo.line_spacing),
                    "reveal_type": t_reveal,
                    "entry_animation": t_entry,
                    "exit_animation": t_exit,
                    "animation_duration": float(typo.animation_duration),
                    "depth": float(typo.depth),
                    "layer": t_layer,
                    "order": int(typo.order),
                    "scale": float(typo.scale),
                    "opacity": float(typo.opacity),
                    "rotation": float(typo.rotation),
                    "ignore_camera": bool(getattr(typo, 'ignore_camera', False)),
                    "animations": getattr(typo, 'animations', None) or getattr(typo, 'animation_tracks', None),
                    "max_width": float(typo.max_width) if typo.max_width else None,
                    "highlight_words": typo.highlight_words or [],
                    "start_time": max(0.0, float(typo.start_time)),
                    "duration": float(typo.duration) if getattr(typo, "duration", None) is not None else None,
                    "end_time": float(typo.end_time) if typo.end_time is not None else None,
                    "end_position_x": typo.end_position_x,
                    "end_position_y": typo.end_position_y,
                    "end_scale": typo.end_scale,
                    "end_rotation": typo.end_rotation,
                    "end_opacity": typo.end_opacity
                })
        else:
            # Backward-compatibility fallback: synthesize badge, headline, and callout
            badge_text = scene.badge or (scene.narrative_beat.upper() if scene.narrative_beat else "CONCEPT")
            if badge_text:
                converted_typography.append({
                    "text": badge_text,
                    "role": "badge",
                    "position_x": 0.5,
                    "position_y": 0.14,
                    "font_size": 16,
                    "color_hex": "#FFFFFF",
                    "anchor": "center",
                    "weight": "bold",
                    "alignment": "center",
                    "tracking": 1.5,
                    "line_spacing": 1.25,
                    "reveal_type": "spring_in",
                    "entry_animation": "spring_in",
                    "exit_animation": None,
                    "animation_duration": 0.4,
                    "depth": 1.2,
                    "layer": "foreground",
                    "order": 1,
                    "scale": 1.0,
                    "opacity": 1.0,
                    "rotation": 0.0,
                    "max_width": None,
                    "highlight_words": [],
                    "start_time": 0.0,
                    "end_time": None
                })

            if scene.title:
                anim_rev = "word_reveal" if entry_type == "spring_in" else "char_reveal"
                converted_typography.append({
                    "text": scene.title,
                    "role": "headline",
                    "position_x": 0.5,
                    "position_y": 0.22,
                    "font_size": 36,
                    "color_hex": "#FFFFFF",
                    "anchor": "center",
                    "weight": "bold",
                    "alignment": "center",
                    "tracking": 0.0,
                    "line_spacing": 1.25,
                    "reveal_type": anim_rev,
                    "entry_animation": entry_type,
                    "exit_animation": None,
                    "animation_duration": 0.5,
                    "depth": 1.25,
                    "layer": "foreground",
                    "order": 2,
                    "scale": 1.0,
                    "opacity": 1.0,
                    "rotation": 0.0,
                    "max_width": None,
                    "highlight_words": ["zero", "mimic"],
                    "start_time": 0.1,
                    "end_time": None
                })

            sub_text = scene.keyphrase or (scene.narration[:90] if scene.narration else "")
            if sub_text:
                converted_typography.append({
                    "text": sub_text,
                    "role": "subheading",
                    "position_x": 0.5,
                    "position_y": 0.82,
                    "font_size": 20,
                    "color_hex": "#94A3B8",
                    "anchor": "center",
                    "weight": "normal",
                    "alignment": "center",
                    "tracking": 0.5,
                    "line_spacing": 1.25,
                    "reveal_type": "fade",
                    "entry_animation": "fade_in",
                    "exit_animation": None,
                    "animation_duration": 0.4,
                    "depth": 1.15,
                    "layer": "foreground",
                    "order": 0,
                    "scale": 1.0,
                    "opacity": 0.9,
                    "rotation": 0.0,
                    "max_width": None,
                    "highlight_words": [],
                    "start_time": 0.3,
                    "end_time": None
                })

        converted = {
            "scene_id": scene.scene_id,
            "index": index,
            "duration": duration,
            "badge": scene.badge or (scene.narrative_beat.upper() if scene.narrative_beat else "CONCEPT"),
            "title": scene.title,
            "narration": scene.narration,
            "keyphrase": scene.keyphrase or "",
            "metaphor": metaphor,
            "background": bg_dict,
            "lighting": {
                "key_light": key_light
            },
            "camera": {
                "zoom": scene.camera.zoom if scene.camera else 1.0,
                "pan_x": scene.camera.pan_x if scene.camera else 0.0,
                "pan_y": scene.camera.pan_y if scene.camera else 0.0,
                "end_zoom": scene.camera.end_zoom if scene.camera and scene.camera.end_zoom is not None else None,
                "end_pan_x": scene.camera.end_pan_x if scene.camera and scene.camera.end_pan_x is not None else None,
                "end_pan_y": scene.camera.end_pan_y if scene.camera and scene.camera.end_pan_y is not None else None,
                "parallax_enabled": scene.camera.parallax_enabled if scene.camera else True,
                "easing": scene.camera.easing if scene.camera else "power2.inOut",
                "animations": scene.camera.animations if scene.camera else None
            },
            "animation": {
                "entry_type": entry_type,
                "duration": scene.animation.duration if scene.animation else 0.5,
                "stagger": scene.animation.stagger if scene.animation else 0.0
            },
            "transitions": {
                "transition_in": trans_in,
                "transition_out": trans_out,
                "duration": scene.transitions.duration if scene.transitions else 0.35
            },
            "objects": converted_objects,
            "typography": converted_typography,
            "audio_cues": [
                {"cue_id": cue.cue_id, "type": cue.type, "timestamp_offset": cue.timestamp_offset,
                 "sound_name": cue.sound_name, "volume": cue.volume}
                for cue in (scene.audio_cues or [])
            ]
        }

        return converted, unsupported
