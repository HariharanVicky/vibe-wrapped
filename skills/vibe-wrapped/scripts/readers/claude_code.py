"""Reader for Claude Code session logs (~/.claude/projects/**.jsonl).

Turns Claude Code's internal log lines into a small, tool-neutral `Usage`
record that collect_facts.py understands. Other tools (Codex, Antigravity)
get their own reader that fills the same record.

Privacy: only metadata is kept. Prompt text is read only when
`prompt_style=True`, and even then only counts and lengths leave this
module (see `PromptStats`). Tool inputs are reduced to a file extension,
the first word of a shell command, or a skill name.

The log format is internal to Claude Code and changes between versions,
so every field access is defensive and unknown lines are skipped.
"""
from __future__ import annotations

import datetime as dt
import glob
import json
import os
import re
from dataclasses import dataclass, field

# Tools that are the Claude desktop app's own bookkeeping, not the user's work.
APP_TOOL_PREFIXES = ("mcp__ccd_",)
APP_TOOLS = {"ToolSearch", "TodoWrite", "TaskCreate", "TaskUpdate", "TaskList", "TaskGet"}

OPENER_RE = re.compile(r"[a-z']+")


@dataclass
class PromptStats:
    """Counts about how the user writes prompts. Never holds prompt text."""
    count: int = 0
    words: list = field(default_factory=list)
    chars: list = field(default_factory=list)
    openers: dict = field(default_factory=dict)
    flags: dict = field(default_factory=dict)

    def add(self, text: str) -> None:
        t = text.strip()
        low = t.lower()
        self.count += 1
        self.words.append(len(t.split()))
        self.chars.append(len(t))
        first = OPENER_RE.findall(low[:40])
        if first:
            self.openers[first[0]] = self.openers.get(first[0], 0) + 1
        checks = {
            "question_mark": "?" in t,
            "we": re.search(r"\b(we|let's|lets|us)\b", low) is not None,
            "please": re.search(r"\b(please|pls|plz)\b", low) is not None,
            "thanks": re.search(r"\b(thanks|thank you|thx|ty)\b", low) is not None,
            "how": re.search(r"\bhow\b", low) is not None,
            "why": re.search(r"\bwhy\b", low) is not None,
            "build": re.search(r"\b(create|build|make|generate|add|implement)\b", low) is not None,
            "check": re.search(r"\b(check|verify|test|review)\b", low) is not None,
            "explain": re.search(r"\b(explain|what is|what are|what's)\b", low) is not None,
            "fix": re.search(r"\b(fix|bug|error|broken)\b", low) is not None,
            "correction": re.match(r"(no|not|wrong|that's not|thats not|still)\b", low) is not None,
            "lowercase_start": t[:1].islower(),
            "no_end_punct": t[-1:].isalnum(),
            "big_paste": len(t) > 2000,
        }
        for k, v in checks.items():
            if v:
                self.flags[k] = self.flags.get(k, 0) + 1


@dataclass
class Usage:
    """Tool-neutral usage record. Times are timezone-aware local datetimes."""
    tool: str = "claude_code"
    prompts: list = field(default_factory=list)          # (time, session_id, project)
    replies: list = field(default_factory=list)          # dicts: time, session, model, out, think_tokens, cache_read, effort
    tool_uses: list = field(default_factory=list)        # dicts: time, session, name, ext, cmd, skill, server
    thinking_ms: list = field(default_factory=list)
    interrupts: int = 0
    tool_errors: int = 0
    approvals: int = 0
    rejections: int = 0
    compactions: int = 0
    helper_agents: int = 0
    prs: set = field(default_factory=set)
    branches: dict = field(default_factory=dict)          # session -> set of branch names
    session_cost: dict = field(default_factory=dict)      # session -> dict of cost-state maxima
    session_project: dict = field(default_factory=dict)
    session_times: dict = field(default_factory=dict)     # session -> list of times (main thread only)
    versions: set = field(default_factory=set)
    prompt_style: PromptStats | None = None
    session_titles: dict = field(default_factory=dict)   # only filled when titles=True
    files_read: int = 0
    lines_skipped: int = 0


def default_root() -> str:
    return os.path.join(os.path.expanduser("~"), ".claude", "projects")


SETUP_CMDS = {"cd", "export", "source", "set", "pushd", "popd", "true", "echo", "mkdir", "sleep"}
UUIDISH = re.compile(r"^[0-9a-f]{8}-[0-9a-f-]{20,}$", re.I)


def main_command(command: str):
    """First real program in a shell line, skipping setup like `cd x &&` or `export A=1;`."""
    for seg in re.split(r"&&|\|\||;|\n", command):
        words = seg.strip().split()
        while words and "=" in words[0] and not words[0].startswith(("-", "/")):
            words = words[1:]  # VAR=value prefix
        if words and words[0] not in SETUP_CMDS and re.match(r"^[A-Za-z0-9_./~][\w.+/~-]*$", words[0]):
            return os.path.basename(words[0])
    return None


def connector_label(raw):
    """Readable connector name, or None for app internals and unnamed connectors."""
    if not raw:
        return None
    raw = str(raw)
    if raw.startswith("ccd_") or UUIDISH.match(raw):
        return None
    return raw.replace("_", " ").strip()


def _project_name(folder: str) -> str:
    """'-Users-me-Documents-My-App' -> 'My-App' (last path part, best effort)."""
    parts = [p for p in folder.split("-") if p]
    if "Documents" in parts:
        parts = parts[parts.index("Documents") + 1:]
    elif len(parts) > 2:
        parts = parts[2:]
    return "-".join(parts) or folder


def _parse_time(ts):
    if not isinstance(ts, str):
        return None
    try:
        return dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone()
    except ValueError:
        return None


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _typed_prompt(d: dict):
    """Return the prompt text if this line is something the user typed, else None."""
    if d.get("type") != "user" or d.get("isMeta") or d.get("isSidechain"):
        return None
    if d.get("isCompactSummary"):
        return None
    c = (d.get("message") or {}).get("content")
    if not isinstance(c, str):
        return None
    s = c.lstrip()
    if not s or s.startswith("<") or s.startswith("[Request interrupted"):
        return None
    return c


def read(root: str | None = None, start=None, end=None, prompt_style: bool = False,
         titles: bool = False) -> Usage:
    """Read every Claude Code log under `root` between `start` and `end` (dates, inclusive)."""
    root = root or default_root()
    u = Usage(prompt_style=PromptStats() if prompt_style else None)
    seen_msgs, seen_tools, seen_prompts = set(), set(), set()

    def in_range(t):
        if t is None:
            return False
        d = t.date()
        return (start is None or d >= start) and (end is None or d <= end)

    files = glob.glob(os.path.join(root, "*", "*.jsonl")) + glob.glob(
        os.path.join(root, "*", "*", "subagents", "*.jsonl"))
    for path in files:
        rel = os.path.relpath(path, root)
        project = _project_name(rel.split(os.sep)[0])
        is_helper = f"{os.sep}subagents{os.sep}" in path
        helper_counted = False
        u.files_read += 1
        try:
            fh = open(path, encoding="utf-8", errors="ignore")
        except OSError:
            continue
        with fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except ValueError:
                    u.lines_skipped += 1
                    continue
                if not isinstance(d, dict):
                    continue
                typ = d.get("type")
                sid = d.get("sessionId") or os.path.basename(path)[:-6]

                # Once-per-session records without timestamps.
                if typ == "custom-title":
                    if titles and isinstance(d.get("customTitle"), str) and not is_helper:
                        u.session_titles[sid] = d["customTitle"][:90]
                    continue
                if typ == "cost-state":
                    c = u.session_cost.setdefault(sid, {})
                    for k in ("totalLinesAdded", "totalLinesRemoved", "totalCostUSD", "totalDuration"):
                        c[k] = max(c.get(k, 0.0), _num(d.get(k)))
                    continue

                t = _parse_time(d.get("timestamp"))
                if not in_range(t):
                    continue
                if is_helper and not helper_counted:
                    u.helper_agents += 1
                    helper_counted = True
                if d.get("version"):
                    u.versions.add(str(d["version"]))

                if typ == "pr-link" and d.get("prNumber"):
                    u.prs.add((str(d.get("prRepository")), str(d.get("prNumber"))))
                    continue
                if typ == "system" and d.get("subtype") == "compact_boundary":
                    u.compactions += 1
                    continue

                if not is_helper:
                    u.session_project.setdefault(sid, project)
                    if typ in ("user", "assistant"):
                        u.session_times.setdefault(sid, []).append(t)
                    br = d.get("gitBranch")
                    if br and br != "HEAD":
                        u.branches.setdefault(sid, set()).add(br)

                if typ == "user":
                    pd = d.get("permissionDecision")
                    if isinstance(pd, dict):
                        if pd.get("decision") == "accept":
                            u.approvals += 1
                        elif pd.get("decision") == "reject":
                            u.rejections += 1
                    content = (d.get("message") or {}).get("content")
                    if isinstance(content, str) and content.startswith("[Request interrupted"):
                        u.interrupts += 1
                    elif isinstance(content, list):
                        for x in content:
                            if not isinstance(x, dict):
                                continue
                            if x.get("type") == "tool_result" and x.get("is_error"):
                                u.tool_errors += 1
                            if x.get("type") == "text" and str(x.get("text", "")).startswith("[Request interrupted"):
                                u.interrupts += 1
                    text = _typed_prompt(d)
                    if text is not None:
                        key = d.get("uuid") or (sid, d.get("timestamp"))
                        if key not in seen_prompts:
                            seen_prompts.add(key)
                            u.prompts.append((t, sid, project))
                            if u.prompt_style is not None:
                                u.prompt_style.add(text)
                    continue

                if typ == "assistant":
                    m = d.get("message") or {}
                    if isinstance(d.get("thinkingDurationMs"), (int, float)):
                        u.thinking_ms.append(d["thinkingDurationMs"])
                    mid = m.get("id")
                    if mid and mid not in seen_msgs:
                        seen_msgs.add(mid)
                        us = m.get("usage") or {}
                        details = us.get("output_tokens_details") or {}
                        model = m.get("model") or "unknown"
                        if model != "<synthetic>":
                            u.replies.append({
                                "time": t, "session": sid, "model": model,
                                "out": us.get("output_tokens") or 0,
                                "think_tokens": details.get("thinking_tokens") or 0,
                                "cache_read": us.get("cache_read_input_tokens") or 0,
                                "effort": d.get("effort"),
                                "helper": is_helper,
                            })
                    for x in m.get("content") or []:
                        if not isinstance(x, dict) or x.get("type") != "tool_use":
                            continue
                        tid = x.get("id")
                        if tid in seen_tools:
                            continue
                        seen_tools.add(tid)
                        name = str(x.get("name") or "")
                        if name in APP_TOOLS or name.startswith(APP_TOOL_PREFIXES):
                            continue
                        inp = x.get("input") if isinstance(x.get("input"), dict) else {}
                        rec = {"time": t, "session": sid, "name": name, "helper": is_helper}
                        fp = inp.get("file_path") or inp.get("notebook_path")
                        if isinstance(fp, str):
                            rec["ext"] = os.path.splitext(fp)[1].lower()
                        if name == "Bash" and isinstance(inp.get("command"), str):
                            cmd = main_command(inp["command"])
                            if cmd:
                                rec["cmd"] = cmd
                        if name == "Skill" and isinstance(inp.get("skill"), str):
                            rec["skill"] = inp["skill"]
                        if name.startswith("mcp__"):
                            srv = connector_label(d.get("attributionMcpServer") or name.split("__")[1])
                            if srv:
                                rec["server"] = srv
                        u.tool_uses.append(rec)
    return u
