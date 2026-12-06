#!/usr/bin/env python3
"""Turn the slide images into a short video for a LinkedIn post.

Each slide shows for a few seconds and slides in from the right, like someone
swiping through the carousel; the last slide ("make your own") stays longer.
Size 1080x1350 (LinkedIn's portrait size), H.264 MP4, no sound.

Made with ffmpeg if it is installed (it never downloads anything). Without it,
the script says so and how to install it; the PDF carousel and images still work.

Usage: python3 video.py "<deck folder>" [--seconds 2.6]
Writes <deck folder>/vibe-wrapped-<mode>-mode.mp4
"""
from __future__ import annotations

import argparse
import glob
import os
import platform
import shutil
import subprocess
import sys

FPS = 30
FADE = 0.45      # seconds of slide-in between two slides
LAST = 4.0       # the last slide stays longer


def install_hint():
    return {"Darwin": "brew install ffmpeg",
            "Windows": "winget install ffmpeg"}.get(platform.system(), "sudo apt install ffmpeg")


def build_command(ffmpeg, images, out, seconds):
    durs = [seconds] * (len(images) - 1) + [LAST]
    cmd = [ffmpeg, "-y", "-loglevel", "error"]
    for img, d in zip(images, durs):
        cmd += ["-loop", "1", "-framerate", str(FPS), "-t", f"{d:.3f}", "-i", img]
    if len(images) == 1:
        graph, last = "[0:v]format=yuv420p[v]", "[v]"
    else:
        parts, prev, elapsed = [], "[0:v]", 0.0
        for k in range(1, len(images)):
            elapsed += durs[k - 1]
            offset = elapsed - k * FADE
            label = f"[x{k}]"
            parts.append(f"{prev}[{k}:v]xfade=transition=slideleft:duration={FADE}:offset={offset:.3f}{label}")
            prev = label
        parts.append(f"{prev}format=yuv420p[v]")
        graph, last = ";".join(parts), "[v]"
    cmd += ["-filter_complex", graph, "-map", last, "-r", str(FPS), "-c:v", "libx264", "-preset", "medium",
            "-crf", "20", "-movflags", "+faststart", "-an", out]
    return cmd, sum(durs) - FADE * (len(images) - 1)


def make(folder, seconds=2.6):
    images = sorted(glob.glob(os.path.join(folder, "slide-*.png")))
    if not images:
        raise SystemExit("No slide images in that folder: run render.py first (it needs Chrome, Edge or Chromium).")
    ffmpeg = os.environ.get("VIBE_WRAPPED_FFMPEG") or shutil.which("ffmpeg")
    if not ffmpeg:
        return None, f"ffmpeg is not installed, so no video was made. Install it with: {install_hint()}"
    pdf = (glob.glob(os.path.join(folder, "vibe-wrapped-*-mode.pdf")) or [""])[0]
    mode = "kalaai" if "kalaai" in os.path.basename(pdf) else "vibe"
    out = os.path.join(folder, f"vibe-wrapped-{mode}-mode.mp4")
    cmd, length = build_command(ffmpeg, images, out, seconds)
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(out):
        return None, f"ffmpeg could not make the video: {r.stderr.strip()[:300]}"
    return out, f"Video: {out} ({len(images)} slides, about {round(length)} seconds)"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("--seconds", type=float, default=2.6, help="seconds per slide")
    a = ap.parse_args(argv)
    out, msg = make(os.path.expanduser(a.folder), a.seconds)
    print(msg)
    return 0 if out else 1


if __name__ == "__main__":
    sys.exit(main())
