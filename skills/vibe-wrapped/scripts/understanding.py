"""Measure Claude's reading of what the user worked on.

Claude writes understanding.json: which sessions belong to which purpose,
the suggested profession and a persona name (see references/understanding.md).
This module checks that file and does all the counting from signals.json, so
every number on a purpose slide is measured, not guessed.
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import re

LANG_BY_EXT = {".py": "Python", ".ts": "TypeScript", ".tsx": "TypeScript", ".js": "JavaScript", ".md": "Markdown",
               ".html": "HTML", ".css": "CSS", ".ipynb": "notebook", ".csv": "CSV", ".sql": "SQL", ".json": "JSON",
               ".docx": "Word", ".pdf": "PDF", ".png": "image", ".jpg": "image", ".svg": "SVG", ".kt": "Kotlin",
               ".java": "Java", ".yml": "YAML", ".yaml": "YAML", ".sh": "shell script"}
ICON_BY_PURPOSE = {"build": "tool", "ai": "tool", "automate": "tool", "debug": "tool", "test": "tool",
                   "docs": "clipboard", "plan": "clipboard", "content": "pen", "design": "pen",
                   "data": "chart", "research": "search", "learn": "search", "personal": "home", "admin": "clipboard"}
# Profession -> score boost per insight category.
BOOSTS = {
    "developer": {"output": 15, "purpose": 5}, "ai engineer": {"output": 15, "purpose": 5},
    "qa engineer": {"collaboration": 15, "toolbox": 10, "output": -10},
    "data analyst": {"depth": 10, "output": -5, "purpose": 5},
    "business analyst": {"purpose": 15, "style": 10, "rhythm": 5, "output": -25},
    "project manager": {"purpose": 15, "style": 10, "rhythm": 5, "output": -25},
    "designer": {"toolbox": 10, "purpose": 10, "output": -15},
    "researcher": {"style": 15, "depth": 10, "output": -25}, "writer": {"style": 15, "depth": 10, "output": -25},
    "student": {"style": 15, "depth": 10, "output": -20}, "founder": {"purpose": 15},
}
SAFE_TEXT = re.compile(r"^[^\d<>{}]{1,200}$")
# Words that look like names but are common on slides: tech acronyms and the deck's own words.
COMMON_WORDS = {
    "AI", "API", "UI", "UX", "PR", "PRs", "QA", "CI", "CD", "MCP", "SDK", "CLI", "POC", "HTML", "CSS", "JSON", "PDF",
    "SQL", "LLM", "RAG", "URL", "ML", "OK", "ID", "IDs", "PM", "GitHub", "LinkedIn", "Claude", "Code", "Vibe", "Wrapped",
    "Kalaai", "Mode", "Python", "TypeScript", "JavaScript", "Markdown", "English",
    "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
    # first words of the standard purposes and roles in references/understanding.md
    "Building", "Fixing", "Testing", "Data", "Requirements", "Planning", "Research", "Design", "Designing",
    "Writing", "Automation", "Learning", "Admin", "Other", "Project", "Product", "Business", "Developer",
    "Designer", "Analyst", "Researcher", "Writer", "Founder", "Student", "Assistant", "Helper", "Debugger",
    "DevOps", "Interior",
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
}
TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:['’]s)?")
CONTACT = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|https?://\S+|www\.\S+|\b[\w-]+\.(?:com|in|io|ai|org|net|dev|app)\b"
                     r"|(?<!\w)@\w{2,}", re.I)


class UnderstandingError(ValueError):
    pass


def _clean(text, field, limit=80):
    t = " ".join(str(text or "").split())
    if not t:
        return ""
    if not SAFE_TEXT.match(t) or len(t) > limit:
        raise UnderstandingError(f"{field} must be short text without numbers: {t!r}")
    return t


def private_names(signals, common=()):
    """Names to keep off the slides, guessed from session titles: words capitalised mid-title
    ("Zenlo", "Meera's"), words with inner capitals ("NovaHub"), acronyms ("ZQX") and a
    title's first word when a capitalised word follows ("Acme Health ...").
    Returns {name: strong}. Strong names are blocked even when they open a sentence."""
    keep = COMMON_WORDS | set(common)
    names, mid = {}, collections.Counter()
    for s in signals.get("sessions", []):
        toks = TOKEN.findall(s.get("title") or "")
        for i, tok in enumerate(toks):
            possessive = tok[-2:] in ("'s", "’s")
            w = tok[:-2] if possessive else tok
            if len(w) < 2 or w in keep:
                continue
            run = i == 0 and len(toks) > 1 and toks[1][:1].isupper() and toks[1] not in keep
            shape = possessive or any(c.isupper() for c in w[1:])
            if shape or run:
                names[w] = True
            elif i > 0 and w[0].isupper():
                mid[w] += 1
                names.setdefault(w, False)
    for w, c in mid.items():
        if c >= 2:
            names[w] = True
    return names


def find_private(text, names):
    """The first name or contact detail in text that should not be shared, else None.
    A weak name ("Data", "Health") counts only mid-sentence; a strong one ("Zenlo") anywhere."""
    m = CONTACT.search(text)
    if m:
        return m.group(0)
    for m in re.finditer(r"[A-Za-z][A-Za-z0-9]*", text):
        w = m.group(0)
        if w not in names:
            continue
        before = text[:m.start()].rstrip(" \"'“‘(")
        opens = not before or before[-1] in ".!?:\n✦·—-"
        if names[w] or not opens:
            return w
    return None


def month_label(iso_month):
    d = dt.date.fromisoformat(iso_month + "-01")
    return d.strftime("%b")


def measure(understanding: dict, signals: dict) -> dict:
    sig = {s["id"]: s for s in signals.get("sessions", [])}
    titles = [s["title"] for s in signals.get("sessions", []) if s.get("title")]
    names = private_names(signals)
    seen = set()
    purposes = []
    hidden = []
    for p in understanding.get("purposes", []):
        # Personal purposes are shared only when the user said yes ("share": true); any purpose
        # can be kept off the slides with "share": false. Hidden sessions count as "Other work".
        share = p.get("share")
        if share is False or (p.get("personal") and share is not True):
            if p.get("label"):
                hidden.append(str(p["label"]))
            continue
        ids = [i for i in p.get("sessions", []) if i in sig and i not in seen]
        seen.update(ids)
        if not ids:
            continue
        ss = [sig[i] for i in ids]
        ft = collections.Counter()
        for s in ss:
            ft.update(s.get("file_types", {}))
        label = _clean(p.get("label"), "purpose label", 40)
        role = _clean(p.get("role"), "purpose role", 30)
        for field, val in (("purpose label", label), ("purpose role", role)):
            leak = find_private(val, names)
            if leak:
                raise UnderstandingError(f"{field} names something private ({leak!r}): {val!r}")
        for t in titles:  # a label must never be a session title
            if len(t) >= 10 and t.lower() in label.lower():
                raise UnderstandingError(f"purpose label copies a session title: {label!r}")
        purposes.append({
            "id": str(p.get("id") or label.lower())[:20], "label": label, "role": role,
            "personal": bool(p.get("personal")),
            "sessions": len(ss), "hours": round(sum(s["hours"] for s in ss), 1),
            "prompts": sum(s.get("prompts", 0) for s in ss),
            "lines_added": sum(s.get("lines_added", 0) for s in ss),
            "file_types": ft.most_common(3),
            "months": sorted({s["start"][:7] for s in ss}),
            "_ids": ids,
        })
    rest = [s for i, s in sig.items() if i not in seen]
    if rest:
        purposes.append({"id": "other", "label": "Other work", "role": "Helper", "personal": False,
                         "sessions": len(rest), "hours": round(sum(s["hours"] for s in rest), 1),
                         "prompts": sum(s.get("prompts", 0) for s in rest),
                         "lines_added": sum(s.get("lines_added", 0) for s in rest),
                         "file_types": [], "months": sorted({s["start"][:7] for s in rest}),
                         "_ids": [s["id"] for s in rest]})
    total_h = sum(p["hours"] for p in purposes) or 1
    total_p = sum(p["prompts"] for p in purposes) or 1
    for p in purposes:
        basis = p["hours"] / total_h if total_h > 1 else p["prompts"] / total_p
        p["share"] = round(100 * basis)
    purposes.sort(key=lambda p: -p["share"])
    main = [p for p in purposes if p["id"] != "other"]
    if not main:
        raise UnderstandingError("no sessions were assigned to a purpose")

    roles = []
    for p in main:
        if p["share"] >= 5 and p["role"] not in [r[0] for r in roles]:
            roles.append((p["role"], p["share"]))
    roles = roles[:5]  # the slide has room for five job titles

    # Chapters: the purpose with the most hours in each period (a month, or a quarter when the
    # year is long), repeats merged; at most four, so the timeline fits one slide.
    months = sorted({sig[i]["start"][:7] for p in main for i in p["_ids"]})
    period = (lambda m: m) if len(months) <= 4 else (lambda m: f"{m[:4]}-Q{(int(m[5:7]) - 1) // 3}")
    by_period = collections.defaultdict(collections.Counter)
    span = collections.defaultdict(list)
    for p in main:
        for i in p["_ids"]:
            s = sig[i]
            key = period(s["start"][:7])
            by_period[key][p["label"]] += s["hours"] or 0.01
            span[key].append(s["start"][:7])
    chapters = []
    for key in sorted(by_period):
        label = by_period[key].most_common(1)[0][0]
        first, last = month_label(min(span[key])), month_label(max(span[key]))
        if chapters and chapters[-1]["label"] == label:
            chapters[-1]["to"] = last
        else:
            chapters.append({"from": first, "to": last, "label": label})
    chapters = chapters[:4]

    side = next((p for p in main if p["personal"] and p["hours"] >= 0.5), None)
    prof = understanding.get("profession") or {}
    persona = understanding.get("persona") or {}
    for p in purposes:
        p.pop("_ids", None)
    texts = {"profession why": prof.get("why"), "persona name": persona.get("name"),
             "persona line": persona.get("line"), "story": understanding.get("story")}
    for field, val in texts.items():
        leak = find_private(str(val or ""), names)
        if leak:
            raise UnderstandingError(f"{field} names something private ({leak!r}): {val!r}")
    return {
        "profession": _clean(prof.get("label"), "profession", 30) or "Developer",
        "profession_why": _clean(prof.get("why"), "profession why", 140) if prof.get("why") else "",
        "persona_name": _clean(persona.get("name"), "persona name", 30),
        "persona_line": _clean(persona.get("line"), "persona line", 90),
        "story": _clean(understanding.get("story"), "story", 90),
        "purposes": purposes, "roles": roles, "chapters": chapters, "side_quest": side,
        "top": main[0], "icon": ICON_BY_PURPOSE.get(main[0]["id"], "tool"),
        "boosts": BOOSTS.get((prof.get("label") or "").strip().lower(), {}),
        "hidden": hidden,
    }


def load(understanding_path, signals_path):
    u = json.load(open(understanding_path, encoding="utf-8"))
    s = json.load(open(signals_path, encoding="utf-8"))
    return measure(u, s), [x["title"] for x in s.get("sessions", []) if x.get("title")]


def file_phrase(ft):
    """[('.md', 40)] -> '40 Markdown files'."""
    if not ft:
        return None
    ext, cnt = ft[0]
    kind = LANG_BY_EXT.get(ext, ext.lstrip(".").upper() or "other")
    return cnt, f"{kind} files written or edited"
