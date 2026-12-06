#!/usr/bin/env python3
"""Write a made-up year of Claude Code logs, for trying Vibe Wrapped without real data.

Reviewers and curious users can run the whole skill on this sample: it has the
same shape as real Claude Code logs (~/.claude/projects) but every session,
title, file name and prompt is invented. The demo person is a product-minded
developer: building features, writing specs, planning, testing, some design
and data work, and a weekend trip as a personal side quest.

Usage: python3 demo_logs.py "<folder>" [--year 2026]
Then:  python3 collect_facts.py --root "<folder>" --year 2026 ...
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import random

PROJECTS = {"shop": "-Users-demo-work-shopfront", "data": "-Users-demo-work-insights",
            "home": "-Users-demo-personal"}

# purpose -> (project, titles, file extensions, commands, lines added range, prompt range)
KINDS = {
    "build": ("shop", ["Checkout API endpoints", "Order history screen", "Cart sync between devices",
                       "Search filters for the catalogue", "Payment retry logic", "Wishlist feature",
                       "Login with magic links", "Notifications service", "Coupon engine refactor",
                       "Admin dashboard tables"],
              [".py", ".ts", ".tsx", ".py", ".ts"], ["git", "npm", "pytest", "python3"], (600, 3200), (12, 60)),
    "docs": ("shop", ["Requirements for loyalty points", "Release notes draft", "API guide for partners",
                      "Spec review for returns flow", "Onboarding doc for new hires"],
             [".md", ".md", ".docx"], ["git"], (150, 700), (8, 30)),
    "plan": ("shop", ["Sprint plan and estimates", "Roadmap review", "Weekly status summary",
                      "Retro notes and actions"], [".md"], [], (20, 120), (5, 18)),
    "test": ("shop", ["Regression test plan", "Fix flaky checkout tests", "Browser tests for signup"],
             [".py", ".ts"], ["pytest", "npx", "git"], (200, 900), (10, 35)),
    "design": ("shop", ["Landing page mockup", "Email template layout", "Icon set for the app"],
               [".html", ".css", ".svg"], ["open"], (150, 800), (8, 25)),
    "data": ("data", ["Signup funnel analysis", "Churn cohort charts", "Sales by region notebook"],
             [".ipynb", ".csv", ".py"], ["python3", "pip"], (100, 600), (8, 30)),
    "personal": ("home", ["Weekend trip itinerary", "Packing list for the trip"], [".md"], [], (10, 60), (4, 12)),
}
# how many sessions of each kind in the year
MIX = {"build": 20, "docs": 7, "plan": 5, "test": 4, "design": 3, "data": 3, "personal": 2}
OPENERS = ["can you", "can we", "let's", "please", "fix", "why does", "add", "make", "ok now", "check",
           "what if", "yes", "show me"]
REST = ["the login flow", "this test", "the chart colours", "it shorter", "the edge cases", "a summary",
        "the error on save", "the spec", "this page", "the numbers"]
MODELS = ["claude-opus-5-5", "claude-opus-5-5", "claude-sonnet-5-5"]


def iso(t):
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def session_days(year, rng, count):
    days = []
    start = dt.date(year, 1, 5)
    span = (dt.date(year, 12, 5) - start).days
    while len(days) < count:
        d = start + dt.timedelta(days=rng.randrange(span))
        if d.weekday() == 6 or (d.weekday() == 5 and rng.random() < 0.7):
            continue  # mostly weekdays
        days.append(d)
    return sorted(days)


def write_session(folder, sid, kind, title, day, rng):
    project, _, exts, cmds, lines, prompts = KINDS[kind]
    tz = dt.timezone(dt.timedelta(hours=5, minutes=30))
    hour = rng.choice([10, 11, 11, 15, 16, 17, 21, 22] if kind != "personal" else [20, 21, 22])
    t = dt.datetime(day.year, day.month, day.day, hour, rng.randrange(60), tzinfo=tz)
    branch = None if kind in ("personal", "plan") else rng.choice(["feature/", "feature/", "fix/"]) + sid[:6]
    out = []

    def rec(**kw):
        kw.setdefault("sessionId", sid)
        kw.setdefault("timestamp", iso(t))
        kw.setdefault("version", "2.4.0")
        if branch:
            kw.setdefault("gitBranch", branch)
        out.append(json.dumps(kw))

    out.append(json.dumps({"type": "custom-title", "sessionId": sid, "customTitle": title}))
    n_prompts = rng.randint(*prompts)
    for i in range(n_prompts):
        text = f"{rng.choice(OPENERS)} {rng.choice(REST)}" + ("?" if rng.random() < 0.35 else "")
        if rng.random() < 0.12:
            text += " thanks"
        rec(type="user", uuid=f"{sid}-u{i}", message={"role": "user", "content": text})
        t += dt.timedelta(seconds=rng.randint(20, 90))
        tools = []
        for j in range(rng.randint(1, 3)):
            tid = f"{sid}-t{i}-{j}"
            r = rng.random()
            if r < 0.45:
                tools.append({"type": "tool_use", "id": tid, "name": rng.choice(["Edit", "Edit", "Write"]),
                              "input": {"file_path": f"/demo/{project}/file{rng.randrange(40)}{rng.choice(exts)}"}})
            elif r < 0.7 and cmds:
                tools.append({"type": "tool_use", "id": tid, "name": "Bash",
                              "input": {"command": f"{rng.choice(cmds)} run"}})
            elif r < 0.85:
                tools.append({"type": "tool_use", "id": tid, "name": "Read",
                              "input": {"file_path": f"/demo/{project}/notes{rng.choice(exts)}"}})
            else:
                tools.append({"type": "tool_use", "id": tid, "name": rng.choice(["WebSearch", "Grep", "Task"]),
                              "input": {}})
        rec(type="assistant", thinkingDurationMs=rng.randint(500, 40000), effort="high",
            message={"id": f"{sid}-m{i}", "model": rng.choice(MODELS), "content": tools,
                     "usage": {"output_tokens": rng.randint(200, 4000),
                               "output_tokens_details": {"thinking_tokens": rng.randint(50, 2500)}}})
        t += dt.timedelta(seconds=rng.randint(30, 240))
        decision = "reject" if rng.random() < 0.01 else "accept"
        rec(type="user", permissionDecision={"decision": decision},
            message={"content": [{"type": "tool_result", "is_error": rng.random() < 0.04}]})
        t += dt.timedelta(seconds=rng.randint(30, 400))
        if rng.random() < 0.02:
            rec(type="system", subtype="compact_boundary")
    if kind == "build" and rng.random() < 0.6:
        rec(type="pr-link", prNumber=rng.randint(10, 400), prRepository="demo/shopfront")
    added = rng.randint(*lines)
    out.append(json.dumps({"type": "cost-state", "sessionId": sid, "totalLinesAdded": added,
                           "totalLinesRemoved": added // rng.randint(4, 12), "totalCostUSD": 0}))
    path = os.path.join(folder, PROJECTS[project])
    os.makedirs(path, exist_ok=True)
    with open(os.path.join(path, f"{sid}.jsonl"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    if kind in ("build", "test") and rng.random() < 0.4:  # a helper agent now and then
        sub = os.path.join(path, sid, "subagents")
        os.makedirs(sub, exist_ok=True)
        with open(os.path.join(sub, "agent-1.jsonl"), "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"type": "user", "sessionId": sid, "isSidechain": True, "timestamp": iso(t),
                                 "message": {"content": "look through the tests"}}) + "\n")


def make(folder, year=2026, seed=7):
    rng = random.Random(seed)
    kinds = [k for k, c in MIX.items() for _ in range(c)]
    rng.shuffle(kinds)
    days = session_days(year, rng, len(kinds))
    used = {}
    for i, (kind, day) in enumerate(zip(kinds, days)):
        titles = KINDS[kind][1]
        title = titles[used.get(kind, 0) % len(titles)]
        used[kind] = used.get(kind, 0) + 1
        sid = f"{rng.getrandbits(32):08x}-demo-{i:04d}"
        write_session(folder, sid, kind, title, day, rng)
    return len(kinds)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("--year", type=int, default=dt.date.today().year)
    a = ap.parse_args(argv)
    folder = os.path.expanduser(a.folder)
    n = make(folder, a.year)
    print(f"Wrote {n} made-up sessions for {a.year} to {folder}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
