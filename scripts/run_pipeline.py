"""Run the whole factory locally in one command (the GitHub workflow runs the same steps).

    python scripts/run_pipeline.py --dry-run            # render only, never uploads
    python scripts/run_pipeline.py --dry-run --offline  # no Anthropic call: uses data/sample_script.json
    python scripts/run_pipeline.py                      # full run: render + upload + log history

Steps: generate_script -> generate_tts -> fetch_stock -> render_video -> upload_youtube
"""
from __future__ import annotations

import argparse
import os
import time

import common as c
import daily_cap
import fetch_stock
import generate_script
import generate_tts
import render_video
import upload_youtube


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="render but do not publish (sets DRY_RUN=true)")
    parser.add_argument("--offline", action="store_true", help="skip Claude and use data/sample_script.json")
    parser.add_argument("--online", action="store_true", help="call Claude via an `ant auth login` profile (no API key)")
    args = parser.parse_args()
    c.load_dotenv()
    if args.dry_run:
        os.environ["DRY_RUN"] = "true"
    c.log("pipeline", f"DRY_RUN={c.is_dry_run()}")
    if not c.is_dry_run():
        reached, count, cap = daily_cap.cap_reached()
        if reached:
            c.log("pipeline", f"daily upload cap reached ({count}/{cap}, Pacific time) - nothing to do")
            return 0

    steps = [
        ("generate_script", lambda: generate_script.main(["--offline"] if args.offline else ["--online"] if args.online else [])),
        ("generate_tts", lambda: generate_tts.main([])),
        ("fetch_stock", lambda: fetch_stock.main([])),
        ("render_video", lambda: render_video.main([])),
        ("upload_youtube", lambda: upload_youtube.main([])),
    ]
    for name, fn in steps:
        started = time.time()
        c.log("pipeline", f"--- {name} ---")
        code = fn()
        if code:
            return code
        c.log("pipeline", f"{name} finished in {time.time() - started:.1f}s")
    c.log("pipeline", f"all steps complete -> {c.FINAL_MP4.relative_to(c.ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
