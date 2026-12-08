"""Step 3 - vertical HD stock clips from Pexels for every `pexels_stock` scene.

Inputs:  build/script.json, build/timeline.json, data/history.json (used Pexels IDs)
Outputs: build/clips/scene_N.mp4   1080x1920, 30 fps, silent, trimmed/looped to the scene length
         build/stock.json          per-scene clip info + photographer credits

Every clip goes through FFmpeg (scale-to-cover, centre crop, fps, trim) so Remotion composites
uniform, seek-friendly H.264 files. A scene with no usable footage degrades to kinetic typography.
"""
from __future__ import annotations

import random
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import common as c

STEP = "stock"
SEARCH_URL = "https://api.pexels.com/videos/search"
MAX_DOWNLOAD_BYTES = 250 * 1024 * 1024
RAW_DIR = c.BUILD / "raw"


def pexels_search(session, query: str, per_page: int = 20) -> list[dict[str, Any]]:
    params = {"query": query, "orientation": "portrait", "size": "medium", "per_page": per_page}
    response = session.get(SEARCH_URL, params=params, timeout=30)
    if response.status_code == 401:
        c.fail(STEP, "Pexels rejected the API key - check the PEXELS_API_KEY secret.")
    if response.status_code == 429:
        c.log(STEP, "Pexels rate limit reached; skipping remaining searches")
        return []
    response.raise_for_status()
    return response.json().get("videos", [])


def pick_file(video: dict[str, Any]) -> dict[str, Any] | None:
    """Pick the smallest portrait rendition that is still >= 1920 px tall (else the tallest)."""
    portrait = [
        f for f in video.get("video_files", [])
        if f.get("link") and (f.get("height") or 0) >= (f.get("width") or 0) and (f.get("height") or 0) >= 1280
        and f.get("file_type", "video/mp4") == "video/mp4"
    ]
    if not portrait:
        return None
    full_hd = [f for f in portrait if f["height"] >= 1920]
    if full_hd:
        return min(full_hd, key=lambda f: f["height"] * (f.get("width") or 1))
    return max(portrait, key=lambda f: f["height"])


def choose_video(session, queries: list[str], banned: set[int], min_seconds: float) -> tuple[dict, dict, str] | None:
    for query in queries:
        if not query:
            continue
        videos = pexels_search(session, query)
        # Keep the most relevant hits first, vary the tail between runs.
        videos = videos[:5] + random.sample(videos[5:], len(videos[5:]))
        for video in videos:
            vid = int(video.get("id", 0))
            if not vid or vid in banned or (video.get("duration") or 0) < min(min_seconds, 6):
                continue
            chosen = pick_file(video)
            if chosen:
                return video, chosen, query
    return None


def download(session, url: str, dest: Path) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise ValueError(f"refusing non-https download: {url}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    size = 0
    with session.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with tmp.open("wb") as f:
            for chunk in r.iter_content(1 << 16):
                size += len(chunk)
                if size > MAX_DOWNLOAD_BYTES:
                    raise ValueError("clip larger than 250 MB")
                f.write(chunk)
    tmp.rename(dest)


def normalize_clip(src: list[str], dest: Path, seconds: float) -> None:
    """Loop if short, trim to length, cover-scale + centre-crop to 1080x1920, 30 fps, no audio."""
    vf = (
        f"scale={c.WIDTH}:{c.HEIGHT}:force_original_aspect_ratio=increase,"
        f"crop={c.WIDTH}:{c.HEIGHT},setsar=1,fps={c.FPS},format=yuv420p"
    )
    cmd = [c.ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error", *src,
           "-t", f"{seconds:.3f}", "-vf", vf, "-an",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
           "-g", str(c.FPS), "-movflags", "+faststart", str(dest)]
    c.run(cmd, STEP)


def placeholder_clip(dest: Path, seconds: float, index: int) -> None:
    """Dry-run stand-in when no PEXELS_API_KEY: a procedurally generated clip (lavfi) pushed
    through the exact same normalisation path, so stock compositing is still exercised."""
    sources = [
        "gradients=s=720x1280:r=30:n=3:c0=0x3a0ca3:c1=0x00b4d8:c2=0xf72585:speed=0.03:type=spiral",
        "gradients=s=720x1280:r=30:n=3:c0=0x0b2540:c1=0x4cc9f0:c2=0xf9c74f:speed=0.025:type=radial",
        "gradients=s=720x1280:r=30:n=3:c0=0x12071f:c1=0x9d4edd:c2=0xffb703:speed=0.03:type=circular",
    ]
    src = ["-f", "lavfi", "-i", sources[index % len(sources)]]
    normalize_clip(src, dest, seconds)


def main(argv: list[str] | None = None) -> int:
    c.load_dotenv()
    c.require(c.SCRIPT_JSON, STEP, "run generate_script.py first")
    c.require(c.TIMELINE_JSON, STEP, "run generate_tts.py first")
    script = c.read_json(c.SCRIPT_JSON)
    timeline = c.read_json(c.TIMELINE_JSON)
    history = c.load_history()
    banned = {int(i) for i in history.get("used_pexels_ids", [])}
    niche_fallback = c.env("PEXELS_FALLBACK_QUERY", "technology abstract")
    c.CLIPS_DIR.mkdir(parents=True, exist_ok=True)

    api_key = c.env("PEXELS_API_KEY")
    # No key: a dry run previews generated placeholder clips; a real run makes every
    # stock beat kinetic typography so the video can still be published without footage.
    use_placeholders = not api_key and c.is_dry_run()
    if not api_key and not use_placeholders:
        c.log(STEP, "PEXELS_API_KEY is not set -> stock beats become kinetic typography (no footage)")

    session = None
    if api_key:
        import requests

        session = requests.Session()
        session.headers.update({"Authorization": api_key, "User-Agent": "shorts-factory/1.0"})

    results: list[dict[str, Any]] = []
    for scene, timing in zip(script["scenes"], timeline["scenes"]):
        if scene["visual_type"] != "pexels_stock":
            continue
        idx = timing["index"]
        # +0.6 s covers the transition overlap into the next scene.
        seconds = round(timing["end"] - timing["start"] + 0.6, 3)
        dest = c.CLIPS_DIR / f"scene_{idx}.mp4"
        entry: dict[str, Any] = {"scene": idx, "query": scene.get("pexels_query", ""), "seconds": seconds}

        if not session:
            if use_placeholders:
                c.log(STEP, f"scene {idx + 1}: DRY RUN without PEXELS_API_KEY -> generated placeholder clip")
                placeholder_clip(dest, seconds, idx)
                entry.update({"clip": f"clips/{dest.name}", "placeholder": True})
            else:
                scene["visual_type"] = "remotion_typography"
                entry["downgraded"] = True
            results.append(entry)
            continue

        query = scene.get("pexels_query", "").strip()
        queries = [query, " ".join(query.split()[:1]), niche_fallback]
        found = choose_video(session, list(dict.fromkeys(queries)), banned, seconds)
        if not found:
            c.log(STEP, f"scene {idx + 1}: no fresh footage for '{query}' -> kinetic typography instead")
            scene["visual_type"] = "remotion_typography"
            entry["downgraded"] = True
            results.append(entry)
            continue

        video, file_info, used_query = found
        banned.add(int(video["id"]))  # never reuse within this video either
        raw = RAW_DIR / f"pexels_{video['id']}.mp4"
        try:
            download(session, file_info["link"], raw)
            normalize_clip(["-stream_loop", "-1", "-i", str(raw)], dest, seconds)
        except Exception as exc:
            c.log(STEP, f"scene {idx + 1}: clip {video['id']} failed ({exc}) -> kinetic typography instead")
            scene["visual_type"] = "remotion_typography"
            entry["downgraded"] = True
            results.append(entry)
            continue

        user = video.get("user") or {}
        entry.update({
            "clip": f"clips/{dest.name}",
            "pexels_id": int(video["id"]),
            "pexels_url": video.get("url"),
            "query_used": used_query,
            "source_size": f"{file_info.get('width')}x{file_info.get('height')}",
            "author": user.get("name"),
            "author_url": user.get("url"),
        })
        c.log(STEP, f"scene {idx + 1}: pexels #{video['id']} '{used_query}' by {user.get('name')} ({entry['source_size']})")
        results.append(entry)

    c.write_json(c.STOCK_JSON, {"clips": results})
    c.write_json(c.SCRIPT_JSON, script)  # persists any downgraded visual types
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
