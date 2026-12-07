#!/usr/bin/env python3
"""The two ways to finish a Vibe Wrapped: Preview or Share. Nothing is posted by this script.

  --preview            make the video too (if ffmpeg is installed) and open the share page in the
                       browser: swipe through the slides, download the video, images (zip) or PDF to
                       post yourself, copy the caption, and the link where others can make their own.
  --prepare FORMAT     get everything ready for Claude to post on LinkedIn in the user's browser:
                       FORMAT is video (default), images or carousel (the PDF). Prints JSON with the
                       caption and the file(s) to attach. Claude then posts only after the user's yes.
  --manual FORMAT      the fallback when Claude can't use the browser: copy the caption, open
                       LinkedIn in the user's browser and show the file; the user posts it.

Usage: python3 share.py "<deck folder>" (--preview | --prepare video|images|carousel | --manual video|images|carousel)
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
    story.get("needs", {}).pop("video", None)
    payload = json.dumps(story, ensure_ascii=False).replace("</", "<\\/")
    open(page, "w", encoding="utf-8").write(html[:m.start(1)] + payload + html[m.end(1):])


def get_files(folder, fmt):
    """The file(s) to attach for a format, making the video if needed. Returns (files, message)."""
    pdf = find(folder, "vibe-wrapped-*-mode.pdf")
    images = sorted(glob.glob(os.path.join(folder, "slide-*.png")))
    if fmt == "video":
        vid = find(folder, "vibe-wrapped-*-mode.mp4")
        msg = ""
        if not vid:
            vid, msg = video_mod.make(folder)
        if vid:
            add_video_to_page(folder, vid)
            return [vid], msg
        return [], msg + " You can share the images or the carousel instead."
    if fmt == "carousel":
        return ([pdf], "") if pdf else ([], "No PDF was made (no Chrome, Edge or Chromium found).")
    return (images, "") if images else ([], "No slide images were made (no Chrome, Edge or Chromium found).")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--preview", action="store_true")
    g.add_argument("--prepare", choices=["video", "images", "carousel"])
    g.add_argument("--manual", choices=["video", "images", "carousel"])
    a = ap.parse_args(argv)
    folder = os.path.expanduser(a.folder)
    cap_path = os.path.join(folder, "caption.txt")
    caption = open(cap_path, encoding="utf-8").read().strip() if os.path.exists(cap_path) else ""
    page = os.path.join(folder, "index.html")

    if a.preview:
        vid, msg = (None, "")
        if find(folder, "slide-*.png") and shutil.which("ffmpeg"):
            files, msg = get_files(folder, "video")
            vid = files[0] if files else None
        open_file(page)
        print(f"Opened the preview: {page}")
        print("On it: swipe through the slides, download the video, images or PDF, copy the caption.")
        if vid:
            print(f"Video: {vid}")
        elif msg:
            print(msg)
        return 0

    fmt = a.prepare or a.manual
    files, msg = get_files(folder, fmt)
    if not files:
        print(msg.strip())
        return 1
    if a.prepare:
        print(json.dumps({"format": fmt, "caption": caption, "files": files,
                          "linkedin": LINKEDIN, "note": msg.strip()}, indent=2, ensure_ascii=False))
        return 0

    copied = copy_to_clipboard(caption) if caption else False
    reveal(files[0] if fmt != "images" else folder)
    webbrowser.open(LINKEDIN)
    attach = {"video": f"the video button (or + > Video) > choose {os.path.basename(files[0])} > Next",
              "carousel": f"+ (or More) > Add a document > choose {os.path.basename(files[0])} > give it a title",
              "images": f"the image button > select all {len(files)} slide images > Next"}[fmt]
    print("LinkedIn is opening in your browser (log in first if asked).")
    print("1. Click \"Start a post\" at the top of your feed.")
    print(f"2. {'Paste the caption (it is copied)' if copied else 'Copy the caption from caption.txt and paste it'}.")
    print(f"3. Add: {attach}.")
    print("4. Check the preview, then press Post.")
    return 0


def open_file(path):
    system = platform.system()
    if system == "Darwin":
        subprocess.run(["open", path])
    elif system == "Windows":
        os.startfile(path)  # type: ignore[attr-defined]
    else:
        subprocess.run(["xdg-open", path])


if __name__ == "__main__":
    sys.exit(main())
