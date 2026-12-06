#!/usr/bin/env python3
"""Last step of Vibe Wrapped: delete the working files once the slides are made.

The working files hold Claude's read of the user's year (signals.json with
optional session titles, understanding.json with purposes and profession,
facts.json, the story files, and demo-logs/ if the sample was used). They are only needed while making the
deck, so they are removed and only the finished slides stay:
<Mode name>/ folders with the PNGs, PDF, caption and preview page.

Usage: python3 cleanup.py "<work folder>"
"""
import glob
import os
import sys

WORK_FILES = ["signals.json", "understanding.json", "facts.json", "story-*.json"]


def cleanup(work):
    removed = []
    demo = os.path.join(work, "demo-logs")
    if os.path.isdir(demo):  # made-up sample logs from demo_logs.py
        import shutil
        shutil.rmtree(demo)
        removed.append("demo-logs/")
    for pattern in WORK_FILES:
        for path in glob.glob(os.path.join(work, pattern)):
            if os.path.isfile(path):
                os.remove(path)
                removed.append(os.path.basename(path))
    return removed


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(__doc__)
        return 2
    work = os.path.expanduser(args[0])
    removed = cleanup(work)
    kept = sorted(d for d in os.listdir(work) if os.path.isdir(os.path.join(work, d))) if os.path.isdir(work) else []
    print(f"Deleted working files: {', '.join(removed) or 'none'}. Kept your slides in: {', '.join(kept) or 'nothing'}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
