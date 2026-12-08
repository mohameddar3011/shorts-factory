"""Step 5 - upload output/short.mp4 to YouTube and log it in data/history.json.

Authenticates non-interactively from three environment variables:
    YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN
(get the refresh token once with scripts/get_youtube_token.py).

Optional: YT_PRIVACY (public|unlisted|private, default public), YT_CATEGORY_ID (default 28 =
Science & Technology), YT_SYNTHETIC_MEDIA (default true - discloses AI narration to YouTube).

With DRY_RUN=true this step does nothing (the video is kept as a CI artifact instead).
"""
from __future__ import annotations

import argparse
import datetime as dt
import random
import time
from pathlib import Path
from typing import Any

import common as c

STEP = "upload"
TOKEN_URI = "https://oauth2.googleapis.com/token"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]
RETRIABLE_STATUS = {500, 502, 503, 504}


def credentials():
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    missing = [k for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN") if not c.env(k)]
    if missing:
        c.fail(STEP, f"missing {', '.join(missing)} - see README 'YouTube OAuth credentials'")
    creds = Credentials(
        token=None,
        refresh_token=c.env("YOUTUBE_REFRESH_TOKEN"),
        client_id=c.env("YOUTUBE_CLIENT_ID"),
        client_secret=c.env("YOUTUBE_CLIENT_SECRET"),
        token_uri=TOKEN_URI,
    )
    try:
        creds.refresh(Request())
    except RefreshError as exc:
        c.fail(STEP, f"could not refresh the YouTube token ({exc}). If your OAuth consent screen is in "
                     "'Testing', refresh tokens expire after 7 days: publish the app to 'In production' and "
                     "re-run scripts/get_youtube_token.py.")
    return creds


def build_metadata(script: dict[str, Any], stock: dict[str, Any]) -> dict[str, Any]:
    title = script["title"].strip()
    if "#shorts" not in title.lower():
        title = f"{title} #Shorts" if len(title) <= 91 else title[:91].rstrip() + " #Shorts"
    title = title[:100]

    hashtags = ["#Shorts"] + [f"#{t.replace(' ', '')}" for t in script.get("tags", [])[:3]]
    credits = sorted({e["author"] for e in stock.get("clips", []) if e.get("author")})
    parts = [script.get("description", "").strip(), " ".join(hashtags)]
    if credits:
        parts.append("Stock footage: " + ", ".join(credits) + " via Pexels.")
    description = "\n\n".join(p for p in parts if p)[:4900]

    tags, total = [], 0
    for tag in script.get("tags", []) + ["shorts"]:
        if total + len(tag) + 2 > 480:  # YouTube caps tags at 500 characters
            break
        if tag not in tags:
            tags.append(tag)
            total += len(tag) + 2
    status: dict[str, Any] = {
        "privacyStatus": c.env("YT_PRIVACY", "public"),
        "selfDeclaredMadeForKids": False,  # madeForKids=False
        "embeddable": True,
    }
    if c.env_bool("YT_SYNTHETIC_MEDIA", True):
        status["containsSyntheticMedia"] = True
    return {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": c.env("YT_CATEGORY_ID", "28"),
            "defaultLanguage": c.env("YT_LANGUAGE", "en"),
            "defaultAudioLanguage": c.env("YT_LANGUAGE", "en"),
        },
        "status": status,
    }


def resumable_upload(youtube, body: dict[str, Any], path: Path) -> dict[str, Any]:
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    media = MediaFileUpload(str(path), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response, retry = None, 0
    while response is None:
        error = None
        try:
            status, response = request.next_chunk()
            if status:
                c.log(STEP, f"uploaded {int(status.progress() * 100)}%")
        except HttpError as exc:
            if exc.resp.status not in RETRIABLE_STATUS:
                if "uploadLimitExceeded" in str(exc):
                    c.fail(STEP, "the channel hit YouTube's own daily upload limit. Verify the channel "
                                 "(https://www.youtube.com/verify) or lower MAX_UPLOADS_PER_DAY.")
                if exc.resp.status == 403 and "quota" in str(exc).lower():
                    c.fail(STEP, "YouTube API quota exceeded (each upload costs ~1,600 of 10,000 daily units). "
                                 "Lower MAX_UPLOADS_PER_DAY or request a quota increase.")
                c.fail(STEP, f"YouTube API error {exc.resp.status}: {getattr(exc, 'reason', exc)}")
            error = f"HTTP {exc.resp.status}"
        except (ConnectionError, TimeoutError, OSError) as exc:
            error = f"network error: {exc}"
        if error:
            retry += 1
            if retry > 8:
                c.fail(STEP, f"giving up after 8 retries ({error})")
            sleep = random.uniform(1, 2 ** retry)
            c.log(STEP, f"{error}; retry {retry} in {sleep:.1f}s")
            time.sleep(sleep)
    if "id" not in response:
        c.fail(STEP, f"unexpected upload response: {response}")
    return response


def record_history(script: dict[str, Any], stock: dict[str, Any], video_id: str, url: str, privacy: str) -> None:
    history = c.load_history()
    pexels_ids = [e["pexels_id"] for e in stock.get("clips", []) if e.get("pexels_id")]
    history["runs"].append({
        "date": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "topic": script.get("topic", ""),
        "title": script["title"],
        "hook": script.get("hook", ""),
        "hook_score": script.get("hook_score"),
        "niche": script.get("niche", ""),
        "youtube_video_id": video_id,
        "youtube_url": url,
        "privacy": privacy,
        "pexels_ids": pexels_ids,
    })
    history["used_pexels_ids"] = list(history.get("used_pexels_ids", [])) + pexels_ids
    c.save_history(history)
    c.log(STEP, f"logged to {c.HISTORY_PATH.relative_to(c.ROOT)} ({len(history['runs'])} published)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--file", type=Path, default=c.FINAL_MP4)
    args = parser.parse_args(argv)
    c.load_dotenv()

    if c.is_dry_run():
        c.log(STEP, "DRY_RUN=true -> not publishing to YouTube (video kept as an artifact)")
        return 0
    c.require(args.file, STEP, "run render_video.py first")
    c.require(c.SCRIPT_JSON, STEP, "run generate_script.py first")
    script = c.read_json(c.SCRIPT_JSON)
    if script.get("source") == "offline-sample":
        c.fail(STEP, "refusing to publish the offline sample script - set ANTHROPIC_API_KEY")
    stock = c.read_json(c.STOCK_JSON) if c.STOCK_JSON.exists() else {"clips": []}
    if any(e.get("placeholder") for e in stock.get("clips", [])):
        c.fail(STEP, "refusing to publish placeholder stock clips - set PEXELS_API_KEY")

    from googleapiclient.discovery import build

    creds = credentials()
    youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)
    try:
        me = youtube.channels().list(part="snippet", mine=True).execute()
        channel = me["items"][0]["snippet"]["title"] if me.get("items") else "?"
        c.log(STEP, f"authenticated as channel '{channel}'")
    except Exception:  # readonly scope is optional; uploading only needs youtube.upload
        pass

    body = build_metadata(script, stock)
    c.log(STEP, f"uploading '{body['snippet']['title']}' as {body['status']['privacyStatus']} ...")
    response = resumable_upload(youtube, body, args.file)
    video_id = response["id"]
    url = f"https://youtube.com/shorts/{video_id}"
    c.log(STEP, f"published: {url}")
    record_history(script, stock, video_id, url, body["status"]["privacyStatus"])

    summary = c.env("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(f"### Published\n\n[{body['snippet']['title']}]({url})\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
