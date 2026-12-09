"""Shared helpers for the Creator Crew toolkit. Standard library only."""

import json
import os
import re
import sys
import unicodedata

BIN_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL_DIR = os.path.dirname(BIN_DIR)
DATA_DIR = os.path.join(SKILL_DIR, "data")


def home():
    """Where the user's Creator Crew files live. Override with CREATOR_CREW_HOME."""
    path = os.environ.get("CREATOR_CREW_HOME") or os.path.join(
        os.path.expanduser("~"), ".claude", "creator")
    return path


def ensure_home():
    path = home()
    os.makedirs(path, exist_ok=True)
    return path


def read_input(path):
    """Read a file, or stdin when path is '-' or missing."""
    if not path or path == "-":
        return sys.stdin.read()
    with open(path, encoding="utf-8-sig") as fh:
        return fh.read()


def write_output(text, path=None):
    if path:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)


def load_data(name):
    with open(os.path.join(DATA_DIR, name), encoding="utf-8") as fh:
        return json.load(fh)


def emit_json(obj):
    print(json.dumps(obj, indent=2, ensure_ascii=False))


# ---------------------------------------------------------------- text basics

WORD_RE = re.compile(r"[^\W_]+(?:['’][^\W_]+)*", re.UNICODE)
SENTENCE_RE = re.compile(r"[^.!?।。\n]+[.!?।。]*")


def words(text):
    return WORD_RE.findall(text)


def sentences(text):
    return [s.strip() for s in SENTENCE_RE.findall(text) if words(s)]


def clamp(value, lo=0.0, hi=100.0):
    return max(lo, min(hi, value))


def ramp(value, bad, good):
    """Map value onto 0..100 where `bad` scores 0 and `good` scores 100.
    Works in either direction (good may be lower than bad)."""
    if good == bad:
        return 100.0
    return clamp((value - bad) / (good - bad) * 100.0)


def meter(score, width=20):
    filled = int(round(score / 100.0 * width))
    return "#" * filled + "." * (width - filled)


def band(score):
    if score >= 75:
        return "STRONG"
    if score >= 55:
        return "OK"
    if score >= 40:
        return "WEAK"
    return "REWRITE"


def dominant_script(text):
    """Rough guess at the writing system: 'latin', 'devanagari', 'arabic', ..."""
    counts = {}
    for ch in text:
        if not ch.isalpha():
            continue
        try:
            name = unicodedata.name(ch).split(" ")[0].lower()
        except ValueError:
            continue
        counts[name] = counts.get(name, 0) + 1
    if not counts:
        return "latin"
    return max(counts, key=counts.get)


def is_english(lang):
    return (lang or "en").lower().split("-")[0] in ("en", "auto")


NUMBER_RE = re.compile(r"(?:[$€£₹¥]\s?)?\d[\d,.]*\s?(?:%|k|m|x|hrs?|hours?|mins?|minutes?|days?|weeks?|months?|years?)?",
                       re.IGNORECASE)


WORD_NUMBER_RE = re.compile(r"\b(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|"
                            r"forty|fifty|hundred|thousand|million|half|double|triple|twice)\b", re.IGNORECASE)


def count_numbers(text):
    return len(NUMBER_RE.findall(text)) + len(WORD_NUMBER_RE.findall(text))


def profile_value(key, default=None):
    """Read one value from the user's profile (lazy import avoids a cycle)."""
    from .data import profile_value as _pv
    return _pv(key, default)
