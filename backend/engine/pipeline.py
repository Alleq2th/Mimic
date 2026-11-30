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
    elevenlabs_key: str = None,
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
            dur = await generate_speech_audio(text, sc_audio, voice=voice, elevenlabs_key=elevenlabs_key)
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
        
        full_voice = os.path.join(temp_dir, "full_voice.mp3")
        subprocess.run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list,
            "-c", "copy", full_voice
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        # 3. Create Ambient Synth Music & Mix
        if progress_callback:
            progress_callback(0.30, "Synthesizing lo-fi synth soundtrack...")
        bgm_wav = os.path.join(temp_dir, "ambient_bgm.wav")
        create_ambient_synth_loop(bgm_wav, duration=total_duration + 2.0)

        mixed_audio = os.path.join(temp_dir, "mixed_audio.aac")
        filter_str = "[1:a]volume=0.22[bgm];[0:a][bgm]amix=inputs=2:duration=first[aout]"
        subprocess.run([
            "ffmpeg", "-y", "-i", full_voice, "-i", bgm_wav,
            "-filter_complex", filter_str, "-map", "[aout]",
            "-c:a", "aac", "-b:a", "192k", mixed_audio
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        # 4. Stream Frames directly to FFmpeg pipe (No PNG files written to disk!)
        if progress_callback:
            progress_callback(0.40, "Streaming vector motion frames directly into FFmpeg...")
        
        hex_clean = accent_hex.lstrip("#")
        accent_rgb = tuple(int(hex_clean[i:i+2], 16) for i in (0, 2, 4)) if len(hex_clean) == 6 else (255, 184, 0)

        out_mp4 = os.path.join(output_dir, f"mimic_{int(total_duration)}s_{os.getpid()}.mp4")
        
        ffmpeg_cmd = [
            "ffmpeg", "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-s", f"{WIDTH}x{HEIGHT}",
            "-pix_fmt", "rgb24",
            "-r", str(FPS),
            "-i", "-",
            "-i", mixed_audio,
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-preset", "faster",
            "-crf", "20",
            "-c:a", "copy",
            "-shortest",
            out_mp4
        ]

        proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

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
                proc.stdin.write(frame_img.tobytes())
                current_frame += 1

                if current_frame % 30 == 0:
                    await asyncio.sleep(0.001) # Yield to event loop so HTTP requests respond instantly!
                    if progress_callback:
                        p = 0.40 + 0.55 * (current_frame / total_frames)
                        progress_callback(p, f"Rendering frame {current_frame}/{total_frames} ({int(p*100)}%)...")

        proc.stdin.close()
        proc.wait()

        if progress_callback:
            progress_callback(1.0, "Video render complete!")

        return out_mp4

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
