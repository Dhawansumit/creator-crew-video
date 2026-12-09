"""Profile, content log, analytics import, trend ranking and calendar export."""

import csv
import sys
import datetime as dt
import io
import os
import re
import statistics
import uuid

from . import common

PROFILE_FILE = "profile.md"
LOG_FILE = "log.csv"
LOG_FIELDS = ["date", "platform", "format", "skill", "hook_formula", "first_line", "status", "url", "notes"]

PROFILE_TEMPLATE = """# My Creator Crew profile

<!--
Every Creator Crew skill (Instagram, LinkedIn, YouTube) reads this one file.
Fill it in once. Edit it any time. Leave a line empty if it does not apply.
Easier: run /crew and answer the questions, or paste 3 of your own posts and
say "build my profile from these".
-->

## Basics

name:
niche:
audience:
offer:
language: en
timezone: auto
platforms: instagram, linkedin, youtube
hours_per_week:
posting_days:
speaking_wpm: 160
emoji: rarely
swearing: no
cta_keyword:
link:
handle_instagram:
handle_linkedin:
handle_youtube:
brand_color:
brand_font:

## How I sound

<!-- Paste 2-3 posts, captions or video transcripts that sound most like you. -->

## Words I use

## Words I never use

## What I believe that others in my niche do not

1.
2.
3.

## Proof I can use

<!-- Real numbers, results and stories only. The crew never invents proof.
If this is empty, drafts will contain {{your number}} for you to fill. -->

## Off limits

<!-- Topics, clients, numbers or claims you cannot post about. -->
"""

REQUIRED = ["niche", "audience", "language", "platforms"]
SECTION_RE = re.compile(r"^##\s+(.+?)\s*$", re.M)
KV_RE = re.compile(r"^([a-z_]+):[ \t]*(.*?)\s*$", re.M)


def profile_path():
    return os.path.join(common.home(), PROFILE_FILE)


def _strip_comments(text):
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


def parse_profile(text):
    text = _strip_comments(text)
    parts = SECTION_RE.split(text)
    sections = {}
    for i in range(1, len(parts) - 1, 2):
        sections[parts[i].strip()] = parts[i + 1].strip()
    basics_block = sections.get("Basics", text)
    basics = {k: v for k, v in KV_RE.findall(basics_block)}
    empty = [name for name, body in sections.items()
             if name != "Basics" and not re.sub(r"^\s*\d+\.\s*$", "", body, flags=re.M).strip()]
    return {"basics": basics, "sections": sections, "empty_sections": empty}


def load_profile():
    path = profile_path()
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return parse_profile(fh.read())


def profile_value(key, default=None):
    prof = load_profile()
    if not prof:
        return default
    val = prof["basics"].get(key, "")
    return val if val else default


def cmd_profile(args):
    path = profile_path()
    if args.action == "path":
        print(path)
        return 0
    if args.action == "home":
        print(common.home())
        return 0
    if args.action == "init":
        common.ensure_home()
        if os.path.exists(path) and not args.force:
            print(f"Profile already exists: {path}")
            return 0
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(PROFILE_TEMPLATE)
        print(f"Created {path}")
        return 0
    prof = load_profile()
    if prof is None:
        print("NO PROFILE YET")
        print(f"  expected at: {path}")
        print("  next step:   run the /crew skill (it asks a few questions), or")
        print("               python3 crew.py profile init")
        return 2
    if args.action == "set":
        if not args.key:
            print("usage: crew.py profile set KEY VALUE")
            return 1
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        value = " ".join(args.value or [])
        pattern = re.compile(rf"^{re.escape(args.key)}:.*$", re.M)
        if pattern.search(text):
            text = pattern.sub(f"{args.key}: {value}", text, count=1)
        else:
            text = text.replace("## Basics\n", f"## Basics\n\n{args.key}: {value}", 1)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"{args.key}: {value}")
        return 0
    if args.action == "get":
        print(prof["basics"].get(args.key, ""))
        return 0
    missing = [k for k in REQUIRED if not prof["basics"].get(k)]
    if args.json:
        common.emit_json({"path": path, **prof, "missing_required": missing})
        return 0
    print(f"PROFILE  {path}")
    for k, v in prof["basics"].items():
        if v:
            print(f"  {k:<16} {v}")
    print()
    print("  missing basics:   " + (", ".join(missing) if missing else "none"))
    print("  empty sections:   " + (", ".join(prof["empty_sections"]) if prof["empty_sections"] else "none"))
    if "How I sound" in prof["empty_sections"]:
        print("  tip: paste 2-3 of your own posts under 'How I sound'. It matters more than anything else.")
    return 0 if not missing else 3


# ------------------------------------------------------------------ the log

def log_path():
    return os.path.join(common.home(), LOG_FILE)


def cmd_log(args):
    path = log_path()
    if args.action == "add":
        common.ensure_home()
        new = not os.path.exists(path)
        row = {
            "date": args.date or dt.date.today().isoformat(),
            "platform": args.platform or "",
            "format": args.format or "",
            "skill": args.skill or "",
            "hook_formula": args.hook or "",
            "first_line": (args.first_line or "").replace("\n", " ")[:200],
            "status": args.status or "approved",
            "url": args.url or "",
            "notes": args.notes or "",
        }
        with open(path, "a", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=LOG_FIELDS)
            if new:
                writer.writeheader()
            writer.writerow(row)
        print(f"logged: {row['date']} {row['platform']} {row['format']} | {row['first_line'][:60]}")
        return 0
    if not os.path.exists(path):
        print("Log is empty. Skills add a line each time you approve a draft.")
        return 0
    with open(path, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    if args.platform:
        rows = [r for r in rows if r["platform"] == args.platform]
    rows = rows[-args.last:]
    if args.json:
        common.emit_json(rows)
        return 0
    for r in rows:
        print(f"{r['date']}  {r['platform']:<10} {r['format']:<10} {r['hook_formula'][:18]:<18} {r['first_line'][:60]}")
    return 0


# ----------------------------------------------------------- reading tables

def read_table(text):
    """Read CSV or TSV (auto-detected) into a list of dicts with lowercased keys."""
    text = text.lstrip("\ufeff")
    sample = text[:4096]
    delim = "\t" if sample.count("\t") > sample.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delim)
    rows = []
    for row in reader:
        rows.append({(k or "").strip().lower(): (v or "").strip() for k, v in row.items()})
    return rows


def to_number(value):
    if value is None:
        return None
    s = str(value).strip().lower().replace(",", "").replace("%", "")
    if not s or s in ("-", "n/a", "na"):
        return None
    mult = 1
    if s.endswith("k"):
        mult, s = 1000, s[:-1]
    elif s.endswith("m"):
        mult, s = 1000000, s[:-1]
    try:
        return float(s) * mult
    except ValueError:
        return None


COLUMN_ALIASES = {
    "views": ["views", "video views", "plays", "reach", "accounts reached", "engaged views", "impressions"],
    "likes": ["likes", "reactions", "like"],
    "comments": ["comments", "comment"],
    "shares": ["shares", "reposts", "sends", "shared"],
    "saves": ["saves", "saved"],
    "watch_time": ["watch time (hours)", "watch time"],
    "avg_view": ["average view duration", "avg. view duration", "average watch time"],
    "ctr": ["impressions click-through rate (%)", "click-through rate", "ctr"],
    "impressions": ["impressions"],
    "reach": ["reach", "accounts reached"],
    "date": ["date", "publish time", "published", "video publish time", "created", "post date", "posted"],
    "title": ["title", "video title", "content", "post", "caption", "description", "post title"],
    "url": ["url", "permalink", "link", "post link"],
}


def detect_columns(rows):
    if not rows:
        return {}
    keys = [k for k in rows[0].keys() if not k.endswith(" id") and k != "id"]
    found = {}
    for exact in (True, False):  # exact names first, then partial matches
        for field, aliases in COLUMN_ALIASES.items():
            if field in found:
                continue
            for alias in aliases:
                hit = next((k for k in keys if (k == alias if exact else alias in k)
                            and k not in found.values()), None)
                if hit:
                    found[field] = hit
                    break
    return found


def parse_date(value):
    if not value:
        return None
    value = value.strip()
    formats = ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d",
               "%m/%d/%Y %H:%M", "%m/%d/%Y", "%d/%m/%Y", "%b %d, %Y", "%d %b %Y")
    for candidate in (value, value[:19], value[:16], value[:12], value[:10]):
        for fmt in formats:
            try:
                return dt.datetime.strptime(candidate.strip(), fmt)
            except ValueError:
                continue
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", value)
    if m:
        return dt.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return None


# ---------------------------------------------------------------- analytics

def cmd_stats(args):
    rows = read_table(common.read_input(args.file))
    cols = detect_columns(rows)
    if "views" not in cols:
        print("Could not find a views / impressions / reach column.")
        print("Columns seen: " + ", ".join(rows[0].keys() if rows else []))
        return 1
    items = []
    for r in rows:
        views = to_number(r.get(cols["views"]))
        if not views:
            continue
        if any(str(v).strip().lower() in ("total", "totals", "grand total") for v in list(r.values())[:3]):
            continue  # summary row in Studio / Meta exports
        item = {"views": views, "title": r.get(cols.get("title", ""), "")[:90],
                "date": r.get(cols.get("date", ""), ""), "url": r.get(cols.get("url", ""), "")}
        if item["title"].startswith("http") and not item["url"]:
            item["url"], item["title"] = item["title"], item["date"] or "(no post text in export)"
        engaged = 0
        for f in ("likes", "comments", "shares", "saves"):
            n = to_number(r.get(cols.get(f, ""))) if f in cols else None
            item[f] = n or 0
            engaged += n or 0
        item["engagement_rate"] = engaged / views * 100 if views else 0
        for f in ("ctr", "impressions", "avg_view"):
            if f in cols:
                item[f] = r.get(cols[f], "")
        reach = to_number(r.get(cols["reach"])) if "reach" in cols else None
        base = reach or views
        item["reach"] = reach or ""
        item["save_rate"] = item["saves"] / base * 100 if base else 0
        item["share_rate"] = item["shares"] / base * 100 if base else 0
        items.append(item)
    if len(items) < 3:
        print("Need at least 3 posts with view counts to compare anything.")
        return 1
    med = statistics.median(i["views"] for i in items)
    for i in items:
        i["multiple"] = i["views"] / med if med else 0
        d = parse_date(i["date"])
        i["weekday"] = d.strftime("%a") if d else ""
    ranked = sorted(items, key=lambda i: i["multiple"], reverse=True)

    weekday = {}
    for i in items:
        if i["weekday"]:
            weekday.setdefault(i["weekday"], []).append(i["multiple"])
    weekday_med = {k: statistics.median(v) for k, v in weekday.items() if len(v) >= 2}

    if args.save:
        common.ensure_home()
        out_dir = os.path.join(common.home(), "stats")
        os.makedirs(out_dir, exist_ok=True)
        out = os.path.join(out_dir, f"{args.platform}.csv")
        fields = ["date", "title", "views", "reach", "likes", "comments", "shares", "saves", "engagement_rate",
                  "save_rate", "share_rate", "multiple", "ctr", "impressions", "avg_view", "url"]
        with open(out, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            for i in ranked:
                w.writerow({k: (round(v, 3) if isinstance(v, float) else v) for k, v in i.items()})

    if args.json:
        common.emit_json({"platform": args.platform, "columns": cols, "median_views": med,
                          "posts": ranked, "weekday_median_multiple": weekday_med})
        return 0

    print(f"STATS  {args.platform}   {len(items)} posts   median {med:,.0f} views")
    print(f"  columns used: " + ", ".join(f"{k}={v}" for k, v in cols.items()))
    if "reach" in cols:
        print("  save and share rates are per account reached")
    print("\n  TOP (by multiple of your own median)")
    for i in ranked[:args.top]:
        extra = "".join(f"  {k} {i[k]}" for k in ("ctr", "avg_view") if i.get(k))
        if i.get("saves") or i.get("shares"):
            extra += f"  saves {i['save_rate']:.1f}% shares {i['share_rate']:.1f}%"
        print(f"    {i['multiple']:5.1f}x  {i['views']:>10,.0f}  eng {i['engagement_rate']:4.1f}%  {i['title'][:50]}{extra}")
    print("\n  BOTTOM")
    for i in ranked[-args.top:]:
        print(f"    {i['multiple']:5.1f}x  {i['views']:>10,.0f}  eng {i['engagement_rate']:4.1f}%  {i['title'][:60]}")
    if weekday_med:
        best = sorted(weekday_med.items(), key=lambda kv: kv[1], reverse=True)
        print("\n  BY WEEKDAY (median multiple, days with 2+ posts)")
        print("    " + "   ".join(f"{d} {m:.2f}x" for d, m in best))
    outliers = [i for i in ranked if i["multiple"] >= 2]
    print(f"\n  {len(outliers)} post(s) did 2x+ your median. Study those first; they are your evidence.")
    if args.save:
        print(f"  saved normalised copy to {os.path.join(common.home(), 'stats', args.platform + '.csv')}")
    return 0


def cmd_report(args):
    stats_dir = os.path.join(common.home(), "stats")
    if not os.path.isdir(stats_dir):
        print("No saved stats yet. Run: crew.py stats EXPORT.csv --platform NAME --save")
        return 1
    summary = []
    best_posts = []
    for name in sorted(os.listdir(stats_dir)):
        if not name.endswith(".csv"):
            continue
        platform = name[:-4]
        with open(os.path.join(stats_dir, name), encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        if not rows:
            continue
        views = [float(r["views"]) for r in rows]
        eng = [float(r["engagement_rate"]) for r in rows]
        summary.append({"platform": platform, "posts": len(rows), "median_views": statistics.median(views),
                        "median_engagement": statistics.median(eng),
                        "outliers": sum(1 for r in rows if float(r["multiple"]) >= 2)})
        for r in rows[:3]:
            best_posts.append({"platform": platform, "multiple": float(r["multiple"]), "title": r["title"]})
    by_formula = {}
    if os.path.exists(log_path()):
        with open(log_path(), encoding="utf-8") as fh:
            shipped = [r for r in csv.DictReader(fh) if r.get("status", "approved") in ("approved", "posted", "")]
        for name in os.listdir(stats_dir):
            if not name.endswith(".csv"):
                continue
            platform = name[:-4]
            with open(os.path.join(stats_dir, name), encoding="utf-8") as fh:
                srows = list(csv.DictReader(fh))
            by_date = {}
            for r in srows:
                d = parse_date(r.get("date", ""))
                if d:
                    by_date.setdefault(d.date().isoformat(), []).append(float(r["multiple"]))
            for lg in shipped:
                if lg["platform"] == platform and lg["hook_formula"] and len(by_date.get(lg["date"], [])) == 1:
                    by_formula.setdefault(lg["hook_formula"], []).append(by_date[lg["date"]][0])
    log_counts = {}
    if os.path.exists(log_path()):
        with open(log_path(), encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                key = (r["platform"], r["hook_formula"] or "-")
                log_counts[key] = log_counts.get(key, 0) + 1
    if args.json:
        common.emit_json({"platforms": summary, "best": best_posts,
                          "formula_results": {k: {"posts": len(v), "median_multiple": statistics.median(v)} for k, v in by_formula.items()},
                          "log": [{"platform": k[0], "hook": k[1], "count": v} for k, v in log_counts.items()]})
        return 0
    print("CROSS-PLATFORM REPORT")
    print(f"  {'platform':<12}{'posts':>6}{'median views':>15}{'median eng':>12}{'2x+ posts':>11}")
    for s in summary:
        print(f"  {s['platform']:<12}{s['posts']:>6}{s['median_views']:>15,.0f}{s['median_engagement']:>11.1f}%{s['outliers']:>11}")
    print("\n  BEST POSTS PER PLATFORM")
    for b in sorted(best_posts, key=lambda b: b["multiple"], reverse=True):
        print(f"    {b['multiple']:4.1f}x  {b['platform']:<10} {b['title'][:60]}")
    if by_formula:
        print("\n  RESULTS BY HOOK FORMULA (log matched to stats by platform and date)")
        for k, v in sorted(by_formula.items(), key=lambda kv: -statistics.median(kv[1])):
            note = "" if len(v) >= 3 else "  (too few posts to trust)"
            print(f"    {statistics.median(v):4.1f}x median over {len(v)} post(s)  {k}{note}")
    if log_counts:
        print("\n  HOOK FORMULAS YOU HAVE SHIPPED (from log.csv)")
        for (plat, hook), n in sorted(log_counts.items(), key=lambda kv: -kv[1])[:10]:
            print(f"    {n:3}  {plat:<10} {hook}")
    return 0


# ------------------------------------------------------------ trend ranking

def classify_hook(line, formulas=None):
    formulas = formulas or common.load_data("hooks.json")["formulas"]
    for f in formulas:
        if f.get("match") and re.search(f["match"], line, re.IGNORECASE):
            return f["name"]
    return "unclassified"


def cmd_trends(args):
    rows = read_table(common.read_input(args.file))
    formulas = common.load_data("hooks.json")["formulas"]
    items = []
    for r in rows:
        views = to_number(r.get("views") or r.get("plays") or r.get("impressions") or r.get("reactions")
                          or r.get("likes"))
        if not views:
            continue
        base = to_number(r.get("median") or r.get("average") or r.get("avg"))
        followers = to_number(r.get("followers") or r.get("subscribers"))
        if base:
            multiple, basis = views / base, "median"
        elif followers:
            multiple, basis = views / followers, "followers"
        else:
            multiple, basis = None, "none"
        hook = r.get("hook") or r.get("first_line") or r.get("title") or ""
        items.append({"account": r.get("account") or r.get("channel") or r.get("author") or "?",
                      "views": views, "multiple": multiple, "basis": basis, "hook": hook,
                      "formula": classify_hook(hook, formulas), "url": r.get("url", "")})
    if not items:
        print("No rows with a views column. Expected columns: account, views (or impressions / reactions),")
        print("median (same measure as views) or followers, hook, url")
        return 1
    ranked = sorted(items, key=lambda i: (i["multiple"] or 0), reverse=True)
    keep = [i for i in ranked if (i["multiple"] or 0) >= args.min]
    counts = {}
    for i in keep:
        counts[i["formula"]] = counts.get(i["formula"], 0) + 1

    lines = [f"# Trend file: {args.platform}", "",
             f"Updated {dt.date.today().isoformat()}. {len(keep)} of {len(items)} posts beat their own "
             f"baseline by {args.min}x or more. Ranked by that multiple, not raw views.", "",
             "## Formulas that are working", ""]
    for name, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        lines.append(f"- **{name}**: {n}")
    lines += ["", "## The posts", "", "| multiple | account | views | formula | hook |", "|---|---|---|---|---|"]
    for i in keep:
        mult = f"{i['multiple']:.1f}x" + ("*" if i["basis"] == "followers" else "")
        hook = i["hook"].replace("|", "/")[:120]
        lines.append(f"| {mult} | {i['account']} | {i['views']:,.0f} | {i['formula']} | {hook} |")
    if any(i["basis"] == "followers" for i in keep):
        lines += ["", "\\* views per follower (no median given), a weaker baseline."]
    md = "\n".join(lines) + "\n"

    if args.save:
        out_dir = os.path.join(common.ensure_home(), "trends")
        os.makedirs(out_dir, exist_ok=True)
        out = os.path.join(out_dir, f"{args.platform}.md")
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(md)
    if args.json:
        common.emit_json({"platform": args.platform, "posts": keep, "formula_counts": counts})
        return 0
    print(md)
    if args.save:
        print(f"saved to {os.path.join(common.home(), 'trends', args.platform + '.md')}")
    return 0


# ---------------------------------------------------------------- calendar

PLAN_LINE_RE = re.compile(
    r"(\d{4}-\d{2}-\d{2})\s+(\d{1,2}:\d{2})?\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|\n]+)")
SHORT = {"instagram": "IG", "linkedin": "LI", "youtube": "YT"}


def _ics_escape(s):
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def cmd_calendar(args):
    if args.file == "-" and sys.stdin.isatty():
        args.file = os.path.join(common.home(), "plan.md")
    text = common.read_input(args.file)
    entries = []
    for m in PLAN_LINE_RE.finditer(text):
        date, time, platform, fmt, title = m.groups()
        entries.append((date, time or args.default_time, platform.strip().lower(), fmt.strip(), title.strip()))
    if not entries:
        print("No plan lines found. Each line should look like:")
        print("  2026-12-14 09:00 | instagram | reel | Why your first 30 posts flop")
        return 1
    tz = args.timezone or common.profile_value("timezone")
    if tz and tz.lower() == "auto":
        tz = None
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Creator Crew//Content Plan//EN", "CALSCALE:GREGORIAN"]
    for date, time, platform, fmt, title in entries:
        start = dt.datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M")
        dtstart = start.strftime("%Y%m%dT%H%M%S")
        tag = SHORT.get(platform, platform[:2].upper())
        out += ["BEGIN:VEVENT", f"UID:{uuid.uuid4()}@creator-crew", f"DTSTAMP:{stamp}",
                (f"DTSTART;TZID={tz}:{dtstart}" if tz else f"DTSTART:{dtstart}"),
                f"DURATION:PT{args.minutes}M",
                f"SUMMARY:{_ics_escape(f'[{tag}] {fmt}: {title}')}",
                f"DESCRIPTION:{_ics_escape(f'Platform: {platform}. Format: {fmt}. Planned by Creator Crew.')}",
                "BEGIN:VALARM", "TRIGGER:-PT30M", "ACTION:DISPLAY", "DESCRIPTION:Post reminder", "END:VALARM",
                "END:VEVENT"]
    out.append("END:VCALENDAR")
    ics = "\r\n".join(out) + "\r\n"
    dest = args.output or os.path.join(common.ensure_home(), "plan.ics")
    with open(dest, "w", encoding="utf-8", newline="") as fh:
        fh.write(ics)
    print(f"CALENDAR  {len(entries)} posts -> {dest}")
    print(f"  timezone: {tz or 'floating (your device time)'}")
    print("  open the file to add it to Apple Calendar, Outlook, or Google Calendar (Settings > Import).")
    return 0


# ------------------------------------------------------------- storyboards

def cmd_storyboard(args):
    """Save an approved script where Creator Crew Video looks for it."""
    folder = os.path.join(common.ensure_home(), "storyboards")
    os.makedirs(folder, exist_ok=True)
    latest = os.path.join(folder, "latest.txt")
    if args.action == "save":
        text = common.read_input(args.file)
        first = next((l for l in text.splitlines() if l.strip() and not l.startswith("#")), "script")
        slug = re.sub(r"[^a-z0-9]+", "-", first.lower()).strip("-")[:40] or "script"
        dated = os.path.join(folder, f"{dt.date.today().isoformat()}-{slug}.txt")
        for path in (dated, latest):
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text if text.endswith("\n") else text + "\n")
        print(f"saved storyboard: {dated}")
        print("Creator Crew Video will use it for the next \"make the video\".")
        return 0
    if args.action == "path":
        print(latest)
        return 0
    files = sorted(f for f in os.listdir(folder) if f.endswith(".txt") and f != "latest.txt")
    for f in files[-args.last:]:
        print(f)
    if not files:
        print("No storyboards saved yet.")
    return 0
