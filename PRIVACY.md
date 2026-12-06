# Privacy

Vibe Wrapped runs on your computer. It has no server, no account and no analytics, and it sends nothing anywhere unless you choose **Share**. Then Claude posts to your LinkedIn only after you have seen the finished post and said yes.

## What is read, and why

| Read from your Claude Code logs | Why it's needed | On a slide? |
|---|---|---|
| Timestamps | Your rhythm: power hour, busiest day, longest session | As counts and times |
| Model names, token and line counts, thinking time | What you built, how deeply Claude thought | As totals |
| Tool names, the first program name of shell commands (e.g. `git`, `pytest`) | How you worked: building, testing, browsing | As counts |
| File extensions of edited files (e.g. `.py`, `.md`) | Your languages, and what each chat was for | As language names |
| Skill and connector names, permission decisions, pull request numbers, branch names | Your toolbox, trust, what you shipped | As counts |
| Project folder names | Grouping chats | Only as "Project A, B…", unless you choose to show names |
| **Opt-in:** your prompt text | Counting prompting patterns (opening word, length, please/thank-you) | Only the counts; text is never kept |
| **Opt-in:** the short titles Claude Code gives your chats | Helping Claude tell what each chat was for | **Never** |

**Never read:** code, file contents, Claude's replies, command arguments.

## What Claude sees

To work out what you used it for, Claude (in your own Claude Code session) reads a per-chat summary: dates, hours, prompt counts, file types, program names, and the titles only if you opted in. That goes through your Claude Code session like anything else Claude reads in a conversation. Claude groups your chats into purposes (e.g. "Building software") and suggests your profession; **you confirm or change it** before any slide is made. Claude never makes up a number: the scripts count everything.

## Nothing personal without your yes

If Claude spots personal work (a home project, health, travel, job search…), it asks you about each one by name ("Would you mind sharing this?") before it can appear. Until you say yes, it is counted as "Other work". You can keep any purpose off the slides.

## Guards on every slide, in both modes

- no session titles
- no names taken from your titles (clients, colleagues, projects), no emails, web links or @handles
- no sensitive words (health, family, religion, caste, gender and similar), except the name of a personal purpose you agreed to share
- no number the scripts didn't measure
- the cost estimate is never put on a slide

You see the full preview before you post anything.

## What is kept, and for how long

- **While the deck is being made:** working files in `~/Vibe Wrapped/<year>/` (`facts.json`, `signals.json`, `understanding.json`, story files).
- **At the end:** these are deleted. Only your slides stay: the PNGs, PDF, caption and preview page in `~/Vibe Wrapped/<year>/<Mode>/`. Delete that folder whenever you like.

## Network

The scripts make no network calls, and the slide fonts are bundled with the plugin. If you choose **Share**, Claude works in LinkedIn's post box in your own browser (where you're already signed in; it never types a password): it adds the caption and your video or images, shows you the finished post, and presses Post only after your yes. It does nothing else on your account. Without browser control, LinkedIn just opens and you post it yourself. The video is made on your computer with ffmpeg. The caption is put on your clipboard, never in a web address.

## Contact

Questions: [GitHub Issues](https://github.com/HariharanVicky/vibe-wrapped/issues). Security problems: [SECURITY.md](SECURITY.md).
