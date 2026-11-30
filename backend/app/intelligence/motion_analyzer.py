import logging
import cv2
import numpy as np
from typing import List, Tuple, Dict, Any, Optional
from ..schemas.visual_dna import (
    MotionAnalysisSchema,
    SceneAnalysisSchema,
    CameraMovement,
    AnimationCharacteristics
)

logger = logging.getLogger("mimic.intelligence.motion")


class MotionAnalyzer:
    """Computes optical flow across scenes to estimate motion intensity, camera movement, and subject dynamics."""

    @classmethod
    def analyze_video_motion(
        cls,
        video_path: str,
        scenes: List[SceneAnalysisSchema],
        fps: float = 30.0
    ) -> Tuple[MotionAnalysisSchema, CameraMovement, AnimationCharacteristics]:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            logger.warning(f"Could not open video file {video_path} for OpenCV motion analysis")
            return (
                MotionAnalysisSchema(method_used="optical_flow_unavailable", camera_movement_confidence=0.0),
                CameraMovement(panning_style="unknown", zoom_behavior="unknown"),
                AnimationCharacteristics(motion_speed=None, easing="unknown", object_entry="unknown", particle_density=None)
            )

        scene_intensities: List[float] = []
        scene_divergences: List[float] = []
        scene_coherences: List[float] = []
        u_means: List[float] = []
        v_means: List[float] = []
        static_count = 0
        observed_scene_count = 0
        temporal_continuity_scores: List[float] = []

        try:
            for scene in scenes:
                # Sample up to 3 frame pairs inside the scene
                sample_times = [
                    scene.start_seconds + scene.duration_seconds * 0.25,
                    scene.start_seconds + scene.duration_seconds * 0.50,
                    scene.start_seconds + scene.duration_seconds * 0.75
                ]

                pair_intensities: List[float] = []
                pair_u: List[float] = []
                pair_v: List[float] = []
                pair_coherences: List[float] = []
                pair_divergences: List[float] = []

                for st in sample_times:
                    if st >= scene.end_seconds or st < 0:
                        continue

                    frame_num1 = int(st * fps)
                    frame_num2 = frame_num1 + 2  # 2 frames forward (~0.06s gap)

                    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_num1)
                    ret1, f1 = cap.read()
                    if not ret1 or f1 is None:
                        continue

                    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_num2)
                    ret2, f2 = cap.read()
                    if not ret2 or f2 is None:
                        continue

                    # Downscale for CPU efficiency
                    gray1 = cv2.cvtColor(cv2.resize(f1, (240, 135)), cv2.COLOR_BGR2GRAY)
                    gray2 = cv2.cvtColor(cv2.resize(f2, (240, 135)), cv2.COLOR_BGR2GRAY)

                    flow = cv2.calcOpticalFlowFarneback(
                        gray1, gray2, None,
                        pyr_scale=0.5, levels=2, winsize=13,
                        iterations=2, poly_n=5, poly_sigma=1.1, flags=0
                    )

                    u = flow[..., 0]
                    v = flow[..., 1]
                    mag = np.sqrt(u**2 + v**2)

                    mean_mag = float(np.mean(mag))
                    pair_intensities.append(mean_mag)

                    mean_u = float(np.mean(u))
                    mean_v = float(np.mean(v))
                    pair_u.append(mean_u)
                    pair_v.append(mean_v)

                    # Spatial coherence: low variance indicates uniform camera movement
                    std_mag = float(np.std(mag))
                    coherence = max(0.0, 1.0 - (std_mag / (mean_mag + 1e-4)))
                    pair_coherences.append(coherence)

                    # Radial divergence from center for zoom estimation
                    h, w = u.shape
                    cx, cy = w / 2.0, h / 2.0
                    y_coords, x_coords = np.mgrid[0:h, 0:w]
                    dx = x_coords - cx
                    dy = y_coords - cy
                    dist = np.sqrt(dx**2 + dy**2) + 1e-4
                    # Radial unit vectors
                    rx = dx / dist
                    ry = dy / dist
                    # Radial projection
                    radial_flow = u * rx + v * ry
                    pair_divergences.append(float(np.mean(radial_flow)))

                if len(pair_intensities) >= 2:
                    for pair_index in range(1, len(pair_intensities)):
                        prev_u, prev_v = pair_u[pair_index - 1], pair_v[pair_index - 1]
                        curr_u, curr_v = pair_u[pair_index], pair_v[pair_index]
                        prev_mag = float(np.hypot(prev_u, prev_v))
                        curr_mag = float(np.hypot(curr_u, curr_v))
                        if max(prev_mag, curr_mag) < 1e-4:
                            direction_score = 1.0
                        elif min(prev_mag, curr_mag) < 1e-4:
                            direction_score = 0.0
                        else:
                            cosine = (prev_u * curr_u + prev_v * curr_v) / (prev_mag * curr_mag)
                            direction_score = (max(-1.0, min(1.0, cosine)) + 1.0) / 2.0
                        magnitude_score = 1.0 - abs(prev_mag - curr_mag) / (max(prev_mag, curr_mag) + 1e-4)
                        temporal_continuity_scores.append((direction_score + magnitude_score) / 2.0)

                if pair_intensities:
                    sc_intensity = round(float(np.mean(pair_intensities)), 3)
                    sc_u = float(np.mean(pair_u))
                    sc_v = float(np.mean(pair_v))
                    sc_coh = float(np.mean(pair_coherences))
                    sc_div = float(np.mean(pair_divergences))

                    scene.motion_intensity = sc_intensity
                    observed_scene_count += 1
                    scene_intensities.append(sc_intensity)
                    scene_divergences.append(sc_div)
                    scene_coherences.append(sc_coh)
                    u_means.append(sc_u)
                    v_means.append(sc_v)

                    # Classify scene motion
                    if sc_intensity < 0.6:
                        scene.motion_type = "static"
                        static_count += 1
                    elif abs(sc_div) > 0.4:
                        scene.motion_type = "zoom_in" if sc_div > 0 else "zoom_out"
                    elif sc_coh > 0.45 and abs(sc_u) > abs(sc_v) * 1.4:
                        scene.motion_type = "horizontal_pan"
                    elif sc_coh > 0.45 and abs(sc_v) > abs(sc_u) * 1.4:
                        scene.motion_type = "vertical_tilt"
                    else:
                        scene.motion_type = "dynamic"
                else:
                    scene.motion_intensity = None
                    scene.motion_type = "unknown"

        finally:
            cap.release()

        # A failed decode is unknown, not evidence that the scene was static.
        if not scene_intensities:
            return (
                MotionAnalysisSchema(method_used="optical_flow_no_samples", camera_movement_confidence=0.0),
                CameraMovement(panning_style="unknown", zoom_behavior="unknown", shake_intensity=None),
                AnimationCharacteristics(motion_speed=None, easing="unknown", object_entry="unknown", particle_density=None)
            )

        # Compute aggregate motion statistics only from decoded optical-flow samples.
        avg_intensity = round(float(np.mean(scene_intensities)), 3)
        peak_intensity = round(float(np.max(scene_intensities)), 3)
        avg_u = float(np.mean(u_means)) if u_means else 0.0
        avg_v = float(np.mean(v_means)) if v_means else 0.0
        avg_coherence = float(np.mean(scene_coherences)) if scene_coherences else 0.0
        avg_div = float(np.mean(scene_divergences)) if scene_divergences else 0.0
        static_ratio = round(static_count / observed_scene_count, 2) if observed_scene_count else None

        # Motion direction and camera movement estimation
        camera_detected = False
        # Coherent flow can be camera motion or coherent subject motion; keep confidence conservative.
        camera_confidence = round(min(0.65, max(0.0, avg_coherence * min(1.0, avg_intensity / 2.0))), 2)

        if avg_intensity < 0.6:
            direction = "static"
            cam_type = "static_fixed"
            cam_panning = "static_with_micro_zooms"
        elif abs(avg_div) > 0.35:
            direction = "zoom_in" if avg_div > 0 else "zoom_out"
            camera_detected = True
            cam_type = "likely_zoom_or_radial_scene_motion"
            cam_panning = "likely_zoom"
        elif avg_coherence > 0.45 and abs(avg_u) > abs(avg_v) * 1.3:
            direction = "horizontal_pan_left" if avg_u < 0 else "horizontal_pan_right"
            camera_detected = True
            cam_type = "likely_pan_or_global_scene_motion"
            cam_panning = "likely_pan"
        elif avg_coherence > 0.45 and abs(avg_v) > abs(avg_u) * 1.3:
            direction = "vertical_tilt_up" if avg_v < 0 else "vertical_tilt_down"
            camera_detected = True
            cam_type = "likely_tilt_or_global_scene_motion"
            cam_panning = "likely_tilt"
        else:
            direction = "dynamic_mixed"
            cam_type = "unclassified_scene_motion"
            cam_panning = "unclassified_dynamic"

        # Motion continuity (consistency across scenes)
        # This is inter-scene flow-intensity consistency, not a calibrated temporal continuity score.
        continuity = round(float(np.mean(temporal_continuity_scores)), 2) if temporal_continuity_scores else None

        motion_schema = MotionAnalysisSchema(
            average_motion_intensity=avg_intensity,
            peak_motion_intensity=peak_intensity,
            dominant_direction=direction,
            camera_movement_detected=camera_detected,
            camera_movement_type=cam_type,
            camera_movement_confidence=camera_confidence,
            subject_motion_intensity=None,
            motion_continuity_score=continuity,
            static_scenes_ratio=static_ratio,
            method_used="dense_optical_flow_farneback"
        )

        camera_movement = CameraMovement(
            panning_style=cam_panning,
            zoom_behavior="likely_zoom" if "zoom" in direction else "unknown",
            shake_intensity=None,
            focal_depth="deep" if avg_intensity < 1.0 else "medium"
        )

        animation_characteristics = AnimationCharacteristics(
            motion_speed=None,
            easing="cubic_bezier(0.16, 1, 0.3, 1)" if avg_intensity > 1.2 else "ease-out",
            object_entry="pop_and_settle" if avg_intensity > 1.0 else "fade_in_up",
            particle_density=0.5 if avg_intensity > 1.5 else 0.2
        )

        return motion_schema, camera_movement, animation_characteristics
