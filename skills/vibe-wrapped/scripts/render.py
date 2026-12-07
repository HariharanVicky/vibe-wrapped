#!/usr/bin/env python3
"""Step 4 of Vibe Wrapped: draw story.json as slides, PNG images and a PDF carousel.

Writes into --out-dir:
  index.html            the share page: a swipeable carousel of the slides, ending on a download
                        card (video, PDF, images, copy caption, open LinkedIn); anything that could
                        not be made shows there greyed out, with what to install
  slide-01.png ...      one 1080x1350 image per slide (LinkedIn portrait size)
  vibe-wrapped-<mode>-mode.pdf         all slides in one PDF: posted as a LinkedIn document it
                                       shows as a swipeable carousel in the feed
  vibe-wrapped-<mode>-mode-images.zip  all slide images in one file
  vibe-wrapped-<mode>-mode.mp4         the slides as a short video (only if ffmpeg is installed)
  caption.txt           the LinkedIn caption

Images and the PDF are made with the Chrome, Edge or Chromium already on the
computer, run in the background. If none is found, index.html is still
written and can be opened by hand.

Usage: python3 render.py story.json --out-dir "~/Vibe Wrapped/2026 Vibe Mode" [--open]
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import video as video_mod  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "..", "templates", "slides.html")
FONTS = os.path.join(HERE, "..", "templates", "fonts")
# Bundled fonts (SIL Open Font License, see templates/fonts/OFL-*.txt), embedded in the page so the
# slides need no network and the preview folder works on its own.
FONT_FILES = {"Inter": "Inter.woff2", "Unbounded": "Unbounded.woff2"}


def font_css():
    import base64
    rules = []
    for family, name in FONT_FILES.items():
        path = os.path.join(FONTS, name)
        if not os.path.exists(path):
            continue
        data = base64.b64encode(open(path, "rb").read()).decode("ascii")
        rules.append(f"@font-face{{font-family:'{family}';font-style:normal;font-weight:100 900;"
                     f"font-display:block;src:url(data:font/woff2;base64,{data}) format('woff2')}}")
    return "\n".join(rules)

BROWSERS = {
    "Darwin": ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
               "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
               "/Applications/Chromium.app/Contents/MacOS/Chromium",
               "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"],
    "Windows": [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"],
}
PATH_NAMES = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "chrome"]


def find_browser():
    env = os.environ.get("VIBE_WRAPPED_BROWSER")
    if env and os.path.exists(env):
        return env
    for p in BROWSERS.get(platform.system(), []):
        p = os.path.expandvars(p)
        if os.path.exists(p):
            return p
    if platform.system() == "Windows":
        local = os.environ.get("LOCALAPPDATA", "")
        p = os.path.join(local, "Google", "Chrome", "Application", "chrome.exe")
        if os.path.exists(p):
            return p
    for name in PATH_NAMES:
        p = shutil.which(name)
        if p:
            return p
    return None


def file_url(path):
    from pathlib import Path
    return Path(path).resolve().as_uri()


def headless(browser, profile, args, timeout=90):
    cmd = [browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
           "--no-default-browser-check", "--force-device-scale-factor=1", f"--user-data-dir={profile}",
           "--virtual-time-budget=5000"] + args
    return subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout).returncode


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
    ap.add_argument("story")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--open", action="store_true", help="open the preview page when done")
    ap.add_argument("--no-images", action="store_true", help="only write index.html")
    a = ap.parse_args(argv)

    story = json.load(open(a.story, encoding="utf-8"))
    out = os.path.expanduser(a.out_dir)
    os.makedirs(out, exist_ok=True)
    for old in os.listdir(out):  # clear images from an earlier run of this folder
        if old.startswith("slide-") and old.endswith(".png"):
            os.remove(os.path.join(out, old))

    html = open(TEMPLATE, encoding="utf-8").read()
    # the page needs only the slides: Claude's read of the year (purposes, profession) stays out of it
    page_story = {k: v for k, v in story.items() if k != "understanding"}
    fonts = font_css()
    index = os.path.join(out, "index.html")

    def write_page(files, needs=None):
        """files: the downloads that exist next to the page; needs: why the others are missing."""
        payload = json.dumps(dict(page_story, files=files, needs=needs or {}), ensure_ascii=False).replace("</", "<\\/")
        with open(index, "w", encoding="utf-8") as fh:
            fh.write(html.replace("/*FONTS*/", fonts).replace("/*STORY_JSON*/null", payload))

    write_page({})
    with open(os.path.join(out, "caption.txt"), "w", encoding="utf-8") as fh:
        fh.write(story.get("caption", "") + "\n")

    n = len(story["slides"])
    made, pdf = [], None
    browser = None if a.no_images else find_browser()
    if browser:
        profile = tempfile.mkdtemp(prefix="vibe-wrapped-")
        url = file_url(index)
        try:
            for i in range(n):
                png = os.path.join(out, f"slide-{i + 1:02d}.png")
                headless(browser, profile, ["--window-size=1080,1350", f"--screenshot={png}", f"{url}?s={i}"])
                if os.path.exists(png):
                    made.append(png)
            pdf = os.path.join(out, f"vibe-wrapped-{story['mode']}-mode.pdf")
            headless(browser, profile, ["--no-pdf-header-footer", "--print-to-pdf-no-header",
                                        f"--print-to-pdf={pdf}", f"{url}?print=1"])
            if not os.path.exists(pdf):
                pdf = None
        finally:
            shutil.rmtree(profile, ignore_errors=True)

    zip_path = os.path.join(out, f"vibe-wrapped-{story['mode']}-mode-images.zip")
    if os.path.exists(zip_path):
        os.remove(zip_path)
    if made:  # all slide images in one file, for posting as images later
        import zipfile
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_STORED) as z:
            for png in made:
                z.write(png, os.path.basename(png))
    files, needs = {}, {}
    video = os.path.join(out, f"vibe-wrapped-{story['mode']}-mode.mp4")
    if os.path.exists(video) and made:
        os.remove(video)  # slides changed: make the video again
    if pdf:
        files["pdf"] = os.path.basename(pdf)
    if made:
        files["zip"] = os.path.basename(zip_path)
    browser_hint = "Needs Google Chrome, Microsoft Edge or Chromium installed"
    if not made:
        needs["zip"] = needs["video"] = browser_hint
    if not pdf:
        needs["pdf"] = browser_hint
    video_msg = ""
    if made:
        vid, video_msg = video_mod.make(out)
        if vid:
            files["video"] = os.path.basename(vid)
        elif "not installed" in video_msg:
            needs["video"] = f"Needs ffmpeg: {video_mod.install_hint()}"
        else:
            needs["video"] = "The video could not be made"
    write_page(files, needs)

    result = {"folder": out, "preview": index, "images": made, "pdf": pdf,
              "images_zip": zip_path if made else None,
              "video": os.path.join(out, files["video"]) if "video" in files else None,
              "caption": os.path.join(out, "caption.txt"), "browser": browser,
              "missing": needs}
    print(json.dumps(result, indent=2))
    if not browser and not a.no_images:
        print("No Chrome, Edge or Chromium found: open index.html to see the slides.", file=sys.stderr)
    if needs.get("video", "").startswith("Needs ffmpeg"):
        print(f"No video: ffmpeg is not installed. Install it with: {video_mod.install_hint()}", file=sys.stderr)
    elif video_msg and "video" not in files and made:
        print(video_msg, file=sys.stderr)
    if browser and len(made) < n:
        print(f"Only {len(made)} of {n} images were made.", file=sys.stderr)
    if a.open:
        open_file(index)
        time.sleep(0.5)
    return 0


if __name__ == "__main__":
    sys.exit(main())
