"""Tests for the Creator Crew toolkit. Run:  python3 -m unittest discover tests"""

import io
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
CREW = os.path.join(os.path.dirname(HERE), "skills", "crew", "bin", "crew.py")
FIX = os.path.join(HERE, "fixtures")
sys.path.insert(0, os.path.dirname(CREW))

from crewlib import data, media, textkit, writing  # noqa: E402


def run(*args, home=None):
    env = dict(os.environ, CREATOR_CREW_HOME=home or tempfile.mkdtemp(), PYTHONIOENCODING="utf-8")
    proc = subprocess.run([sys.executable, CREW, *args], capture_output=True, text=True, env=env,
                          encoding="utf-8", errors="replace")
    return proc.returncode, proc.stdout + proc.stderr


class PolishTests(unittest.TestCase):
    def test_keeps_emoji_and_indic_joiners(self):
        src = "Family \U0001F468‍\U0001F469‍\U0001F467 and क्‍ष here.​"
        out, rep = textkit.polish(src, "en")
        self.assertIn("\U0001F468‍\U0001F469‍\U0001F467", out)
        self.assertIn("क्‍ष", out)
        self.assertNotIn("​", out)
        self.assertEqual(rep["invisible"].get("zero width space"), 1)

    def test_strips_stray_joiner_in_latin_text(self):
        out, _ = textkit.polish("hel‍lo world", "en")
        self.assertEqual(out, "hello world")

    def test_swaps_filler_but_not_inside_urls_or_handles(self):
        src = "We leverage this. See https://site.com/leverage and @leverage_daily"
        out, rep = textkit.polish(src, "en")
        self.assertIn("We use this.", out)
        self.assertIn("https://site.com/leverage", out)
        self.assertIn("@leverage_daily", out)

    def test_typography(self):
        out, _ = textkit.polish("It’s fine — really… pages 5–10", "en")
        self.assertEqual(out, "It's fine, really... pages 5-10")

    def test_flags_structures_without_rewriting(self):
        src = "This is not just a tool, it's a partner."
        out, rep = textkit.polish(src, "en")
        self.assertEqual(out, src)
        self.assertTrue(any(f["name"] == "not-X-but-Y frame" for f in rep["flags"]))

    def test_unknown_language_still_cleans_characters(self):
        out, rep = textkit.polish("Hola​ mundo — amigos", "es")
        self.assertEqual(out, "Hola mundo, amigos")
        self.assertFalse(rep["lexicon"])


class CheckTests(unittest.TestCase):
    def test_human_text_beats_generated_text(self):
        robotic = ("In today's fast-paced world, it is important to note that leveraging robust tools is crucial. "
                   "Furthermore, seamless workflows empower teams. Moreover, holistic strategies elevate results.")
        human = ("I lost $6,400 on one project last year. No written scope. The client kept adding pages "
                 "and I kept saying yes. Now I send a one-page scope before any call. It takes me 20 minutes. "
                 "Would you send one?")
        self.assertGreater(textkit.check(human)["overall"], textkit.check(robotic)["overall"] + 25)


class HookTests(unittest.TestCase):
    def test_ranking(self):
        weak = writing.score_hook("Hey guys, today I want to talk about productivity tips.", "reel")
        strong = writing.score_hook("Editing one video took me 6 hours. Now it's 40 minutes.", "reel")
        self.assertGreater(strong["overall"], weak["overall"] + 25)
        self.assertEqual(strong["formula"], "Clock Shrink")

    def test_formula_classification(self):
        self.assertEqual(data.classify_hook("Nobody warns you that pricing is a skill"), "Quiet Truth")
        self.assertEqual(data.classify_hook("This two-line email booked 14 calls"), "Proof First")
        self.assertEqual(data.classify_hook("Stop posting every day"), "Hard Stop")

    def test_non_english_skips_word_checks(self):
        r = writing.score_hook("Mera pehla video flop hua tha", "reel", "hi")
        self.assertIn("FIT", r["checks"])
        self.assertNotIn("STAKES", r["checks"])


class CommandTests(unittest.TestCase):
    def test_profile_roundtrip(self):
        home = tempfile.mkdtemp()
        self.assertEqual(run("profile", home=home)[0], 2)
        run("profile", "init", home=home)
        run("profile", "set", "niche", "home baking", home=home)
        code, out = run("profile", "get", "niche", home=home)
        self.assertEqual(out.strip(), "home baking")

    def test_timing_flags_long_beats(self):
        code, out = run("timing", os.path.join(FIX, "reel-script.txt"), "--target", "30")
        self.assertIn("LONG beat", out)
        self.assertIn("loop: yes", out)

    def test_preview_flags_warm_up_opening(self):
        code, out = run("preview", os.path.join(FIX, "caption.txt"), "--platform", "instagram")
        self.assertIn("[ FIX] opening", out)
        self.assertEqual(code, 1)

    def test_chapters_are_valid(self):
        code, out = run("chapters", os.path.join(FIX, "talk.srt"))
        self.assertEqual(code, 0, out)
        self.assertIn("00:00 Intro", out)

    def test_cuts_find_retakes_and_filler(self):
        code, out = run("cuts", os.path.join(FIX, "talk.srt"))
        self.assertIn("RETAKE", out)
        self.assertIn("FILLER", out)

    def test_shorts(self):
        code, out = run("shorts", os.path.join(FIX, "talk.srt"), "--count", "2")
        self.assertIn("opens with", out)

    def test_stats_detects_columns(self):
        code, out = run("stats", os.path.join(FIX, "ig-export.csv"), "--platform", "instagram")
        self.assertIn("title=description", out)
        self.assertIn("views=reach", out)

    def test_trends(self):
        code, out = run("trends", os.path.join(FIX, "trends.tsv"), "--platform", "instagram")
        self.assertIn("80.0x", out)

    def test_calendar(self):
        home = tempfile.mkdtemp()
        dest = os.path.join(home, "p.ics")
        code, out = run("calendar", os.path.join(FIX, "plan.md"), "-o", dest, "--timezone", "Europe/London", home=home)
        with open(dest) as fh:
            ics = fh.read()
        self.assertEqual(ics.count("BEGIN:VEVENT"), 4)
        self.assertIn("DTSTART;TZID=Europe/London:20261214T090000", ics)

    def test_retention(self):
        code, out = run("retention", os.path.join(FIX, "retention.csv"), "--duration", "243")
        self.assertIn("OPENING DROP", out)

    def test_slides_svg(self):
        out_dir = tempfile.mkdtemp()
        code, out = run("slides", os.path.join(FIX, "carousel.txt"), "--out", out_dir, "--no-render")
        self.assertTrue(os.path.exists(os.path.join(out_dir, "slide-05.svg")))

    def test_log(self):
        home = tempfile.mkdtemp()
        run("log", "add", "--platform", "youtube", "--format", "short", "--first-line", "hello", home=home)
        code, out = run("log", home=home)
        self.assertIn("youtube", out)


class RegressionTests(unittest.TestCase):
    def test_cut_times_keep_tenths(self):
        code, out = run("cuts", os.path.join(FIX, "talk.srt"))
        self.assertIn("00:11.1 - 00:11.9", out)

    def test_stats_skips_total_row(self):
        tmp = os.path.join(tempfile.mkdtemp(), "t.csv")
        with open(os.path.join(FIX, "ig-export.csv")) as src, open(tmp, "w") as dst:
            lines = src.read().splitlines()
            dst.write("\n".join([lines[0], "Total,,,61600,3000,400,700,1700"] + lines[1:]))
        code, out = run("stats", tmp, "--platform", "instagram")
        self.assertIn("8 posts", out)

    def test_retention_warns_without_duration(self):
        code, out = run("retention", os.path.join(FIX, "retention.csv"))
        self.assertIn("--duration", out)

    def test_chapter_validation(self):
        tmp = os.path.join(tempfile.mkdtemp(), "c.txt")
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write("00:00 Intro\n00:51 Middle\n00:55 Too close\n02:51 End\n")
        code, out = run("chapters", tmp, "--validate")
        self.assertEqual(code, 1)
        self.assertIn("shorter than 10 seconds", out)

    def test_labels_are_not_spoken_and_rehook_gaps_flagged(self):
        tmp = os.path.join(tempfile.mkdtemp(), "s.txt")
        with open(tmp, "w") as fh:
            fh.write("Opening line here.\n[SECTION ONE]\n" + " ".join(["word"] * 300) + "\n")
        code, out = run("timing", tmp, "--platform", "youtube")
        self.assertNotIn("SECTION ONE", out)
        self.assertIn("without a re-hook", out)

    def test_shorts_do_not_repeat_openings(self):
        code, out = run("shorts", os.path.join(FIX, "talk.srt"), "--count", "3")
        firsts = [l for l in out.splitlines() if "opens with" in l]
        self.assertEqual(len(firsts), len(set(firsts)))


class StoryboardTests(unittest.TestCase):
    def test_save_and_latest(self):
        home = tempfile.mkdtemp()
        src = os.path.join(home, "s.txt")
        with open(src, "w", encoding="utf-8") as fh:
            fh.write("# template: joke\nMy Wi-Fi went down.\n")
        code, out = run("storyboard", "save", src, home=home)
        self.assertEqual(code, 0, out)
        with open(os.path.join(home, "storyboards", "latest.txt"), encoding="utf-8") as fh:
            self.assertIn("My Wi-Fi went down.", fh.read())
        self.assertIn("my-wi-fi-went-down", run("storyboard", home=home)[1])


if __name__ == "__main__":
    unittest.main()
