#!/usr/bin/env node

/**
 * Mimic Motion Engine CLI
 * Streams programmatic 2D vector animation frames directly into FFmpeg.
 */

const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');
const { createCanvas } = require('@napi-rs/canvas');
const { renderSceneFrame } = require('./scene_renderer');
const { createSceneTimeline } = require('./gsap_motion');
const { LottieEngine } = require('./lottie_engine');
const { ThreeEngine } = require('./three_engine');

function parseArgs() {
  const args = process.argv.slice(2);
  const params = {
    plan: null,
    output: null,
    width: 720,
    height: 1280,
    fps: 30,
    audio: null,
    crf: 22,
    preset: 'veryfast'
  };

  for (let i = 0; i < args.length; i++) {
    if (args[i] === '--plan' && args[i + 1]) params.plan = args[++i];
    else if (args[i] === '--output' && args[i + 1]) params.output = args[++i];
    else if (args[i] === '--width' && args[i + 1]) params.width = parseInt(args[++i], 10);
    else if (args[i] === '--height' && args[i + 1]) params.height = parseInt(args[++i], 10);
    else if (args[i] === '--fps' && args[i + 1]) params.fps = parseInt(args[++i], 10);
    else if (args[i] === '--audio' && args[i + 1]) params.audio = args[++i];
    else if (args[i] === '--crf' && args[i + 1]) params.crf = parseInt(args[++i], 10);
    else if (args[i] === '--preset' && args[i + 1]) params.preset = args[++i];
  }

  if (!params.plan || !params.output) {
    console.error('Usage: node render_cli.js --plan <plan.json> --output <out.mp4> [--width 720] [--height 1280] [--fps 30] [--audio <audio.mp3>]');
    process.exit(1);
  }
  return params;
}

async function main() {
  const params = parseArgs();
  const startTime = Date.now();

  const planRaw = fs.readFileSync(params.plan, 'utf-8');
  const plan = JSON.parse(planRaw);

  const scenes = plan.storyboard || plan.scenes || [];
  if (!scenes || scenes.length === 0) {
    console.error(JSON.stringify({ error: 'EMPTY_STORYBOARD', message: 'Production plan has no storyboard scenes.' }));
    process.exit(2);
  }

  // Pre-calculate timeline schedule
  let totalDuration = 0;
  const schedule = scenes.map((sc, idx) => {
    const dur = Math.max(0.5, Number(sc.duration) || 5.0);
    const start = totalDuration;
    totalDuration += dur;
    return {
      index: idx,
      scene: sc,
      start,
      duration: dur,
      end: totalDuration,
      timeline: createSceneTimeline(sc, dur)
    };
  });
  const animationWarnings = schedule.flatMap(({ index, timeline }) => timeline.warnings.map((message) => {
    const warning = `scene ${index + 1}: ${message}`;
    process.stderr.write(JSON.stringify({ event: 'warning', message: warning }) + '\n');
    return warning;
  }));

  const lottieEngine = new LottieEngine().init();
  await lottieEngine.preloadPlan(plan);
  const threeEngine = new ThreeEngine().init();
  await threeEngine.preloadPlan(plan);
  const width = params.width;
  const height = params.height;
  const fps = params.fps;
  const totalFrames = Math.max(1, Math.round(totalDuration * fps));

  // Ensure output directory exists
  const outDir = path.dirname(params.output);
  if (!fs.existsSync(outDir)) {
    fs.mkdirSync(outDir, { recursive: true });
  }

  // Build FFmpeg command arguments
  const ffmpegArgs = [
    '-y',
    '-f', 'rawvideo',
    '-pixel_format', 'rgba',
    '-video_size', `${width}x${height}`,
    '-framerate', `${fps}`,
    '-i', 'pipe:0'
  ];

  if (params.audio && fs.existsSync(params.audio)) {
    ffmpegArgs.push('-i', params.audio);
    ffmpegArgs.push('-c:a', 'aac', '-b:a', '192k', '-shortest');
  }

  ffmpegArgs.push(
    '-c:v', 'libx264',
    '-preset', params.preset,
    '-crf', String(params.crf),
    '-pix_fmt', 'yuv420p',
    params.output
  );

  const ffmpeg = spawn('ffmpeg', ffmpegArgs, { stdio: ['pipe', 'pipe', 'pipe'] });

  let ffmpegErr = '';
  ffmpeg.stderr.on('data', (d) => {
    ffmpegErr += d.toString();
  });

  const canvas = createCanvas(width, height);
  const ctx = canvas.getContext('2d');

  let currentSceneIdx = 0;

  try {
    for (let frame = 0; frame < totalFrames; frame++) {
    const globalTime = frame / fps;

    // Advance to matching scene in timeline
    while (
      currentSceneIdx < schedule.length - 1 &&
      globalTime >= schedule[currentSceneIdx].end
    ) {
      currentSceneIdx++;
    }

    const item = schedule[currentSceneIdx];
    const sceneTime = Math.max(0, globalTime - item.start);
    lottieEngine.play(sceneTime);

    // Sample the paused scene-local timeline at this exact frame timestamp.
    item.timeline.sample(sceneTime);

    // Render frame
    renderSceneFrame(
      ctx,
      width,
      height,
      item.scene,
      sceneTime,
      item.duration,
      item.index,
      schedule.length,
      globalTime,
      item.timeline,
      lottieEngine,
      threeEngine
    );

    // Extract raw RGBA bytes and stream into FFmpeg
    const imgData = ctx.getImageData(0, 0, width, height);
    const rawBuf = Buffer.from(imgData.data.buffer, imgData.data.byteOffset, imgData.data.byteLength);

    const canContinue = ffmpeg.stdin.write(rawBuf);
    if (!canContinue) {
      await new Promise((resolve) => ffmpeg.stdin.once('drain', resolve));
    }

    // Report progress periodically on stderr
    if (frame % 15 === 0 || frame === totalFrames - 1) {
      const prog = (frame + 1) / totalFrames;
      process.stderr.write(JSON.stringify({
        event: 'progress',
        frame: frame + 1,
        totalFrames,
        progress: Math.min(1.0, prog),
        sceneIndex: currentSceneIdx
      }) + '\n');
    }
    }
  } catch (renderError) {
    ffmpeg.stdin.destroy();
    ffmpeg.kill('SIGTERM');
    throw renderError;
  } finally {
    schedule.forEach(({ timeline }) => timeline.dispose());
    lottieEngine.dispose();
    threeEngine.dispose();
  }

  ffmpeg.stdin.end();

  await new Promise((resolve, reject) => {
    ffmpeg.on('close', (code) => {
      if (code === 0) resolve();
      else reject(new Error(`FFmpeg exited with code ${code}: ${ffmpegErr}`));
    });
    ffmpeg.on('error', reject);
  });

  const elapsed = (Date.now() - startTime) / 1000;
  const fileSize = fs.existsSync(params.output) ? fs.statSync(params.output).size : 0;

  const result = {
    status: 'success',
    output_path: params.output,
    width,
    height,
    fps,
    total_frames: totalFrames,
    duration: totalDuration,
    scenes_count: schedule.length,
    file_size_bytes: fileSize,
    elapsed_seconds: elapsed,
    rendering_fps: Number((totalFrames / Math.max(0.01, elapsed)).toFixed(1)),
    animation_warnings: [...animationWarnings, ...lottieEngine.warnings, ...threeEngine.warnings]
  };

  process.stdout.write(JSON.stringify(result) + '\n');
}

main().catch((err) => {
  process.stderr.write(`Error: ${err.message}\n`);
  process.exit(1);
});
