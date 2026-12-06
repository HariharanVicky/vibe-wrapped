#!/usr/bin/env python3
"""Help the user share their Vibe Wrapped, the way they chose. Nothing is posted by this script.

  --linkedin video     make a short video of the slides (video.py, needs ffmpeg), copy the caption
                       (it ends with the link where others can make their own), open LinkedIn in the
                       user's browser and show the video. The user clicks "Start a post", pastes the
                       caption, adds the video and presses Post.
  --linkedin carousel  the same with the PDF (+ > Add a document): LinkedIn shows a document post as
                       a carousel people swipe through in the feed.
  --linkedin images    the same with the slide images (shown as a grid that opens into a swipe viewer).
  --later              open nothing; list the video, PDF, images, caption and share page to use later.

Usage: python3 share.py "<deck folder>" (--linkedin video|carousel|images | --later)
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import platform
import shutil
import subprocess
import sys
import webbrowser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import video as video_mod  # noqa: E402

LINKEDIN = "https://www.linkedin.com/feed/"


def copy_to_clipboard(text):
    system = platform.system()
    cmds = {"Darwin": [["pbcopy"]], "Windows": [["clip"]]}.get(system, [["wl-copy"], ["xclip", "-selection", "clipboard"],
                                                                          ["xsel", "--clipboard", "--input"]])
    for cmd in cmds:
        if shutil.which(cmd[0]):
            try:
                data = text.encode("utf-16-le") if system == "Windows" else text.encode("utf-8")
                subprocess.run(cmd, input=data, check=True)
                return True
            except (OSError, subprocess.CalledProcessError):
                continue
    return False


def reveal(path):
    """Show a file (selected) or a folder in Finder / Explorer / the file manager."""
    system = platform.system()
    if system == "Darwin":
        subprocess.run(["open", "-R", path] if os.path.isfile(path) else ["open", path])
    elif system == "Windows":
        subprocess.run(["explorer", f"/select,{path}"] if os.path.isfile(path) else ["explorer", path])
    else:
        subprocess.run(["xdg-open", os.path.dirname(path) if os.path.isfile(path) else path])


def find(folder, pattern):
    return (glob.glob(os.path.join(folder, pattern)) or [None])[0]


def add_video_to_page(folder, video):
    """Show the new video's download button on the share page (the page keeps its data on one line)."""
    import re
    page = os.path.join(folder, "index.html")
    if not os.path.exists(page):
        return
    html = open(page, encoding="utf-8").read()
    m = re.search(r"const STORY = (\{.*\});\n", html)
    if not m:
        return
    story = json.loads(m.group(1).replace("<\\/", "</"))
    story.setdefault("files", {})["video"] = os.path.basename(video)
    payload = json.dumps(story, ensure_ascii=False).replace("</", "<\\/")
    open(page, "w", encoding="utf-8").write(html[:m.start(1)] + payload + html[m.end(1):])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--linkedin", choices=["video", "carousel", "images"])
    g.add_argument("--later", action="store_true")
    a = ap.parse_args(argv)
    folder = os.path.expanduser(a.folder)
    pdf, zip_ = find(folder, "vibe-wrapped-*-mode.pdf"), find(folder, "vibe-wrapped-*-mode-images.zip")
    images = sorted(glob.glob(os.path.join(folder, "slide-*.png")))
    cap_path = os.path.join(folder, "caption.txt")
    caption = open(cap_path, encoding="utf-8").read().strip() if os.path.exists(cap_path) else ""

    if a.later:
        vid = find(folder, "vibe-wrapped-*-mode.mp4")
        print("Saved to share later:")
        for label, p in (("Video", vid), ("PDF carousel", pdf), ("All images (zip)", zip_),
                         ("Share page", os.path.join(folder, "index.html")), ("Caption", cap_path)):
            if p and os.path.exists(p):
                print(f"  {label}: {p}")
        print(f"  Slide images: {len(images)} PNGs in {folder}")
        return 0

    if a.linkedin == "video":
        vid = find(folder, "vibe-wrapped-*-mode.mp4")
        if not vid:
            vid, msg = video_mod.make(folder)
            print(msg)
            if not vid:
                print("You can post the swipeable carousel instead: share.py --linkedin carousel")
                return 1
        add_video_to_page(folder, vid)
        target, attach = vid, f"the video button (or + > Video) > choose {os.path.basename(vid)} > Next"
    elif a.linkedin == "carousel":
        if not pdf:
            print("No PDF was made (no Chrome, Edge or Chromium found). Open the share page instead.")
            return 1
        target, attach = pdf, (f"+ (or More) > Add a document > choose {os.path.basename(pdf)} > "
                               "give it a title such as \"My Vibe Wrapped\"")
    else:
        if not images:
            print("No slide images were made (no Chrome, Edge or Chromium found). Open the share page instead.")
            return 1
        target, attach = folder, f"the image button > select slide-01.png to slide-{len(images):02d}.png > Next"

    copied = copy_to_clipboard(caption) if caption else False
    reveal(target)
    webbrowser.open(LINKEDIN)
    print("LinkedIn is opening in your browser (log in first if asked).")
    print("1. Click \"Start a post\" at the top of your feed.")
    print(f"2. {'Paste the caption (it is copied)' if copied else 'Copy the caption from caption.txt and paste it'}.")
    print(f"3. Add: {attach}.")
    print("4. Check the preview, then press Post.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
