"""Tests for Creator Crew Video. Run:  python3 -m unittest discover tests"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.join(os.path.dirname(HERE), "skills", "crew-video")
VIDEO = os.path.join(SKILL, "video.py")
sys.path.insert(0, os.path.join(SKILL, "bin"))
os.environ.setdefault("CREATOR_CREW_HOME", tempfile.mkdtemp())

from videolib import render, voice  # noqa: E402

FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def run(*args, home=None):
    env = dict(os.environ, CREATOR_CREW_HOME=home or tempfile.mkdtemp(), PYTHONIOENCODING="utf-8",
               CREW_VOICE_DIR=tempfile.mkdtemp())
    p = subprocess.run([sys.executable, VIDEO, *args], capture_output=True, text=True, env=env,
                       encoding="utf-8", errors="replace")
    return p.returncode, p.stdout + p.stderr


class ScriptTests(unittest.TestCase):
    def test_storyboard_settings_and_marks(self):
        meta, scenes, say = render.parse_storyboard(
            "# template: joke\n# say: SaaS = sass\nLine one.\n[pause 0.5]\n!Punch.\n## Head\n1. Tip\n[b-roll]\n")
        self.assertEqual(meta["template"], "joke")
        self.assertEqual(say, {"SaaS": "sass"})
        self.assertEqual([s["text"] for s in scenes], ["Line one.", "Punch.", "Head", "Tip"])
        self.assertTrue(scenes[1]["emph"])
        self.assertEqual(scenes[2]["kind"], "heading")
        self.assertEqual(scenes[3]["number"], "1")

    def test_plain_script_splits_into_sentences(self):
        meta, scenes, _ = render.parse_storyboard("First sentence. Second one! Third?")
        self.assertEqual(len(scenes), 3)

    def test_pronunciation_only_changes_speech(self):
        self.assertEqual(voice.spoken("SaaS is great, SaaS-like no.", {"SaaS": "sass"}), "sass is great, SaaS-like no.")

    def test_caption_chunks_are_balanced(self):
        chunks = render.chunk("and started deleting pauses from the transcript.", 26)
        self.assertEqual(len(chunks), 2)
        self.assertTrue(all(len(c.split()) >= 2 for c in chunks))
        self.assertTrue(all(len(c) <= 30 for c in render.chunk(
            "I stopped scrubbing the timeline, and started deleting pauses straight from the transcript.", 26)))

    def test_word_and_phrase_modes(self):
        _, scenes, _ = render.parse_storyboard("# template: story\nThree little words here.\n")
        sentences = [(0, "Three little words here.", 0.3, 1.8)]
        word = render.build_ass(scenes, sentences, 2.5, (1080, 1920), "story", "word", "6d4aff", "ffd43b", "Arial", "")
        phrase = render.build_ass(scenes, sentences, 2.5, (1080, 1920), "story", "phrase", "6d4aff", "ffd43b", "Arial", "")
        self.assertEqual(word.count("Dialogue: 1,"), 4)
        self.assertEqual(phrase.count("Dialogue: 1,"), 1)

    def test_voice_defaults_per_language(self):
        self.assertEqual(voice.lang_settings("hi"), ("hi", "hf_alpha"))
        self.assertEqual(voice.lang_settings("en", "bf_emma"), ("en-gb", "bf_emma"))


@unittest.skipUnless(FFMPEG, "FFmpeg not installed")
class RenderTests(unittest.TestCase):
    def test_multi_format_without_voice(self):
        tmp = tempfile.mkdtemp()
        board = os.path.join(tmp, "b.txt")
        with open(board, "w", encoding="utf-8") as fh:
            fh.write("# template: joke\n# size: short,square\nMy Wi-Fi went down.\n!So I talked to my family.\n")
        code, out = run("make", board, "--out", os.path.join(tmp, "j.mp4"), "--voice", "none", "--json")
        self.assertEqual(code, 0, out)
        data = json.loads(out[out.index("{"):])
        sizes = {(o["width"], o["height"]) for o in data["outputs"]}
        self.assertEqual(sizes, {(1080, 1920), (1080, 1080)})
        self.assertTrue(os.path.exists(os.path.join(tmp, "j.srt")))

    def test_text_input_and_latest_storyboard(self):
        home = tempfile.mkdtemp()
        os.makedirs(os.path.join(home, "storyboards"))
        with open(os.path.join(home, "storyboards", "latest.txt"), "w", encoding="utf-8") as fh:
            fh.write("# size: square\nSaved by another skill.\n")
        out_mp4 = os.path.join(home, "latest.mp4")
        code, out = run("make", "--out", out_mp4, "--voice", "none", home=home)
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.exists(out_mp4))
        code, out = run("make", "--text", "Pasted script. Two sentences.", "--size", "wide",
                        "--out", os.path.join(home, "t.mp4"), "--voice", "none", home=home)
        self.assertEqual(code, 0, out)

    def test_edit_cuts_pauses(self):
        tmp = tempfile.mkdtemp()
        board = os.path.join(tmp, "raw.txt")
        with open(board, "w", encoding="utf-8") as fh:
            fh.write("# size: wide\nFirst line here.\n[pause 2.5]\nUm.\nSecond line is here now.\n")
        raw = os.path.join(tmp, "raw.mp4")
        self.assertEqual(run("make", board, "--out", raw, "--voice", "none", "--handle", "")[0], 0)
        out = os.path.join(tmp, "e.mp4")
        code, text = run("edit", raw, "--transcript", os.path.join(tmp, "raw.srt"), "--out", out, "--captions")
        self.assertEqual(code, 0, text)
        before = float(render.probe(raw)["format"]["duration"])
        after = float(render.probe(out)["format"]["duration"])
        self.assertLess(after, before - 1.5)

    def test_doctor(self):
        self.assertIn("VIDEO DOCTOR", run("doctor")[1])


if __name__ == "__main__":
    unittest.main()
