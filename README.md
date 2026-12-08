# Vibe Wrapped — for Claude Code

Your year with Claude Code as a designed slide carousel you can post on LinkedIn. Inspired by year-end recaps.

> *Spotify Wrapped shows your year in music. I vibe-coded with Claude Code all year, so I wanted my year wrapped too. That's Vibe Wrapped.*

- **Vibe Mode** 🛠: celebrate your year: what you used AI for, Claude's job titles, your rhythm, what you built, how you ask
- **Kalaai Mode** 🔥: Claude gently roasts your habits (*kalaai* is Tamil for teasing), gentle or spicy

Every deck is different. Claude first works out what *you* used it for (building software, writing specs, planning, testing, design, a side quest at home…) and your likely profession. You confirm it, and the deck leads with the cards that matter for you: a developer's deck and a business analyst's deck look different.

**Guide and live demo:** https://hariharanvicky.github.io/vibe-wrapped/

*Vibe Wrapped is an independent project. It is not affiliated with, sponsored or endorsed by Anthropic or Spotify. "Claude" and "Claude Code" are trademarks of Anthropic and are used here only to say what the plugin works with.*

## Install

In a terminal (needs the `claude` command from Claude Code):

```bash
claude plugin marketplace add HariharanVicky/vibe-wrapped
claude plugin install vibe-wrapped@vibe-wrapped
```

Start a new Claude Code session after installing.

### Update

```bash
claude plugin marketplace update vibe-wrapped
claude plugin update vibe-wrapped@vibe-wrapped
```

If it says it's already at the latest version, reinstall:

```bash
claude plugin uninstall vibe-wrapped@vibe-wrapped
claude plugin install vibe-wrapped@vibe-wrapped
```

Start a new session after updating.

### Remove

```bash
claude plugin uninstall vibe-wrapped@vibe-wrapped
claude plugin marketplace remove vibe-wrapped
```

## Use

Try one of these:

1. "Make my Vibe Wrapped"
2. "Roast my Claude Code year in Kalaai Mode"
3. "Show me a Vibe Wrapped demo with sample data" (uses made-up logs; nothing of yours is read)

Or type `/vibe-wrapped`. Claude asks three questions (mode; whether to allow deeper personal insights from session titles and prompting style; whether to hide project names), shows what it thinks you used Claude for, and asks before putting anything personal on a slide. It writes a LinkedIn caption with you (proud, funny, short or your own words), then opens your deck.

Your deck opens in the browser as a swipeable carousel. After the last slide comes a download card: the video, the PDF carousel, all images, Copy caption and Open LinkedIn. Post it yourself whenever you like.

Everything is in `~/Vibe Wrapped/<year>/<Mode>/`:

- `index.html`: the **share page**, with your slides as a swipeable carousel, the caption, ending on a download card for the video, PDF or all images, Copy caption and Open LinkedIn
- `vibe-wrapped-<mode>-mode.mp4`: the video (made when you preview or share, if ffmpeg is installed)
- `vibe-wrapped-<mode>-mode.pdf`: the carousel, for a LinkedIn document post
- `slide-01.png` …: each slide at 1080×1350, and all of them in `vibe-wrapped-<mode>-mode-images.zip`
- `caption.txt`: the caption

Nothing goes to LinkedIn: you download the files and post them yourself.

## What it reads, and what it does

- **Reads** your Claude Code logs in `~/.claude/projects/` on your computer. By default only metadata: times, tool and program names, file types, line counts, models. Prompt text and session titles only if you opt in, and they never appear on a slide. Details in [PRIVACY.md](PRIVACY.md).
- **Shares with Claude, in your own session:** a per-chat summary (dates, hours, file types, program names, and titles if you opted in) so Claude can work out what each chat was for. This goes through your Claude Code session like anything else Claude reads. Vibe Wrapped has no server of its own and sends nothing anywhere else.
- **Writes** working files to `~/Vibe Wrapped/<year>/` and **deletes them at the end**, keeping only your slides.
- **Runs** the Chrome, Edge or Chromium already on your computer in the background (headless) to turn the slides into PNG images and a PDF. No browser? You still get `index.html`.
- **Works offline:** the slide fonts (Unbounded and Inter, SIL Open Font License) are bundled in `templates/fonts/`, so drawing the slides makes no network calls. The only web page it ever opens is LinkedIn, in your own browser, and only when you choose to post. The last slide and the caption carry a link to this project's guide page so others can make their own; you can remove it from the caption.
- **Does not change** your Claude Code settings. Claude Code keeps logs for 30 days by default, so a first run may cover only the last month. To keep a full year for next time, add `"cleanupPeriodDays": 400` to `~/.claude/settings.json` yourself.

## Needs

Python 3.9+ (standard library only); for images and the PDF, Chrome, Edge or Chromium; for the video, ffmpeg. Built for macOS, Windows and Linux.

## How it works

1. `collect_facts.py`: logs → numbers (`facts.json`) and one line per chat (`signals.json`)
2. Claude reads the signals and writes `understanding.json`: purposes, profession, persona (see `references/understanding.md`). You confirm it.
3. `pick_insights.py`: picks your slides, persona and roasts. Every number is calculated here, never by Claude.
4. `check_copy.py`: blocks invented numbers, session titles, names, emails, links and sensitive topics.
5. `render.py`: slides → PNG + PDF + images zip + the share page.
6. `video.py` makes the video from the slides; `share.py` copies the caption, opens LinkedIn and shows the file to attach, or lists the files to share later.
7. `cleanup.py`: deletes the working files.

`demo_logs.py` writes a made-up year of logs for trying it out. The guide page lives in `docs/`; rebuild its demo decks with `python3 tools/build_guide_demo.py`. Run the tests with `python3 -m unittest discover -s tests`.

## For reviewers: testing without real data

Ask Claude: "Show me a Vibe Wrapped demo with sample data". Or run the steps by hand from `skills/vibe-wrapped/scripts/`:

```
python3 demo_logs.py /tmp/vw/demo-logs --year 2026
python3 collect_facts.py --root /tmp/vw/demo-logs --year 2026 --out /tmp/vw/facts.json --signals /tmp/vw/signals.json --prompt-style --titles
python3 pick_insights.py /tmp/vw/facts.json --mode vibe --out /tmp/vw/story.json
python3 check_copy.py /tmp/vw/story.json --signals /tmp/vw/signals.json
python3 render.py /tmp/vw/story.json --out-dir "/tmp/vw/Vibe Mode"
python3 cleanup.py /tmp/vw
```

## Support

- Questions and bugs: [GitHub Issues](https://github.com/HariharanVicky/vibe-wrapped/issues)
- Security problems: [SECURITY.md](SECURITY.md)
- Privacy: [PRIVACY.md](PRIVACY.md)

## Licence

[MIT](LICENSE)
