"""Daily upload cap: skip a run before it spends anything once today's limit is reached.

YouTube's default API quota (10,000 units/day per Google Cloud project, ~1,600 per upload)
allows about 6 uploads a day and resets at midnight Pacific time. Uploads beyond that fail with
`quotaExceeded`, so runs past MAX_UPLOADS_PER_DAY are skipped up front instead of wasting
Claude credits and runner minutes on a video that cannot be published.

    MAX_UPLOADS_PER_DAY=6   default quota; raise it (e.g. to 10) once Google grants more quota

Prints the decision and, on GitHub Actions, writes `skip=true|false` to $GITHUB_OUTPUT.
Exit code is always 0 - skipping is not a failure.
"""
from __future__ import annotations

import datetime as dt
from typing import Any
from zoneinfo import ZoneInfo

import common as c

STEP = "cap"
QUOTA_TZ = ZoneInfo("America/Los_Angeles")  # YouTube API quota resets at midnight PT
DEFAULT_CAP = 6


def uploads_today(history: dict[str, Any], now: dt.datetime | None = None) -> int:
    now = (now or dt.datetime.now(dt.timezone.utc)).astimezone(QUOTA_TZ)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    count = 0
    for run in history.get("runs", []):
        if not run.get("youtube_video_id"):
            continue
        try:
            when = dt.datetime.fromisoformat(run["date"])
        except (KeyError, ValueError):
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=dt.timezone.utc)
        if when >= day_start:
            count += 1
    return count


def cap_reached() -> tuple[bool, int, int]:
    cap = int(c.env_float("MAX_UPLOADS_PER_DAY", DEFAULT_CAP))
    count = uploads_today(c.load_history())
    return count >= cap, count, cap


def main() -> int:
    c.load_dotenv()
    if c.is_dry_run():
        skip, message = False, "dry run - the upload cap does not apply"
    else:
        skip, count, cap = cap_reached()
        message = f"{count}/{cap} uploads so far today (Pacific time)" + (" -> skipping this run" if skip else "")
    c.log(STEP, message)
    output = c.env("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as f:
            f.write(f"skip={'true' if skip else 'false'}\n")
    summary = c.env("GITHUB_STEP_SUMMARY")
    if summary and skip:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(f"### Skipped\n\nDaily upload cap reached: {message}. Raise `MAX_UPLOADS_PER_DAY` "
                    "after Google approves a YouTube API quota increase.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
