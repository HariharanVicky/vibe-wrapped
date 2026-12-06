#!/usr/bin/env python3
"""Step 1 of Vibe Wrapped: read local AI-tool logs and write facts.json.

facts.json holds only numbers and labels (no prompt text, no code). Every
fact has an entry in `how` that says how it was computed, so any number on
a slide can be traced back.

Usage:
  python3 collect_facts.py --out facts.json [--year 2026] [--since 2026-01-01 --until 2026-12-31]
                           [--prompt-style] [--show-projects] [--root ~/.claude/projects]
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from readers import claude_code  # noqa: E402

LANG = {
    ".py": "Python", ".ipynb": "Python", ".ts": "TypeScript", ".tsx": "TypeScript",
    ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".md": "Markdown", ".mdx": "Markdown", ".html": "HTML", ".htm": "HTML",
    ".css": "CSS", ".scss": "CSS", ".java": "Java", ".kt": "Kotlin", ".kts": "Kotlin",
    ".swift": "Swift", ".go": "Go", ".rs": "Rust", ".rb": "Ruby", ".php": "PHP",
    ".cs": "C#", ".cpp": "C++", ".cc": "C++", ".c": "C", ".h": "C", ".sql": "SQL",
    ".sh": "Shell", ".zsh": "Shell", ".yml": "YAML", ".yaml": "YAML", ".json": "JSON",
    ".dart": "Dart", ".vue": "Vue", ".svelte": "Svelte", ".r": "R", ".scala": "Scala",
}
BUILD_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit", "Bash"}
EXPLORE_TOOLS = {"Read", "Grep", "Glob", "WebSearch", "WebFetch"}
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
GAP_MINUTES = 30  # gaps longer than this inside a session count as idle


def work_group(name: str) -> str:
    if name in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        return "Building files"
    if name == "Bash":
        return "Running commands"
    if name in ("Read", "Grep", "Glob"):
        return "Reading code"
    if name in ("WebSearch", "WebFetch"):
        return "Researching the web"
    if "Browser" in name or "chrome" in name.lower() or "playwright" in name.lower():
        return "Checking in browser"
    if name in ("Agent", "Task"):
        return "Helper agents"
    if name.startswith("mcp__") or name in ("Skill", "Artifact"):
        return "Docs, skills and connectors"
    return "Other tools"


def longest_streak(days):
    best = cur = 0
    best_end = None
    prev = None
    for d in sorted(days):
        cur = cur + 1 if prev and (d - prev).days == 1 else 1
        if cur > best:
            best, best_end = cur, d
        prev = d
    return best, best_end


def active_hours(times):
    ts = sorted(times)
    secs = 0.0
    for a, b in zip(ts, ts[1:]):
        g = (b - a).total_seconds()
        if g < GAP_MINUTES * 60:
            secs += g
    return secs / 3600


def pct(a, b):
    return round(100.0 * a / b, 1) if b else 0.0


def build_facts(u, start, end, show_projects=False):
    how = {}
    f = {"tool": u.tool, "period": {"start": str(start) if start else None, "end": str(end) if end else None}}

    # ---------- coverage and rhythm ----------
    ptimes = [t for t, _, _ in u.prompts]
    days = collections.Counter(t.date() for t in ptimes)
    hours = [0] * 24
    week = [0] * 7
    for t in ptimes:
        hours[t.hour] += 1
        week[t.weekday()] += 1
    total = len(ptimes)
    first = min(days) if days else None
    last = max(days) if days else None
    streak, streak_end = longest_streak(days)
    busiest = max(days.items(), key=lambda kv: kv[1]) if days else (None, 0)
    gaps = []
    sd = sorted(days)
    for a, b in zip(sd, sd[1:]):
        gaps.append(((b - a).days - 1, b))
    gap = max(gaps, default=(0, None), key=lambda g: g[0])
    night = sum(hours[h] for h in (22, 23, 0, 1, 2, 3, 4))
    early = sum(hours[h] for h in (5, 6, 7, 8))
    weekend = week[5] + week[6]
    peak_hour = max(range(24), key=lambda h: hours[h]) if total else None
    peak_day = max(range(7), key=lambda d: week[d]) if total else None
    f["coverage"] = {
        "first_day": str(first) if first else None, "last_day": str(last) if last else None,
        "span_days": (last - first).days + 1 if first else 0,
        "active_days": len(days), "prompts": total,
    }
    how["coverage"] = "Typed prompts (not system or helper-agent messages), grouped by local date."
    f["rhythm"] = {
        "hours": hours, "weekdays": week, "weekday_names": WEEKDAYS,
        "daily": {str(k): v for k, v in sorted(days.items())},
        "peak_hour": peak_hour, "peak_hour_prompts": hours[peak_hour] if total else 0,
        "peak_weekday": WEEKDAYS[peak_day] if peak_day is not None else None,
        "peak_weekday_prompts": week[peak_day] if peak_day is not None else 0,
        "zero_weekdays": [WEEKDAYS[i] for i in range(7) if total and week[i] == 0],
        "longest_streak_days": streak, "streak_end": str(streak_end) if streak_end else None,
        "busiest_day": str(busiest[0]) if busiest[0] else None, "busiest_day_prompts": busiest[1],
        "longest_gap_days": gap[0], "comeback_day": str(gap[1]) if gap[1] else None,
        "comeback_prompts": days.get(gap[1], 0) if gap[1] else 0,
        "night_share": pct(night, total), "early_share": pct(early, total),
        "weekend_share": pct(weekend, total),
    }
    how["rhythm"] = "Prompt counts by local hour and weekday. Night = 10 pm–5 am, early = 5–9 am."

    # ---------- sessions ----------
    sess = {s: ts for s, ts in u.session_times.items() if ts}
    durations = {s: active_hours(ts) for s, ts in sess.items()}
    longest = max(durations.items(), key=lambda kv: kv[1], default=(None, 0.0))
    med = statistics.median(durations.values()) if durations else 0.0
    f["sessions"] = {
        "count": len(sess),
        "active_hours_total": round(sum(durations.values()), 1),
        "median_hours": round(med, 2),
        "longest_hours": round(longest[1], 1),
        "longest_date": str(min(sess[longest[0]]).date()) if longest[0] else None,
        "longest_project": (u.session_project.get(longest[0]) if show_projects else None),
        "prompts_per_session_median": statistics.median(
            collections.Counter(s for _, s, _ in u.prompts).values()) if u.prompts else 0,
    }
    how["sessions"] = f"Active time = sum of gaps under {GAP_MINUTES} min between messages in a session."

    # ---------- output ----------
    in_scope = set(sess)
    added = sum(c.get("totalLinesAdded", 0) for s, c in u.session_cost.items() if s in in_scope)
    removed = sum(c.get("totalLinesRemoved", 0) for s, c in u.session_cost.items() if s in in_scope)
    cost = sum(c.get("totalCostUSD", 0) for s, c in u.session_cost.items() if s in in_scope)
    langs = collections.Counter()
    for r in u.tool_uses:
        if r["name"] in ("Edit", "Write", "MultiEdit", "NotebookEdit") and r.get("ext") in LANG:
            langs[LANG[r["ext"]]] += 1
    branches = set().union(*u.branches.values()) if u.branches else set()
    feat = sum(1 for b in branches if b.lower().startswith(("feat", "feature")))
    fix = sum(1 for b in branches if b.lower().startswith(("fix", "bug", "hotfix")))
    f["output"] = {
        "lines_added": int(added), "lines_removed": int(removed),
        "add_per_delete": round(added / removed) if removed else None,
        "pull_requests": len(u.prs),
        "languages": langs.most_common(6),
        "files_touched": sum(langs.values()),
        "feature_branches": feat, "fix_branches": fix,
    }
    how["output"] = ("Lines from Claude Code's per-session totals; languages from file extensions of "
                     "edited files; branches by name prefix (feat/fix).")

    # ---------- collaboration ----------
    decisions = u.approvals + u.rejections
    f["collaboration"] = {
        "approvals": u.approvals, "rejections": u.rejections,
        "approval_rate": pct(u.approvals, decisions) if decisions else None,
        "interrupts": u.interrupts, "tool_errors": u.tool_errors,
        "helper_agents": u.helper_agents, "compactions": u.compactions,
    }
    how["collaboration"] = "Permission decisions, stopped replies, failed tool calls, helper-agent logs, context summaries."

    # ---------- depth ----------
    think_s = sum(u.thinking_ms) / 1000.0
    f["depth"] = {
        "thinking_hours": round(think_s / 3600, 1),
        "longest_think_seconds": round(max(u.thinking_ms, default=0) / 1000),
        "thinking_tokens": sum(r["think_tokens"] for r in u.replies),
        "replies": len(u.replies),
        "output_tokens": sum(r["out"] for r in u.replies),
    }
    how["depth"] = "Thinking time as recorded on each reply."

    # ---------- toolbox ----------
    names = collections.Counter(r["name"] for r in u.tool_uses)
    groups = collections.Counter(work_group(r["name"]) for r in u.tool_uses)
    cmds = collections.Counter(r["cmd"] for r in u.tool_uses if r.get("cmd"))
    skills = collections.Counter(r["skill"] for r in u.tool_uses if r.get("skill"))
    servers = collections.Counter(r["server"] for r in u.tool_uses if r.get("server"))
    build = sum(v for k, v in names.items() if k in BUILD_TOOLS)
    explore = sum(v for k, v in names.items() if k in EXPLORE_TOOLS)
    f["toolbox"] = {
        "tool_calls": sum(names.values()),
        "work_mix": groups.most_common(),
        "top_commands": cmds.most_common(5),
        "skills": skills.most_common(5),
        "connectors": servers.most_common(5),
        "build_share": pct(build, build + explore),
        "browser_checks": groups.get("Checking in browser", 0),
        "updates_seen": len(u.versions),
    }
    how["toolbox"] = "Tool calls Claude made, grouped by kind. App bookkeeping tools are left out."

    # ---------- models ----------
    models = collections.Counter(r["model"] for r in u.replies)
    efforts = collections.Counter(r["effort"] for r in u.replies if r.get("effort"))
    f["models"] = {
        "mix": [(m, pct(c, len(u.replies))) for m, c in models.most_common(4)],
        "effort": efforts.most_common(),
    }

    # ---------- private: never put on a shared slide unless the user asks ----------
    projects = collections.Counter(p for _, _, p in u.prompts)
    f["private"] = {
        "cost_usd": round(cost, 2),
        "projects": projects.most_common(8) if show_projects else
        [(f"Project {chr(65 + i)}", n) for i, (_, n) in enumerate(projects.most_common(8))],
        "top_project_share": pct(projects.most_common(1)[0][1], total) if projects else 0,
    }
    how["private"] = "Cost is Claude Code's own API-price estimate. Project names hidden unless --show-projects."

    # ---------- prompt style (opt-in) ----------
    ps = u.prompt_style
    if ps is not None and ps.count:
        fl = ps.flags
        n = ps.count
        f["prompt_style"] = {
            "prompts": n,
            "median_words": statistics.median(ps.words),
            "median_chars": statistics.median(ps.chars),
            "longest_chars": max(ps.chars),
            "top_openers": sorted(ps.openers.items(), key=lambda kv: -kv[1])[:5],
            "we_share": pct(fl.get("we", 0), n),
            "question_mark_share": pct(fl.get("question_mark", 0), n),
            "please": fl.get("please", 0), "thanks": fl.get("thanks", 0),
            "how": fl.get("how", 0), "why": fl.get("why", 0),
            "ask_mix": {k: pct(fl.get(k, 0), n) for k in ("build", "check", "explain", "fix")},
            "correction_share": pct(fl.get("correction", 0), n),
            "lowercase_share": pct(fl.get("lowercase_start", 0), n),
            "no_end_punct_share": pct(fl.get("no_end_punct", 0), n),
            "big_pastes": fl.get("big_paste", 0),
        }
        how["prompt_style"] = "Opt-in. Counted locally from prompt text; the text itself is never stored."
    f["how"] = how
    f["meta"] = {"files_read": u.files_read, "lines_skipped": u.lines_skipped,
                 "generated": dt.datetime.now().astimezone().isoformat(timespec="seconds")}
    return f


def build_signals(u, show_projects=False):
    """One compact line per session, for Claude to work out what each session was for.

    Holds no prompt text or code. Session titles are included only when the
    user opted in (reader called with titles=True); they are used for
    reasoning and must never appear on a slide.
    """
    per = {}
    labels = {}
    for i, (p, _) in enumerate(collections.Counter(u.session_project.values()).most_common()):
        labels[p] = p if show_projects else f"Project {chr(65 + i) if i < 26 else i}"
    prompts = collections.Counter(s for _, s, _ in u.prompts)
    for sid, ts in u.session_times.items():
        if not ts:
            continue
        per[sid] = {"id": sid[:8], "start": str(min(ts).date()), "end": str(max(ts).date()),
                    "hours": round(active_hours(ts), 2), "prompts": prompts.get(sid, 0),
                    "project": labels.get(u.session_project.get(sid)), "title": u.session_titles.get(sid),
                    "file_types": collections.Counter(), "commands": collections.Counter(),
                    "work": collections.Counter(), "skills": collections.Counter(), "connectors": collections.Counter()}
    for r in u.tool_uses:
        sg = per.get(r["session"])
        if not sg:
            continue
        sg["work"][work_group(r["name"])] += 1
        if r.get("ext") and r["name"] in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
            sg["file_types"][r["ext"]] += 1
        if r.get("cmd"):
            sg["commands"][r["cmd"]] += 1
        if r.get("skill"):
            sg["skills"][r["skill"]] += 1
        if r.get("server"):
            sg["connectors"][r["server"]] += 1
    out = []
    for sid, sg in per.items():
        c = u.session_cost.get(sid, {})
        sg["lines_added"] = int(c.get("totalLinesAdded", 0))
        for key in ("file_types", "commands", "work", "skills", "connectors"):
            sg[key] = dict(sg[key].most_common(5))
        if not sg["title"]:
            sg.pop("title")
        out.append(sg)
    out.sort(key=lambda x: x["start"])
    return {"sessions": out,
            "note": "Per-session signals for working out purposes. Titles are for reasoning only, never for slides."}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="facts.json")
    ap.add_argument("--year", type=int)
    ap.add_argument("--since")
    ap.add_argument("--until")
    ap.add_argument("--root", help="Claude Code projects folder (default ~/.claude/projects)")
    ap.add_argument("--prompt-style", action="store_true", help="opt-in: count prompt-writing patterns locally")
    ap.add_argument("--show-projects", action="store_true", help="keep real project names in facts.json")
    ap.add_argument("--signals", help="also write per-session signals (for the purpose analysis) to this file")
    ap.add_argument("--titles", action="store_true", help="opt-in: include session titles in the signals file")
    a = ap.parse_args(argv)
    year = a.year or (None if (a.since or a.until) else dt.date.today().year)
    start = dt.date.fromisoformat(a.since) if a.since else (dt.date(year, 1, 1) if year else None)
    end = dt.date.fromisoformat(a.until) if a.until else (dt.date(year, 12, 31) if year else None)
    u = claude_code.read(a.root, start, end, prompt_style=a.prompt_style, titles=a.titles)
    facts = build_facts(u, start, end, show_projects=a.show_projects)
    facts["period"]["year"] = year
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(facts, fh, indent=2, default=str)
    if a.signals:
        with open(a.signals, "w", encoding="utf-8") as fh:
            json.dump(build_signals(u, a.show_projects), fh, indent=1)
    c = facts["coverage"]
    print(f"Read {facts['meta']['files_read']} log files: {c['prompts']} prompts on {c['active_days']} days "
          f"({c['first_day']} to {c['last_day']}). Wrote {a.out}")
    if not c["prompts"]:
        print("No Claude Code activity found in this period.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
