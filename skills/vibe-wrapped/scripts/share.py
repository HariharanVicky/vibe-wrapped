#!/usr/bin/env python3
"""Last-but-one step of Vibe Wrapped: help the user share their deck, the way they chose.

  --linkedin carousel  copy the caption, open LinkedIn's post box in the user's own browser,
                       and show the PDF in the file manager. The user attaches the PDF
                       (+ > Add a document), pastes the caption and presses Post.
                       LinkedIn shows a document post as a swipeable carousel.
  --linkedin images    the same, but shows the slide images to attach instead (LinkedIn
                       shows several images as a grid that opens into a swipe viewer).
  --later              nothing is opened; prints where the PDF, images, zip, caption and
                       share page are, to post or send later.

Nothing is posted or uploaded by this script: the user presses Post themselves.

Usage: python3 share.py "<deck folder>" (--linkedin carousel|images | --later)
"""
from __future__ import annotations

import argparse
import glob
import os
import platform
import shutil
import subprocess
import sys
import webbrowser

COMPOSER = "https://www.linkedin.com/feed/?shareActive=true"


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


def files(folder):
    pdf = (glob.glob(os.path.join(folder, "vibe-wrapped-*-mode.pdf")) or [None])[0]
    zip_ = (glob.glob(os.path.join(folder, "vibe-wrapped-*-mode-images.zip")) or [None])[0]
    images = sorted(glob.glob(os.path.join(folder, "slide-*.png")))
    cap = os.path.join(folder, "caption.txt")
    caption = open(cap, encoding="utf-8").read().strip() if os.path.exists(cap) else ""
    return pdf, zip_, images, caption, os.path.join(folder, "index.html")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--linkedin", choices=["carousel", "images"])
    g.add_argument("--later", action="store_true")
    a = ap.parse_args(argv)
    folder = os.path.expanduser(a.folder)
    pdf, zip_, images, caption, page = files(folder)

    if a.later:
        print("Saved to share later:")
        for label, p in (("PDF carousel", pdf), ("All images (zip)", zip_), ("Share page", page),
                         ("Caption", os.path.join(folder, "caption.txt"))):
            if p and os.path.exists(p):
                print(f"  {label}: {p}")
        print(f"  Slide images: {len(images)} PNGs in {folder}")
        return 0

    if a.linkedin == "carousel" and not pdf:
        print("No PDF was made (no Chrome, Edge or Chromium found). Use --linkedin images, or open the share page.")
        return 1
    if a.linkedin == "images" and not images:
        print("No slide images were made (no Chrome, Edge or Chromium found). Open the share page instead.")
        return 1
    copied = copy_to_clipboard(caption) if caption else False
    reveal(pdf if a.linkedin == "carousel" else folder)
    webbrowser.open(COMPOSER)
    attach = (f"+ (or More) > Add a document > choose {os.path.basename(pdf)} > give it a title"
              if a.linkedin == "carousel" else
              f"the image button > select slide-01.png to slide-{len(images):02d}.png (all {len(images)}) > Next")
    print("LinkedIn's post box is opening in your browser (log in first if asked).")
    print(f"1. {'Paste the caption (it is copied)' if copied else 'Copy the caption from caption.txt and paste it'}.")
    print(f"2. Attach: {attach}.")
    print("3. Check the preview, then press Post.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
