"""polish (clean a draft) and check (score how human it reads).

Design notes
- Invisible characters are handled by CONTEXT, not by a blanket delete. A zero
  width joiner inside an emoji sequence or a Devanagari/Bengali/Arabic word is
  part of the spelling; deleting it breaks the text. It is only stripped where
  no script needs it.
- Lexicon swaps are per language (data/lexicon/<lang>.json). With no lexicon
  for a language, polish still does the invisible and typography passes.
- Structural patterns are flagged, never auto-rewritten.
"""

import os
import re
import statistics
import unicodedata

from . import common

# Scripts where ZWJ / ZWNJ are legitimately part of words.
JOINING_SCRIPTS = ("DEVANAGARI", "BENGALI", "GURMUKHI", "GUJARATI", "ORIYA", "TAMIL", "TELUGU",
                   "KANNADA", "MALAYALAM", "SINHALA", "ARABIC", "SYRIAC", "MYANMAR", "KHMER", "PERSIAN")
RTL_SCRIPTS = ("ARABIC", "HEBREW", "SYRIAC", "THAANA")

ALWAYS_DELETE = {
    0x200B: "zero width space",
    0x2060: "word joiner",
    0xFEFF: "byte order mark",
    0x00AD: "soft hyphen",
    0x180E: "mongolian vowel separator",
    0x2061: "function application", 0x2062: "invisible times", 0x2063: "invisible separator",
    0x2064: "invisible plus",
}
TO_SPACE = {0x00A0: "no-break space", 0x202F: "narrow no-break space", 0x2007: "figure space",
            0x2009: "thin space", 0x200A: "hair space", 0x2002: "en space", 0x2003: "em space",
            0x3000: "ideographic space"}


def _script(ch):
    try:
        return unicodedata.name(ch).split(" ")[0]
    except ValueError:
        return ""


def _is_emoji(ch):
    cp = ord(ch)
    return (0x1F000 <= cp <= 0x1FAFF or 0x2600 <= cp <= 0x27BF or cp in (0xFE0F, 0x20E3)
            or 0x1F3FB <= cp <= 0x1F3FF)


def clean_invisible(text, lang="en"):
    hits = {}

    def note(name):
        hits[name] = hits.get(name, 0) + 1

    has_rtl = any(_script(c) in RTL_SCRIPTS for c in text if c.isalpha())
    out = []
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        cp = ord(ch)
        prev = out[-1] if out else ""
        nxt = text[i + 1] if i + 1 < n else ""
        if cp in ALWAYS_DELETE:
            note(ALWAYS_DELETE[cp])
        elif cp in TO_SPACE:
            if lang.startswith("fr") and cp in (0x202F, 0x00A0):
                out.append(ch)  # French typography uses these before ; : ! ?
            else:
                note(TO_SPACE[cp])
                out.append(" ")
        elif cp in (0x200D, 0x200C):
            keep = (prev and nxt and (_is_emoji(prev) or _is_emoji(nxt))) or \
                   (prev and _script(prev) in JOINING_SCRIPTS) or (nxt and _script(nxt) in JOINING_SCRIPTS)
            if keep:
                out.append(ch)
            else:
                note("zero width joiner" if cp == 0x200D else "zero width non-joiner")
        elif cp in (0x200E, 0x200F, 0x061C, 0x202A, 0x202B, 0x202C, 0x202D, 0x202E, 0x2066, 0x2067, 0x2068, 0x2069):
            if has_rtl:
                out.append(ch)
            else:
                note("direction mark")
        elif 0xE0000 <= cp <= 0xE007F:
            # Tag characters are legitimate only inside a subdivision flag emoji (black flag + tags).
            j = len(out) - 1
            while j >= 0 and 0xE0000 <= ord(out[j]) <= 0xE007F:
                j -= 1
            if j >= 0 and ord(out[j]) == 0x1F3F4:
                out.append(ch)
            else:
                note("hidden tag character")
        elif unicodedata.category(ch) == "Cf" and not _is_emoji(ch):
            note(f"format char U+{cp:04X}")
        else:
            out.append(ch)
        i += 1
    return "".join(out), hits


def clean_typography(text, keep_dashes=False):
    hits = {}

    def sub(pattern, repl, name, s, flags=0):
        new, count = re.subn(pattern, repl, s, flags=flags)
        if count:
            hits[name] = hits.get(name, 0) + count
        return new

    if not keep_dashes:
        text = sub(r"(\d)\s*[–—]\s*(\d)", r"\1-\2", "dash in number range", text)
        text = sub(r"\s*—\s*", ", ", "em dash", text)
        text = sub(r"\s+–\s+", ", ", "spaced en dash", text)
        text = sub("–", "-", "en dash", text)
    text = sub("[“”„‟″]", '"', "curly double quote", text)
    text = sub("[‘’‚‛′]", "'", "curly single quote", text)
    text = sub("…", "...", "ellipsis character", text)
    text = sub(r"(?m)^(\s*)[•●▪◦‣]\s*", r"\1- ", "bullet character", text)
    # tidy punctuation a swap may have left behind
    text = re.sub(r",\s*([,.;:!?])", r"\1", text)
    text = re.sub(r"(?m),\s*$", "", text)
    text = re.sub(r"(?m)^\s*,\s*", "", text)
    return text, hits


URL_RE = re.compile(r"https?://\S+|www\.\S+|\b[\w.+-]+@[\w-]+\.[\w.]+|[@#][\w.]+")


def _protect(text):
    saved = []

    def keep(m):
        saved.append(m.group(0))
        return f"\u0001{len(saved) - 1}\u0001"

    return URL_RE.sub(keep, text), saved


def _restore(text, saved):
    return re.sub("\u0001(\\d+)\u0001", lambda m: saved[int(m.group(1))], text)


def load_lexicon(lang):
    code = (lang or "en").lower().split("-")[0]
    path = os.path.join(common.DATA_DIR, "lexicon", f"{code}.json")
    if not os.path.exists(path):
        return None
    import json
    with open(path, encoding="utf-8") as fh:
        lex = json.load(fh)
    user = os.path.join(common.home(), f"lexicon-{code}.json")
    if os.path.exists(user):  # the user's own additions win
        with open(user, encoding="utf-8") as fh:
            extra = json.load(fh)
        lex["swap"] = extra.get("swap", []) + lex.get("swap", [])
        lex["flag"] = lex.get("flag", []) + extra.get("flag", [])
    return lex


def _case_like(src, repl):
    if not repl:
        return repl
    if src.isupper() and len(src) > 2:
        return repl.upper()
    if src[:1].isupper():
        return repl[:1].upper() + repl[1:]
    return repl


CUT = "\u0002"  # marks where a phrase was removed, so only those spots get re-capitalised


def swap_words(text, lex):
    hits = []
    for entry in sorted(lex.get("swap", []), key=lambda e: -len(e["find"])):
        find = entry["find"]
        left = r"\b" if find[:1].isalnum() else ""
        right = r"\b" if find[-1:].isalnum() else ""
        body = left + re.escape(find).replace(r"\ ", r"\s+") + right
        if not entry["to"]:
            body += r"[ \t]*,?[ \t]*"
        pat = re.compile(body, re.IGNORECASE)
        found = pat.findall(text)
        if found:
            hits.append({"find": find, "to": entry["to"] or "(cut)", "count": len(found), "kind": entry.get("kind", "")})
            text = pat.sub(lambda m: _case_like(m.group(0), entry["to"]) if entry["to"] else CUT, text)
    if CUT in text:
        def recap(m):
            before, ch = m.group(1), m.group(2)
            return before + (ch.upper() if re.search(r"(?:^|[.!?]\s*|\n\s*)$", before) else ch)
        text = re.sub(r"(^|[\s\S]{0,3})" + CUT + r"+\s*(\w?)", lambda m: recap(m), text)
        text = text.replace(CUT, "")
        text = re.sub(r"[ \t]{2,}", " ", text)
        text = re.sub(r"(?m)^[ \t]+(?=\S)", "", text)
        text = re.sub(r"(?m)^([,;:.]\s*)+", "", text)
        text = re.sub(r" +([,.;:!?])", r"\1", text)
    return text, hits


def find_flags(text, lex):
    out = []
    for f in (lex or {}).get("flag", []):
        try:
            matches = list(re.finditer(f["pattern"], text, re.IGNORECASE | re.MULTILINE))
        except re.error:
            continue
        if len(matches) >= f.get("min", 1):
            sample = matches[0].group(0).strip().replace("\n", " ")[:70]
            out.append({"name": f["name"], "count": len(matches), "example": sample, "fix": f["fix"]})
    return out


def polish(text, lang="en", keep_dashes=False):
    text, saved = _protect(text)
    text, inv = clean_invisible(text, lang)
    text, typo = clean_typography(text, keep_dashes)
    lex = load_lexicon(lang)
    swaps = []
    if lex:
        text, swaps = swap_words(text, lex)
    text = _restore(text, saved)
    flags = find_flags(text, lex)
    return text, {"invisible": inv, "typography": typo, "swaps": swaps, "flags": flags,
                  "lexicon": bool(lex)}


def cmd_polish(args):
    lang = args.lang or common.profile_value("language", "en")
    src = common.read_input(args.file)
    clean, rep = polish(src, lang, args.keep_dashes)
    if args.json:
        common.emit_json({"text": clean, "report": rep, "language": lang})
        return 0
    if args.output:
        common.write_output(clean, args.output)
    elif not args.report_only:
        print(clean.rstrip("\n"))
    if args.report or args.report_only or args.output:
        print("\n" + "-" * 60)
        print(f"POLISH REPORT  (language: {lang}{'' if rep['lexicon'] else ', no word list for this language'})")
        total = sum(rep["invisible"].values())
        print(f"  hidden characters removed: {total}")
        for k, v in rep["invisible"].items():
            print(f"    {v:4} x {k}")
        print(f"  typography fixes: {sum(rep['typography'].values())}")
        for k, v in rep["typography"].items():
            print(f"    {v:4} x {k}")
        print(f"  word swaps: {sum(s['count'] for s in rep['swaps'])}")
        for s in rep["swaps"]:
            print(f"    {s['count']:4} x {s['find']!r} -> {s['to']!r}")
        if rep["flags"]:
            print("  NEEDS A HUMAN EDIT (not changed automatically):")
            for f in rep["flags"]:
                print(f"    - {f['name']} x{f['count']}: \"{f['example']}\"\n        {f['fix']}")
        if args.output:
            print(f"\n  clean text written to {args.output}")
    return 0


# ------------------------------------------------------------------ check

CONTRACTION_RE = re.compile(r"\b\w+['\u2019](?:t|s|re|ve|ll|d|m)\b", re.IGNORECASE)
PERSON_RE = re.compile(r"\b(?:i|i'm|i've|my|me|we|our|you|your|you're)\b", re.IGNORECASE)


def _rhythm(text):
    lens = [len(common.words(s)) for s in common.sentences(text)]
    if len(lens) < 3:
        return 70.0, f"only {len(lens)} sentence(s), rhythm not measurable"
    mean = statistics.mean(lens)
    spread = statistics.pstdev(lens) / mean if mean else 0
    return common.ramp(spread, 0.2, 0.65), f"sentence-length spread {spread:.2f} (aim for 0.5+)"


def _concrete(text):
    w = common.words(text)
    if not w:
        return 0.0, "no words"
    nums = common.count_numbers(text)
    names = len(re.findall(r"(?<![.!?]\s)(?<!^)\b[A-Z][a-z]{2,}", text, re.M))
    per100 = (nums * 2 + names) / len(w) * 100
    return common.ramp(per100, 0.5, 6.0), f"{nums} numbers, {names} names per {len(w)} words"


def _filler(text, lex):
    if not lex:
        return None, "no word list for this language"
    w = common.words(text)
    _, swaps = swap_words(text, lex)
    count = sum(s["count"] for s in swaps)
    per100 = count / max(len(w), 1) * 100
    top = ", ".join(s["find"] for s in swaps[:4])
    return common.ramp(per100, 3.0, 0.0), f"{count} filler phrase(s)" + (f": {top}" if top else "")


def _tells(text, lang):
    _, inv = clean_invisible(text, lang)
    _, typo = clean_typography(text)
    hidden = sum(inv.values())
    marks = sum(typo.values())
    emoji_lines = len(re.findall(r"(?m)^\s*[✅✔➡⭐⚡\U0001F449\U0001F680\U0001F525\U0001F4A1\U0001F3AF]", text))
    per1k = (hidden * 4 + marks + emoji_lines * 2) / max(len(text), 1) * 1000
    return common.ramp(per1k, 10.0, 0.0), f"{hidden} hidden chars, {marks} typographic tells, {emoji_lines} emoji bullets"


def _voice(text):
    w = common.words(text)
    if not w:
        return 0.0, "no words"
    contractions = len(CONTRACTION_RE.findall(text)) / len(w) * 100
    person = len(PERSON_RE.findall(text)) / len(w) * 100
    questions = text.count("?")
    score = common.ramp(contractions, 0, 3.0) * 0.45 + common.ramp(person, 0.5, 6.0) * 0.4 + min(questions, 2) * 7.5
    return common.clamp(score), f"{contractions:.1f} contractions and {person:.1f} I/you per 100 words, {questions} question(s)"


def check(text, lang="en", short=False):
    lex = load_lexicon(lang)
    english = common.is_english(lang)
    short = short or len(common.words(text)) < 40
    results = {"TELLS": _tells(text, lang)} if short else {"RHYTHM": _rhythm(text), "TELLS": _tells(text, lang)}
    filler = _filler(text, lex)
    if filler[0] is not None:
        results["FILLER"] = filler
    if short:
        pass
    else:
        results["CONCRETE"] = _concrete(text) if english else (
            common.ramp(common.count_numbers(text) / max(len(common.words(text)), 1) * 200, 0.5, 6.0), "numbers only (non-English)")
    if english and not short:
        results["VOICE"] = _voice(text)
    scores = [max(v[0], 1.0) for v in results.values()]
    # geometric mean: one weak check drags the total down, the way it does for a reader
    overall = statistics.geometric_mean(scores)
    weakest = min(results, key=lambda k: results[k][0])
    verdict = "PASS" if overall >= 68 and results[weakest][0] >= 50 else "FIX"
    return {"checks": {k: {"score": round(v[0], 1), "detail": v[1]} for k, v in results.items()},
            "overall": round(overall, 1), "verdict": verdict, "weakest": weakest,
            "skipped": ([] if english else ["VOICE (English only)"]) + (["RHYTHM, CONCRETE, VOICE (short text)"] if short else [])}


def _render_check(res, label=None):
    if label:
        print(f"[{label}]")
    for name, c in res["checks"].items():
        print(f"  {name:<9} {common.meter(c['score'])} {c['score']:5.1f}  {c['detail']}")
    if res["skipped"]:
        print("  skipped:  " + ", ".join(res["skipped"]))
    print(f"  HUMAN SCORE {res['overall']:.1f}  {res['verdict']}" +
          ("" if res["verdict"] == "PASS" else f"   (fix {res['weakest']} first)"))


def cmd_check(args):
    lang = args.lang or common.profile_value("language", "en")
    results = []
    for path in args.files or ["-"]:
        text = common.read_input(path)
        results.append((path, check(text, lang, getattr(args, "short", False))))
    if args.json:
        common.emit_json([{"file": p, **r} for p, r in results])
        return 0
    for p, r in results:
        _render_check(r, None if len(results) == 1 else p)
        print()
    if len(results) == 2:
        a, b = results[0][1]["overall"], results[1][1]["overall"]
        print(f"CHANGE  {a:.1f} -> {b:.1f}  ({b - a:+.1f})")
    return 0 if results[-1][1]["verdict"] == "PASS" else 1
