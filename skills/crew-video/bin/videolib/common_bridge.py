"""Use the shared Creator Crew toolkit (profile, transcripts) that ships next to this skill.

The `crew` skill folder sits beside `crew-video` in every Creator Crew repo. If an
app installed the skills in separate places, set CREW_TOOLKIT to the crew/bin folder.
"""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # .../skills/crew-video
CANDIDATES = [os.environ.get("CREW_TOOLKIT"), os.path.join(os.path.dirname(HERE), "crew", "bin")]
for c in CANDIDATES:
    if c and os.path.isdir(os.path.join(c, "crewlib")):
        sys.path.insert(0, c)
        break
else:
    raise SystemExit("The shared `crew` skill was not found next to crew-video. Install it, or set CREW_TOOLKIT.")

from crewlib import common, data, media  # noqa: E402

home = common.home
emit_json = common.emit_json
profile_value = data.profile_value
load_profile = data.load_profile
load_transcript = media.load_transcript
find_cuts = media.find_cuts
