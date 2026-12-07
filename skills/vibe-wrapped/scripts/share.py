#!/usr/bin/env python3
"""The last step of a Vibe Wrapped: open the preview page. Nothing is posted or uploaded.

  --preview   make the video if it is still missing (and ffmpeg is installed), then open the
              share page in the browser: swipe through the slides; after the last one, a download
              card has the video, the PDF carousel, all images (zip), Copy caption and Open LinkedIn.
              The user posts it themselves.

Usage: python3 share.py "<deck folder>" --preview
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import platform
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import video as video_mod  # noqa: E402


def find(folder, pattern):
    return (glob.glob(os.path.join(folder, pattern)) or [None])[0]


def add_video_to_page(folder, video):
    """Show the new video's download button on the share page (the page keeps its data on one line)."""
    page = os.path.join(folder, "index.html")
    if not os.path.exists(page):
        return
    html = open(page, encoding="utf-8").read()
    m = re.search(r"const STORY = (\{.*\});\n", html)
    if not m:
        return
    story = json.loads(m.group(1).replace("<\\/", "</"))
    story.setdefault("files", {})["video"] = os.path.basename(video)
    story.get("needs", {}).pop("video", None)
    payload = json.dumps(story, ensure_ascii=False).replace("</", "<\\/")
    open(page, "w", encoding="utf-8").write(html[:m.start(1)] + payload + html[m.end(1):])


def open_file(path):
    system = platform.system()
    if system == "Darwin":
        subprocess.run(["open", path])
    elif system == "Windows":
        os.startfile(path)  # type: ignore[attr-defined]
    else:
        subprocess.run(["xdg-open", path])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("--preview", action="store_true", help="open the preview page (the default)")
    a = ap.parse_args(argv)
    folder = os.path.expanduser(a.folder)
    page = os.path.join(folder, "index.html")
    if not os.path.exists(page):
        print(f"No preview page in {folder}: run render.py first.")
        return 1

    vid, msg = find(folder, "vibe-wrapped-*-mode.mp4"), ""
    if not vid and find(folder, "slide-*.png") and shutil.which("ffmpeg"):
        vid, msg = video_mod.make(folder)
    if vid:
        add_video_to_page(folder, vid)
    open_file(page)
    print(f"Opened the preview: {page}")
    print("Swipe through the slides; after the last one, download the video, PDF or images and copy the caption.")
    if vid:
        print(f"Video: {vid}")
    elif msg:
        print(msg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
