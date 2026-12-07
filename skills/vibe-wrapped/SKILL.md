---
name: vibe-wrapped
description: Make the user's "Vibe Wrapped", a year-in-review carousel of how they worked with Claude Code (inspired by year-end music recaps), in Vibe Mode (celebration) or Kalaai Mode (a roast), ready to post on LinkedIn. Use when the user asks for their Vibe Wrapped, their AI year in review, their Claude Code wrapped or recap, to roast their Claude usage, or runs /vibe-wrapped. Reads the user's own local Claude Code logs (metadata by default), has no server of its own, and the user posts it to LinkedIn themselves from the preview page; it can also run on made-up sample data.
---

# Vibe Wrapped

Turn the user's own Claude Code logs into a designed slide carousel (1080×1350 PNGs + one PDF) and a LinkedIn caption. Everything runs on their computer.

Scripts live in `scripts/` next to this file. Run them with this skill's folder as the base path (use `python3`; on Windows use `py` or `python`). They need only Python 3.9+ and, for images and the PDF, Chrome, Edge or Chromium.

## 1. Ask three quick questions

Ask these together in one go (use the question tool if you have one), with these defaults:

1. **Which mode?** **Vibe Mode** (celebrate your AI year, default) or **Kalaai Mode** 🔥 (Claude roasts your habits). If Kalaai Mode: gentle or **spicy** (default)?
2. **Deeper personal insights?** (opt-in, default **no**). Explain: with this on, you (Claude, in this chat) read the short session titles Claude Code gave their chats, to understand what each one was for (coding, specs, planning, design, a home project…), and the scripts count prompting patterns such as their favourite opening word. Titles and prompt text are never shown on a slide or saved in the output. Without it, the purpose of each session is still worked out from file types and programs, just less precisely.
3. **Hide project names?** (default **yes**). Hidden names never reach the slides.

Use the current year unless the user names another period.

**Trying it with sample data:** if the user asks for a demo, to try it without their own logs, or has no Claude Code history yet, use made-up logs instead (skip question 2's privacy explanation; nothing real is read):

```bash
python3 scripts/demo_logs.py "<work>/demo-logs" --year <year>
```

Then add `--root "<work>/demo-logs" --prompt-style --titles` to the collect step below, and say on hand-over that the deck is from sample data.

## 2. Collect the facts

Use a work folder `~/Vibe Wrapped/<year>/` (create it). Then:

```bash
python3 scripts/collect_facts.py --year <year> --out "<work>/facts.json" --signals "<work>/signals.json" [--prompt-style --titles] [--show-projects]
```

Add `--prompt-style --titles` only if they said yes to question 2, and `--show-projects` only if they said no to question 3.

- If it reports no activity, tell the user there's no Claude Code activity for that period on this computer and stop.
- Read `coverage` in facts.json. If `active_days` is under 7, say the deck will be short.
- **Log retention:** Claude Code deletes logs after 30 days unless `cleanupPeriodDays` is set in `~/.claude/settings.json`. If `coverage.first_day` is less than a year back, tell the user their recap only covers `first_day` to `last_day` for this reason. Tell them that if they want next year's Wrapped to cover the whole year, they can add `"cleanupPeriodDays": 400` to that file themselves. Don't edit the settings file for them.

## 3. Understand what they used Claude for

This is what makes each deck personal: a developer, a business analyst and a project manager should each get the cards they would be proud to share.

Read `references/understanding.md`, then read `<work>/signals.json` (one line per session). Assign every session to a purpose, suggest a profession and name a persona, and write `<work>/understanding.json` as that guide describes. You only label and group; the scripts do all the counting.

Then show the user what you understood:

```bash
python3 scripts/pick_insights.py "<work>/facts.json" --understanding "<work>/understanding.json" --signals "<work>/signals.json" --summary
```

Tell them in two or three lines: their suggested profession and why, and the top purposes with their shares. Ask "Does that sound like you?" If they correct you, update understanding.json and show the summary again.

**Ask before sharing anything personal.** Personal purposes (`"personal": true`) are kept off the slides until the user says yes. For each one, ask separately, naming it: "I noticed some sessions on *Designing a home*. Would you mind sharing this on your slides?" Set `"share": true` only if they say yes; otherwise leave it out and its sessions count as "Other work". Do the same for any work purpose they might not want colleagues to see (for example job search or interview prep: mark it personal). The user can also keep any purpose off with `"share": false`. Never decide for them that something personal is fine to share.

If the scripts report an error in understanding.json (for example a label with a number or a copied session title), fix the file and run again.

## 4. Pick the insights

```bash
python3 scripts/pick_insights.py "<work>/facts.json" --mode vibe|kalaai [--spice gentle|spicy] --understanding "<work>/understanding.json" --signals "<work>/signals.json" --out "<work>/story-<mode>.json"
```

This chooses this user's most interesting slides for their profession, their purpose cards (marked "AI's read" on the slide), their persona and, in Kalaai Mode, their roast lines.

## 5. Polish the words and the caption

You may rewrite the text fields of `story-<mode>.json` (`headline`, `headline2`, `line`, `line2`, `sub`, `quote`, `gentle`, `spicy`, `short`, `caption`) so they read fresh and personal. Rules:

- **Use only numbers that are already in the story or facts.json.** Never add, round differently, or estimate a number. Never claim time or money saved.
- Keep each line about as short as the original; the slides have fixed space.
- Kalaai Mode roasts only the user's own Claude habits: no jokes about bodies, health, family, religion, caste, gender, colleagues, clients or employers, and no insults. Playful, never cruel. Gentle means friendly teasing.
- Don't change `type`, `data`, `tiles` numbers, `allowed_numbers` or anything under `persona` except its `line`.
- Never put a session title, a person's, client's or company's name on a slide or in the caption.

**The caption** (`caption` in the story) is what goes on the LinkedIn post. The default has a hook, three or four "→" lines with measured numbers, a question that invites comments, and hashtags. Show it to the user and ask if they'd like it as is or in another tone: **proud**, **funny**, **short** (two lines), or in their own words. Rewrite it to match, keeping the hook / points / question / hashtags shape, the line "Made locally with Vibe Wrapped for Claude Code." and the same rules as the slides (only measured numbers, no names or titles).

Then always run the checker, and fix anything it lists before going on:

```bash
python3 scripts/check_copy.py "<work>/story-<mode>.json" --signals "<work>/signals.json"
```

## 6. Draw the slides

```bash
python3 scripts/render.py "<work>/story-<mode>.json" --out-dir "<work>/<Mode name>"
```

It prints JSON with the folder, the PNG list, the PDF, the images zip, the video and `caption.txt`, and writes the **share page** (`index.html`, opened in step 7): the slides as a swipeable carousel like a LinkedIn post, ending on a download card (video, PDF, all images, copy caption, open LinkedIn), and the caption.

**Check `missing` in that JSON before going on.** It names each download that could not be made and why; the download card shows those greyed out with the same reason. Tell the user plainly, for example:
- `video` "Needs ffmpeg": the video needs ffmpeg (`brew install ffmpeg` on Mac, `winget install ffmpeg` on Windows, `sudo apt install ffmpeg` on Linux). Offer to install it; only with the user's yes, then run step 6 again.
- `zip` / `pdf` "Needs Google Chrome, Microsoft Edge or Chromium": no supported browser was found, so there are no images, PDF or video. Ask them to install Chrome or Edge (or set `VIBE_WRAPPED_BROWSER` to its path) and run step 6 again.

If `missing` is empty, all downloads are there.

## 7. Preview

Tell the user their persona (from `story.persona.title`, or `roast_title` in Kalaai Mode) and two or three standout numbers. Then open the deck:

```bash
python3 scripts/share.py "<work>/<Mode name>" --preview
```

It opens the share page in their browser (and makes the video if it is still missing and ffmpeg is installed). They swipe through the slides; after the last slide comes a **download card** with the video, the PDF carousel (swipe arrows inside a LinkedIn post), all images (zip), Copy caption and Open LinkedIn. Tell them where the folder is and that they post it themselves from there.

Then offer the other mode ("Want the Kalaai Mode version too?"). Running it again later picks up new activity.

## 8. Clean up

When the user is done (they don't want the other mode, or both are made), delete the working files so no profile of their year is left behind:

```bash
python3 scripts/cleanup.py "<work>"
```

This removes signals.json, understanding.json, facts.json, the story files and any demo logs, and keeps only the `<Mode name>` folders with the slides. Tell the user in one line that the working files were deleted.

Never post, upload or send anything for the user, and don't open LinkedIn pages that take actions.

## Privacy (tell the user if they ask)

Only metadata is read by default: times, tool names, models, file types, line counts and similar. With the deeper-insights opt-in, session titles are read by Claude in this chat to understand the work, and prompt text is counted; neither is shown on a slide. No code, file contents or replies are read. You (Claude) see a per-chat summary in this session, the same way you see anything in a conversation; the plugin makes no network calls (fonts are bundled). Nothing goes to LinkedIn: the user downloads the files from the preview page and posts them themselves. Working files are deleted at the end (step 8); only the slides stay. Full details: PRIVACY.md in the plugin folder. The dollar estimate is kept in facts.json under `private` and never put on a slide.
