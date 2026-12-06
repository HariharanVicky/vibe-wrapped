#!/usr/bin/env python3
"""Step 2 of Vibe Wrapped: turn facts.json into story.json.

story.json lists the slides to draw, in order, with their data and default
text. Each insight is a small function below: it decides whether it applies
to this user, how interesting it is (score 0–100), and what the slide says.
The highest-scoring insights are kept, so every user gets a different deck.

Claude may rewrite any text field in story.json afterwards to make it
fresher; check_copy.py then makes sure no number was invented.

Usage:
  python3 pick_insights.py facts.json --mode vibe|kalaai [--spice gentle|spicy] [--out story.json]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import understanding as und  # noqa: E402

MAX_MIDDLE_VIBE = 9      # slides between persona and summary
MAX_ROAST_SLIDES = 4     # roast slides between roast cover and roast summary
GUIDE_URL = "hariharanvicky.github.io/vibe-wrapped"   # the user guide, where others can make their own


# ---------- helpers ----------
def n(x):
    """1234 -> '1,234'; 7.9 -> '7.9'."""
    if isinstance(x, float) and not x.is_integer():
        return f"{x:,.1f}"
    return f"{int(round(x)):,}"


def k(x):
    """77359 -> '77k', 2395395 -> '2.4M'."""
    if x >= 1_000_000:
        return f"{x / 1_000_000:.1f}M"
    if x >= 10_000:
        return f"{x / 1000:.0f}k"
    return n(x)


FULL_DAY = {"Mon": "Monday", "Tue": "Tuesday", "Wed": "Wednesday", "Thu": "Thursday",
            "Fri": "Friday", "Sat": "Saturday", "Sun": "Sunday"}


def full_day(d):
    return FULL_DAY.get(d, d)


def hour_label(h):
    if h is None:
        return "?"
    if h == 0:
        return "12 am"
    if h == 12:
        return "12 pm"
    return f"{h % 12} {'am' if h < 12 else 'pm'}"


def day_label(iso):
    if not iso:
        return ""
    d = dt.date.fromisoformat(iso)
    return f"{d.day} {d.strftime('%b')}"


def dur(sec):
    m, s = divmod(int(sec), 60)
    return f"{m}m {s:02d}s" if m else f"{s}s"


def covers(f):
    c = f["coverage"]
    a, b = c["first_day"], c["last_day"]
    if not a:
        return ""
    da, db = dt.date.fromisoformat(a), dt.date.fromisoformat(b)
    if da.year == db.year:
        return f"{da.day} {da.strftime('%b')} – {db.day} {db.strftime('%b')} {db.year}"
    return f"{day_label(a)} {da.year} – {day_label(b)} {db.year}"


# ---------- persona ----------
ARCHETYPES = {
    ("builder", "solo"): ("Builder-Operator", "tool", "You don't chat with AI. You put it to work: build, run, check, ship."),
    ("builder", "delegator"): ("Architect-General", "building", "You design the plan and send a squad of agents to build it."),
    ("explorer", "solo"): ("Curious Investigator", "search", "You use AI to read, dig and understand before you touch anything."),
    ("explorer", "delegator"): ("Research Director", "compass", "You send agents out to explore and bring the answers back."),
}


def persona(f, U=None):
    p = _persona(f)
    if U:
        if U["persona_name"]:
            p["name"] = U["persona_name"]
            p["title"] = f"The {p['modifier'] + ' ' if p['modifier'] else ''}{U['persona_name']}"
        if U["persona_line"]:
            p["line"] = U["persona_line"]
        p["icon"] = U["icon"]
        p["profession"] = U["profession"]
    return p


def _persona(f):
    tb, co, rh, se = f["toolbox"], f["collaboration"], f["rhythm"], f["sessions"]
    axis1 = "builder" if tb["build_share"] >= 50 else "explorer"
    per_session = co["helper_agents"] / max(se["count"], 1)
    axis2 = "delegator" if per_session >= 1.5 else "solo"
    name, icon, line = ARCHETYPES[(axis1, axis2)]
    mod = None
    if rh["night_share"] >= 20 or (rh["peak_hour"] is not None and rh["peak_hour"] >= 18):
        mod = "Night-Owl"
    elif rh["early_share"] >= 15 or (rh["peak_hour"] is not None and rh["peak_hour"] <= 8):
        mod = "Early-Bird"
    elif rh["weekend_share"] >= 30:
        mod = "Weekend"
    elif se["longest_hours"] >= 8:
        mod = "Marathon"
    title = f"The {mod + ' ' if mod else ''}{name}"
    # Roast twin
    rate = co["approval_rate"] or 0
    if rate >= 99:
        first = "Yes-Man"
    elif co["interrupts"] >= 30:
        first = "Rage-Stopper"
    elif (f["output"]["add_per_delete"] or 0) >= 15:
        first = "Never-Delete"
    else:
        first = "Chaos"
    second = "Marathoner" if se["longest_hours"] >= 8 else ("Night Shifter" if mod == "Night-Owl" else name.split("-")[-1])
    return {
        "title": title, "name": name, "modifier": mod, "icon": icon, "line": line,
        "x": "solo" if axis2 == "solo" else "delegator", "y": axis1,
        "build_share": tb["build_share"], "agents_per_session": round(per_session, 1),
        "roast_title": f"The {first} {second}",
    }


# ---------- vibe insights: each returns (score, slide) or None ----------
def ins_day_one(f):
    c, r = f["coverage"], f["rhythm"]
    if c["active_days"] < 3:
        return None
    return 70, {"type": "day_one", "category": "rhythm",
                "kicker": "Day one", "headline": f"It all began on {day_label(c['first_day'])}.",
                "line": "Every square is a day. The brighter it is, the more you asked.",
                "data": {"daily": r["daily"], "first": c["first_day"], "last": c["last_day"]},
                "tiles": [[n(c["active_days"]), "active days"], [n(r["longest_streak_days"]), "day streak"],
                          [n(r["busiest_day_prompts"]), f"prompts on {day_label(r['busiest_day'])}, your biggest day"]]}


def ins_rhythm(f):
    r = f["rhythm"]
    if not f["coverage"]["prompts"]:
        return None
    share = 100 * r["peak_hour_prompts"] / max(f["coverage"]["prompts"], 1)
    zero = r["zero_weekdays"]
    tail = f"{full_day(zero[0])}s are sacred." if zero else f"Quietest day: {full_day(min(zip(r['weekdays'], r['weekday_names']))[1])}."
    return 60 + min(share * 2, 30), {
        "type": "rhythm", "category": "rhythm", "kicker": "Your rhythm",
        "big": hour_label(r["peak_hour"]),
        "line": f"is your power hour. {n(r['peak_hour_prompts'])} prompts at that hour.",
        "headline": f"{full_day(r['peak_weekday'])}s are yours.", "headline2": tail,
        "data": {"hours": r["hours"], "weekdays": r["weekdays"], "names": r["weekday_names"]}}


def ins_built(f):
    o = f["output"]
    if o["lines_added"] < 200:
        return None
    pages = round(o["lines_added"] / 50)
    tail = (f"For every line you deleted, you added {o['add_per_delete']}. Only {n(o['lines_removed'])} removed."
            if o["add_per_delete"] else "You haven't deleted a single line. Bold.")
    return 55 + min(o["lines_added"] / 2000, 40), {
        "type": "built", "category": "output", "kicker": "What you built",
        "big": n(o["lines_added"]), "headline": "lines written with Claude",
        "line": f"That's about {n(pages)} book pages of code.",
        "line2": tail, "data": {"added": o["lines_added"], "removed": o["lines_removed"]}}


def ins_languages(f):
    langs = f["output"]["languages"]
    if len(langs) < 2:
        return None
    top = langs[0][0]
    return 50 + min(len(langs) * 5, 25), {
        "type": "languages", "category": "output", "kicker": "Your languages",
        "headline": f"You spoke {top}, fluently.",
        "line": f"{n(f['output']['files_touched'])} file edits across {len(langs)} languages. "
                f"{langs[1][0]} was your second language.",
        "data": {"langs": langs[:5]}}


def ins_thinking(f):
    d = f["depth"]
    if d["thinking_hours"] < 0.5:
        return None
    return 55 + min(d["thinking_hours"] * 3, 35), {
        "type": "thinking", "category": "depth", "kicker": "Deep thinking",
        "headline": "Claude spent", "big": f"{d['thinking_hours']}h", "headline2": "thinking for you.",
        "tiles": [[dur(d["longest_think_seconds"]), "longest single think"], [k(d["thinking_tokens"]), "thinking tokens"]]}


def ins_marathon(f):
    s = f["sessions"]
    if s["longest_hours"] < 2 or not s["median_hours"]:
        return None
    ratio = s["longest_hours"] / max(s["median_hours"], 0.1)
    return 50 + min(ratio * 3, 45), {
        "type": "marathon", "category": "depth", "kicker": "The marathon",
        "big": f"{s['longest_hours']}h", "headline": f"in one session. {day_label(s['longest_date'])}. Legendary.",
        "data": {"typical": s["median_hours"], "longest": s["longest_hours"], "times": round(ratio)},
        "tiles": [[n(s["count"]), "sessions this year"], [n(f["collaboration"]["compactions"]),
                  "times the chat got so long Claude had to summarise it"]]}


def ins_asking(f):
    p = f.get("prompt_style")
    if not p or p["prompts"] < 30 or not p["top_openers"]:
        return None
    w, c = p["top_openers"][0]
    return 75, {"type": "asking", "category": "style", "kicker": "How you ask",
                "headline": "Your favourite word was", "word": w,
                "line": f"{n(c)} prompts started with it.",
                "data": {"openers": p["top_openers"][:5]},
                "tiles": [[n(p["median_words"]), "words per prompt. Tweet-sized asks."],
                          [f"{n(p['we_share'])}%", 'of prompts say "we". Claude is your teammate.']]}


def ins_work_mix(f):
    mix = f["toolbox"]["work_mix"]
    if f["toolbox"]["tool_calls"] < 50:
        return None
    top = mix[0][0].lower()
    total = sum(v for _, v in mix)
    return 55, {"type": "work_mix", "category": "toolbox", "kicker": "Your work mix",
                "headline": f"You mostly asked Claude to keep {top}.",
                "data": {"mix": mix[:5], "top_share": round(100 * mix[0][1] / total)}}


def ins_trust(f):
    c, o = f["collaboration"], f["output"]
    if c["approval_rate"] is None or c["approvals"] < 30:
        return None
    return 50 + (20 if c["approval_rate"] >= 99 else 0), {
        "type": "trust", "category": "collaboration", "kicker": "Trust and ship",
        "big": f"{c['approval_rate']}%", "line": f"You approved {n(c['approvals'])} of Claude's actions "
                                                   f"and said no only {n(c['rejections'])} times.",
        "data": {"rate": c["approval_rate"]},
        "tiles": [[n(o["pull_requests"]), "pull requests opened from AI sessions"],
                  [n(c["helper_agents"]), "helper agents sent off to work in parallel"],
                  [n(c["tool_errors"]), "bumps Claude hit and worked around"],
                  [n(c["interrupts"]), "times you hit stop mid-reply"]]}


def ins_night_owl(f):
    r = f["rhythm"]
    if r["night_share"] < 15:
        return None
    return 60 + r["night_share"], {"type": "big_stat", "category": "rhythm", "theme": "night",
                                   "kicker": "Night owl", "big": f"{n(r['night_share'])}%",
                                   "headline": "of your prompts came after 10 pm.",
                                   "line": "The bugs come out at night. So do you."}


def ins_early_bird(f):
    r = f["rhythm"]
    if r["early_share"] < 15:
        return None
    return 60 + r["early_share"], {"type": "big_stat", "category": "rhythm", "theme": "sunrise",
                                   "kicker": "Early bird", "big": f"{n(r['early_share'])}%",
                                   "headline": "of your prompts came before 9 am.",
                                   "line": "Coffee, then commits."}


def ins_comeback(f):
    r = f["rhythm"]
    if r["longest_gap_days"] < 4 or r["comeback_prompts"] < 10:
        return None
    return 45 + r["longest_gap_days"], {"type": "big_stat", "category": "rhythm", "theme": "comeback",
                                        "kicker": "The comeback", "big": f"{r['longest_gap_days']} days",
                                        "headline": "away from Claude.",
                                        "line": f"Then on {day_label(r['comeback_day'])} you came back with "
                                                f"{n(r['comeback_prompts'])} prompts."}


def ins_delegator(f):
    c = f["collaboration"]
    if c["helper_agents"] < 15:
        return None
    return 50 + min(c["helper_agents"] / 3, 40), {
        "type": "big_stat", "category": "collaboration", "theme": "squad",
        "kicker": "Your AI squad", "big": n(c["helper_agents"]),
        "headline": "helper agents sent out to work in parallel.",
        "line": "You don't wait for answers. You delegate."}


def ins_branches(f):
    o = f["output"]
    total = o["feature_branches"] + o["fix_branches"]
    if total < 5:
        return None
    feat = round(100 * o["feature_branches"] / total)
    label = "Feature builder" if feat >= 60 else ("Firefighter" if feat <= 40 else "Builder and firefighter")
    return 45, {"type": "big_stat", "category": "output", "theme": "branches", "kicker": "Builder or firefighter?",
                "big": f"{feat}%", "headline": f"of your branches were new features. {label}.",
                "line": f"{n(o['feature_branches'])} feature branches, {n(o['fix_branches'])} fix branches."}


# ---------- purpose insights (need Claude's reading of the sessions, see understanding.py) ----------
def ins_purpose_mix(f, U):
    ps = [p for p in U["purposes"] if p["share"] >= 1][:5]
    if len(ps) < 2:
        return None
    top = ps[0]
    return 92, {"type": "purpose_mix", "category": "purpose", "ai_read": True, "kicker": "What you used AI for",
                "headline": f"You used Claude for {sum(1 for p in U['purposes'] if p['id'] != 'other' and p['share'] >= 1)} kinds of work.",
                "line": f"Most of all: {top['label'].lower()}, {top['share']}% of your Claude time.",
                "data": {"mix": [[p["label"], p["share"]] for p in ps]}}


def ins_roles(f, U):
    roles = U["roles"]
    if len(roles) < 2:
        return None
    return 86, {"type": "roles", "category": "purpose", "ai_read": True, "kicker": "Claude's job titles",
                "big": n(len(roles)), "headline": f"This year you hired Claude as {len(roles)} people.",
                "data": {"roles": [[r, sh] for r, sh in roles[:5]]}}


def ins_chapters(f, U):
    ch = U["chapters"]
    if len(ch) < 2:
        return None
    return 80, {"type": "chapters", "category": "purpose", "ai_read": True, "kicker": "Your year in chapters",
                "headline": U["story"] or "Every month had a different main job.",
                "data": {"chapters": ch[:6]}}


def ins_focus(f, U):
    t = U["top"]
    if t["sessions"] < 2:
        return None
    tiles = [[f"{t['hours']}h", "with Claude"], [n(t["sessions"]), "sessions"]]
    fp = und.file_phrase(t["file_types"])
    if fp:
        tiles.append([n(fp[0]), fp[1]])
    if t["lines_added"] >= 100:
        tiles.append([n(t["lines_added"]), "lines added"])
    return 76, {"type": "focus", "category": "purpose", "ai_read": True, "kicker": f"Deep dive · {t['label']}",
                "big": f"{t['share']}%", "headline": f"of your Claude time went into {t['label'].lower()}.",
                "line": f"Claude's main job for you: {t['role'].lower()}.", "tiles": tiles[:4]}


def ins_side_quest(f, U):
    sq = U["side_quest"]
    if not sq:
        return None
    return 78, {"type": "side_quest", "category": "purpose", "ai_read": True, "kicker": "Side quest",
                "headline": "Not everything was work.",
                "big": sq["label"], "line": f"Claude was also your {sq['role'].lower()}.",
                "tiles": [[f"{sq['hours']}h", "on it"], [n(sq["sessions"]), "sessions"]]}


PURPOSE_INSIGHTS = [ins_purpose_mix, ins_roles, ins_chapters, ins_focus, ins_side_quest]


VIBE_INSIGHTS = [ins_day_one, ins_rhythm, ins_built, ins_languages, ins_thinking, ins_marathon,
                 ins_asking, ins_work_mix, ins_trust, ins_night_owl, ins_early_bird, ins_comeback,
                 ins_delegator, ins_branches]
ORDER = ["day_one", "persona", "purpose_mix", "roles", "chapters", "focus", "rhythm", "big_stat:night",
         "big_stat:sunrise", "big_stat:comeback",
         "built", "languages", "big_stat:branches", "thinking", "marathon", "asking", "work_mix",
         "big_stat:squad", "trust"]


# ---------- Kalaai Mode roast lines ----------
def roasts(f):
    """Each roast: (score, dict). Gentle and spicy wording for every line."""
    o, c, r, s, tb = f["output"], f["collaboration"], f["rhythm"], f["sessions"], f["toolbox"]
    p = f.get("prompt_style") or {}
    out = []
    if o["add_per_delete"] and o["add_per_delete"] >= 5:
        out.append((90, {"id": "delete_key", "type": "roast_compare", "kicker": "The delete key",
                         "a": [n(o["lines_added"]), "added"], "b": [n(o["lines_removed"]), "deleted"],
                         "ratio": o["lines_removed"] / max(o["lines_added"], 1),
                         "short": f"Added {n(o['lines_added'])} lines, deleted {n(o['lines_removed'])}.",
                         "gentle": "Your delete key is feeling a little left out.",
                         "spicy": "Your delete key is in witness protection.",
                         "sub": f"For every line you deleted, you wrote {o['add_per_delete']} more. Bold strategy."}))
    if (c["approval_rate"] or 0) >= 98 and c["approvals"] >= 100:
        out.append((85, {"id": "yes_man", "type": "roast_stat", "kicker": "Trust issues? Never heard of them",
                         "big": f"{n(c['approvals'])} yes", "short": f"{n(c['approvals'])} yes, {n(c['rejections'])} no.",
                         "gentle": "Claude appreciates the trust. Maybe read one or two?",
                         "spicy": "Claude has your car keys now.",
                         "sub": f"And only {n(c['rejections'])} times did you say no."}))
    if p and p.get("please", 0) >= 5 and p.get("please", 0) >= 3 * max(p.get("thanks", 0), 1):
        out.append((88, {"id": "manners", "type": "roast_compare", "kicker": "Manners",
                         "a": [n(p["please"]), "please"], "b": [n(p["thanks"]), "thank you"],
                         "ratio": p["thanks"] / max(p["please"], 1),
                         "short": f'"Please" {n(p["please"])} times, "thank you" {n(p["thanks"])}.',
                         "gentle": "Claude would love a thank-you once in a while.",
                         "spicy": "Claude is starting a union.",
                         "sub": f"{n(p['please'])} pleases, {n(p['thanks'])} thank-yous. You ask nicely, then ghost."}))
    if tb["top_commands"]:
        cmd, cnt = tb["top_commands"][0]
        out.append((60, {"id": "top_command", "type": "roast_terminal", "kicker": "Lost and found",
                         "cmd": cmd, "big": f"{n(cnt)}×",
                         "short": f"Claude's #1 command for you: {cmd}, {n(cnt)} times.",
                         "gentle": f"{cmd}, {cmd}, {cmd}. Consistency is a virtue.",
                         "spicy": f"{n(cnt)} runs of {cmd}. At this point it's a personality."}))
    if r["zero_weekdays"] and r["peak_weekday_prompts"] >= 50:
        z = r["zero_weekdays"][0]
        out.append((70, {"id": "ghost_day", "type": "roast_stat", "kicker": f"{full_day(z)} ghost",
                         "big": "0", "short": f"Zero {full_day(z)} sessions. {full_day(r['peak_weekday'])}? {n(r['peak_weekday_prompts'])} prompts.",
                         "gentle": f"{full_day(z)}s off, {full_day(r['peak_weekday'])}s all in. Balanced, sort of.",
                         "spicy": f"{full_day(r['peak_weekday'])} you is unhinged.",
                         "sub": f"Zero {full_day(z)} sessions. {full_day(r['peak_weekday'])}: {n(r['peak_weekday_prompts'])} prompts."}))
    if s["longest_hours"] >= 6:
        out.append((80, {"id": "marathon", "type": "roast_stat", "kicker": "The chair",
                         "big": f"{s['longest_hours']}h", "short": f"{s['longest_hours']} hours in one session.",
                         "gentle": "Remember to stretch. Claude worries.",
                         "spicy": "Your chair is now part of your skeleton."}))
    if p and p.get("lowercase_share", 0) >= 70 and p.get("no_end_punct_share", 0) >= 70:
        out.append((72, {"id": "grammar", "type": "roast_stat", "kicker": "Typing style",
                         "big": f"{n(p['lowercase_share'])}%",
                         "short": f"{n(p['lowercase_share'])}% lowercase, {n(p['no_end_punct_share'])}% no full stop.",
                         "gentle": "Speed over grammar. Very efficient.",
                         "spicy": "Your English teacher felt that."}))
    if p and p.get("top_openers") and p["top_openers"][0][0] in ("can", "could"):
        w, cnt = p["top_openers"][0]
        out.append((66, {"id": "can", "type": "roast_stat", "kicker": "The magic word",
                         "big": f'"{w}"', "short": f'{n(cnt)} prompts start with "{w}".',
                         "gentle": "Yes, Claude can. Always could.",
                         "spicy": "Yes, Claude can. It has been able to the whole time."}))
    if c["interrupts"] >= 10:
        out.append((62, {"id": "rage_stop", "type": "roast_stat", "kicker": "Rage stop",
                         "big": n(c["interrupts"]), "short": f"You hit stop {n(c['interrupts'])} times mid-reply.",
                         "gentle": "Sometimes you just know.",
                         "spicy": "Claude still remembers every one."}))
    if c["compactions"] >= 5:
        out.append((58, {"id": "memory", "type": "roast_stat", "kicker": "Memory loss",
                         "big": n(c["compactions"]), "short": f"The chat got summarised {n(c['compactions'])} times.",
                         "gentle": "Long talks. Claude took notes.",
                         "spicy": "You talked so long Claude needed a nap."}))
    eff = dict(f["models"]["effort"])
    if eff and eff.get("medium", 0) >= 0.9 * sum(eff.values()) and sum(eff.values()) > 100:
        out.append((55, {"id": "medium", "type": "roast_stat", "kicker": "Medium effort",
                         "big": n(eff["medium"]), "short": f"{n(eff['medium'])} replies on medium effort.",
                         "gentle": "Medium effort, maximum output.",
                         "spicy": "You asked for 'good enough' and got 'good enough'."}))
    if p and p.get("longest_chars", 0) >= 5000:
        out.append((64, {"id": "novella", "type": "roast_stat", "kicker": "The great paste",
                         "big": n(p["longest_chars"]), "short": f"A {n(p['longest_chars'])}-character prompt.",
                         "gentle": "You really like context.",
                         "spicy": "That's not a prompt. That's a novella."}))
    return sorted(out, key=lambda x: -x[0])


def purpose_roasts(U):
    out = []
    sq = U["side_quest"]
    if sq:
        out.append((84, {"id": "side_quest", "type": "roast_stat", "kicker": "Side quest",
                         "big": f"{sq['hours']}h", "short": f"{sq['hours']}h of {sq['label'].lower()} with a coding AI.",
                         "gentle": "Claude enjoyed the change of scenery.",
                         "spicy": f"Claude signed up to write code. You made it your {sq['role'].lower()}."}))
    docs = next((p for p in U["purposes"] if p["id"] in ("docs", "plan", "content")), None)
    if docs and docs["share"] >= 25:
        out.append((76, {"id": "docs_heavy", "type": "roast_stat", "kicker": "Markdown machine",
                         "big": f"{docs['share']}%", "short": f"{docs['share']}% of your Claude time: {docs['label'].lower()}.",
                         "gentle": "Claude writes a lovely spec, to be fair.",
                         "spicy": "You bought a sports car to deliver letters."}))
    build = next((p for p in U["purposes"] if p["id"] in ("build", "ai")), None)
    if build and build["share"] >= 60:
        out.append((66, {"id": "all_build", "type": "roast_stat", "kicker": "All build, no talk",
                         "big": f"{build['share']}%", "short": f"{build['share']}% building, barely any planning.",
                         "gentle": "Ship first, explain later. Respect.",
                         "spicy": "Requirements? Never met them."}))
    if len(U["roles"]) >= 4:
        out.append((70, {"id": "many_hats", "type": "roast_stat", "kicker": "Too many hats",
                         "big": n(len(U["roles"])), "short": f"You made Claude do {len(U['roles'])} different jobs.",
                         "gentle": "Claude loves variety. Mostly.",
                         "spicy": "Claude would like to discuss its job description with HR."}))
    return out


def build_story(f, mode="vibe", spice="spicy", U=None):
    per = persona(f, U)
    cov = covers(f)
    c = f["coverage"]
    slides = []
    if mode == "vibe":
        picked = [r for r in (fn(f) for fn in VIBE_INSIGHTS) if r]
        if U:
            picked += [r for r in (fn(f, U) for fn in PURPOSE_INSIGHTS) if r]
            boosts = U["boosts"]
            picked = [(sc + boosts.get(sl["category"], 0), sl) for sc, sl in picked]
        picked.sort(key=lambda x: -x[0])
        keep, cats = [], {}
        limit = MAX_MIDDLE_VIBE + (2 if U else 0)
        for score, sl in picked:
            # at most 2 slides per category (4 for purpose cards) so the deck stays varied
            if cats.get(sl["category"], 0) >= (5 if sl["category"] == "purpose" else 2):
                continue
            cats[sl["category"]] = cats.get(sl["category"], 0) + 1
            sl["score"] = round(score)
            keep.append(sl)
            if len(keep) >= limit:
                break
        keep.append({"type": "persona", "kicker": "Your AI persona", "score": 100})
        def slot(s):
            t = s["type"] + (":" + s["theme"] if s.get("theme") else "")
            return ORDER.index(t) if t in ORDER else 99
        keep.sort(key=slot)
        slides.append({"type": "cover", "headline": "vibe wrapped.",
                       "line": f"{n(f['sessions']['count'])} sessions. {n(c['prompts'])} prompts. One very busy "
                               f"partnership. Swipe to see how you really work with AI."})
        slides.extend(keep)
        lang = f["output"]["languages"][0][0] if f["output"]["languages"] else None
        tiles = [[n(f["output"]["lines_added"]), "lines built with AI"],
                 [hour_label(f["rhythm"]["peak_hour"]), "power hour"],
                 [f"{f['depth']['thinking_hours']}h", "Claude thinking for me"],
                 [f"{f['sessions']['longest_hours']}h", "longest session"]]
        if U:
            tiles.append([f"{U['top']['share']}%", U["top"]["label"].lower()])
        else:
            tiles.append([lang, "top language"] if lang else [n(f["coverage"]["active_days"]), "active days"])
        tiles.append([n(f["output"]["pull_requests"]), "pull requests shipped"] if f["output"]["pull_requests"]
                     else [n(f["collaboration"]["helper_agents"]), "helper agents"])
        slides.append({"type": "summary", "kicker": "My Vibe Wrapped · Vibe Mode", "tiles": tiles,
                       "quote": "Short asks, big builds." if (f.get("prompt_style") or {}).get("median_words", 99) < 20
                       else "Big asks, big builds."})
    else:
        rs = sorted(roasts(f) + (purpose_roasts(U) if U else []), key=lambda x: -x[0])
        slides.append({"type": "roast_cover", "headline": "your AI year, roasted.",
                       "line": "We read the data. Claude has notes. Swipe at your own risk."})
        for score, r in rs[:MAX_ROAST_SLIDES]:
            r["line"] = r[spice]
            r["score"] = score
            slides.append(r)
        slides.append({"type": "roast_summary", "kicker": "My Vibe Wrapped · Kalaai Mode",
                       "lines": [[r["short"], r[spice]] for _, r in rs[:4]],
                       "quote": None})
    slides.append({"type": "try_it", "kicker": "Your turn",
                   "headline": "Make your own Vibe Wrapped.",
                   "line": "Free. Runs on your own machine with Claude Code. Nothing is uploaded.",
                   "link": GUIDE_URL})
    for i, sl in enumerate(slides):
        sl["index"] = i
    if U and mode == "vibe":
        side = [sl for sl in slides if sl["type"] == "side_quest"]
        if side:  # side quest just before the summary
            slides.remove(side[0])
            at = next(k for k, sl in enumerate(slides) if sl["type"] == "summary")
            slides.insert(at, side[0])
        for i, sl in enumerate(slides):
            sl["index"] = i
    caption = make_caption(f, per, mode, slides, U)
    allowed = set(numbers_in(facts_text(f)))
    for sl in slides:
        allowed.update(numbers_in(json.dumps(sl, ensure_ascii=False)))
    allowed.update(numbers_in(caption))
    words = {w for w in re.findall(r"[A-Za-z][A-Za-z0-9]*", facts_text(f)) if w[:1].isupper()}
    return {"allowed_numbers": sorted(allowed), "allowed_words": sorted(words), "guide": GUIDE_URL,
            "mode": mode, "spice": spice, "covers": cov, "year": f["period"].get("year"),
            "persona": per, "slides": slides, "caption": caption,
            "understanding": ({"profession": U["profession"], "purposes": U["purposes"], "roles": U["roles"]}
                              if U else None),
            "facts_digest": {"prompts": c["prompts"], "active_days": c["active_days"]}}


NUM_RE = None


def numbers_in(text):
    """Number-like tokens, normalised (commas dropped): '77,359' -> '77359', '7.9h' -> '7.9h'."""
    import re
    global NUM_RE
    NUM_RE = NUM_RE or re.compile(r"\d[\d,]*(?:\.\d+)?\s?(?:k|M|h|%|×|x|s)?")
    return [t.replace(",", "").replace(" ", "") for t in NUM_RE.findall(text)]


def facts_text(f):
    """Every fact value written the ways a slide might write it."""
    parts = []

    def walk(v):
        if isinstance(v, bool) or v is None:
            return
        if isinstance(v, (int, float)):
            parts.extend([n(v), k(v), f"{v}", f"{v}%", f"{v}h", f"{round(v)}"])
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, (list, tuple)):
            for x in v:
                walk(x)
        elif isinstance(v, str):
            parts.append(v)
    walk({kk: vv for kk, vv in f.items() if kk not in ("how", "meta")})
    return " ".join(parts)


def soft_lower(t):
    """Lowercase the first letter unless it starts an acronym: 'AI engineer' stays, 'Developer' -> 'developer'."""
    return t if t[:2].isupper() else t[:1].lower() + t[1:]


def make_caption(f, per, mode, slides, U=None):
    """A LinkedIn caption: hook, a few measured points, a question for comments, hashtags.
    Claude may rewrite it in the user's tone (SKILL.md step 5); check_copy still checks every number."""
    year = f["period"].get("year") or ""
    me = per["title"].replace("The ", "the ", 1)
    tags = "#VibeWrapped #ClaudeCode #AI #BuildInPublic"
    if mode == "vibe":
        points = []
        if U:
            mix = ", ".join(f"{p['share']}% {soft_lower(p['label'])}" for p in U["purposes"][:3] if p["id"] != "other")
            points.append(f"→ Where my AI hours went: {mix}")
        if f["output"].get("lines_added"):
            points.append(f"→ {n(f['output']['lines_added'])} lines built together")
        points.append(f"→ Power hour: {hour_label(f['rhythm']['peak_hour'])}")
        if U and len(U["roles"]) >= 2:
            points.append(f"→ I hired Claude as {len(U['roles'])} people: "
                          f"{', '.join(soft_lower(r) for r, _ in U['roles'])}")
        return (f"{year}, wrapped. 🛠\n\n"
                f"I asked Claude to look back at our year together. Its verdict: I'm {me}. Fair.\n\n"
                + "\n".join(points) +
                "\n\nWhat would your AI job title be? 👇\n\n"
                f"Make your own (free, runs on your machine): {GUIDE_URL}\n{tags}")
    burn = ""
    last = next((sl for sl in slides if sl.get("type") == "roast_summary"), {})
    if last.get("lines"):
        burn = f"→ {last['lines'][0][1]}\n"
    return (f"I let Claude roast my {year}. It did not hold back. 🔥\n\n"
            f"Verdict: {per['roast_title']}.\n{burn}\n"
            "Would you survive yours? 👇\n\n"
            f"Get roasted yourself (free, runs on your machine): {GUIDE_URL}\n#VibeWrapped #KalaaiMode #ClaudeCode #AI")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("facts")
    ap.add_argument("--mode", choices=["vibe", "kalaai"], default="vibe")
    ap.add_argument("--spice", choices=["gentle", "spicy"], default="spicy")
    ap.add_argument("--out", default="story.json")
    ap.add_argument("--understanding", help="Claude's understanding.json (needs --signals)")
    ap.add_argument("--signals", help="signals.json from collect_facts.py")
    ap.add_argument("--summary", action="store_true",
                    help="only print the measured purpose mix, to confirm with the user")
    a = ap.parse_args(argv)
    f = json.load(open(a.facts, encoding="utf-8"))
    U = None
    if a.understanding:
        if not a.signals:
            ap.error("--understanding needs --signals")
        try:
            U, _ = und.load(a.understanding, a.signals)
        except und.UnderstandingError as e:
            print(f"understanding.json problem: {e}", file=sys.stderr)
            return 1
    if a.summary:
        if not U:
            ap.error("--summary needs --understanding and --signals")
        print(f"Suggested profession: {U['profession']}" + (f" ({U['profession_why']})" if U["profession_why"] else ""))
        for p in U["purposes"]:
            print(f"  {p['share']:>3}%  {p['label']}  ({p['sessions']} sessions, {p['hours']}h) as {p['role']}")
        if U["side_quest"]:
            print(f"Side quest (shared, you said yes): {U['side_quest']['label']}")
        for h in U.get("hidden", []):
            print(f"Kept off the slides (counted as Other work): {h}")
        print("Chapters: " + " -> ".join(f"{c['from']}{'' if c['from'] == c['to'] else '-' + c['to']}: {c['label']}"
                                         for c in U["chapters"]))
        return 0
    story = build_story(f, a.mode, a.spice, U)
    json.dump(story, open(a.out, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(f"{a.mode} story: {len(story['slides'])} slides -> {a.out}")
    for sl in story["slides"]:
        print(f"  {sl['index'] + 1:>2}. {sl['type']:<15} {sl.get('kicker', '')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
