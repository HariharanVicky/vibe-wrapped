# Privacy

Vibe Wrapped runs entirely on your computer. There is no server, account or upload.

**Read by default (metadata only):** timestamps, session IDs, model names, token and line counts, tool names, the file extension of edited files, the first program name of shell commands, skill and connector names, permission decisions, pull request numbers and git branch names.

**Read only if you opt in to "deeper personal insights":**
- your prompt text, to count patterns (opening word, length, please/thank-you, question marks). Only the counts are kept; the text is never saved, shown or sent.
- the short titles Claude Code gives your chats. They go into `signals.json` on your computer so Claude, in your own session, can tell what each chat was for (coding, specs, planning, a home project…). They are never put on a slide or in the caption; the copy checker blocks them.

**Nothing personal without your yes:** if Claude spots personal work (a home project, health, travel, job search…), it asks you about each one ("Would you mind sharing this?") before it can appear. Until you say yes it is counted as "Other work". You can keep any purpose off the slides.

**Guards on every slide, in both modes:** no session titles; no names taken from your titles (clients, colleagues, projects); no emails, web links or @handles; no sensitive words (health, family, religion, caste, gender and similar), except the name of a personal purpose you agreed to share; and no number the scripts didn't measure. You also see the full preview before posting.

**How Claude reads your year:** Claude, in your session, groups your chats into purposes (for example "Building software" or "Requirements, specs and docs") and suggests your profession. You confirm or change it before any slide is made. The scripts then count hours and shares; Claude never makes up a number. Purpose cards carry an "AI's read" tag.

**Never read or kept:** code, file contents, Claude's replies, command arguments, or conversation text.

**Kept on your computer:** `facts.json` (numbers only), `signals.json` (one line per chat: times, file types, program names, and titles only if you opted in), `understanding.json`, the story file and the slides. Project names are replaced by "Project A, B…" unless you choose to show them. The cost estimate stays in `facts.json` and is never put on a slide.

**Leaves your computer:** only the files you choose to post yourself.
