"""Shared helpers for every pipeline step: paths, env, history state, FFmpeg discovery."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, NoReturn

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
OUTPUT = ROOT / "output"
DATA = ROOT / "data"
ASSETS = ROOT / "assets"
REMOTION = ROOT / "remotion"
HISTORY_PATH = DATA / "history.json"

# build/ artefacts shared between steps
SCRIPT_JSON = BUILD / "script.json"
VOICE_MP3 = BUILD / "voice.mp3"
WORDS_JSON = BUILD / "words.json"
CAPTIONS_VTT = BUILD / "captions.vtt"
TIMELINE_JSON = BUILD / "timeline.json"
STOCK_JSON = BUILD / "stock.json"
PROPS_JSON = BUILD / "props.json"
CLIPS_DIR = BUILD / "clips"
FINAL_MP4 = OUTPUT / "short.mp4"

FPS = 30
WIDTH, HEIGHT = 1080, 1920
VISUAL_TYPES = ("remotion_chart", "remotion_typography", "pexels_stock")


# --------------------------------------------------------------------------- env
def load_dotenv(path: Path = ROOT / ".env") -> None:
    """Minimal .env loader (KEY=VALUE lines). Never overrides variables already set."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip().removeprefix("export ").strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def env_bool(name: str, default: bool = False) -> bool:
    value = env(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_float(name: str, default: float) -> float:
    try:
        return float(env(name, str(default)))  # type: ignore[arg-type]
    except ValueError:
        return default


def is_dry_run() -> bool:
    return env_bool("DRY_RUN", False)


def log(step: str, message: str) -> None:
    print(f"[{step}] {message}", flush=True)


def fail(step: str, message: str, code: int = 1) -> NoReturn:
    print(f"[{step}] ERROR: {message}", file=sys.stderr, flush=True)
    raise SystemExit(code)


# --------------------------------------------------------------------------- json
def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    """Atomic write so a crashed step never leaves half-written state behind."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def require(path: Path, step: str, hint: str) -> None:
    if not path.exists():
        fail(step, f"missing {path.relative_to(ROOT)} - {hint}")


# --------------------------------------------------------------------------- history
EMPTY_HISTORY: dict[str, Any] = {"version": 1, "runs": [], "used_pexels_ids": []}


def load_history() -> dict[str, Any]:
    if not HISTORY_PATH.exists():
        return json.loads(json.dumps(EMPTY_HISTORY))
    data = read_json(HISTORY_PATH)
    data.setdefault("version", 1)
    data.setdefault("runs", [])
    data.setdefault("used_pexels_ids", [])
    return data


def save_history(history: dict[str, Any]) -> None:
    history["used_pexels_ids"] = sorted({int(i) for i in history.get("used_pexels_ids", [])})
    write_json(HISTORY_PATH, history)


def normalize_text(text: str) -> str:
    return re.sub(r"[^0-9a-z ]+", "", text.lower()).strip()


# --------------------------------------------------------------------------- ffmpeg
def ffmpeg_bin() -> str:
    """System ffmpeg if present, otherwise the static build shipped by imageio-ffmpeg."""
    explicit = env("FFMPEG_BIN")
    if explicit:
        return explicit
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg  # type: ignore

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:  # pragma: no cover - only hit on broken installs
        raise RuntimeError("ffmpeg not found: install ffmpeg or `pip install imageio-ffmpeg`") from exc


def run(cmd: list[str], step: str, cwd: Path | None = None, stream: bool = False) -> str:
    """Run a command; on failure print the tail of its output and exit."""
    if stream:
        proc = subprocess.run(cmd, cwd=cwd)
        if proc.returncode != 0:
            fail(step, f"command failed ({proc.returncode}): {' '.join(cmd[:4])} ...")
        return ""
    proc = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stdout[-4000:] + "\n")
        fail(step, f"command failed ({proc.returncode}): {' '.join(cmd[:4])} ...")
    return proc.stdout


def media_duration(path: Path) -> float:
    """Duration in seconds. Uses ffprobe when available, else parses `ffmpeg -i`."""
    probe = shutil.which("ffprobe")
    if probe:
        out = subprocess.run(
            [probe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        try:
            return float(out.stdout.strip())
        except ValueError:
            pass
    proc = subprocess.run([ffmpeg_bin(), "-hide_banner", "-i", str(path)], stderr=subprocess.PIPE, text=True)
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr)
    if not match:
        raise RuntimeError(f"could not read duration of {path}")
    h, m, s = match.groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


def has_audio_and_video(path: Path) -> tuple[bool, bool]:
    proc = subprocess.run([ffmpeg_bin(), "-hide_banner", "-i", str(path)], stderr=subprocess.PIPE, text=True)
    return ("Audio:" in proc.stderr, "Video:" in proc.stderr)
