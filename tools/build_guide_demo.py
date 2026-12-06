#!/usr/bin/env python3
"""Build the demo decks shown on the guide page (docs/), from made-up data only.

Runs the real pipeline on demo_logs.py's invented year, with the understanding
Claude would write for it, and renders the decks as share pages in
docs/demo/vibe/ and docs/demo/kalaai/ (no images, no PDF: the page draws itself).

Usage: python3 tools/build_guide_demo.py
"""
import collections
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "skills", "vibe-wrapped", "scripts")
DOCS = os.path.join(ROOT, "docs", "demo")

RULES = [("personal", ["trip", "packing"]), ("test", ["test"]),
         ("docs", ["requirements", "release notes", "guide", "spec", "onboarding"]),
         ("plan", ["sprint", "roadmap", "status", "retro"]), ("design", ["mockup", "template", "icon"]),
         ("data", ["funnel", "churn", "notebook"])]
META = {"build": ("Building software", "Developer"), "docs": ("Requirements, specs and docs", "Business analyst"),
        "plan": ("Planning and project management", "Project manager"), "test": ("Testing and QA", "QA engineer"),
        "design": ("Design and UI", "Designer"), "data": ("Data and analysis", "Analyst"),
        "personal": ("Planning a trip", "Travel planner")}


def run(*args):
    subprocess.check_call([sys.executable, *args], stdout=subprocess.DEVNULL)


def main():
    work = tempfile.mkdtemp(prefix="vw-guide-")
    try:
        logs = os.path.join(work, "demo-logs")
        run(os.path.join(SCRIPTS, "demo_logs.py"), logs, "--year", "2026")
        facts, sig = os.path.join(work, "facts.json"), os.path.join(work, "signals.json")
        run(os.path.join(SCRIPTS, "collect_facts.py"), "--root", logs, "--year", "2026", "--out", facts,
            "--signals", sig, "--prompt-style", "--titles")
        groups = collections.defaultdict(list)
        for s in json.load(open(sig))["sessions"]:
            t = (s.get("title") or "").lower()
            groups[next((k for k, ws in RULES if any(w in t for w in ws)), "build")].append(s["id"])
        und = {"profession": {"label": "Developer", "why": "Most hours went into building, with specs and planning alongside."},
               "persona": {"name": "Builder-Planner", "line": "You ship it, and you plan what ships next."},
               "purposes": [{"id": k, "label": META[k][0], "role": META[k][1],
                             **({"personal": True, "share": True} if k == "personal" else {}), "sessions": v}
                            for k, v in groups.items()],
               "story": "From building features to planning the next release."}
        up = os.path.join(work, "understanding.json")
        json.dump(und, open(up, "w"))
        for mode in ("vibe", "kalaai"):
            story = os.path.join(work, f"story-{mode}.json")
            run(os.path.join(SCRIPTS, "pick_insights.py"), facts, "--mode", mode, "--understanding", up,
                "--signals", sig, "--out", story)
            run(os.path.join(SCRIPTS, "check_copy.py"), story, "--signals", sig)
            out = os.path.join(DOCS, mode)
            shutil.rmtree(out, ignore_errors=True)
            run(os.path.join(SCRIPTS, "render.py"), story, "--out-dir", out, "--no-images")
            os.remove(os.path.join(out, "caption.txt"))
        print(f"Demo decks written to {DOCS}")
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
