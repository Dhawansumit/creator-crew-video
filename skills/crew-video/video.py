#!/usr/bin/env python3
"""video.py - Creator Crew Video. Any script in, finished video out.

  doctor     what is installed and what is missing
  setup      install the natural voice once (Kokoro, free, offline afterwards)
  voices     list the natural voices
  sample     render a sentence in two or three voices so you can pick one
  make       script or storyboard -> finished MP4(s) + thumbnail + captions
  edit       your recording -> pauses, filler and retakes cut, captions burned in

Run any command with -h for its options.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "bin"))

from videolib import render  # noqa: E402


def build():
    p = argparse.ArgumentParser(prog="video.py", description="Creator Crew Video",
                                formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split("\n\n")[1])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("doctor", help="what is installed")
    s.set_defaults(fn=render.cmd_doctor)
    s = sub.add_parser("setup", help="install the natural voice once")
    s.set_defaults(fn=render.cmd_setup)
    s = sub.add_parser("voices", help="list natural voices")
    s.set_defaults(fn=render.cmd_voices)
    s = sub.add_parser("sample", help="hear a sentence in a few voices")
    s.add_argument("text", nargs="?", default="Here is how I cut my editing time from six hours to forty minutes.")
    s.add_argument("--voices", help="comma-separated voice names (default: three good ones for your language)")
    s.add_argument("--speed", type=float, default=0.88)
    s.add_argument("--lang")
    s.add_argument("--out-dir", default="voice-samples")
    s.set_defaults(fn=render.cmd_sample)
    s = sub.add_parser("make", help="script -> finished video")
    s.add_argument("file", nargs="?", help="storyboard or plain script (default: the latest saved storyboard)")
    s.add_argument("--text", help="the script itself, instead of a file")
    s.add_argument("--out", help="output .mp4 (default video.mp4)")
    s.add_argument("--template", choices=list(render.TEMPLATES))
    s.add_argument("--size", help="short, wide, square, portrait; comma-separate for several at once")
    s.add_argument("--captions", choices=["word", "phrase", "none"])
    s.add_argument("--background", help="gradient, #hex, an image or a video clip")
    s.add_argument("--music", help="your own music file")
    s.add_argument("--voice", choices=["auto", "kokoro", "system", "none"])
    s.add_argument("--voice-name", help="e.g. af_heart, bf_emma, am_michael")
    s.add_argument("--speed", type=float, help="voice speed, default 0.88 (lower is calmer)")
    s.add_argument("--lang")
    s.add_argument("--color", help="accent colour (default: profile brand_color)")
    s.add_argument("--highlight", help="caption highlight colour (default: profile caption_color or yellow)")
    s.add_argument("--font")
    s.add_argument("--handle", help="small on-screen handle; \"\" for none")
    s.add_argument("--keep-temp", action="store_true")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=render.cmd_make)
    s = sub.add_parser("edit", help="your recording -> edited video")
    s.add_argument("file")
    s.add_argument("--transcript", help=".srt, .vtt or Whisper .json")
    s.add_argument("--out")
    s.add_argument("--floor", type=float, default=0.7)
    s.add_argument("--captions", action="store_true")
    s.add_argument("--vertical", action="store_true")
    s.set_defaults(fn=render.cmd_edit)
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
    except RuntimeError as exc:
        print(str(exc))
        return 1


if __name__ == "__main__":
    sys.exit(main())
