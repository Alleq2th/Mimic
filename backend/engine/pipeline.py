import os
import shutil
import asyncio
import subprocess
from typing import List, Dict, Any, Callable
from .tts import generate_speech_audio, DEFAULT_VOICE
from .sfx_generator import create_beep_wav, create_whoosh_wav, create_ambient_synth_loop
from .director import build_script_from_topic, detect_metaphor
from .renderer import render_frame, WIDTH, HEIGHT, FPS

async def render_video_job(
    topic: str,
    scenes: List[Dict[str, Any]] = None,
    voice: str = DEFAULT_VOICE,
    accent_hex: str = "#00F0FF",
    elevenlabs_key: str = None,
    output_dir: str = "/app/outputs",
    progress_callback: Callable[[float, str], None] = None
) -> str:
    """Executes end-to-end Python + FFmpeg video generation."""
    os.makedirs(output_dir, exist_ok=True)
    temp_dir = os.path.join(output_dir, f"temp_{os.getpid()}_{int(asyncio.get_event_loop().time())}")
    os.makedirs(temp_dir, exist_ok=True)
    frames_dir = os.path.join(temp_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)

    try:
        # 1. Plan scenes
        if progress_callback:
            progress_callback(0.05, "Structuring scene script and metaphors...")
        if not scenes:
            scenes = build_script_from_topic(topic)
        
        # Ensure metaphors are set
        for s in scenes:
            if "metaphor" not in s or not s["metaphor"]:
                s["metaphor"] = detect_metaphor(s.get("narration", "") + " " + s.get("title", ""))

        # 2. Generate Voiceovers for each scene
        if progress_callback:
            progress_callback(0.15, "Generating neural TTS voiceover...")
        scene_audios = []
        scene_durations = []
        for i, sc in enumerate(scenes):
            sc_audio = os.path.join(temp_dir, f"voice_{i}.mp3")
            text = sc.get("narration", sc.get("title", ""))
            dur = await generate_speech_audio(text, sc_audio, voice=voice, elevenlabs_key=elevenlabs_key)
            # Ensure minimum duration for readability
            dur = max(4.0, dur)
            scene_audios.append(sc_audio)
            scene_durations.append(dur)

        total_duration = sum(scene_durations)
        total_frames = int(total_duration * FPS)

        # Concatenate speech tracks
        concat_list = os.path.join(temp_dir, "concat.txt")
        with open(concat_list, "w") as f:
            for sc_audio in scene_audios:
                f.write("file '" + sc_audio + "'\n")
        
        full_voice = os.path.join(temp_dir, "full_voice.mp3")
        subprocess.run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list,
            "-c", "copy", full_voice
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        # 3. Create Ambient Synth Music & SFX
        if progress_callback:
            progress_callback(0.30, "Synthesizing ambient audio & UI sound effects...")
        bgm_wav = os.path.join(temp_dir, "ambient_bgm.wav")
        create_ambient_synth_loop(bgm_wav, duration=total_duration + 2.0)

        # Mix voice + ducked bgm
        mixed_audio = os.path.join(temp_dir, "mixed_audio.aac")
        filter_str = "[1:a]volume=0.22[bgm];[0:a][bgm]amix=inputs=2:duration=first[aout]"
        subprocess.run([
            "ffmpeg", "-y", "-i", full_voice, "-i", bgm_wav,
            "-filter_complex", filter_str, "-map", "[aout]",
            "-c:a", "aac", "-b:a", "192k", mixed_audio
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        # 4. Render 720x1280 frames
        if progress_callback:
            progress_callback(0.45, "Rendering motion graphics frames...")
        
        # Parse accent hex to RGB
        hex_clean = accent_hex.lstrip("#")
        accent_rgb = tuple(int(hex_clean[i:i+2], 16) for i in (0, 2, 4)) if len(hex_clean) == 6 else (0, 240, 255)

        current_frame = 0
        total_scenes = len(scenes)

        for s_idx, (sc, s_dur) in enumerate(zip(scenes, scene_durations)):
            s_frames = int(s_dur * FPS)
            for f in range(s_frames):
                s_prog = f / max(1, s_frames - 1)
                g_prog = current_frame / max(1, total_frames - 1)
                
                frame_img = render_frame(
                    frame_idx=current_frame,
                    total_frames=total_frames,
                    current_scene=sc,
                    scene_idx=s_idx,
                    total_scenes=total_scenes,
                    scene_progress=s_prog,
                    global_progress=g_prog,
                    accent_rgb=accent_rgb
                )
                frame_img.save(os.path.join(frames_dir, f"frame_{current_frame:05d}.png"))
                current_frame += 1

                if current_frame % 60 == 0 and progress_callback:
                    p = 0.45 + 0.40 * (current_frame / total_frames)
                    progress_callback(p, f"Rendering frame {current_frame}/{total_frames}...")

        # 5. Encode with FFmpeg
        if progress_callback:
            progress_callback(0.88, "Encoding final H.264 MP4 with FFmpeg...")
        
        out_mp4 = os.path.join(output_dir, f"mimic_render_{os.getpid()}_{int(total_duration)}s.mp4")
        subprocess.run([
            "ffmpeg", "-y",
            "-framerate", str(FPS),
            "-i", os.path.join(frames_dir, "frame_%05d.png"),
            "-i", mixed_audio,
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-preset", "fast",
            "-crf", "20",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            out_mp4
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        if progress_callback:
            progress_callback(1.0, "Video render complete!")

        return out_mp4

    finally:
        # Cleanup temp directory
        shutil.rmtree(temp_dir, ignore_errors=True)
