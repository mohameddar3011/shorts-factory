"""Step 2 - narration with edge-tts (free, no key) + word-level timestamps.

Inputs:  build/script.json
Outputs: build/voice.mp3       narration audio
         build/words.json      [{text, start, end}] in seconds (drives the captions)
         build/captions.vtt    WebVTT, one cue per caption group (handy for review / upload)
         build/timeline.json   real start/end of every scene, aligned to the spoken words
"""
from __future__ import annotations

import asyncio
import re
import time
from typing import Any

import common as c

STEP = "tts"
DEFAULT_VOICE = "en-US-AndrewNeural"
TICKS_PER_SECOND = 10_000_000  # edge-tts reports offsets in 100 ns units
TARGET_SECONDS = 50.0
MIN_SECONDS, MAX_SECONDS = 44.0, 57.0
TAIL_SECONDS = 0.7


async def _synthesize(text: str, voice: str, rate: str, pitch: str, out_path) -> list[dict[str, Any]]:
    import edge_tts

    words: list[dict[str, Any]] = []
    communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
    with open(out_path, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / TICKS_PER_SECOND
                words.append({
                    "text": chunk["text"],
                    "start": round(start, 3),
                    "end": round(start + chunk["duration"] / TICKS_PER_SECOND, 3),
                })
    return words


def synthesize(text: str, voice: str, rate: str, pitch: str) -> list[dict[str, Any]]:
    last_error: Exception | None = None
    for attempt in range(1, 5):
        try:
            words = asyncio.run(_synthesize(text, voice, rate, pitch, c.VOICE_MP3))
            if not words or c.VOICE_MP3.stat().st_size < 10_000:
                raise RuntimeError("edge-tts returned no audio/word boundaries")
            return words
        except Exception as exc:  # network hiccups are common on shared CI runners
            last_error = exc
            c.log(STEP, f"edge-tts attempt {attempt} failed: {exc}")
            time.sleep(2 * attempt)
    c.fail(STEP, f"edge-tts failed after retries: {last_error}")


def retime(rate: str, duration: float) -> str:
    """Speech rate that brings `duration` to ~TARGET_SECONDS, clamped to a natural range."""
    match = re.fullmatch(r"([+-]?\d+)%", rate.strip())
    base = int(match.group(1)) if match else 0
    wanted = (100 + base) * duration / TARGET_SECONDS - 100
    return f"{int(round(max(-8, min(25, wanted)))):+d}%"


def _norm(text: str) -> str:
    return re.sub(r"[^0-9a-z]", "", text.lower())


def align_scenes(scenes: list[dict[str, Any]], words: list[dict[str, Any]], duration: float) -> list[dict[str, float]]:
    """Map each scene to the moment its first word is spoken.

    Works on cumulative character counts (letters/digits only) instead of word counts, so it
    survives tokenisation differences between the script and the TTS boundaries (contractions,
    hyphenated words, numbers). The scale factor absorbs any residual length mismatch.
    """
    scene_chars = [len(_norm(s["narration"])) for s in scenes]
    word_chars = [len(_norm(w["text"])) for w in words]
    total_scene, total_words = max(1, sum(scene_chars)), max(1, sum(word_chars))
    scale = total_words / total_scene

    cumulative, before = [], 0
    for n in word_chars:
        cumulative.append(before)
        before += n

    starts = [0.0]
    offset = 0
    for i in range(1, len(scenes)):
        offset += scene_chars[i - 1]
        target = offset * scale
        idx = next((j for j, cum in enumerate(cumulative) if cum >= target - 1), len(words) - 1)
        # Cut a hair before the first word lands so the visual change leads the voice.
        starts.append(max(starts[-1] + 0.5, words[idx]["start"] - 0.08))

    timeline = []
    for i, start in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else duration
        timeline.append({"index": i, "start": round(start, 3), "end": round(end, 3)})
    return timeline


def caption_groups(words: list[dict[str, Any]], max_words: int = 3, max_chars: int = 18) -> list[list[dict[str, Any]]]:
    groups: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    for w in words:
        if current:
            gap = w["start"] - current[-1]["end"]
            chars = sum(len(x["text"]) + 1 for x in current) + len(w["text"])
            if len(current) >= max_words or gap > 0.3 or chars > max_chars:
                groups.append(current)
                current = []
        current.append(w)
    if current:
        groups.append(current)
    return groups


def write_vtt(words: list[dict[str, Any]]) -> None:
    def ts(t: float) -> str:
        h, rem = divmod(max(0.0, t), 3600)
        m, s = divmod(rem, 60)
        return f"{int(h):02d}:{int(m):02d}:{s:06.3f}"

    lines = ["WEBVTT", ""]
    for i, group in enumerate(caption_groups(words), 1):
        lines += [str(i), f"{ts(group[0]['start'])} --> {ts(group[-1]['end'])}",
                  " ".join(w["text"] for w in group).upper(), ""]
    c.CAPTIONS_VTT.write_text("\n".join(lines), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    c.load_dotenv()
    c.require(c.SCRIPT_JSON, STEP, "run generate_script.py first")
    script = c.read_json(c.SCRIPT_JSON)
    scenes = script["scenes"]
    narration = " ".join(s["narration"] for s in scenes)

    voice = c.env("TTS_VOICE", DEFAULT_VOICE)
    rate = c.env("TTS_RATE", "+5%")
    pitch = c.env("TTS_PITCH", "+0Hz")
    c.log(STEP, f"voice={voice} rate={rate} words={len(narration.split())}")

    words = synthesize(narration, voice, rate, pitch)
    duration = c.media_duration(c.VOICE_MP3)
    if not MIN_SECONDS <= duration <= MAX_SECONDS and c.env_bool("TTS_AUTO_RATE", True):
        new_rate = retime(rate, duration)
        if new_rate != rate:
            c.log(STEP, f"narration is {duration:.1f}s (target 45-55s); re-synthesising at rate {new_rate}")
            rate = new_rate
            words = synthesize(narration, voice, rate, pitch)
            duration = c.media_duration(c.VOICE_MP3)

    words = [w for w in words if _norm(w["text"])]  # drop punctuation-only tokens
    total = round(max(duration, words[-1]["end"]) + TAIL_SECONDS, 3)
    timeline = align_scenes(scenes, words, total)

    c.write_json(c.WORDS_JSON, words)
    write_vtt(words)
    c.write_json(c.TIMELINE_JSON, {
        "fps": c.FPS,
        "audio_seconds": round(duration, 3),
        "duration_seconds": total,
        "voice": voice,
        "rate": rate,
        "scenes": timeline,
    })
    c.log(STEP, f"voice.mp3 {duration:.1f}s, {len(words)} word timestamps, video length {total:.1f}s")
    for t, s in zip(timeline, scenes):
        c.log(STEP, f"  scene {t['index'] + 1}: {t['start']:6.2f}s -> {t['end']:6.2f}s  [{s['visual_type']}]")
    if not 40 <= duration <= 60:
        c.log(STEP, f"warning: narration is {duration:.1f}s (target 45-55s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
