import uuid
import logging
from typing import Optional, Callable
from ..schemas.visual_dna import (
    VisualDNAProfile,
    Composition,
    SceneStructure
)
from .media_validator import MediaValidator
from .scene_detector import SceneDetector
from .visual_analyzer import VisualAnalyzer
from .motion_analyzer import MotionAnalyzer
from .transitions_analyzer import TransitionsAnalyzer
from ..core.errors import AnalysisError
from .typography_analyzer import TypographyAnalyzer
from .audio_analyzer import AudioAnalyzer

logger = logging.getLogger("mimic.intelligence.video_analyzer")


class VideoAnalyzerEngine:
    """
    Main orchestration engine for video intelligence and Visual DNA profile extraction.
    Executes modular analysis stages and synthesizes structured, timestamped DNA profiles.
    """

    @classmethod
    def analyze_reference_video(
        cls,
        video_path: str,
        job_id: Optional[str] = None,
        profile_name: Optional[str] = None,
        original_filename: Optional[str] = None,
        progress_callback: Optional[Callable[[float, str, str], None]] = None
    ) -> VisualDNAProfile:
        active_job_id = job_id or f"job_{uuid.uuid4().hex[:12]}"
        name = profile_name or (f"Clone of {original_filename}" if original_filename else "Extracted Visual DNA")

        def report(progress: float, stage: str, msg: str):
            if progress_callback:
                try:
                    progress_callback(progress, stage, msg)
                except Exception as e:
                    logger.warning(f"Error in progress callback: {e}")

        # Stage 1: Validate media container and extract metadata
        report(0.10, "video_validation", "Validating video format and probing container streams")
        metadata = MediaValidator.validate_and_probe(video_path, original_filename=original_filename)

        # Stage 2: Scene boundary detection and keyframe extraction
        report(0.25, "scene_detection", "Detecting scene cuts, timing boundaries, and extracting keyframes")
        scenes = SceneDetector.detect_scenes(
            video_path=video_path,
            total_duration=metadata.duration_seconds,
            job_id=active_job_id
        )
        if not scenes or any(not scene.keyframe_file for scene in scenes):
            raise AnalysisError(
                "Could not extract and store representative keyframes for every detected scene",
                error_code="KEYFRAME_EXTRACTION_FAILED"
            )

        # Stage 3: Visual appearance, color clustering, and composition
        report(0.45, "visual_analysis", "Analyzing color palette, contrast, luminance, and spatial composition")
        visual_appearance, color_palette = VisualAnalyzer.analyze_scenes_visuals(scenes)

        # Stage 4: Motion dynamics and optical flow
        report(0.65, "motion_analysis", "Computing dense optical flow, camera movement, and subject dynamics")
        motion_analysis, camera_movement, animation_chars = MotionAnalyzer.analyze_video_motion(
            video_path=video_path,
            scenes=scenes,
            fps=metadata.fps
        )

        # Stage 5: Transitions and editing rhythm
        report(0.78, "transitions_analysis", "Evaluating cut boundaries, scene pacing, and cuts-per-minute")
        transitions, editing_rhythm, scene_durations = TransitionsAnalyzer.analyze_transitions_and_rhythm(
            scenes=scenes,
            total_duration=metadata.duration_seconds
        )

        # Stage 6: Typography and OCR observations
        report(0.88, "typography_analysis", "Detecting on-screen typography regions and text hierarchies")
        typography_observations, typography_chars = TypographyAnalyzer.analyze_typography(scenes)

        # Stage 7: Audio loudness and dynamics
        report(0.95, "audio_analysis", "Measuring audio energy, volume levels, and silence ratios")
        audio_analysis, audio_chars = AudioAnalyzer.analyze_audio(
            video_path=video_path,
            has_audio=metadata.has_audio,
            duration=metadata.audio_duration_seconds
        )

        # Composition structure
        focal_pts = [s.focal_quadrant for s in scenes]
        primary_focal = max(set(focal_pts), key=focal_pts.count) if focal_pts else "center_upper_third"
        composition = Composition(
            aspect_ratio=metadata.aspect_ratio,
            safe_margins=None,
            focal_point=primary_focal,
            visual_density=visual_appearance.density_classification
        )

        # Heuristic Scene Structure
        # Narrative beats cannot be inferred from video pixels without speech/script understanding.
        scene_structure = SceneStructure(
            hook_type="unknown", problem_beat="unknown", solution_beat="unknown",
            climax_beat="unknown", cta_beat="unknown"
        )
        camera_movement.focal_depth = "unavailable_without_depth_model"
        camera_movement.shake_intensity = None
        animation_chars.motion_speed = None
        animation_chars.easing = "unknown_from_pixel_motion"
        animation_chars.object_entry = "unknown_from_pixel_motion"
        animation_chars.particle_density = None

        # Scores are conservative, uncalibrated indicators of method coverage, not probabilities.
        confidence_scores = {
            "metadata_extraction": 1.0,
            "scene_detection": 0.75,
            "color_palette": 0.85 if scenes else 0.0,
            "motion_estimation": motion_analysis.camera_movement_confidence,
            "editing_rhythm": 0.75 if len(scenes) > 1 else 0.55,
            "audio_levels": 0.8 if metadata.has_audio and audio_analysis.mean_volume_db is not None else (0.0 if metadata.has_audio else 1.0),
            "typography_detection": 0.75 if typography_observations.text_detected else (0.0 if not typography_observations.ocr_engine_available else 0.5),
            "overall_confidence": 0.0
        }
        applicable = [v for k, v in confidence_scores.items() if k != "overall_confidence"]
        confidence_scores["overall_confidence"] = round(sum(applicable) / len(applicable), 2) if applicable else 0.0

        analysis_methods = [
            "ffprobe_json_stream_inspection",
            "ffmpeg_scene_select_filter_threshold_0_28",
            "ffmpeg_midpoint_keyframe_extraction",
            "pillow_median_cut_palette_quantization",
            "pillow_luminance_contrast_saturation_and_edge_distribution",
            "opencv_farneback_dense_optical_flow",
            "ffmpeg_volumedetect_filter",
            "ffmpeg_silencedetect_filter_noise_minus_30db_duration_0_3s"
        ]
        if typography_observations.ocr_engine_available:
            analysis_methods.append("tesseract_ocr_image_to_data")

        warnings = ["Confidence scores are conservative, uncalibrated indicators and are not statistical probabilities."]
        if not metadata.has_audio:
            warnings.append("No audio stream was detected; audio-derived characteristics are not applicable.")
        elif audio_analysis.mean_volume_db is None:
            warnings.append("Audio was present but FFmpeg could not measure loudness; audio level fields are unavailable.")
        if not typography_observations.ocr_engine_available:
            warnings.append("OCR engine is unavailable; text detection was skipped.")
        if not typography_observations.text_detected and typography_observations.ocr_engine_available:
            warnings.append("OCR found no text in sampled keyframes; this does not prove that the video contains no text.")
        if motion_analysis.method_used in ("optical_flow_unavailable", "optical_flow_no_samples"):
            warnings.append("OpenCV could not obtain usable frame pairs for optical-flow analysis; motion observations are unavailable.")
        elif motion_analysis.camera_movement_detected:
            warnings.append("Camera movement is a low-confidence heuristic: coherent optical flow may also come from scene-wide subject motion.")
        if len(scenes) == 1:
            warnings.append("No scene-change boundaries exceeded the configured FFmpeg threshold; the full clip is represented as one scene.")
        warnings.append("FFmpeg scene-score labels for likely hard cuts are heuristic indicators, not calibrated probabilities. Fades, dissolves, and beat synchronization are not detected by this version.")

        unsupported_capabilities = [
            "fade_and_dissolve_classification",
            "audio_beat_detection_and_cut_sync",
            "speech_transcription",
            "speech_rate_estimation",
            "music_genre_and_sound_effect_classification",
            "exact_font_identification",
            "text_visibility_duration_estimation",
            "text_color_contrast_estimation",
            "reliable_camera_vs_subject_motion_separation",
            "subject_motion_intensity_without_object_tracking",
            "3d_camera_depth_tracking"
        ]
        observation_provenance = {
            "source_metadata": "measured",
            "scene_boundaries_and_keyframes": "measured_with_thresholded_scene_change_detection",
            "color_palette_and_image_statistics": "measured_colors_with_heuristic_palette_roles_from_sampled_keyframes",
            "lighting_style_and_composition": "heuristic_interpretation_of_measured_pixels",
            "motion_intensity_and_flow_direction": "measured_optical_flow",
            "motion_continuity_score": "heuristic_consecutive_sample_flow_direction_and_magnitude_similarity",
            "subject_motion_intensity": "unavailable_without_object_tracking",
            "camera_movement": "heuristic_interpretation_of_global_optical_flow",
            "transition_style": "unavailable",
            "editing_pace": "measured_from_scene_boundary_count_and_duration",
            "typography_regions": "measured_by_ocr" if typography_observations.ocr_engine_available else "unavailable",
            "audio_loudness_and_silence": "measured_by_ffmpeg" if metadata.has_audio else "not_applicable",
            "speech_music_and_beats": "unavailable",
            "narrative_beats": "unavailable_without_transcription_or_script",
            "animation_style_and_particle_density": "unavailable_from_pixel_motion"
        }

        profile = VisualDNAProfile(
            profile_id=f"dna_{uuid.uuid4().hex[:12]}",
            name=name,
            color_palette=color_palette,
            typography_characteristics=typography_chars,
            scene_structure=scene_structure,
            scene_durations=scene_durations,
            camera_movement=camera_movement,
            animation_characteristics=animation_chars,
            transitions=transitions,
            composition=composition,
            audio_characteristics=audio_chars,
            editing_rhythm=editing_rhythm,
            source_metadata=metadata,
            scenes=scenes,
            visual_appearance=visual_appearance,
            motion_analysis=motion_analysis,
            typography_observations=typography_observations,
            audio_analysis=audio_analysis,
            confidence_scores=confidence_scores,
            analysis_methods=analysis_methods,
            observation_provenance=observation_provenance,
            warnings=warnings,
            unsupported_capabilities=unsupported_capabilities
        )

        report(1.0, "completed", "Visual DNA extraction completed successfully")
        return profile
