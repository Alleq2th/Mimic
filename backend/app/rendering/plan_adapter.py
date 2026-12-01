"""
Production Plan to Motion Engine Instruction Adapter.
Translates versioned ProductionPlanSchema and SceneSchema into validated rendering instructions.
Reports any unsupported properties explicitly.
"""

from typing import Dict, Any, List, Tuple
from ..schemas.production_plan import ProductionPlanSchema
from ..schemas.scene import SceneSchema
from ..core.errors import RenderingError


SUPPORTED_ASPECT_RATIOS = {
    "9:16": {"720p": (720, 1280), "1080p": (1080, 1920)},
    "16:9": {"720p": (1280, 720), "1080p": (1920, 1080)},
}

SUPPORTED_FPS = (24, 30)

SUPPORTED_METAPHORS = {
    "network", "shield", "security", "firewall", "barrier",
    "terminal", "code", "database", "server", "coins", "payment",
    "finance", "chains", "blockchain", "target", "radar", "door",
    "portal", "metric", "diagram", "chart"
}

SUPPORTED_TRANSITIONS = {
    "cut", "fade", "slide_left", "slide_right", "slide_up", "slide_down",
    "zoom", "scale", "wipe", "mask_circle"
}

SUPPORTED_ANIMATION_ENTRIES = {
    "spring_in", "spring", "char_reveal", "word_reveal", "scale_tracking",
    "fade_in", "slide_up", "zoom_in"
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
                "sfx_enabled": plan.audio_instructions.sfx_enabled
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
                "pan_y": scene.camera.pan_y if scene.camera else 0.0
            },
            "animation": {
                "entry_type": entry_type,
                "duration": scene.animation.duration if scene.animation else 0.5
            },
            "transitions": {
                "transition_in": trans_in,
                "transition_out": trans_out,
                "duration": scene.transitions.duration if scene.transitions else 0.35
            },
            "objects": [obj.model_dump() for obj in scene.objects] if scene.objects else []
        }

        return converted, unsupported
