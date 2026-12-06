# Vibe Wrapped — for Claude Code

Your AI year with Claude Code as a designed, shareable carousel. Inspired by year-end recaps.

- **Vibe Mode** 🛠: celebrate your year (persona, rhythm, what you built, how you ask, and more)
- **Kalaai Mode** 🔥: Claude roasts your habits (*kalaai* is Tamil for teasing), gentle or spicy

Every deck is different. Claude first works out what *you* used it for (building software, writing specs, planning, testing, design, a side quest at home…) and your likely profession, you confirm it, and then the deck leads with the cards that matter for you: a developer's deck and a business analyst's deck look different.

## Install

```
/plugin marketplace add Hariharan27/vibe-wrapped
/plugin install vibe-wrapped@vibe-wrapped
```

## Use

Type `/vibe-wrapped` (or just ask "make my Vibe Wrapped"). Answer three questions: mode, whether to allow deeper personal insights (session titles and prompting style, never shown on slides), and whether to hide project names. Then confirm Claude's read of your year. You get, in `~/Vibe Wrapped/<year>/<Mode>/`:

- `vibe-wrapped-<mode>-mode.pdf`: the carousel, ready to post on LinkedIn as a document
- `slide-01.png` …: each slide at 1080×1350
- `caption.txt`: a suggested caption
- `index.html`: a preview of the whole deck

You post it yourself: on LinkedIn, start a post → **+** / **More** → **Add a document** → upload the PDF.

## Needs

Python 3.9+ (standard library only) and Chrome, Edge or Chromium for the images and PDF. Without a browser you still get `index.html`.

## Good to know

- Claude Code keeps its logs for 30 days by default, so a first run may cover only the last month. The skill offers to set `cleanupPeriodDays` so next year's recap covers the whole year.
- Fonts load from Google Fonts; offline, system fonts are used.

## How it works

`collect_facts.py` (logs → numbers and per-chat signals) → Claude writes `understanding.json` (purposes, profession, persona; see `references/understanding.md`) → `pick_insights.py` (numbers → this user's slides, persona and roasts) → `check_copy.py` (no invented numbers, roast stays kind) → `render.py` (slides → PNG + PDF). Readers for other tools (Codex, Antigravity) can be added next to `readers/claude_code.py`.

Run the tests with `python3 -m unittest discover -s tests`.

See [PRIVACY.md](PRIVACY.md).
