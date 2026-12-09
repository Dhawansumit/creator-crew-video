"""Transcript and video tools: cuts, chapters, shorts, retention.

Reads .srt, .vtt or Whisper-style .json transcripts. Never touches media files;
everything here prints a plan that you apply in your own editor.
"""

import json
import re
import statistics

from . import common
from .data import read_table, to_number

TS_RE = re.compile(r"(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{1,3})")


def _ts(s):
    m = TS_RE.search(s)
    if not m:
        return None
    h, mnt, sec, ms = m.groups()
    return int(h or 0) * 3600 + int(mnt) * 60 + int(sec) + int(ms.ljust(3, "0")) / 1000


def load_transcript(path):
    text = common.read_input(path)
    stripped = text.lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        data = json.loads(text)
        segs = data.get("segments", data) if isinstance(data, dict) else data
        return [(float(s["start"]), float(s["end"]), s.get("text", "").strip()) for s in segs]
    cues = []
    for block in re.split(r"\n\s*\n", text.replace("\r", "")):
        lines = [l for l in block.strip().split("\n") if l.strip()]
        for i, l in enumerate(lines):
            if "-->" in l:
                a, b = l.split("-->")[:2]
                start, end = _ts(a), _ts(b)
                body = " ".join(lines[i + 1:])
                body = re.sub(r"<[^>]+>", "", body).strip()
                if start is not None and end is not None and body:
                    cues.append((start, end, body))
                break
    return cues


def mmss_tenths(t):
    t = max(0.0, t)
    m, sec = divmod(t, 60)
    return f"{int(m):02d}:{sec:04.1f}"


def mmss(t):
    t = max(0, int(round(t)))
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


# --------------------------------------------------------------------- cuts

FILLER_ONLY_RE = re.compile(r"^(?:\W*(?:um+|uh+|er+|ah+|hmm+|like|you know|so|so yeah|okay|ok|right|basically|"
                            r"actually|i mean|kind of|sort of|anyway)\W*)+$", re.I)
FILLER_WORD_RE = re.compile(r"\b(?:um+|uh+|er+|you know|i mean|basically|kind of|sort of)\b", re.I)


def _norm(s):
    return " ".join(common.words(s.lower()))


def find_cuts(cues, floor=0.7):
    """Return (start, end, kind, note) for dead air, filler-only cues and first takes of retakes."""
    cuts = []
    for i, (s, e, t) in enumerate(cues):
        if i:
            gap = s - cues[i - 1][1]
            if gap > floor:
                keep = 0.25
                cuts.append((cues[i - 1][1] + keep / 2, s - keep / 2, "DEAD AIR", f"{gap:.1f}s pause"))
        if FILLER_ONLY_RE.match(t):
            cuts.append((s, e, "FILLER", t[:40]))
        if i + 1 < len(cues):
            a, b = _norm(t).split()[:4], _norm(cues[i + 1][2]).split()[:4]
            if len(a) >= 3 and a == b:
                cuts.append((s, e, "RETAKE", f"first take of '{' '.join(a)}...'"))
    return sorted(cuts)


def cmd_cuts(args):
    cues = load_transcript(args.file)
    if not cues:
        print("No cues found. Give an .srt, .vtt or Whisper .json transcript.")
        return 1
    cuts = find_cuts(cues, args.floor)
    filler_words = sum(len(FILLER_WORD_RE.findall(t)) for _, _, t in cues)
    saved = sum(max(0, b - a) for a, b, _, _ in cuts)
    runtime = cues[-1][1]
    if args.json:
        common.emit_json({"runtime": runtime, "saved": round(saved, 1), "filler_words_inside_cues": filler_words,
                          "cuts": [{"start": round(a, 2), "end": round(b, 2), "type": k, "note": n} for a, b, k, n in cuts]})
        return 0
    print(f"CUT LIST  {len(cuts)} cuts   saves {saved:.1f}s   {mmss(runtime)} -> {mmss(runtime - saved)}")
    for a, b, kind, note in cuts:
        print(f"  {mmss_tenths(a)} - {mmss_tenths(b)}  {kind:<8} {note}")
    print(f"\n  {filler_words} filler word(s) inside spoken lines (um, you know, basically...). Trim those in the edit too.")
    print("  Nothing was cut. Apply this list in your editor (CapCut, Premiere, DaVinci, Descript...).")
    return 0


# ----------------------------------------------------------------- chapters

STOP = set("""a an the and or but so to of in on at for with from by is are was were be been it this that
these those i you we they he she my your our their me us them just like really very can will would
could should do does did not no yes have has had what when where how why which who about into out up
then than there here also get got going gonna want know think one two all some more most much""".split())


def _keywords(text, n=3):
    counts = {}
    for w in common.words(text.lower()):
        if len(w) > 3 and w not in STOP:
            counts[w] = counts.get(w, 0) + 1
    return [w for w, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n]]


CHAPTER_LINE_RE = re.compile(r"^\s*((?:\d+:)?\d{1,2}:\d{2})\s+(.+)$")


def validate_chapter_list(text):
    entries = []
    for line in text.splitlines():
        m = CHAPTER_LINE_RE.match(line)
        if m:
            parts = [int(x) for x in m.group(1).split(":")]
            secs = sum(v * 60 ** i for i, v in enumerate(reversed(parts)))
            entries.append((secs, m.group(2).strip()))
    problems = []
    if not entries:
        return entries, ["no chapter lines found (format: 00:00 Title)"]
    if entries[0][0] != 0:
        problems.append("first chapter must be 00:00")
    if len(entries) < 3:
        problems.append("YouTube needs at least 3 chapters")
    for (a, t1), (b, _) in zip(entries, entries[1:]):
        if b <= a:
            problems.append(f"'{t1}' is out of order")
        elif b - a < 10:
            problems.append(f"'{t1}' is shorter than 10 seconds")
    return entries, problems


def cmd_chapters(args):
    if args.validate:
        entries, problems = validate_chapter_list(common.read_input(args.file))
        print(f"CHAPTER CHECK  {len(entries)} chapters")
        print("VALID for YouTube." if not problems else "NOT VALID: " + "; ".join(problems))
        return 0 if not problems else 1
    cues = load_transcript(args.file)
    if len(cues) < 6:
        print("Transcript too short for chapters.")
        return 1
    runtime = cues[-1][1]
    target = args.target or max(3, min(12, int(runtime // 60)))
    candidates = []
    for i in range(1, len(cues)):
        gap = cues[i][0] - cues[i - 1][1]
        t = cues[i][0]
        before = " ".join(c[2] for c in cues if t - 60 <= c[0] < t)
        after = " ".join(c[2] for c in cues if t <= c[0] < t + 60)
        kb, ka = set(_keywords(before, 12)), set(_keywords(after, 12))
        shift = 1 - (len(kb & ka) / len(kb | ka)) if (kb | ka) else 0
        candidates.append((gap * 1.0 + shift * 1.5, t))
    picked = [0.0]
    for score, t in sorted(candidates, reverse=True):
        if len(picked) >= target:
            break
        if t < 10 or runtime - t < 10:
            continue
        if all(abs(t - p) >= max(10, runtime / (target * 2.5)) for p in picked):
            picked.append(t)
    picked.sort()
    chapters = []
    for i, start in enumerate(picked):
        end = picked[i + 1] if i + 1 < len(picked) else runtime
        seg = " ".join(c[2] for c in cues if start <= c[0] < end)
        title = "Intro" if i == 0 else " / ".join(_keywords(seg, 3)).title() or f"Part {i + 1}"
        chapters.append((start, end, title))
    problems = []
    if chapters[0][0] != 0:
        problems.append("first chapter must start at 00:00")
    if len(chapters) < 3:
        problems.append("YouTube needs at least 3 chapters")
    for s, e, t in chapters:
        if e - s < 10:
            problems.append(f"'{t}' is shorter than 10 seconds")
    if args.json:
        common.emit_json({"chapters": [{"start": mmss(s), "seconds": round(s, 1), "title": t} for s, e, t in chapters],
                          "valid": not problems, "problems": problems})
        return 0
    print("CHAPTERS  (draft titles from keywords - rewrite them in plain words)\n")
    for s, e, t in chapters:
        print(f"{mmss(s)} {t}")
    print("\n" + ("VALID for YouTube: starts at 00:00, 3+ chapters, each 10s+." if not problems
                  else "NOT VALID: " + "; ".join(problems)))
    return 0 if not problems else 1


# ------------------------------------------------------------------- shorts

WEAK_START_RE = re.compile(r"^\s*(?:and|but|so|because|which|that|it|this|they|he|she|also|then|like)\b", re.I)


def cmd_shorts(args):
    from .writing import score_hook
    cues = load_transcript(args.file)
    if not cues:
        print("No cues found.")
        return 1
    lang = args.lang or "en"
    windows = []
    for i in range(len(cues)):
        start = cues[i][0]
        if i and cues[i][0] - cues[i - 1][1] < 0.3 and not re.search(r"[.!?]\s*$", cues[i - 1][2]):
            continue  # must begin at a pause or a sentence boundary
        text = []
        for j in range(i, len(cues)):
            text.append(cues[j][2])
            dur = cues[j][1] - start
            if dur < args.min:
                continue
            if dur > args.max:
                break
            body = " ".join(text)
            if not re.search(r"[.!?]\s*$", cues[j][2]):
                continue
            first = common.sentences(body)[0] if common.sentences(body) else body
            hook = score_hook(first, "short", lang)["overall"]
            standalone = 0 if WEAK_START_RE.match(body) else 100
            density = common.count_numbers(body) / max(len(common.words(body)), 1) * 100
            score = hook * 0.55 + standalone * 0.25 + common.ramp(density, 0, 4) * 0.2
            windows.append((score, start, cues[j][1], first, body))
    picked = []
    for w in sorted(windows, reverse=True):
        if any(_norm(w[3]) == _norm(p[3]) for p in picked):
            continue
        if all(w[2] <= p[1] or w[1] >= p[2] for p in picked):
            picked.append(w)
        if len(picked) >= args.count:
            break
    if args.json:
        common.emit_json([{"score": round(s, 1), "start": mmss(a), "end": mmss(b), "seconds": round(b - a, 1),
                           "first_line": f, "text": t} for s, a, b, f, t in picked])
        return 0
    print(f"SHORTS HIDING IN THIS VIDEO  ({args.min}-{args.max}s, best first)\n")
    for n, (s, a, b, f, t) in enumerate(picked, 1):
        print(f"{n}. {mmss(a)} - {mmss(b)}  ({b - a:.0f}s)  score {s:.0f}")
        print(f"   opens with: \"{f[:90]}\"")
        if WEAK_START_RE.match(t):
            print("   note: starts mid-thought - record or caption a new first line")
        print()
    if not picked:
        print("No clean self-contained segments found. Try --min 15 --max 60.")
    return 0


# ---------------------------------------------------------------- retention

def cmd_retention(args):
    rows = read_table(common.read_input(args.file))
    if not rows:
        print("Empty file.")
        return 1
    keys = list(rows[0].keys())
    pos_key = next((k for k in keys if any(x in k for x in ("position", "time", "second", "progress", "video"))), keys[0])
    ret_key = next((k for k in keys if any(x in k for x in ("retention", "watching", "audience", "percent", "%"))
                    and k != pos_key), keys[-1])
    pts = []
    for r in rows:
        p, v = to_number(r.get(pos_key)), to_number(r.get(ret_key))
        if p is not None and v is not None:
            pts.append((p, v))
    if len(pts) < 5:
        print(f"Could not read enough points (columns used: {pos_key}, {ret_key}).")
        return 1
    pts.sort()
    if max(v for _, v in pts) <= 1.5:
        pts = [(p, v * 100) for p, v in pts]
    is_ratio = max(p for p, _ in pts) <= 1.0
    is_percent = is_ratio or max(p for p, _ in pts) <= 100 and args.duration
    dur = args.duration
    looks_percent = is_ratio or max(p for p, _ in pts) <= 100
    if looks_percent and not dur:
        print("NOTE: positions look like percentages of the video. Pass --duration SECONDS for real")
        print("      timestamps and the 30-second hook figure. Showing percentages only.\n")
        is_percent = True

    def secs(p):
        if is_ratio:
            return p * dur if dur else None
        if is_percent:
            return p / 100 * dur if dur else None
        return p

    def label(p):
        s = secs(p)
        return mmss(s) if s is not None else f"{p * 100 if is_ratio else p:.0f}%"

    start_v = pts[0][1]
    at30 = None
    for p, v in pts:
        s = secs(p)
        if s is not None and s >= 30:
            at30 = v
            break
    drops = []
    for (p1, v1), (p2, v2) in zip(pts, pts[1:]):
        drops.append((v1 - v2, p1, p2, v1, v2))
    body = drops[len(drops) // 10: -max(len(drops) // 10, 1)] or drops
    typical = statistics.median([d[0] for d in body]) if body else 0
    def after_hook(d):
        s = secs(d[1])
        return s >= 30 if s is not None else d[1] >= (0.1 if is_ratio else 10)
    big_drops = [d for d in sorted(drops, reverse=True) if d[0] > max(typical * 3, 2.0) and after_hook(d)][:3]
    spikes = [d for d in drops if d[0] < -1.0][:3]
    mid = [pt for pt in pts if 0.2 <= (pts.index(pt) / len(pts)) <= 0.8]
    slide = (mid[0][1] - mid[-1][1]) / max(len(mid), 1) * 10 if len(mid) > 2 else 0
    cues = load_transcript(args.transcript) if args.transcript else []

    def said_at(p):
        s = secs(p)
        if s is None or not cues:
            return ""
        near = [c for c in cues if c[0] <= s + 2 and c[1] >= s - 3]
        return " ".join(c[2] for c in near)[:110]

    if args.json:
        common.emit_json({"start": start_v, "at_30s": at30, "sharp_drops": [{"from": label(c[1]), "to": label(c[2]), "drop": round(c[0], 1),
                          "said": said_at(c[1])} for c in big_drops], "rewatch_spikes": [label(s[1]) for s in spikes],
                          "slide_per_10_points": round(slide, 2), "end": pts[-1][1]})
        return 0
    print("RETENTION")
    if at30 is not None:
        print(f"  OPENING DROP  {start_v:.0f}% -> {at30:.0f}% at 0:30  (lost {start_v - at30:.0f} points in the opening)")
    else:
        print(f"  start {start_v:.0f}%   (give --duration SECONDS to measure the first 30s)")
    print(f"  END        {pts[-1][1]:.0f}% still watching at the end")
    print(f"  STEADY FADE  about {slide:.1f} points lost per 10 samples through the middle")
    print("\n  SHARP DROPS (one moment pushed people out)")
    for c in big_drops:
        print(f"    {label(c[1])} -> {label(c[2])}: -{c[0]:.1f} points")
        if said_at(c[1]):
            print(f"      you were saying: \"{said_at(c[1])}\"")
    if not big_drops:
        print("    none - the drop-off is gradual")
    if spikes:
        print("\n  REWATCH SPIKES (people went back): " + ", ".join(label(s[1]) for s in spikes))
    print("\n  Fix order: the opening drop first, then the biggest sharp drop, then the steady fade.")
    return 0
