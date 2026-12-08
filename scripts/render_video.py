"""Step 4 - render the Short with Remotion, then master the audio with FFmpeg.

Inputs:  build/script.json, build/timeline.json, build/words.json, build/stock.json,
         build/voice.mp3, build/clips/*, assets/bg-music.mp3 (or assets/music/*.mp3)
Outputs: build/props.json   input props for the Remotion `Short` composition
         output/short.mp4   1080x1920 H.264 + AAC, loudness-normalised to -14 LUFS (YouTube target)

`build/` is passed to Remotion as its public dir, so the composition loads
staticFile("voice.mp3"), staticFile("music.mp3") and staticFile("clips/scene_N.mp4").
"""
from __future__ import annotations

import hashlib
import random
import shutil
from typing import Any

import common as c
import make_placeholder_music

STEP = "render"
THEME_COUNT = 4  # keep in sync with remotion/src/theme.ts


def pick_music() -> str | None:
    if c.env_bool("DISABLE_MUSIC"):
        return None
    library = sorted((c.ASSETS / "music").glob("*.mp3")) if (c.ASSETS / "music").exists() else []
    source = random.choice(library) if library else c.ASSETS / "bg-music.mp3"
    if not source.exists():
        c.log(STEP, "assets/bg-music.mp3 missing -> generating the royalty-free placeholder bed")
        make_placeholder_music.generate(source)
    shutil.copyfile(source, c.BUILD / "music.mp3")
    c.log(STEP, f"music bed: {source.relative_to(c.ROOT)}")
    return "music.mp3"


def build_props() -> dict[str, Any]:
    script = c.read_json(c.SCRIPT_JSON)
    timeline = c.read_json(c.TIMELINE_JSON)
    words = c.read_json(c.WORDS_JSON)
    stock = c.read_json(c.STOCK_JSON) if c.STOCK_JSON.exists() else {"clips": []}
    clips = {e["scene"]: e.get("clip") for e in stock["clips"] if e.get("clip")}

    scenes = []
    for scene, timing in zip(script["scenes"], timeline["scenes"]):
        idx = timing["index"]
        visual = scene["visual_type"]
        clip = clips.get(idx) if visual == "pexels_stock" else None
        if visual == "pexels_stock" and not clip:
            visual = "remotion_typography"
        stat = scene.get("stat") or {}
        scenes.append({
            "index": idx,
            "visualType": visual,
            "start": timing["start"],
            "end": timing["end"],
            "narration": scene["narration"],
            "onScreenText": scene.get("on_screen_text", ""),
            "emphasis": scene.get("emphasis_word", ""),
            "clip": clip,
            "stat": {
                "value": float(stat.get("value") or 0),
                "prefix": stat.get("prefix", ""),
                "suffix": stat.get("suffix", ""),
                "label": stat.get("label", ""),
                "decimals": int(stat.get("decimals") or 0),
                "bars": [{"label": b["label"], "value": float(b["value"])} for b in stat.get("bars", [])],
            } if visual == "remotion_chart" else None,
        })

    digest = hashlib.sha256(script["title"].encode()).digest()
    return {
        "title": script["title"],
        "hook": script["hook"],
        "durationInSeconds": timeline["duration_seconds"],
        "voice": "voice.mp3",
        "music": pick_music(),
        "musicDuckDb": c.env_float("MUSIC_DUCK_DB", -22.0),
        "musicGapDb": c.env_float("MUSIC_GAP_DB", -16.0),
        "themeIndex": digest[0] % THEME_COUNT,
        "words": words,
        "scenes": scenes,
    }


def npx() -> str:
    found = shutil.which("npx") or shutil.which("npx.cmd")
    if not found:
        c.fail(STEP, "npx not found - install Node.js 20+")
    return found


def main(argv: list[str] | None = None) -> int:
    c.load_dotenv()
    for path, hint in [(c.SCRIPT_JSON, "generate_script.py"), (c.TIMELINE_JSON, "generate_tts.py"),
                       (c.WORDS_JSON, "generate_tts.py"), (c.VOICE_MP3, "generate_tts.py")]:
        c.require(path, STEP, f"run {hint} first")
    if not (c.REMOTION / "node_modules").exists():
        c.fail(STEP, "remotion/node_modules missing - run `npm ci` inside remotion/")

    props = build_props()
    c.write_json(c.PROPS_JSON, props)
    c.OUTPUT.mkdir(parents=True, exist_ok=True)
    raw = c.BUILD / "render_raw.mp4"

    cmd = [
        npx(), "remotion", "render", "src/index.ts", "Short", str(raw),
        f"--props={c.PROPS_JSON}",
        f"--public-dir={c.BUILD}",
        "--codec=h264", f"--crf={c.env('RENDER_CRF', '20')}", "--pixel-format=yuv420p",
        "--audio-codec=aac", "--audio-bitrate=192k",
        f"--concurrency={c.env('REMOTION_CONCURRENCY', '100%')}",
        "--overwrite",
    ]
    frames = c.env("RENDER_FRAMES")  # e.g. "0-89" for a quick partial render
    if frames:
        cmd.append(f"--frames={frames}")
    c.log(STEP, f"rendering {props['durationInSeconds']:.1f}s, {len(props['scenes'])} scenes with Remotion ...")
    c.run(cmd, STEP, cwd=c.REMOTION, stream=True)

    # Master: loudness-normalise to YouTube's -14 LUFS, keep the video stream untouched.
    c.log(STEP, "mastering audio (loudnorm -14 LUFS) + faststart")
    c.run([
        c.ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error", "-i", str(raw),
        "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy",
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", str(c.FINAL_MP4),
    ], STEP)

    has_audio, has_video = c.has_audio_and_video(c.FINAL_MP4)
    duration = c.media_duration(c.FINAL_MP4)
    if not (has_audio and has_video):
        c.fail(STEP, f"output is missing streams (audio={has_audio}, video={has_video})")
    size_mb = c.FINAL_MP4.stat().st_size / 1e6
    c.log(STEP, f"done: {c.FINAL_MP4.relative_to(c.ROOT)} ({duration:.1f}s, {size_mb:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
