#!/usr/bin/env python3
"""crew.py - the Creator Crew toolkit. One command, every check.

Runs on plain Python 3.8+ with no installs, no network and no API keys.
Everything stays on your machine.

  profile    show / init / get / set your shared creator profile
  polish     strip AI tells from a draft (hidden chars, typography, filler)
  check      score how human a draft reads (compare two drafts too)
  hook       score and rank opening lines for a platform
  timing     beat sheet for a spoken script, with flags
  preview    what a caption/post/description shows before "more"
  title      YouTube title + thumbnail pairing check
  slides     carousel copy -> slide images + PDF
  trends     rank collected posts against each account's usual numbers
  stats      read an analytics export and find your outliers
  report     one report across every platform you have stats for
  calendar   turn a plan into a calendar file (.ics)
  log        record what you shipped / list it
  storyboard save an approved script for Creator Crew Video
  cuts       edit list from a transcript (dead air, filler, retakes)
  chapters   YouTube chapters from a transcript, validated
  shorts     find the Shorts hiding inside a long video's transcript
  retention  read a YouTube retention export: opening drop, sharp drops, steady fade

Run any command with -h for its options.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from crewlib import data, media, slides, textkit, writing  # noqa: E402

VERSION = "1.0.0"


def build():
    p = argparse.ArgumentParser(prog="crew.py", description="Creator Crew toolkit",
                                formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split("\n\n")[2])
    p.add_argument("--version", action="version", version=f"Creator Crew toolkit {VERSION}")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("profile", help="your shared creator profile")
    s.add_argument("action", nargs="?", default="show", choices=["show", "init", "path", "home", "get", "set"])
    s.add_argument("key", nargs="?")
    s.add_argument("value", nargs="*")
    s.add_argument("--force", action="store_true", help="init: overwrite an existing profile")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=data.cmd_profile)

    s = sub.add_parser("polish", help="clean a draft")
    s.add_argument("file", nargs="?", default="-")
    s.add_argument("--lang", help="language code, default from your profile")
    s.add_argument("--keep-dashes", action="store_true", help="leave em/en dashes alone")
    s.add_argument("--report", action="store_true", help="print the clean text and what changed")
    s.add_argument("--report-only", action="store_true", help="only print what would change")
    s.add_argument("-o", "--output")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=textkit.cmd_polish)

    s = sub.add_parser("check", help="score how human a draft reads")
    s.add_argument("files", nargs="*", help="one file, or two to compare before/after")
    s.add_argument("--lang")
    s.add_argument("--short", action="store_true", help="short text (bio, comment, overlay): skip rhythm")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=textkit.cmd_check)

    s = sub.add_parser("hook", help="score opening lines")
    s.add_argument("file", nargs="?", default="-", help="one hook per line")
    s.add_argument("--line", help="score a single line")
    s.add_argument("--platform", default="reel", choices=list(writing.PLATFORMS))
    s.add_argument("--lang")
    s.add_argument("--detail", action="store_true", help="show every check for every hook")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=writing.cmd_hook)

    s = sub.add_parser("timing", help="beat sheet for a spoken script")
    s.add_argument("file", nargs="?", default="-")
    s.add_argument("--platform", default="reel", choices=["reel", "short", "youtube"])
    s.add_argument("--target", type=float, help="how long the video should be, in seconds")
    s.add_argument("--wpm", type=float, help="your speaking pace, default from profile (160)")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=writing.cmd_timing)

    s = sub.add_parser("preview", help="what shows before 'more'")
    s.add_argument("file", nargs="?", default="-")
    s.add_argument("--platform", default="instagram", choices=list(writing.PREVIEW))
    s.add_argument("--cut", type=int, help="override the visible character count")
    s.add_argument("--keywords", help="comma-separated words that should be visible")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=writing.cmd_preview)

    s = sub.add_parser("title", help="YouTube title + thumbnail check")
    s.add_argument("file", nargs="?", default="-", help="one per line: title || thumbnail text")
    s.add_argument("--title")
    s.add_argument("--thumb")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=writing.cmd_title)

    s = sub.add_parser("slides", help="carousel copy -> slides")
    s.add_argument("file", nargs="?", default="-")
    s.add_argument("--out", default="carousel")
    s.add_argument("--size", default="portrait", choices=list(slides.SIZES))
    s.add_argument("--color")
    s.add_argument("--handle")
    s.add_argument("--dark", action="store_true")
    s.add_argument("--png", action="store_true", help="also export PNG per slide (needs Chrome)")
    s.add_argument("--no-render", action="store_true", help="skip PDF/PNG even if Chrome exists")
    s.set_defaults(fn=slides.cmd_slides)

    s = sub.add_parser("trends", help="rank collected posts against each account's usual numbers")
    s.add_argument("file", nargs="?", default="-")
    s.add_argument("--platform", required=True)
    s.add_argument("--min", type=float, default=2.0)
    s.add_argument("--save", action="store_true", help="write ~/.claude/creator/trends/PLATFORM.md")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=data.cmd_trends)

    s = sub.add_parser("stats", help="read an analytics export")
    s.add_argument("file", nargs="?", default="-")
    s.add_argument("--platform", required=True)
    s.add_argument("--top", type=int, default=5)
    s.add_argument("--save", action="store_true", help="keep a normalised copy for `report`")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=data.cmd_stats)

    s = sub.add_parser("report", help="cross-platform report")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=data.cmd_report)

    s = sub.add_parser("calendar", help="plan -> .ics calendar file")
    s.add_argument("file", nargs="?", default="-", help="plan file (default: ~/.claude/creator/plan.md)")
    s.add_argument("-o", "--output")
    s.add_argument("--timezone", help="e.g. Europe/London; default from profile")
    s.add_argument("--default-time", default="09:00")
    s.add_argument("--minutes", type=int, default=30)
    s.set_defaults(fn=data.cmd_calendar)

    s = sub.add_parser("log", help="what you shipped")
    s.add_argument("action", nargs="?", default="list", choices=["add", "list"])
    s.add_argument("--platform")
    s.add_argument("--format")
    s.add_argument("--skill")
    s.add_argument("--hook")
    s.add_argument("--first-line")
    s.add_argument("--status")
    s.add_argument("--url")
    s.add_argument("--notes")
    s.add_argument("--date")
    s.add_argument("--last", type=int, default=20)
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=data.cmd_log)

    s = sub.add_parser("storyboard", help="save an approved script for Creator Crew Video")
    s.add_argument("action", nargs="?", default="list", choices=["save", "list", "path"])
    s.add_argument("file", nargs="?", default="-")
    s.add_argument("--last", type=int, default=10)
    s.set_defaults(fn=data.cmd_storyboard)

    s = sub.add_parser("cuts", help="edit list from a transcript")
    s.add_argument("file")
    s.add_argument("--floor", type=float, default=0.7, help="pauses longer than this many seconds")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=media.cmd_cuts)

    s = sub.add_parser("chapters", help="YouTube chapters from a transcript")
    s.add_argument("file")
    s.add_argument("--target", type=int)
    s.add_argument("--validate", action="store_true", help="check an edited chapter list (00:00 Title lines) instead")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=media.cmd_chapters)

    s = sub.add_parser("shorts", help="find Shorts inside a long transcript")
    s.add_argument("file")
    s.add_argument("--min", type=float, default=20)
    s.add_argument("--max", type=float, default=55)
    s.add_argument("--count", type=int, default=5)
    s.add_argument("--lang")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=media.cmd_shorts)

    s = sub.add_parser("retention", help="read a retention export")
    s.add_argument("file")
    s.add_argument("--duration", type=float, help="video length in seconds")
    s.add_argument("--transcript", help="transcript to show what was said at each drop")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=media.cmd_retention)

    return p


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build().parse_args(argv)
    try:
        return args.fn(args) or 0
    except FileNotFoundError as exc:
        print(f"File not found: {exc.filename}")
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
