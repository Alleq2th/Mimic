import os
import logging
import numpy as np
from PIL import Image
from typing import List, Tuple, Dict, Any, Optional
from ..storage import get_storage
from ..core.errors import AnalysisError
from ..schemas.visual_dna import (
    VisualAppearanceSchema,
    SceneAnalysisSchema,
    ColorOccurrence,
    ColorPalette
)

logger = logging.getLogger("mimic.intelligence.visual")


def rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{int(r):02X}{int(g):02X}{int(b):02X}"


def get_luminance(r: int, g: int, b: int) -> float:
    return round((0.299 * r + 0.587 * g + 0.114 * b) / 255.0, 3)


class VisualAnalyzer:
    """Extracts measured visual characteristics: palette, brightness, contrast, lighting, and composition."""

    @classmethod
    def analyze_scenes_visuals(
        cls,
        scenes: List[SceneAnalysisSchema]
    ) -> Tuple[VisualAppearanceSchema, ColorPalette]:
        storage = get_storage()

        all_scene_colors: List[List[Tuple[int, int, int]]] = []
        brightnesses: List[float] = []
        contrasts: List[float] = []
        saturations: List[float] = []
        color_occurrences: Dict[str, Dict[str, Any]] = {}

        for scene in scenes:
            if not scene.keyframe_file:
                continue

            keyframe_path = storage.get_file_path(scene.keyframe_file)
            if not keyframe_path or not os.path.exists(keyframe_path):
                continue

            try:
                with Image.open(keyframe_path) as img:
                    img_rgb = img.convert("RGB")
                    # Downsample for high-performance analysis
                    img_small = img_rgb.resize((160, 90), Image.Resampling.BILINEAR)
                    np_img = np.array(img_small, dtype=np.float32)

                    # 1. Brightness, Contrast, Saturation
                    r, g, b = np_img[:, :, 0], np_img[:, :, 1], np_img[:, :, 2]
                    luminance_channel = 0.299 * r + 0.587 * g + 0.114 * b

                    mean_bright = float(np.mean(luminance_channel) / 255.0)
                    std_contrast = float(np.std(luminance_channel) / 255.0)

                    # Saturation calculation: (max - min) / max
                    c_max = np.maximum(np.maximum(r, g), b)
                    c_min = np.minimum(np.minimum(r, g), b)
                    delta = c_max - c_min
                    sat_mask = c_max > 0
                    sat = np.zeros_like(c_max)
                    sat[sat_mask] = delta[sat_mask] / c_max[sat_mask]
                    mean_sat = float(np.mean(sat))

                    brightnesses.append(mean_bright)
                    contrasts.append(std_contrast)
                    saturations.append(mean_sat)

                    scene.brightness = round(mean_bright, 3)
                    scene.contrast = round(std_contrast, 3)

                    # 2. Composition / Rule of Thirds
                    # Compute simple spatial gradients
                    diff_y = np.abs(np.diff(luminance_channel, axis=0))
                    diff_x = np.abs(np.diff(luminance_channel, axis=1))
                    edge_energy = np.zeros_like(luminance_channel)
                    edge_energy[:-1, :] += diff_y
                    edge_energy[:, :-1] += diff_x

                    h, w = luminance_channel.shape
                    h3, w3 = h // 3, w // 3

                    # Grid cells: top, center, bottom; left, mid, right
                    top_e = np.mean(edge_energy[:h3, :])
                    center_e = np.mean(edge_energy[h3:2*h3, :])
                    bottom_e = np.mean(edge_energy[2*h3:, :])

                    left_e = np.mean(edge_energy[:, :w3])
                    mid_e = np.mean(edge_energy[:, w3:2*w3])
                    right_e = np.mean(edge_energy[:, 2*w3:])

                    if float(np.mean(edge_energy)) < 0.5:
                        focal = "unknown_low_edge_energy"
                    elif center_e >= top_e and center_e >= bottom_e:
                        focal = "center"
                    elif top_e > bottom_e:
                        focal = "upper_third"
                    else:
                        focal = "lower_third"

                    if focal != "unknown_low_edge_energy":
                        if left_e > mid_e * 1.3:
                            focal = f"left_{focal}"
                        elif right_e > mid_e * 1.3:
                            focal = f"right_{focal}"

                    scene.focal_quadrant = focal

                    # 3. Quantized Colors & Palette
                    # Quantize image to 8 representative colors
                    quantized = img_small.quantize(colors=8, method=Image.Quantize.MEDIANCUT).convert("RGB")
                    q_pixels = [tuple(pixel) for pixel in np.asarray(quantized).reshape(-1, 3)]
                    total_px = len(q_pixels)

                    # Corner pixels indicate likely background
                    corners = [q_pixels[0], q_pixels[w-1], q_pixels[(h-1)*w], q_pixels[-1]]
                    bg_candidate = max(set(corners), key=corners.count)
                    bg_candidate_hex = rgb_to_hex(*bg_candidate)
                    scene.background_hex = bg_candidate_hex

                    from collections import Counter
                    counts = Counter(q_pixels)
                    top_colors = counts.most_common(8)

                    scene_palette_hex = []
                    for col, count in top_colors:
                        hex_str = rgb_to_hex(*col)
                        scene_palette_hex.append(hex_str)
                        lum = get_luminance(*col)
                        if hex_str not in color_occurrences:
                            color_occurrences[hex_str] = {
                                "rgb": list(col),
                                "count": count,
                                "lum": lum
                            }
                        else:
                            color_occurrences[hex_str]["count"] += count

                    if scene_palette_hex:
                        scene.dominant_hex = scene_palette_hex[0]
            except Exception as e:
                logger.warning(f"Failed visual analysis on scene {scene.scene_index}: {e}")

        # Never synthesize visual values when extracted keyframes could not be decoded.
        if len(brightnesses) != len(scenes) or not color_occurrences:
            raise AnalysisError("Could not decode every stored keyframe for visual analysis", error_code="VISUAL_ANALYSIS_UNAVAILABLE")

        # Compute measured aggregate pixel statistics.
        mean_brightness = round(float(np.mean(brightnesses)), 3)
        mean_contrast = round(float(np.mean(contrasts)), 3)
        mean_saturation = round(float(np.mean(saturations)), 3)

        # Visual consistency (1.0 - variance of brightness across scenes)
        if len(brightnesses) > 1:
            var_bright = float(np.var(brightnesses))
            consistency = max(0.2, min(1.0, round(1.0 - (var_bright * 4.0), 2)))
        else:
            consistency = None

        # Lighting classification
        if mean_brightness > 0.65 and mean_contrast < 0.25:
            lighting = "high_key"
        elif mean_brightness < 0.35:
            lighting = "low_key"
        elif mean_contrast > 0.28:
            lighting = "high_contrast"
        else:
            lighting = "balanced"

        # Sort aggregated colors by frequency
        sorted_colors = sorted(color_occurrences.items(), key=lambda item: item[1]["count"], reverse=True)
        total_counted = sum(item[1]["count"] for item in sorted_colors) or 1

        dominant_occurrences: List[ColorOccurrence] = []
        for hex_code, data in sorted_colors[:8]:
            dominant_occurrences.append(ColorOccurrence(
                hex=hex_code,
                rgb=data["rgb"],
                percentage=round(data["count"] / total_counted, 3),
                luminance=data["lum"]
            ))

        # Assign role-based palette
        primary_hex = dominant_occurrences[0].hex if dominant_occurrences else "#FFB800"

        # Secondary color: next prominent color distinct from primary
        secondary_hex = primary_hex
        for occ in dominant_occurrences[1:]:
            if occ.hex != primary_hex:
                secondary_hex = occ.hex
                break

        # Background color: darkest prominent color or corner candidate
        darkest_color = min(dominant_occurrences, key=lambda o: o.luminance) if dominant_occurrences else None
        bg_hex = darkest_color.hex if darkest_color else primary_hex

        # Accent color: highest saturation or distinct vibrant color
        accent_hex = secondary_hex if secondary_hex != primary_hex else primary_hex
        for occ in dominant_occurrences:
            if occ.hex not in (primary_hex, bg_hex):
                accent_hex = occ.hex
                break

        # Color temperature estimation (from primary color)
        r_p, g_p, b_p = dominant_occurrences[0].rgb if dominant_occurrences else (255, 184, 0)
        if r_p > b_p * 1.2:
            temperature = "warm"
        elif b_p > r_p * 1.2:
            temperature = "cool"
        else:
            temperature = "neutral"

        visual_appearance = VisualAppearanceSchema(
            dominant_colors=dominant_occurrences,
            primary_hex=primary_hex,
            secondary_hex=secondary_hex,
            accent_hex=accent_hex,
            background_hex=bg_hex,
            brightness_mean=mean_brightness,
            contrast_std=mean_contrast,
            saturation_mean=mean_saturation,
            lighting_style=lighting,
            visual_consistency_score=consistency,
            color_temperature=temperature,
            density_classification="minimal_focused" if mean_contrast < 0.22 else "medium_balanced"
        )

        palette = ColorPalette(
            primary=primary_hex,
            secondary=secondary_hex,
            accent=accent_hex,
            background=bg_hex,
            # Text colors are not inferable reliably from these sampled keyframes.
            text=None,
            text_muted=None
        )

        return visual_appearance, palette
