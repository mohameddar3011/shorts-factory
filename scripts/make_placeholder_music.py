"""Generate a royalty-free placeholder music bed at assets/bg-music.mp3.

The track is synthesised from scratch with FFmpeg (soft chord pad + plucked arpeggio, Am-F-C-G),
so it carries no third-party copyright. Replace it with any track you have the rights to
(YouTube Audio Library, Pixabay Music, ...) - or drop several .mp3 files into assets/music/ and
the renderer picks one at random per video.

    python scripts/make_placeholder_music.py [--out assets/bg-music.mp3] [--force]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import common as c

STEP = "music"
SEGMENT = 8.0  # seconds per chord
# (root, third, fifth) in Hz - Am, F, C, G
CHORDS = [(110.00, 130.81, 164.81), (87.31, 110.00, 130.81), (130.81, 164.81, 196.00), (98.00, 123.47, 146.83)]


def chord_expr(f1: float, f2: float, f3: float) -> str:
    env = f"min(1,t/1.2)*min(1,({SEGMENT}-t)/1.2)"  # smooth in/out so chord changes never click
    pad = (f"0.16*(sin(2*PI*{f1}*t)+0.8*sin(2*PI*{f2}*t)+0.7*sin(2*PI*{f3}*t)+0.25*sin(2*PI*{2 * f1}*t))"
           f"*(0.75+0.25*sin(2*PI*0.25*t))")
    step = "mod(floor(t/0.25),4)"
    note = (f"if(eq({step},0),{4 * f1},if(eq({step},1),{4 * f2},if(eq({step},2),{4 * f3},{4 * f2})))")
    arp = f"0.07*sin(2*PI*{note}*t)*exp(-14*mod(t,0.25))"
    return f"({pad}+{arp})*{env}"


def generate(out: Path, loops: int = 2) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    inputs: list[str] = []
    for f1, f2, f3 in CHORDS:
        inputs += ["-f", "lavfi", "-i", f"aevalsrc='{chord_expr(f1, f2, f3)}':s=44100:d={SEGMENT}"]
    n = len(CHORDS)
    concat = "".join(f"[{i}:a]" for i in range(n)) + f"concat=n={n}:v=0:a=1[prog]"
    total = SEGMENT * n * loops
    graph = (
        f"{concat};[prog]aloop=loop={loops - 1}:size={int(SEGMENT * n * 44100)},"
        "aecho=0.8:0.6:90|180:0.25|0.15,lowpass=f=2400,highpass=f=60,"
        f"afade=t=in:d=1.5,afade=t=out:st={total - 2.5}:d=2.5,"
        "pan=stereo|c0=c0|c1=c0,volume=0.9,alimiter=limit=0.9[out]"
    )
    c.run([c.ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error", *inputs,
           "-filter_complex", graph, "-map", "[out]", "-t", f"{total}",
           "-c:a", "libmp3lame", "-b:a", "160k", str(out)], STEP)
    c.log(STEP, f"wrote {out} ({total:.0f}s placeholder bed)")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=c.ASSETS / "bg-music.mp3")
    parser.add_argument("--force", action="store_true", help="overwrite an existing file")
    args = parser.parse_args(argv)
    if args.out.exists() and not args.force:
        c.log(STEP, f"{args.out} already exists (use --force to overwrite)")
        return 0
    generate(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
