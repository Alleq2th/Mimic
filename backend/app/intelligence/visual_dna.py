import uuid
from typing import Optional, Dict, Any
from ..schemas.visual_dna import (
    VisualDNAProfile, ColorPalette, TypographyCharacteristics,
    SceneStructure, SceneDurations, CameraMovement, AnimationCharacteristics,
    Transitions, Composition, AudioCharacteristics, EditingRhythm
)


class VisualDNAService:
    """Extracts, infers and manages Visual DNA profiles from topics, prompts or reference videos."""

    @staticmethod
    def create_default_profile(name: str = "Cyber Tech Minimal", primary_hex: str = "#FFB800", accent_hex: str = "#00F0FF") -> VisualDNAProfile:
        return VisualDNAProfile(
            profile_id=str(uuid.uuid4()),
            name=name,
            color_palette=ColorPalette(
                primary=primary_hex,
                secondary=accent_hex,
                accent="#10B981",
                background="#080B10",
                text="#FFFFFF",
                text_muted="#94A3B8"
            ),
            typography_characteristics=TypographyCharacteristics(
                font_family="DejaVuSans, sans-serif",
                scale=1.0,
                weight_hierarchy=["bold", "black", "medium"],
                tracking=0.0,
                title_case="uppercase"
            ),
            scene_structure=SceneStructure(),
            scene_durations=SceneDurations(),
            camera_movement=CameraMovement(),
            animation_characteristics=AnimationCharacteristics(),
            transitions=Transitions(),
            composition=Composition(),
            audio_characteristics=AudioCharacteristics(),
            editing_rhythm=EditingRhythm()
        )

    @classmethod
    def infer_dna_from_brand(cls, brand_config: Optional[Dict[str, Any]] = None) -> VisualDNAProfile:
        brand = brand_config or {}
        primary = brand.get("primary_color", "#FFB800")
        accent = brand.get("accent_color", "#00F0FF")
        return cls.create_default_profile(name="Custom Brand DNA", primary_hex=primary, accent_hex=accent)
