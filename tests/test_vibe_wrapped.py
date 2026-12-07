"""Tests for Vibe Wrapped. Run: python3 -m unittest discover -s tests"""
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "skills", "vibe-wrapped", "scripts")
sys.path.insert(0, SCRIPTS)

import check_copy  # noqa: E402
import collect_facts  # noqa: E402
import pick_insights  # noqa: E402
import understanding  # noqa: E402
import cleanup  # noqa: E402
import demo_logs  # noqa: E402
from readers import claude_code  # noqa: E402


def line(**kw):
    return json.dumps(kw) + "\n"


def ts(day, hour, minute=0):
    return dt.datetime(2026, 3, day, hour, minute, tzinfo=dt.timezone.utc).isoformat().replace("+00:00", "Z")


class FakeLogs:
    """Writes a tiny Claude Code projects folder."""

    def __init__(self):
        self.root = tempfile.mkdtemp(prefix="vw-test-")
        proj = os.path.join(self.root, "-Users-me-Documents-Secret-Client")
        os.makedirs(os.path.join(proj, "s1", "subagents"))
        with open(os.path.join(proj, "s1.jsonl"), "w") as fh:
            for day in (2, 3, 4, 9):
                fh.write(line(type="user", sessionId="s1", uuid=f"u{day}", timestamp=ts(day, 9),
                              message={"role": "user", "content": "can we build the login page?"}))
                # one assistant reply split across two lines with the same message id
                for part in ("a", "b"):
                    content = [{"type": "tool_use", "id": f"t{day}", "name": "Edit",
                                "input": {"file_path": "/x/app.py", "old_string": "SECRET CODE"}}] if part == "a" else \
                              [{"type": "tool_use", "id": f"b{day}", "name": "Bash",
                                "input": {"command": "cd /x && pytest -q"}}]
                    fh.write(line(type="assistant", sessionId="s1", timestamp=ts(day, 9, 5), thinkingDurationMs=4000,
                                  effort="medium",
                                  message={"id": f"m{day}", "model": "claude-test", "content": content,
                                           "usage": {"output_tokens": 100, "output_tokens_details": {"thinking_tokens": 40}}}))
                fh.write(line(type="user", sessionId="s1", timestamp=ts(day, 9, 6), permissionDecision={"decision": "accept"},
                              message={"content": [{"type": "tool_result", "is_error": day == 9}]}))
            fh.write(line(type="user", sessionId="s1", timestamp=ts(4, 10), isMeta=True, message={"content": "system note"}))
            fh.write(line(type="user", sessionId="s1", timestamp=ts(4, 10), message={"content": "<command-name>/x</command-name>"}))
            fh.write(line(type="user", sessionId="s1", timestamp=ts(4, 10, 1), message={"content": "[Request interrupted by user]"}))
            fh.write(line(type="pr-link", sessionId="s1", prNumber=7, prRepository="me/app", timestamp=ts(4, 11)))
            fh.write(line(type="pr-link", sessionId="s1", prNumber=7, prRepository="me/app", timestamp=ts(4, 12)))
            fh.write(line(type="system", subtype="compact_boundary", sessionId="s1", timestamp=ts(4, 12)))
            fh.write(line(type="cost-state", sessionId="s1", totalLinesAdded=500, totalLinesRemoved=20, totalCostUSD=3.5))
            fh.write("not json\n")
            # outside the period: must be ignored
            fh.write(line(type="user", sessionId="s1", uuid="old", timestamp="2025-12-31T09:00:00Z",
                          message={"content": "old prompt"}))
        with open(os.path.join(proj, "s1", "subagents", "agent-1.jsonl"), "w") as fh:
            fh.write(line(type="user", sessionId="s1", isSidechain=True, timestamp=ts(2, 9, 2),
                          message={"content": "helper task"}))

    def cleanup(self):
        shutil.rmtree(self.root, ignore_errors=True)


class CollectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.logs = FakeLogs()
        u = claude_code.read(cls.logs.root, dt.date(2026, 1, 1), dt.date(2026, 12, 31), prompt_style=True)
        cls.f = collect_facts.build_facts(u, dt.date(2026, 1, 1), dt.date(2026, 12, 31))
        cls.u = u

    @classmethod
    def tearDownClass(cls):
        cls.logs.cleanup()

    def test_prompts_filtered_and_period(self):
        self.assertEqual(self.f["coverage"]["prompts"], 4)  # meta, commands, interrupts, helper and 2025 excluded
        self.assertEqual(self.f["coverage"]["active_days"], 4)
        self.assertEqual(self.f["rhythm"]["longest_streak_days"], 3)

    def test_replies_deduplicated(self):
        self.assertEqual(self.f["depth"]["replies"], 4)
        self.assertEqual(self.f["depth"]["output_tokens"], 400)

    def test_tools_and_commands(self):
        self.assertEqual(self.f["toolbox"]["top_commands"][0][0], "pytest")  # `cd x &&` skipped
        self.assertEqual(self.f["output"]["languages"][0], ["Python", 4] if isinstance(self.f["output"]["languages"][0], list) else ("Python", 4))

    def test_counts(self):
        c = self.f["collaboration"]
        self.assertEqual((c["approvals"], c["interrupts"], c["tool_errors"], c["helper_agents"], c["compactions"]), (4, 1, 1, 1, 1))
        self.assertEqual(self.f["output"]["pull_requests"], 1)
        self.assertEqual(self.f["output"]["lines_added"], 500)

    def test_privacy(self):
        text = json.dumps(self.f, default=str)
        for secret in ("SECRET CODE", "login page", "Secret-Client", "/x/app.py"):
            self.assertNotIn(secret, text)
        self.assertEqual(self.f["private"]["projects"][0][0], "Project A")
        self.assertEqual(self.f["prompt_style"]["top_openers"][0][0], "can")

    def test_story_and_checker(self):
        for mode in ("vibe", "kalaai"):
            story = pick_insights.build_story(self.f, mode)
            self.assertEqual(check_copy.check(story), [], mode)
            self.assertNotIn("Secret", json.dumps(story))
        story = pick_insights.build_story(self.f, "vibe")
        story["slides"][0]["line"] = "You saved 37 hours this year."
        self.assertTrue(any("37" in p for p in check_copy.check(story)))
        roast = pick_insights.build_story(self.f, "kalaai")
        next(sl for sl in roast["slides"] if sl["type"] == "roast_summary")["lines"][0][1] = "You're lazy."
        self.assertTrue(any("lazy" in p for p in check_copy.check(roast)))


def sig(i, month, hours, title=None, ext=".py"):
    s = {"id": i, "start": f"2026-{month}-05T10:00:00", "hours": hours, "prompts": int(hours * 10),
         "lines_added": int(hours * 100), "file_types": {ext: 3}}
    if title:
        s["title"] = title
    return s


SIGNALS = {"sessions": [
    sig("a1", "10", 6.0, "Build login API"), sig("a2", "11", 4.0, "Fix payment flow for Zenlo client"),
    sig("b1", "12", 3.0, "Write requirements for review", ".md"), sig("b2", "12", 2.0, None, ".md"),
    sig("c1", "11", 1.0, "Interior design", ".png"), sig("z9", "11", 0.5),
]}
UNDERSTANDING = {
    "profession": {"label": "Business analyst", "why": "Lots of specs alongside the build."},
    "persona": {"name": "Builder-Analyst", "line": "You build it, then you write down why."},
    "purposes": [
        {"id": "build", "label": "Building software", "role": "Developer", "sessions": ["a1", "a2"]},
        {"id": "docs", "label": "Requirements, specs and docs", "role": "Business analyst", "sessions": ["b1", "b2"]},
        {"id": "personal", "label": "Designing a home", "role": "Interior designer", "personal": True, "share": True,
         "sessions": ["c1", "nope"]},
    ],
    "story": "From shipping features to writing the specs behind them.",
}


class UnderstandingTests(unittest.TestCase):
    def setUp(self):
        self.U = understanding.measure(json.loads(json.dumps(UNDERSTANDING)), SIGNALS)

    def test_measured_shares_and_other(self):
        by = {p["id"]: p for p in self.U["purposes"]}
        self.assertEqual(by["build"]["hours"], 10.0)
        self.assertEqual(by["build"]["sessions"], 2)
        self.assertEqual(by["other"]["sessions"], 1)  # z9 was not assigned; unknown ids are ignored
        self.assertEqual(sum(p["share"] for p in self.U["purposes"]) in (99, 100, 101), True)
        self.assertEqual(self.U["top"]["id"], "build")

    def test_roles_chapters_side_quest_boosts(self):
        self.assertEqual([r for r, _ in self.U["roles"]][:2], ["Developer", "Business analyst"])
        self.assertEqual([c["label"] for c in self.U["chapters"]],
                         ["Building software", "Requirements, specs and docs"])
        self.assertEqual(self.U["side_quest"]["label"], "Designing a home")
        self.assertLess(self.U["boosts"]["output"], 0)  # a business analyst's deck leads with purposes

    def test_rejects_numbers_and_copied_titles(self):
        bad = json.loads(json.dumps(UNDERSTANDING))
        bad["purposes"][0]["label"] = "Building 3 apps"
        with self.assertRaises(understanding.UnderstandingError):
            understanding.measure(bad, SIGNALS)
        bad = json.loads(json.dumps(UNDERSTANDING))
        bad["purposes"][1]["label"] = "Write requirements for review"
        with self.assertRaises(understanding.UnderstandingError):
            understanding.measure(bad, SIGNALS)

    def test_story_with_purposes_passes_checker_and_hides_titles(self):
        logs = FakeLogs()
        try:
            u = claude_code.read(logs.root, dt.date(2026, 1, 1), dt.date(2026, 12, 31))
            f = collect_facts.build_facts(u, dt.date(2026, 1, 1), dt.date(2026, 12, 31))
        finally:
            logs.cleanup()
        titles = [x["title"] for x in SIGNALS["sessions"] if x.get("title")]
        for mode in ("vibe", "kalaai"):
            story = pick_insights.build_story(f, mode, U=self.U)
            self.assertEqual(check_copy.check(story, titles), [], mode)
            text = json.dumps(story)
            self.assertNotIn("Zenlo", text)
        vibe = pick_insights.build_story(f, "vibe", U=self.U)
        self.assertIn("purpose_mix", [s["type"] for s in vibe["slides"]])
        vibe["slides"][1]["line"] = "Mostly: Fix payment flow for Zenlo client."
        self.assertTrue(any("session title" in p for p in check_copy.check(vibe, titles)))

    def test_personal_purpose_needs_a_yes(self):
        asked = json.loads(json.dumps(UNDERSTANDING))
        del asked["purposes"][2]["share"]  # not asked yet -> kept off the slides
        U = understanding.measure(asked, SIGNALS)
        self.assertIsNone(U["side_quest"])
        self.assertNotIn("Designing a home", [p["label"] for p in U["purposes"]])
        self.assertNotIn("Interior designer", [r for r, _ in U["roles"]])
        self.assertEqual(U["hidden"], ["Designing a home"])
        self.assertEqual({p["id"]: p for p in U["purposes"]}["other"]["sessions"], 2)
        asked["purposes"][1]["share"] = False  # any purpose can be kept off
        self.assertNotIn("docs", [p["id"] for p in understanding.measure(asked, SIGNALS)["purposes"]])

    def test_names_and_contacts_blocked(self):
        names = understanding.private_names(SIGNALS)
        self.assertIn("Zenlo", names)
        self.assertEqual(understanding.find_private("Shipping the Zenlo app", names), "Zenlo")
        self.assertEqual(understanding.find_private("Ping me at me@x.com", names), "me@x.com")
        self.assertIsNone(understanding.find_private("Building software, mostly.", names))
        bad = json.loads(json.dumps(UNDERSTANDING))
        bad["purposes"][0]["label"] = "Building for Zenlo"
        with self.assertRaises(understanding.UnderstandingError):
            understanding.measure(bad, SIGNALS)

    def test_sensitive_words_checked_in_vibe_mode(self):
        logs = FakeLogs()
        try:
            u = claude_code.read(logs.root, dt.date(2026, 1, 1), dt.date(2026, 12, 31))
            f = collect_facts.build_facts(u, dt.date(2026, 1, 1), dt.date(2026, 12, 31))
        finally:
            logs.cleanup()
        story = pick_insights.build_story(f, "vibe", U=self.U)
        story["slides"][1]["line"] = "Claude helped with your therapy notes."
        self.assertTrue(any("therapy" in p for p in check_copy.check(story, signals=SIGNALS)))
        story["slides"][1]["line"] = "Claude helped with Zenlo all year."
        self.assertTrue(any("private" in p for p in check_copy.check(story, signals=SIGNALS)))

    def test_generic_titles_are_not_guarded(self):
        self.assertFalse(check_copy.distinctive("Interior design"))
        self.assertTrue(check_copy.distinctive("Write requirements for review"))
        self.assertTrue(check_copy.distinctive("Meera's doc"))


class ReviewReadinessTests(unittest.TestCase):
    def test_demo_logs_run_end_to_end_and_cleanup(self):
        work = tempfile.mkdtemp(prefix="vw-demo-")
        try:
            py = sys.executable
            logs = os.path.join(work, "demo-logs")
            self.assertGreater(demo_logs.make(logs, 2026), 30)
            facts, sig = os.path.join(work, "facts.json"), os.path.join(work, "signals.json")
            subprocess.check_call([py, os.path.join(SCRIPTS, "collect_facts.py"), "--root", logs, "--year", "2026",
                                   "--out", facts, "--signals", sig, "--prompt-style", "--titles"],
                                  stdout=subprocess.DEVNULL)
            signals = json.load(open(sig))
            self.assertTrue(all(x.get("title") for x in signals["sessions"]))
            und = {"profession": {"label": "Developer"}, "persona": {"name": "Builder-Planner"},
                   "purposes": [{"id": "build", "label": "Building software", "role": "Developer",
                                 "sessions": [x["id"] for x in signals["sessions"]][:30]},
                                {"id": "docs", "label": "Requirements, specs and docs", "role": "Business analyst",
                                 "sessions": [x["id"] for x in signals["sessions"]][30:]}]}
            json.dump(und, open(os.path.join(work, "understanding.json"), "w"))
            story = os.path.join(work, "story-vibe.json")
            subprocess.check_call([py, os.path.join(SCRIPTS, "pick_insights.py"), facts, "--understanding",
                                   os.path.join(work, "understanding.json"), "--signals", sig, "--out", story],
                                  stdout=subprocess.DEVNULL)
            subprocess.check_call([py, os.path.join(SCRIPTS, "check_copy.py"), story, "--signals", sig],
                                  stdout=subprocess.DEVNULL)
            out = os.path.join(work, "Vibe Mode")
            subprocess.check_call([py, os.path.join(SCRIPTS, "render.py"), story, "--out-dir", out, "--no-images"],
                                  stdout=subprocess.DEVNULL)
            html = open(os.path.join(out, "index.html")).read()
            self.assertNotIn('"understanding"', html)  # Claude's read of the year stays out of the page
            for title in {x["title"] for x in signals["sessions"]}:
                self.assertNotIn(title, html)
            removed = cleanup.cleanup(work)
            self.assertEqual(sorted(os.listdir(work)), ["Vibe Mode"])
            self.assertIn("understanding.json", removed)
            self.assertIn("demo-logs/", removed)
        finally:
            shutil.rmtree(work, ignore_errors=True)

    def test_chapters_and_roles_fit_their_slides(self):
        sessions = [sig(f"s{m:02d}", f"{m:02d}", 1.0, None) for m in range(1, 13)]
        und = {"purposes": [{"id": f"p{k}", "label": lab, "role": role,
                             "sessions": [f"s{m:02d}" for m in range(1, 13) if m % 6 == k]}
                            for k, (lab, role) in enumerate([("Building software", "Developer"),
                                                             ("Testing and QA", "QA engineer"),
                                                             ("Design and UI", "Designer"),
                                                             ("Data and analysis", "Analyst"),
                                                             ("Planning and project management", "Project manager"),
                                                             ("Research and exploration", "Researcher")])]}
        U = understanding.measure(und, {"sessions": sessions})
        self.assertLessEqual(len(U["chapters"]), 4)
        self.assertLessEqual(len(U["roles"]), 5)

    def test_no_network_calls(self):
        import re
        tpl = open(os.path.join(ROOT, "skills", "vibe-wrapped", "templates", "slides.html")).read()
        self.assertNotIn("http://", tpl)
        # the only web address is LinkedIn, opened by the user's click, with nothing in the address
        self.assertEqual(set(re.findall(r"https://[^\"'`\s)$]+", tpl)) - {"https://"}, {"https://www.linkedin.com/feed/"})
        self.assertIn("https://${esc(S.guide)}/", tpl)  # the guide link, from pick_insights.GUIDE_URL
        share = open(os.path.join(SCRIPTS, "share.py")).read()
        self.assertEqual(set(re.findall(r"https://[^\"'`\s)]+", share)), set())  # opens only the local page
        for f in os.listdir(SCRIPTS):
            if f.endswith(".py"):
                code = open(os.path.join(SCRIPTS, f)).read()
                for mod in ("urllib", "http.client", "socket", "requests"):
                    self.assertNotIn(f"import {mod}", code, f)
        css = __import__("render").font_css()
        self.assertEqual(css.count("@font-face"), 2)

    def test_share_page_and_later(self):
        work = tempfile.mkdtemp(prefix="vw-share-")
        try:
            logs = FakeLogs()
            u = claude_code.read(logs.root, dt.date(2026, 1, 1), dt.date(2026, 12, 31))
            logs.cleanup()
            f = collect_facts.build_facts(u, dt.date(2026, 1, 1), dt.date(2026, 12, 31))
            story = pick_insights.build_story(f, "vibe")
            self.assertIn("job title", story["caption"])
            self.assertEqual(check_copy.check(story), [])
            sp = os.path.join(work, "story.json")
            json.dump(story, open(sp, "w"))
            out = os.path.join(work, "Vibe Mode")
            subprocess.check_call([sys.executable, os.path.join(SCRIPTS, "render.py"), sp, "--out-dir", out,
                                   "--no-images"], stdout=subprocess.DEVNULL)
            html = open(os.path.join(out, "index.html")).read()
            self.assertIn('"files": {}', html)  # no PDF or zip made, so no download buttons
            self.assertIn('Needs Google Chrome', html)  # the card says what is missing and why
            self.assertIn('"guide": "hariharanvicky.github.io/vibe-wrapped"', html)
            r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "share.py"), out, "--prepare", "video"],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 2)  # posting options are gone: Claude never posts
        finally:
            shutil.rmtree(work, ignore_errors=True)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not installed")
    def test_video_from_slides(self):
        import video
        work = tempfile.mkdtemp(prefix="vw-video-")
        try:
            png = os.path.join(work, "slide-01.png")
            subprocess.check_call(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=purple:s=1080x1350",
                                   "-frames:v", "1", png])
            shutil.copy(png, os.path.join(work, "slide-02.png"))
            open(os.path.join(work, "vibe-wrapped-vibe-mode.pdf"), "w").close()
            out, msg = video.make(work, seconds=1.0)
            self.assertTrue(out and out.endswith("vibe-wrapped-vibe-mode.mp4") and os.path.getsize(out) > 0, msg)
        finally:
            shutil.rmtree(work, ignore_errors=True)

    def test_video_without_ffmpeg_says_how(self):
        import video
        work = tempfile.mkdtemp(prefix="vw-noff-")
        try:
            open(os.path.join(work, "slide-01.png"), "wb").close()
            old = os.environ.get("PATH", "")
            os.environ["PATH"] = work
            try:
                out, msg = video.make(work)
            finally:
                os.environ["PATH"] = old
            self.assertIsNone(out)
            self.assertIn("ffmpeg", msg)
        finally:
            shutil.rmtree(work, ignore_errors=True)

    def test_end_slide_and_caption_link(self):
        logs = FakeLogs()
        u = claude_code.read(logs.root, dt.date(2026, 1, 1), dt.date(2026, 12, 31))
        logs.cleanup()
        f = collect_facts.build_facts(u, dt.date(2026, 1, 1), dt.date(2026, 12, 31))
        for mode in ("vibe", "kalaai"):
            story = pick_insights.build_story(f, mode)
            self.assertEqual(story["slides"][-1]["type"], "try_it")
            self.assertIn(pick_insights.GUIDE_URL, story["caption"])
            self.assertEqual(check_copy.check(story), [], mode)  # the guide link is allowed
            story["caption"] += " Write to me at a@b.com"
            self.assertTrue(any("a@b.com" in p for p in check_copy.check(story)))

    def test_skill_never_edits_settings(self):
        skill = open(os.path.join(ROOT, "skills", "vibe-wrapped", "SKILL.md")).read()
        self.assertIn("Don't edit the settings file", skill)
        for f in os.listdir(SCRIPTS):
            if f.endswith(".py"):
                self.assertNotIn("settings.json", open(os.path.join(SCRIPTS, f)).read(), f)


class CliTest(unittest.TestCase):
    def test_end_to_end_without_browser(self):
        logs = FakeLogs()
        out = tempfile.mkdtemp(prefix="vw-out-")
        try:
            py = sys.executable
            facts, story = os.path.join(out, "facts.json"), os.path.join(out, "story.json")
            subprocess.check_call([py, os.path.join(SCRIPTS, "collect_facts.py"), "--root", logs.root,
                                   "--year", "2026", "--out", facts], stdout=subprocess.DEVNULL)
            subprocess.check_call([py, os.path.join(SCRIPTS, "pick_insights.py"), facts, "--out", story],
                                  stdout=subprocess.DEVNULL)
            subprocess.check_call([py, os.path.join(SCRIPTS, "check_copy.py"), story], stdout=subprocess.DEVNULL)
            subprocess.check_call([py, os.path.join(SCRIPTS, "render.py"), story, "--out-dir", out, "--no-images"],
                                  stdout=subprocess.DEVNULL)
            html = open(os.path.join(out, "index.html")).read()
            self.assertIn('"mode": "vibe"', html)
            self.assertNotIn("/*STORY_JSON*/", html)
        finally:
            logs.cleanup()
            shutil.rmtree(out, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
