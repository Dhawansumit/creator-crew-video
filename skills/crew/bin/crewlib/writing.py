"""hook, timing, preview and title: the checks that run before something is posted.

These are heuristics computed from the text alone. They catch weak drafts; they
do not predict views. Each report says which checks ran and why.
"""

import re
import statistics

from . import common
from .data import classify_hook, profile_value

# platform -> how the opening is consumed
PLATFORMS = {
    "reel":     {"label": "Instagram Reel / short video", "kind": "spoken", "seconds": 3.0},
    "short":    {"label": "YouTube Short", "kind": "spoken", "seconds": 3.0},
    "youtube":  {"label": "YouTube long-form intro", "kind": "spoken", "seconds": 12.0},
    "linkedin": {"label": "LinkedIn post opening", "kind": "read", "chars": 140},
    "caption":  {"label": "Instagram caption opening", "kind": "read", "chars": 125},
    "title":    {"label": "YouTube title", "kind": "read", "chars": 60},
}

STAKES_RE = re.compile(r"\b(?:mistake|lost|lose|losing|wrong|never|stop|cost|costing|quit|fail(?:ed|ing)?|broke|"
                       r"risk|secret|nobody|no one|warning|before|regret|worst|biggest|without|wasted?|"
                       r"refund|fired|rejected|ignored|myth|lie|dead|killing|problem|why|truth|"
                       r"now|used to|became|instead|but|vs|until|finally|only|exact)\b", re.I)
GAP_RE = re.compile(r"\?|\b(?:here'?s (?:why|how|what)|the reason|until|turns out|what happened|"
                    r"the (?:one|only)|guess|surprised|nobody expected|but then|so i|this is why|"
                    r"number \d|the \w+ one)\b", re.I)
AUDIENCE_RE = re.compile(r"\b(?:you|your|you'?re|if you)\b", re.I)
SELF_RE = re.compile(r"\b(?:i|my|me|i'?m|i'?ve|we|our)\b", re.I)
SOFT_OPEN_RE = re.compile(r"^\s*(?:hey|hi|hello|so,? |okay|ok,? |today|in this (?:video|post)|welcome|"
                          r"i wanted to|i want to talk|let'?s talk|quick (?:post|video)|have you ever)\b", re.I)


def _wpm():
    try:
        return float(profile_value("speaking_wpm", 160))
    except (TypeError, ValueError):
        return 160.0


def score_hook(line, platform="reel", lang="en"):
    plat = PLATFORMS.get(platform, PLATFORMS["reel"])
    w = common.words(line)
    n = max(len(w), 1)
    english = common.is_english(lang)
    res = {}

    # FIT: can it be consumed in the window the platform gives you?
    if plat["kind"] == "spoken":
        first = common.sentences(line)
        n = max(len(common.words(first[0] if first else line)), 1) if plat["seconds"] < 6 else n
        secs = n / _wpm() * 60
        res["FIT"] = (common.ramp(secs, plat["seconds"] * 2.2, plat["seconds"]) if secs > plat["seconds"] else 100.0,
                      f"first sentence {n} words, about {secs:.1f}s to say (window {plat['seconds']:.0f}s)" if plat["seconds"] < 6
                      else f"{n} words, about {secs:.1f}s to say (window {plat['seconds']:.0f}s)")
    else:
        chars = len(line)
        res["FIT"] = (100.0 if chars <= plat["chars"] else common.ramp(chars, plat["chars"] * 1.8, plat["chars"]),
                      f"{chars} chars (visible before the cut: about {plat['chars']})")

    nums = common.count_numbers(line)
    caps = len(re.findall(r"(?<!^)(?<![.!?] )\b[A-Z][a-z]{2,}", line))
    res["CONCRETE"] = (common.clamp(nums * 45 + caps * 20 + (15 if n <= 14 else 0)),
                       f"{nums} number(s), {caps} name(s)")

    if english:
        stakes = len(STAKES_RE.findall(line))
        contrast = 25 if common.count_numbers(line) >= 2 else 0
        res["STAKES"] = (common.clamp(20 + stakes * 30 + contrast + (15 if "?" in line else 0)),
                         f"{stakes} tension word(s)" + (", number contrast" if contrast else ""))
        first_hit = None
        for idx, token in enumerate(w):
            if STAKES_RE.fullmatch(token) or re.fullmatch(r"\d[\d,.]*", token):
                first_hit = idx
                break
        pos = (first_hit / n) if first_hit is not None else 1.0
        res["FRONT"] = (common.ramp(pos, 0.85, 0.15), "payload in the first third" if pos <= 0.34
                        else ("payload late in the line" if first_hit is not None else "no payload word found"))
        aud, me = len(AUDIENCE_RE.findall(line)), len(SELF_RE.findall(line))
        res["AIM"] = (common.clamp(25 + aud * 45 + me * 35), f"{aud} 'you', {me} 'I/we'")
        gap = len(GAP_RE.findall(line))
        soft = bool(SOFT_OPEN_RE.search(line))
        res["PULL"] = (common.clamp(50 + gap * 30 + (10 if common.count_numbers(line) else 0) - (50 if soft else 0)),
                       ("soft opener - cut the warm-up. " if soft else "") + f"{gap} open-loop cue(s)")
    scores = [max(v[0], 1.0) for v in res.values()]
    # half average, half geometric mean: one dead property still costs you, but does not zero a good line
    overall = 0.5 * statistics.mean(scores) + 0.5 * statistics.geometric_mean(scores)
    weakest = min(res, key=lambda k: res[k][0])
    return {"line": line, "platform": platform, "overall": round(overall, 1), "band": common.band(overall),
            "weakest": weakest, "formula": classify_hook(line) if english else "n/a",
            "checks": {k: {"score": round(v[0], 1), "detail": v[1]} for k, v in res.items()},
            "skipped": [] if english else ["STAKES", "FRONT", "AIM", "PULL (English word lists)"]}


def cmd_hook(args):
    lang = args.lang or profile_value("language", "en")
    if args.line:
        lines = [args.line]
    else:
        lines = [l.strip() for l in common.read_input(args.file).splitlines() if l.strip() and not l.startswith("#")]
    results = sorted((score_hook(l, args.platform, lang) for l in lines), key=lambda r: -r["overall"])
    if args.json:
        common.emit_json(results)
        return 0
    print(f"HOOKS  {PLATFORMS.get(args.platform, PLATFORMS['reel'])['label']}   ranked")
    for i, r in enumerate(results, 1):
        mark = "->" if i == 1 else "  "
        print(f"{mark} {r['overall']:5.1f} {r['band']:<7} [{r['formula']}] {r['line'][:80]}")
        if len(results) == 1 or args.detail:
            for name, c in r["checks"].items():
                print(f"       {name:<9} {common.meter(c['score'], 14)} {c['score']:5.1f}  {c['detail']}")
            if r["skipped"]:
                print("       skipped: " + ", ".join(r["skipped"]))
        print(f"       weakest: {r['weakest']}")
    if results and results[0]["overall"] < 55:
        print("\nNone of these is strong yet. Go back to the idea: what is the one specific, true thing?")
    return 0


# ------------------------------------------------------------------ timing

SCREEN_RE = re.compile(r"^\s*(?:\[(?:screen|text|on-?screen)\]|(?:screen|text|on-?screen)\s*:)\s*(.+)$", re.I)
CUE_RE = re.compile(r"^\s*\[[^\]]*\]\s*$")  # any line that is only [a label] is a cue, not speech
REHOOK_RE = re.compile(r"re-?hook|hook|open loop|payoff", re.I)


def cmd_timing(args):
    text = common.read_input(args.file)
    wpm = args.wpm or _wpm()
    plat = args.platform
    limits = {"reel": (3, 5.0), "short": (3, 5.0), "youtube": (15, 14)}[plat]
    beats, screens, markers = [], [], []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if CUE_RE.match(line):
            if REHOOK_RE.search(line):
                markers.append(len(beats))
            continue
        m = SCREEN_RE.match(line)
        if m:
            screens.append((len(beats), m.group(1).strip()))
            continue
        beats.append(line)
    if len(beats) == 1:  # one paragraph: split into sentences
        beats = common.sentences(beats[0])
    if not beats:
        print("No spoken lines found.")
        return 1
    t = 0.0
    rows, flags = [], []
    dry_run = 0
    for i, b in enumerate(beats):
        n = len(common.words(b))
        dur = n / wpm * 60 + 0.25
        concrete = common.count_numbers(b) > 0 or bool(re.search(r"(?<!^)\b[A-Z][a-z]{2,}", b))
        dry_run = 0 if concrete else dry_run + 1
        note = ""
        first = common.sentences(b)
        hook_dur = len(common.words(first[0] if first else b)) / wpm * 60
        if i == 0 and hook_dur > limits[0]:
            note = f"HOOK first sentence runs {hook_dur:.1f}s (keep under {limits[0]}s)"
        elif dur > limits[1]:
            note = f"LONG beat {dur:.1f}s: split it or cut on the visual"
        elif dry_run == 3:
            note = "3 beats with nothing concrete: add a number, name or example"
        if note:
            flags.append(f"beat {i + 1}: {note}")
        rows.append((t, dur, b, note))
        t += dur
    total = t
    hook_words = {w.lower() for w in common.words(beats[0]) if len(w) > 3}
    last_words = {w.lower() for w in common.words(beats[-1]) if len(w) > 3}
    loops = bool(hook_words & last_words)
    if args.target:
        drift = (total - args.target) / args.target
        if abs(drift) > 0.15:
            flags.append(f"length {total:.1f}s vs target {args.target}s ({drift:+.0%})")
    starts = [r[0] for r in rows]
    hook_times = [0.0] + [starts[i] if i < len(starts) else total for i in markers]
    if plat == "youtube":
        for a, b in zip(hook_times, hook_times[1:] + [total]):
            if b - a > 90:
                flags.append(f"{b - a:.0f}s without a re-hook ({int(a // 60)}:{a % 60:04.1f} to {int(b // 60)}:{b % 60:04.1f}); "
                             "add a [re-hook] line with a new open question")
    for idx, s in screens:
        if len(common.words(s)) > 6:
            flags.append(f"screen text '{s[:40]}' is {len(common.words(s))} words (keep to 6)")

    if args.json:
        common.emit_json({"wpm": wpm, "total_seconds": round(total, 1), "loops": loops,
                          "beats": [{"start": round(s, 1), "seconds": round(d, 1), "line": b, "flag": f} for s, d, b, f in rows],
                          "screen": [{"after_beat": i, "text": s} for i, s in screens], "flags": flags})
        return 0
    print(f"TIMING  {len(beats)} beats  {total:.1f}s at {wpm:.0f} wpm" + (f"  (target {args.target}s)" if args.target else ""))
    for s, d, b, f in rows:
        print(f"  {int(s // 60)}:{s % 60:04.1f}  {d:4.1f}s  {b[:70]}" + (f"\n                 ^ {f}" if f else ""))
    if screens:
        print("\n  ON-SCREEN TEXT")
        for i, s in screens:
            print(f"    after beat {i}: {s}")
    if plat in ("reel", "short"):
        print(f"\n  loop: {'yes, the ending echoes the hook' if loops else 'no - echo a word from the hook in the last line so a replay feels seamless'}")
    print("\n  " + ("CLEAN - ready to record." if not flags else f"{len(flags)} thing(s) to fix:"))
    for f in flags:
        print(f"    - {f}")
    return 0 if not flags else 1


# ----------------------------------------------------------------- preview

PREVIEW = {
    "instagram": {"cut": 125, "limit": 2200, "max_tags": 5, "hard_tags": 30, "name": "Instagram caption"},
    "linkedin": {"cut": 140, "limit": 3000, "max_tags": 3, "hard_tags": 30, "name": "LinkedIn post", "cut_desktop": 210},
    "youtube": {"cut": 150, "limit": 5000, "max_tags": 3, "hard_tags": 15, "name": "YouTube description"},
}
CTA_RE = re.compile(r"\b(?:comment|save|share|follow|subscribe|dm me|link in bio|reply|tag|download|sign up|join|"
                    r"book|grab|get the|click|watch)\b", re.I)


def _box(text, width=62):
    lines = []
    for para in text.split("\n"):
        while len(para) > width:
            cut = para.rfind(" ", 0, width)
            cut = cut if cut > 0 else width
            lines.append(para[:cut])
            para = para[cut:].lstrip()
        lines.append(para)
    out = ["  +" + "-" * (width + 2) + "+"]
    out += [f"  | {l:<{width}} |" for l in lines]
    out.append("  +" + "-" * (width + 2) + "+")
    return "\n".join(out)


def cmd_preview(args):
    text = common.read_input(args.file).strip()
    p = PREVIEW[args.platform]
    cut = args.cut or p["cut"]
    visible = text[:cut]
    if len(text) > cut:
        space = visible.rfind(" ")
        visible = (visible[:space] if space > cut * 0.6 else visible) + " ... more"
    first_line = text.split("\n", 1)[0]
    tags = re.findall(r"(?<!\w)#\w+", text)
    mentions = re.findall(r"(?<!\w)@[\w.]+", text)
    links = re.findall(r"https?://\S+", text)
    checks = []

    def add(ok, label, detail):
        checks.append(("ok" if ok is True else ("WARN" if ok is None else "FIX"), label, detail))

    add(not SOFT_OPEN_RE.search(first_line), "opening", "starts with the point" if not SOFT_OPEN_RE.search(first_line)
        else "opens with a warm-up; move the strongest line first")
    add(not first_line.lstrip().startswith(("#", "@")), "first word", "no tag or mention at the very start")
    hook_in_window = len(first_line) <= cut
    add(hook_in_window or None, "first line fits", f"{len(first_line)} chars of {cut} visible")
    add(len(text) <= p["limit"], "length", f"{len(text)} / {p['limit']} chars")
    if len(tags) > p["hard_tags"]:
        add(False, "hashtags", f"{len(tags)} tags - over the platform limit of {p['hard_tags']}")
    else:
        add(len(tags) <= p["max_tags"] or None, "hashtags", f"{len(tags)} (aim for {p['max_tags']} or fewer, specific ones)")
    tail = text[-300:]
    closing_q = bool(re.search(r"\?\s*(?:#\w+\s*)*$", text))
    has_cta = bool(CTA_RE.search(tail)) or closing_q
    add(has_cta or None, "call to action", ("ends on a question" if closing_q else "found near the end") if has_cta
        else "no clear ask at the end - one ask, not three")
    if args.platform == "linkedin":
        add(not links or None, "links", "none in the body" if not links
            else f"{len(links)} link(s) in the body - many creators move links to the first comment")
        long_paras = [para for para in text.split("\n\n") if len(para) > 300]
        add(not long_paras or None, "white space", "short paragraphs" if not long_paras else f"{len(long_paras)} paragraph(s) over 300 chars")
    if args.platform == "youtube":
        has_chapters = bool(re.search(r"(?m)^\s*0?0:00\b", text))
        add(has_chapters or None, "chapters", "chapter list found" if has_chapters else "no 00:00 chapter list (run crew.py chapters)")
    if args.keywords:
        for kw in [k.strip() for k in args.keywords.split(",") if k.strip()]:
            add(kw.lower() in visible.lower() or None, f"keyword '{kw}'", "in the visible part" if kw.lower() in visible.lower()
                else "not in the visible part")

    if args.json:
        common.emit_json({"platform": args.platform, "visible": visible, "checks": checks,
                          "hashtags": tags, "mentions": mentions, "links": links})
        return 0
    print(f"PREVIEW  {p['name']} - what people see before they tap")
    print(_box(visible))
    if args.platform == "linkedin":
        print(f"  (mobile cut shown at {cut}; desktop shows about {p['cut_desktop']})")
    for status, label, detail in checks:
        print(f"  [{status:>4}] {label:<18} {detail}")
    fails = sum(1 for c in checks if c[0] == "FIX")
    return 0 if not fails else 1


# ------------------------------------------------------------------ title

CLICKBAIT_RE = re.compile(r"\b(?:shocking|insane|crazy|unbelievable|you won'?t believe|mind[- ]?blowing|gone wrong)\b", re.I)


def score_title(title, thumb=""):
    tw = [w.lower() for w in common.words(title)]
    th = [w.lower() for w in common.words(thumb)]
    res = {}
    length = len(title)
    res["LENGTH"] = (100.0 if length <= 50 else common.ramp(length, 90, 50), f"{length} chars (mobile shows ~45-50, desktop ~60)")
    nums = common.count_numbers(title)
    res["SPECIFIC"] = (common.clamp(40 + nums * 35 + (20 if re.search(r"(?<!^)\b[A-Z][a-z]{2,}", title) else 0)
                                    - (35 if CLICKBAIT_RE.search(title) else 0)),
                       f"{nums} number(s)" + (", vague hype words" if CLICKBAIT_RE.search(title) else ""))
    contrast = common.count_numbers(title) >= 2
    pull = 30 + len(STAKES_RE.findall(title)) * 30 + len(GAP_RE.findall(title)) * 25 + (30 if contrast else 0)
    res["PULL"] = (common.clamp(pull), "before/after contrast" if contrast else (
        "tension or curiosity present" if STAKES_RE.search(title) or GAP_RE.search(title) else "no tension or open question"))
    caps_words = [w for w in common.words(title) if len(w) > 2 and w.isupper()]
    res["TONE"] = (100.0 - min(len(caps_words), 4) * 20, f"{len(caps_words)} all-caps word(s)")
    if thumb:
        overlap = {w for w in th if len(w) > 2} & {w for w in tw if len(w) > 2}
        res["PAIRING"] = (common.clamp(100 - len(overlap) * 35 - max(len(th) - 4, 0) * 15),
                          f"thumbnail {len(th)} word(s), {len(overlap)} repeated from title" +
                          (f" ({', '.join(sorted(overlap))})" if overlap else ""))
    scores = [max(v[0], 1.0) for v in res.values()]
    overall = 0.5 * statistics.mean(scores) + 0.5 * statistics.geometric_mean(scores)
    return {"title": title, "thumb": thumb, "overall": round(overall, 1), "band": common.band(overall),
            "checks": {k: {"score": round(v[0], 1), "detail": v[1]} for k, v in res.items()},
            "mobile_view": title if len(title) <= 48 else title[:46].rstrip() + "..."}


def cmd_title(args):
    pairs = []
    if args.title:
        pairs.append((args.title, args.thumb or ""))
    else:
        for line in common.read_input(args.file).splitlines():
            if not line.strip():
                continue
            t, _, th = line.partition("||")
            pairs.append((t.strip(), th.strip()))
    results = sorted((score_title(t, th) for t, th in pairs), key=lambda r: -r["overall"])
    if args.json:
        common.emit_json(results)
        return 0
    print("TITLE + THUMBNAIL  ranked")
    for i, r in enumerate(results, 1):
        print(f"{'->' if i == 1 else '  '} {r['overall']:5.1f} {r['band']:<7} {r['title']}" + (f"   || {r['thumb']}" if r["thumb"] else ""))
        for name, c in r["checks"].items():
            print(f"       {name:<9} {common.meter(c['score'], 14)} {c['score']:5.1f}  {c['detail']}")
        print(f"       on a phone: {r['mobile_view']}")
    return 0
