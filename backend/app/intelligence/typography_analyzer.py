import os
import logging
from typing import List, Tuple, Dict, Any, Optional
from PIL import Image
from ..storage import get_storage
from ..core.config import settings
from ..schemas.visual_dna import (
    TypographyObservationsSchema,
    TypographyRegion,
    SceneAnalysisSchema,
    TypographyCharacteristics
)

logger = logging.getLogger("mimic.intelligence.typography")


class TypographyAnalyzer:
    """Detects text regions, spatial positioning, visual scale, and contrast via optional OCR."""

    @classmethod
    def analyze_typography(
        cls,
        scenes: List[SceneAnalysisSchema]
    ) -> Tuple[TypographyObservationsSchema, TypographyCharacteristics]:
        storage = get_storage()
        
        # Check if OCR is enabled and pytesseract/tesseract binary are available
        ocr_available = False
        pytesseract_mod = None

        if settings.ENABLE_OCR:
            try:
                import pytesseract
                # Test whether tesseract binary can execute
                version = pytesseract.get_tesseract_version()
                ocr_available = True
                pytesseract_mod = pytesseract
                logger.info(f"Tesseract OCR available (version {version})")
            except Exception as e:
                logger.warning(f"Tesseract OCR unavailable or binary missing: {e}")
                ocr_available = False

        if not ocr_available or not pytesseract_mod:
            return (
                TypographyObservationsSchema(
                    ocr_engine_available=False,
                    text_detected=False,
                    regions=[],
                    prominent_texts=[],
                    estimated_primary_position="unknown",
                    hierarchy_detected=[],
                    notes="OCR engine (tesseract) not available; typography observations are unavailable."
                ),
                TypographyCharacteristics(font_family="unknown", scale=None, weight_hierarchy=[], tracking=None, title_case="unknown")
            )

        detected_regions: List[TypographyRegion] = []
        all_text_lines: List[str] = []
        positions: List[str] = []
        sizes: List[str] = []

        for scene in scenes:
            if not scene.keyframe_file:
                continue

            keyframe_path = storage.get_file_path(scene.keyframe_file)
            if not keyframe_path or not os.path.exists(keyframe_path):
                continue

            try:
                with Image.open(keyframe_path) as img:
                    w, h = img.size
                    data = pytesseract_mod.image_to_data(img, output_type=pytesseract_mod.Output.DICT)
                    
                    n_boxes = len(data.get("text", []))
                    scene_texts: List[str] = []

                    for i in range(n_boxes):
                        raw_text = data["text"][i].strip()
                        conf = float(data["conf"][i])

                        if conf > 40.0 and len(raw_text) > 1:
                            x, y, bw, bh = data["left"][i], data["top"][i], data["width"][i], data["height"][i]
                            
                            norm_x = round(x / w, 3)
                            norm_y = round(y / h, 3)
                            norm_w = round(bw / w, 3)
                            norm_h = round(bh / h, 3)

                            # Determine spatial positioning role
                            center_y = norm_y + (norm_h / 2.0)
                            if center_y < 0.33:
                                pos_role = "upper_third"
                            elif center_y > 0.66:
                                pos_role = "lower_third"
                            else:
                                pos_role = "center"

                            # Determine scale role
                            if norm_h > 0.08:
                                size_role = "large"
                            elif norm_h > 0.04:
                                size_role = "medium"
                            else:
                                size_role = "small"

                            positions.append(pos_role)
                            sizes.append(size_role)
                            scene_texts.append(raw_text)

                            detected_regions.append(TypographyRegion(
                                text=raw_text,
                                confidence=round(conf / 100.0, 2),
                                bbox_normalized={
                                    "x": norm_x,
                                    "y": norm_y,
                                    "width": norm_w,
                                    "height": norm_h
                                },
                                position_role=pos_role,
                                estimated_size=size_role,
                                contrast_ratio=None
                            ))

                    if scene_texts:
                        scene.detected_text = scene_texts
                        all_text_lines.extend(scene_texts)

            except Exception as e:
                logger.warning(f"Error during OCR extraction on scene {scene.scene_index}: {e}")

        text_found = len(detected_regions) > 0
        primary_pos = max(set(positions), key=positions.count) if positions else "unknown"
        unique_sizes = list(set(sizes))

        observations = TypographyObservationsSchema(
            ocr_engine_available=True,
            text_detected=text_found,
            regions=detected_regions[:20],
            prominent_texts=all_text_lines[:10],
            estimated_primary_position=primary_pos,
            hierarchy_detected=unique_sizes,
            notes="Text bounding regions and sizes measured using OCR. Typeface names are not fabricated; standard robust font stacks are recommended."
        )

        typo_chars = TypographyCharacteristics(
            font_family="unknown",
            scale=(1.2 if "large" in unique_sizes else 1.0) if text_found else None,
            weight_hierarchy=[],
            tracking=None,
            title_case=("uppercase" if any(t.isupper() and len(t) > 3 for t in all_text_lines) else "titlecase") if text_found else "unknown"
        )

        return observations, typo_chars
