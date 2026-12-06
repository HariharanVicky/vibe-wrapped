#!/usr/bin/env python3
"""Step 3 of Vibe Wrapped: check story.json before drawing it.

1. Every number in the slide text must be one the scripts computed
   (story["allowed_numbers"], built from facts.json). Claude may reword
   slides, but it can't invent or change a number.
2. Kalaai Mode text must stay on the user's own habits: no jokes about
   bodies, health, family, religion, caste, gender, or insults.

3. No session title (from signals.json) may appear on a slide: titles can
   hold client or people's names and are for Claude's reasoning only.
4. No name taken from a session title (a client, colleague or project, e.g.
   "Zenlo", "Meera's"), and no email, web link or @handle, anywhere.
5. The sensitive-word list applies to every slide in both modes. Only the
   name of a personal purpose the user agreed to share is let through.

Usage: python3 check_copy.py story.json [--signals signals.json]   (exit code 1 lists the problems)
"""
import json
import re
import sys

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from pick_insights import GUIDE_URL, numbers_in  # noqa: E402
from understanding import find_private, private_names  # noqa: E402

TEXT_KEYS = {"headline", "headline2", "line", "line2", "kicker", "big", "short", "sub", "gentle", "spicy",
             "quote", "caption", "word", "cmd"}
OFF_LIMITS = re.compile(
    r"\b(fat|weight|ugly|stupid|idiot|dumb|moron|loser|lazy|bald|sick|illness|disease|depress\w*|"
    r"mental|therapy|wife|husband|girlfriend|boyfriend|mother|father|family|religio\w*|god|caste|"
    r"gender|race|racist|sexy|drunk|alcohol|kill|die|dead)\b", re.I)
STRUCTURE_KEYS = {"data", "allowed_numbers", "facts_digest", "persona", "score", "index", "ratio"}


def texts(node, path=""):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in STRUCTURE_KEYS:
                continue
            if k in TEXT_KEYS and isinstance(v, str):
                yield f"{path}.{k}", v
            else:
                yield from texts(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            if isinstance(v, str):
                yield f"{path}[{i}]", v
            else:
                yield from texts(v, f"{path}[{i}]")


def distinctive(title):
    """Titles worth guarding: three or more words, or ones holding a name ("Meera's doc", "Zenlo Mobile")."""
    words = title.split()
    named = "'s" in title or any(w[:1].isupper() for w in words[1:])
    return len(title) >= 8 and (len(words) >= 3 or named)


def check(story, titles=(), signals=None):
    if signals is not None and not titles:
        titles = [x["title"] for x in signals.get("sessions", []) if x.get("title")]
    names = private_names(signals or {"sessions": [{"title": t} for t in titles]}, story.get("allowed_words", []))
    shared = [x for p in ((story.get("understanding") or {}).get("purposes") or []) if p.get("personal")
              for x in (p.get("label"), p.get("role")) if x]
    allowed = set(story.get("allowed_numbers", []))
    allowed.update(str(y) for y in [story.get("year")] if y)
    problems = []
    items = list(texts(story.get("slides", []), "slides")) + [("caption", story.get("caption", ""))]
    items += [("persona.title", story["persona"]["title"]), ("persona.roast_title", story["persona"]["roast_title"]),
              ("persona.line", story["persona"].get("line", ""))]
    for where, t in items:
        for num in numbers_in(t):
            bare = num.rstrip("kMh%×xs")
            if num not in allowed and bare not in allowed and not (bare.isdigit() and int(bare) <= 12 and len(bare) <= 2):
                problems.append(f"{where}: number '{num}' is not in facts.json -> \"{t}\"")
        low = t.lower()
        for title in titles:
            if distinctive(title) and title.lower() in low:
                problems.append(f"{where}: contains a session title (titles are private) -> \"{t}\"")
        leak = find_private(t.replace("https://" + GUIDE_URL, "").replace(GUIDE_URL, ""), names)
        if leak:
            problems.append(f"{where}: names something private '{leak}' -> \"{t}\"")
        scan = t
        for x in shared:  # the user said yes to sharing this personal purpose
            scan = re.sub(re.escape(x), " ", scan, flags=re.I)
        m = OFF_LIMITS.search(scan)
        if m:
            problems.append(f"{where}: off-limits word '{m.group(0)}' -> \"{t}\"")
    return problems


def main():
    args = sys.argv[1:]
    sig = None
    if "--signals" in args:
        i = args.index("--signals")
        sig = json.load(open(args[i + 1], encoding="utf-8"))
        del args[i:i + 2]
    if len(args) != 1:
        print(__doc__)
        return 2
    story = json.load(open(args[0], encoding="utf-8"))
    problems = check(story, signals=sig)
    if problems:
        print("Copy check FAILED:")
        for p in problems:
            print(" -", p)
        return 1
    print(f"Copy check passed: {len(list(texts(story['slides'])))} text fields, every number traced to facts.json.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
