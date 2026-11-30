import uuid
import logging
from typing import Optional, Dict, Any, Callable
from ..schemas.visual_dna import (
    VisualDNAProfile, ColorPalette, TypographyCharacteristics,
    SceneStructure, SceneDurations, CameraMovement, AnimationCharacteristics,
    Transitions, Composition, AudioCharacteristics, EditingRhythm
)
from .video_analyzer import VideoAnalyzerEngine

logger = logging.getLogger("mimic.intelligence.visual_dna")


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

    @classmethod
    def analyze_reference_video(
        cls,
        video_path: str,
        job_id: Optional[str] = None,
        profile_name: Optional[str] = None,
        original_filename: Optional[str] = None,
        progress_callback: Optional[Callable[[float, str, str], None]] = None
    ) -> VisualDNAProfile:
        """Deep analysis of reference video extracting empirical Visual DNA."""
        return VideoAnalyzerEngine.analyze_reference_video(
            video_path=video_path,
            job_id=job_id,
            profile_name=profile_name,
            original_filename=original_filename,
            progress_callback=progress_callback
        )
