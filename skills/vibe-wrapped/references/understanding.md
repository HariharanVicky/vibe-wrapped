# Working out what the user used Claude for

Read `signals.json`: one line per session with its dates, hours, prompts, an anonymous project label, the title (only if the user opted in), the file types it edited, the programs it ran, the kinds of tool work, skills and connectors. From that, write `understanding.json`. The scripts then do all the counting; you only **assign sessions to purposes** and **name things**.

## 1. Assign every session to one purpose

Pick the best fit from this list. Use a custom purpose only when nothing fits (give it an `id`, `label` and `role` the same way).

| id | label | role (Claude as…) | typical signals |
|---|---|---|---|
| `build` | Building software | Developer | .py .ts .js .java .kt edits, many lines added, git, npm, pytest |
| `ai` | Building AI and agents | AI engineer | agent, prompt, LLM, RAG or model words in titles; claude-api skill; .py with prompts |
| `debug` | Fixing and debugging | Debugger | fix, bug, error, issue, broken in titles; few lines added; reading and running |
| `test` | Testing and QA | QA engineer | test, QA, verify in titles; pytest, jest, playwright; browser checks |
| `data` | Data and analysis | Analyst | .ipynb .csv .sql .xlsx; pandas, python3 scripts; charts, dataviz skill |
| `docs` | Requirements, specs and docs | Business analyst | .md .docx .pdf edits; requirement, spec, proposal, approach, scope in titles; docs or pdf skills |
| `plan` | Planning and project management | Project manager | plan, roadmap, estimate, status, meeting, call, review, stakeholder in titles; few code edits |
| `research` | Research and exploration | Researcher | research, compare, evaluate, explore, feasibility in titles; web and browser reading; few edits |
| `design` | Design and UI | Designer | .html .css .svg .png .jpg; design, UI, mockup, layout, illustration in titles |
| `content` | Writing and content | Writer | blog, post, email, article, caption, deck in titles; prose files |
| `automate` | Automation and DevOps | DevOps engineer | deploy, CI, pipeline, docker, scripts, cron; .yml .sh |
| `learn` | Learning | Student | learn, explain, understand, tutorial, course in titles; reading over writing |
| `admin` | Admin and forms | Assistant | forms, filling, invoices, settings, organising files |
| `personal` | A personal side quest | (name it, e.g. Interior designer) | clearly non-work: home, travel, health, hobby, family event, job search or interview prep. Set `"personal": true`; it stays off the slides until the user says yes (`"share": true`) |

Rules:
- Judge each session from **all** its signals. A session titled "Agent design planning" that edits 121 .py files is `ai` or `build`, not `plan`.
- Sessions with no title and few signals: use the project's dominant purpose, or `build` if it ran code, else `research`.
- Short purpose names only. **Never copy a session title, a person's name, a client, company or project name into any label.** Labels must be generic ("Building software", not "Building the Zenlo app"). The scripts reject labels holding names found in titles, emails or links.
- Personal labels stay gentle and general ("Designing a home", "A health side project"), never a diagnosis, amount or person.

## 2. Suggest the user's profession

From the purpose mix (by hours), suggest one: Developer, AI engineer, QA engineer, Data analyst, Business analyst, Project manager, Designer, Researcher, Writer, Founder (a wide mix of build, docs and plan), Student. Say why in one short sentence. The user confirms or changes it before slides are made.

## 3. Name the persona

Two words joined by a hyphen, from the top two roles or the user's style, e.g. "Builder-Analyst", "Planner-Builder", "Designer-Debugger". No numbers, no names.

## 4. Write understanding.json

```json
{
  "profession": {"label": "Developer", "why": "Most hours went into building and AI work, with specs on the side."},
  "persona": {"name": "Builder-Analyst", "line": "You build it, then you write down why."},
  "purposes": [
    {"id": "build", "label": "Building software", "role": "Developer", "sessions": ["0c0bcb42", "1f2e3d4c"]},
    {"id": "docs", "label": "Requirements, specs and docs", "role": "Business analyst", "sessions": ["9a8b7c6d"]},
    {"id": "personal", "label": "Designing a home", "role": "Interior designer", "personal": true, "sessions": ["5e6f7a8b"]}
  ],
  "story": "From shipping features to writing the specs behind them."
}
```

- `sessions` use the 8-character `id` from signals.json. Every session goes in exactly one purpose.
- `story` is one line, no numbers, no names.
- Keep all text free of numbers: the scripts add the numbers.

## What the scripts do with it

`pick_insights.py --understanding understanding.json --signals signals.json` measures each purpose (hours, sessions, share, file types, lines), the roles you gave Claude, the chapters of the year (the main purpose month by month), any side quest, and favours the measured cards that matter for the confirmed profession. Purpose cards carry an "AI's read" tag on the slide.

## Cards each profession tends to want

| Profession | Leads with |
|---|---|
| Developer, AI engineer | what you built, languages, pull requests, purposes, marathon |
| QA engineer | testing share, browser checks, bumps worked around, trust |
| Data analyst | data purpose, notebooks and scripts, thinking time |
| Business analyst, Project manager | purposes, chapters, docs written, how you ask, rhythm |
| Designer | design purpose, HTML and images made, browser checks |
| Researcher, Writer, Student | purposes, how you ask, thinking time, rhythm |
| Founder | purposes, Claude's job titles, chapters |
