import os
import shutil
import asyncio
import subprocess
from typing import List, Dict, Any, Callable
from .tts import generate_speech_audio, DEFAULT_VOICE
from .sfx_generator import create_ambient_synth_loop
from .director import build_script_from_topic, detect_metaphor
from .renderer import render_frame, WIDTH, HEIGHT, FPS


async def render_video_job(
    topic: str,
    scenes: List[Dict[str, Any]] = None,
    voice: str = DEFAULT_VOICE,
    accent_hex: str = "#FFB800",
    output_dir: str = "/app/outputs",
    progress_callback: Callable[[float, str], None] = None
) -> str:
    """High-performance Python + Edge-TTS + Pillow + FFmpeg raw pipe video generation."""
    os.makedirs(output_dir, exist_ok=True)
    temp_dir = os.path.join(output_dir, f"temp_{os.getpid()}_{int(asyncio.get_event_loop().time())}")
    os.makedirs(temp_dir, exist_ok=True)

    try:
        # 1. Plan scenes
        if progress_callback:
            progress_callback(0.05, "Structuring scene script and concepts...")
        if not scenes:
            scenes = build_script_from_topic(topic)
        
        # Populate concept names for bottom dock
        concept_names = [sc.get("badge", sc.get("title", f"STEP {idx+1}")).split()[-1] for idx, sc in enumerate(scenes)]
        for sc in scenes:
            sc["scenes_names"] = concept_names
            if "metaphor" not in sc or not sc["metaphor"]:
                sc["metaphor"] = detect_metaphor(sc.get("narration", "") + " " + sc.get("title", ""))

        # 2. Generate Voiceovers for each scene
        if progress_callback:
            progress_callback(0.15, "Generating neural TTS voiceover...")
        scene_audios = []
        scene_durations = []
        for i, sc in enumerate(scenes):
            sc_audio = os.path.join(temp_dir, f"voice_{i}.mp3")
            text = sc.get("narration", sc.get("title", ""))
            dur = await generate_speech_audio(text, sc_audio, voice=voice)
            dur = max(4.0, dur)
            scene_audios.append(sc_audio)
            scene_durations.append(dur)
            await asyncio.sleep(0.01)

        total_duration = sum(scene_durations)
        total_frames = int(total_duration * FPS)

        # Concatenate speech tracks
        concat_list = os.path.join(temp_dir, "concat.txt")
        with open(concat_list, "w") as f:
            for sc_audio in scene_audios:
                f.write("file '" + sc_audio + "'\n")
        
        merged_voice = os.path.join(temp_dir, "voiceover.wav")
        cmd_merge = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list, "-c:a", "pcm_s16le", merged_voice]
        subprocess.run(cmd_merge, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        # 3. Procedural ambient background music
        if progress_callback:
            progress_callback(0.35, "Synthesizing lo-fi ambient soundtrack...")
        bgm_wav = os.path.join(temp_dir, "bgm.wav")
        create_ambient_synth_loop(bgm_wav, duration=total_duration + 1.0)

        # 4. Stream Raw RGB frames into FFmpeg stdin
        if progress_callback:
            progress_callback(0.50, f"Rendering {total_frames} motion graphic frames...")

        raw_video = os.path.join(temp_dir, "video_raw.mp4")
        ffmpeg_cmd = [
            "ffmpeg", "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-s", f"{WIDTH}x{HEIGHT}",
            "-pix_fmt", "rgb24",
            "-r", str(FPS),
            "-i", "-",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-tune", "animation",
            "-crf", "22",
            "-pix_fmt", "yuv420p",
            raw_video
        ]

        pipe = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        # Calculate time boundaries for scenes
        scene_boundaries = []
        cur_t = 0.0
        for dur in scene_durations:
            scene_boundaries.append((cur_t, cur_t + dur))
            cur_t += dur

        for frame_idx in range(total_frames):
            t = frame_idx / float(FPS)
            current_sc_idx = 0
            for idx, (st, en) in enumerate(scene_boundaries):
                if st <= t < en:
                    current_sc_idx = idx
                    break
            else:
                current_sc_idx = len(scenes) - 1

            im = render_frame(
                frame_idx=frame_idx,
                total_frames=total_frames,
                scene=scenes[current_sc_idx],
                scene_index=current_sc_idx,
                total_scenes=len(scenes),
                accent_hex=accent_hex,
                topic=topic
            )
            pipe.stdin.write(im.tobytes())

            if frame_idx % 90 == 0 and progress_callback:
                pct = 0.50 + (frame_idx / float(total_frames)) * 0.35
                progress_callback(pct, f"Rendered frame {frame_idx}/{total_frames} ({int(pct*100)}%)")

        pipe.stdin.close()
        pipe.wait()

        # 5. Composite Video + Voiceover + Ducked Background Music
        if progress_callback:
            progress_callback(0.90, "Muxing audio layers and finalizing H.264 MP4...")

        final_filename = f"mimic_{abs(hash(topic)) % 100000:05d}.mp4"
        final_mp4 = os.path.join(output_dir, final_filename)

        mix_cmd = [
            "ffmpeg", "-y",
            "-i", raw_video,
            "-i", merged_voice,
            "-i", bgm_wav,
            "-filter_complex",
            "[2:a]volume=0.22,aloop=loop=-1:size=2e+09[bgm];"
            "[1:a]volume=1.05[vox];"
            "[bgm][vox]amix=inputs=2:duration=first:dropout_transition=2[aout]",
            "-map", "0:v:0",
            "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            final_mp4
        ]
        subprocess.run(mix_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        if progress_callback:
            progress_callback(1.0, "Render completed successfully!")

        return final_mp4

    finally:
        # Cleanup temporary files
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)
