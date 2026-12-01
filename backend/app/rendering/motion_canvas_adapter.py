"""
Motion Canvas / Skia 2D Motion Graphics Renderer Adapter.
Implements the high-performance, server-side 2D vector animation pipeline.
Communicates with the Node.js motion engine via streaming CLI interface.
"""

import os
import json
import shutil
import asyncio
import logging
import subprocess
import tempfile
from typing import Optional, List, Callable, Dict, Any
from .base import RendererInterface
from .plan_adapter import PlanToMotionInstructionAdapter
from ..schemas.scene import SceneSchema
from ..schemas.production_plan import ProductionPlanSchema
from ..core.errors import RenderingError
from ..core.config import settings
from ..audio.library import KenneyAudioAdapter
from ..audio.music import MusicSynthesizer
from ..audio.events import build_audio_events
from ..audio.mixer import AudioMixer, AudioEvent

logger = logging.getLogger("mimic.rendering.motion_canvas")

MOTION_ENGINE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "motion_engine")
)
CLI_SCRIPT_PATH = os.path.join(MOTION_ENGINE_DIR, "render_cli.js")


class MotionCanvasRendererAdapter(RendererInterface):
    """High-performance 2D motion graphics rendering adapter.
    Uses declarative scene graphs, kinetic typography, and Skia Canvas streamed to FFmpeg."""

    @property
    def engine_name(self) -> str:
        return "motion_canvas"

    def is_available(self) -> bool:
        has_node = bool(shutil.which("node"))
        has_ffmpeg = bool(shutil.which("ffmpeg"))
        has_script = os.path.exists(CLI_SCRIPT_PATH)
        return has_node and has_ffmpeg and has_script

    async def render_scene(
        self,
        scene: SceneSchema,
        plan: ProductionPlanSchema,
        output_path: str
    ) -> str:
        """Renders an individual scene as a standalone MP4 clip."""
        single_scene_plan = plan.model_copy(deep=True)
        single_scene_plan.storyboard = [scene]
        return await self.render_plan(single_scene_plan, output_path)

    async def render_plan(
        self,
        plan: ProductionPlanSchema,
        output_path: str,
        progress_callback: Optional[Callable[[float, str], None]] = None
    ) -> str:
        """Executes full multi-scene motion graphics video rendering."""
        if not self.is_available():
            raise RenderingError(
                "Motion Canvas engine dependencies not met (requires node, ffmpeg, and render_cli.js).",
                "RENDERER_UNAVAILABLE"
            )

        instructions, unsupported = PlanToMotionInstructionAdapter.convert(plan)
        if unsupported:
            logger.info(f"Rendering plan {plan.plan_id} with notices: {unsupported}")

        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        temp_dir = os.path.join(settings.TEMP_DIR, f"mc_{plan.plan_id}")
        os.makedirs(temp_dir, exist_ok=True)

        plan_file = os.path.join(temp_dir, "instructions.json")
        audio_file = os.path.join(temp_dir, "narration.mp3")
        music_file = os.path.join(temp_dir, "background.wav")
        mixed_file = os.path.join(temp_dir, "mixed.mp4")

        try:
            with open(plan_file, "w", encoding="utf-8") as f:
                json.dump(instructions, f, indent=2)

            # Generate audio if voice narration is present
            has_audio = False
            full_text = " ".join([sc.get("narration", "") for sc in instructions["scenes"] if sc.get("narration")]).strip()
            voice_id = instructions.get("audio_settings", {}).get("voice_id", "en-US-ChristopherNeural")

            if full_text and settings.ENVIRONMENT != "test":
                try:
                    if progress_callback:
                        progress_callback(0.08, "Generating neural voiceover...")
                    cmd_tts = ["edge-tts", "--voice", voice_id, "--text", full_text, "--write-media", audio_file]
                    proc_tts = await asyncio.create_subprocess_exec(
                        *cmd_tts, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
                    )
                    _, stderr_tts = await proc_tts.communicate()
                    if proc_tts.returncode == 0 and os.path.exists(audio_file) and os.path.getsize(audio_file) > 0:
                        has_audio = True
                    else:
                        logger.warning(f"TTS generation returned non-zero, continuing without audio: {stderr_tts.decode()}")
                except Exception as tts_err:
                    logger.warning(f"Audio generation skipped or failed: {tts_err}")

            # Assemble CLI arguments
            cmd = [
                "node", CLI_SCRIPT_PATH,
                "--plan", plan_file,
                "--output", output_path,
                "--width", str(instructions["width"]),
                "--height", str(instructions["height"]),
                "--fps", str(instructions["fps"]),
                "--crf", "22",
                "--preset", "veryfast"
            ]
            # Render the visual stream silent; the Python audio bus mixes voice, music, and timestamped SFX afterward.

            logger.info(f"Spawning Motion Canvas engine: {' '.join(cmd)}")
            if progress_callback:
                progress_callback(0.15, "Initializing 2D motion graphics engine...")

            # Prepare environment for headless 3D rasterization
            sub_env = os.environ.copy()
            if "VK_ICD_FILENAMES" not in sub_env:
                for icd in [
                    "/usr/share/vulkan/icd.d/lvp_icd.x86_64.json",
                    "/usr/share/vulkan/icd.d/lvp_icd.json",
                    "/etc/vulkan/icd.d/lvp_icd.json",
                    "/tmp/lavapipe_icd.json",
                ]:
                    if os.path.exists(icd):
                        sub_env["VK_ICD_FILENAMES"] = icd
                        break

            candidate_ld_dirs = ["/usr/lib/x86_64-linux-gnu", "/usr/lib", "/lib"]
            import glob
            for d in glob.glob("/nix/store/*vulkan-loader*/lib") + glob.glob("/nix/store/*mesa*/lib"):
                if os.path.isdir(d) and d not in candidate_ld_dirs:
                    candidate_ld_dirs.insert(0, d)

            curr_ld = sub_env.get("LD_LIBRARY_PATH", "")
            ld_parts = [p for p in curr_ld.split(":") if p]
            for d in candidate_ld_dirs:
                if os.path.exists(d) and d not in ld_parts:
                    ld_parts.append(d)
            if ld_parts:
                sub_env["LD_LIBRARY_PATH"] = ":".join(ld_parts)

            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=sub_env
            )

            async def read_progress():
                while True:
                    line = await proc.stderr.readline()
                    if not line:
                        break
                    text = line.decode().strip()
                    if text.startswith("{") and text.endswith("}"):
                        try:
                            data = json.loads(text)
                            if data.get("event") == "progress" and progress_callback:
                                p = float(data.get("progress", 0.0))
                                sc_idx = data.get("sceneIndex", 0)
                                scaled_prog = 0.15 + (p * 0.80)
                                progress_callback(
                                    min(0.95, scaled_prog),
                                    f"Rendering scene {sc_idx + 1}/{len(instructions['scenes'])} ({int(p * 100)}%)"
                                )
                            elif data.get("event") == "warning":
                                logger.warning("Motion Canvas animation: %s", data.get("message", "unsupported animation instruction"))
                        except Exception:
                            pass

            stdout_chunks = []
            async def read_stdout():
                while True:
                    chunk = await proc.stdout.read(4096)
                    if not chunk:
                        break
                    stdout_chunks.append(chunk)

            try:
                await asyncio.wait_for(
                    asyncio.gather(read_progress(), read_stdout(), proc.wait()),
                    timeout=240.0
                )
            except asyncio.TimeoutError:
                proc.kill()
                raise RenderingError(f"Motion Canvas rendering timed out after 240s for plan {plan.plan_id}.", "RENDER_TIMEOUT")

            if proc.returncode != 0:
                raise RenderingError(f"Motion Canvas CLI failed with code {proc.returncode}.", "RENDER_FAILED")

            # Build music and deterministic scene/cue events, then mux the full bus with FFmpeg.
            audio_settings = instructions.get("audio_settings", {})
            duration = sum(max(0.5, float(scene.get("duration", 5.0))) for scene in instructions.get("scenes", []))
            music_volume = float(audio_settings.get("bgm_volume", 0.18))
            has_music = music_volume > 0.0
            if has_music:
                try:
                    MusicSynthesizer.generate_ambient_loop(
                        music_file, duration=duration,
                        mood=audio_settings.get("music_mood", "lo_fi"),
                        volume=min(1.0, music_volume)
                    )
                except Exception as music_err:
                    logger.warning("Procedural background music unavailable; continuing with other audio: %s", music_err)
                    music_file = None
            else:
                music_file = None

            library = KenneyAudioAdapter().init()
            event_result = build_audio_events(
                instructions.get("scenes", []), library,
                enabled=bool(audio_settings.get("sfx_enabled", True))
            )
            for warning in event_result.warnings:
                logger.warning("Audio library: %s", warning)
            if event_result.events or has_audio or music_file:
                try:
                    AudioMixer().mix(
                        video_path=output_path, output_path=mixed_file, duration=duration,
                        voice_path=audio_file if has_audio else None,
                        music_path=music_file, events=event_result.events,
                        music_volume=1.0,
                        fade_in=float(audio_settings.get("music_fade_in_seconds", 0.5)),
                        fade_out=float(audio_settings.get("music_fade_out_seconds", 0.7)),
                        ducking_db=float(audio_settings.get("ducking_db", -14.0)),
                        ducking_enabled=bool(audio_settings.get("voiceover_ducking_enabled", True))
                    )
                    # Temp storage and final output can be different mounts (e.g. Render/tests);
                    # stage beside the destination, then atomically replace it.
                    fd, staged_output = tempfile.mkstemp(prefix=".mimic-mixed-", suffix=".mp4", dir=os.path.dirname(os.path.abspath(output_path)))
                    os.close(fd)
                    try:
                        shutil.copyfile(mixed_file, staged_output)
                        os.replace(staged_output, output_path)
                    finally:
                        if os.path.exists(staged_output):
                            os.unlink(staged_output)
                except Exception as mix_err:
                    raise RenderingError(f"Audio mixing failed: {mix_err}", "AUDIO_MIX_FAILED") from mix_err
            library.dispose()

            # Validate the final muxed MP4 after the audio bus has completed.
            self._validate_output(output_path, instructions)

            if progress_callback:
                progress_callback(1.0, "Video rendering completed.")

            return output_path

        finally:
            try:
                if os.path.exists(temp_dir):
                    shutil.rmtree(temp_dir)
            except Exception as clean_err:
                logger.warning(f"Failed to cleanup temp dir {temp_dir}: {clean_err}")

    async def assemble_video(
        self,
        scene_video_paths: List[str],
        audio_path: str,
        output_path: str
    ) -> str:
        from .ffmpeg_renderer import FFmpegRendererAdapter
        return await FFmpegRendererAdapter().assemble_video(scene_video_paths, audio_path, output_path)

    def _validate_output(self, output_path: str, instructions: Dict[str, Any]) -> None:
        """Strictly validates the output video container, dimensions, and codecs."""
        if not os.path.exists(output_path):
            raise RenderingError(f"Output video file not found at {output_path}", "OUTPUT_NOT_FOUND")

        size = os.path.getsize(output_path)
        if size < 1000:
            raise RenderingError(f"Output video file too small ({size} bytes).", "CORRUPT_OUTPUT")

        try:
            probe_cmd = [
                "ffprobe", "-v", "error",
                "-show_entries", "stream=width,height,codec_name,duration,r_frame_rate",
                "-show_entries", "format=duration",
                "-of", "json",
                output_path
            ]
            res = subprocess.run(probe_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
            probe_data = json.loads(res.stdout.decode())

            streams = probe_data.get("streams", [])
            video_stream = next((s for s in streams if s.get("codec_name") in ("h264", "hevc", "vp9")), None)
            if not video_stream:
                raise RenderingError("Rendered file contains no valid video stream.", "INVALID_STREAMS")

            v_width = int(video_stream.get("width", 0))
            v_height = int(video_stream.get("height", 0))
            if v_width != instructions["width"] or v_height != instructions["height"]:
                raise RenderingError(
                    f"Resolution mismatch: expected {instructions['width']}x{instructions['height']}, got {v_width}x{v_height}",
                    "RESOLUTION_MISMATCH"
                )
        except Exception as e:
            if isinstance(e, RenderingError):
                raise
            raise RenderingError(f"Failed to inspect rendered output with ffprobe: {e}", "PROBE_FAILED")
