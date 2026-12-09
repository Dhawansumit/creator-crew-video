---
name: crew-video
description: >-
  Makes finished video files from any script. Turns an idea, joke, tip list,
  story, quote, pasted script, or a script approved in another Creator Crew
  skill into an MP4 with a natural voice-over, captions that pop word by word
  or appear as clean phrases, a background and a thumbnail, as a vertical
  Short or Reel, a wide YouTube video, or a square or portrait feed post, several
  at once if asked. Also auto-edits the creator's own recording (cuts pauses,
  filler and retakes, burns in captions, crops to vertical). Use when the user
  says "make the video", "turn this into a video", "make a Short", "make a Reel",
  "render it", "faceless video", "video from this script", "make it square too",
  "change the voice", "edit my recording", "cut the pauses" or "add captions".
---

# crew-video

**You get:** a finished, upload-ready video made on your own computer, with a
thumbnail and a captions file, in every format you need.

Tool: `python3 video.py <command>` in this skill's folder (on Windows, use `py`
instead of `python3` if `python3` is not found). It reads the shared Creator
Crew profile from the `crew` skill next to it.

## 1. First time only: check the tools

```bash
python3 video.py doctor
```

- **FFmpeg missing, or "cannot draw captions"** (required): the doctor prints the
  install command for this computer (`brew install ffmpeg-full` on Mac, because
  Homebrew's plain `ffmpeg` has no caption engine; `winget install --id Gyan.FFmpeg -e`
  on Windows; `sudo apt install ffmpeg` on Linux). Show it, offer to run it, and
  run it only after the user says yes. The tool finds `ffmpeg-full` by itself.
- **Natural voice missing** (recommended): offer `python3 video.py setup`. It
  installs a free voice engine into its own folder (about 400 MB, once) and
  works offline afterwards. If the user declines, make captions-only videos.
  Offer the computer's built-in voice only if they ask: it sounds robotic.

## 2. Brand colour (first time only)

The default background is a slow gradient in the creator's brand colour. Check
`python3 ../crew/bin/crew.py profile get brand_color`. If it is empty, ask once:
**"What's your brand colour? A hex code like #ff3d7f, or just a colour name."**
Convert a name to a hex code yourself, show it, and save it:
`python3 ../crew/bin/crew.py profile set brand_color #ff3d7f`. If they have no
brand colour, use purple `#6d4aff` and say they can change it any time.

## 3. Help them pick a voice (first time, or "change the voice")

You cannot hear audio, so let the user choose:

```bash
python3 video.py sample "A line from their own script." --out-dir voice-samples
```

It writes three voices for their language (for example `af_heart`, `af_bella`,
`am_michael` for English; Hindi, Spanish, French, Italian, Portuguese,
Japanese, Chinese and British English have their own). `python3 video.py voices`
lists all of them. Ask which one sounds best, then save it with the shared
toolkit: `python3 ../crew/bin/crew.py profile set voice_name af_heart`.
Speed: 0.88 by default (calm and clear); save another with
`profile set voice_speed 0.82`.

**Pronunciation:** if a name or acronym sounds wrong, add it to the profile
under a `## Pronunciation` section, one per line (`SaaS = sass`,
`Nginx = engine x`), or in the storyboard as `# say: SaaS = sass`. Captions keep the
real spelling.

## 4. Find the script

| The user has | Use |
|---|---|
| just approved a script in another crew skill | nothing to pass: `make` picks up the latest saved storyboard |
| pasted a script or typed an idea | write it into a storyboard file (step 5) |
| a file (notes, blog text, script) | read it, turn it into a storyboard |
| their own recording | go to step 8 |

For an idea with no script yet, write the script first: score two or three
opening lines with `python3 ../crew/bin/crew.py hook hooks.txt --platform short`
(or `reel`, `youtube`) and keep the best. Polish the text (`polish --report`,
`check`) so it sounds like the creator.

## 5. Write the storyboard

```
# template: joke
# size: short,square
# captions: word
# background: gradient
My Wi-Fi went down for five minutes.
So I had to talk to my family.
[pause 0.7]
!They seem like nice people.
```

| Setting | Choices |
|---|---|
| `template` | `joke` (punchline marked `!` pops), `tips` (title line, then `1.` `2.`), `story`, `quote`, `explainer` (`## Step` titles) |
| `size` | `short` 1080x1920 (Shorts, Reels, TikTok), `wide` 1920x1080 (YouTube), `square` 1080x1080, `portrait` 1080x1350; several with commas |
| `captions` | `word` (each word lights up, best for Shorts), `phrase` (clean chunks, best for longer videos), `none` |
| `background` | `gradient`, a hex colour, an image file (slow zoom) or a video clip (looped, darkened) |
| `music` | the user's own track, mixed under the voice and ducked while speaking |

A plain script with no settings also works: each sentence becomes a scene.
Keep Shorts and Reels under about 60 seconds unless the idea needs more.

Show the storyboard and ask: **"Render this?"**

## 6. Render

```bash
python3 video.py make story.txt --out my-video.mp4
python3 video.py make --text "Paste the whole script here." --size wide --out talk.mp4
```

Flags override the storyboard: `--template`, `--size`, `--captions`,
`--background`, `--music`, `--voice-name`, `--speed`, `--lang`, `--highlight`,
`--handle`, `--json`.

## 7. Check it, then hand over

Read the printed checks for every format (size, length, loudness near -14
LUFS). Open the thumbnail images and look: captions inside the frame and
readable? If not, shorten lines, switch captions to `phrase`, or change the
background, then render again.

```
VIDEO READY
files       my-video-short.mp4 (1080x1920, 18.4s), my-video-square.mp4
thumbnail   my-video-short-thumbnail.jpg
captions    my-video.srt
voice       af_heart at 0.88
next        a title and caption from the platform's crew skill
```

Ask: **"Upload this, or change something?"** On yes, log it:

```bash
python3 ../crew/bin/crew.py log add --platform youtube --format short --skill crew-video --first-line "the first line"
```

## 8. Edit the creator's own recording

Needs the recording and a timestamped transcript (`.srt`, `.vtt` or Whisper
`.json`; most editors and YouTube Studio can export one).

```bash
python3 ../crew/bin/crew.py cuts raw.srt
python3 video.py edit raw.mp4 --transcript raw.srt --captions
python3 video.py edit raw.mp4 --transcript raw.srt --captions --vertical --out short.mp4
```

Show the cut list first, then the before and after length. The sound is
cleaned and levelled too. The original file is never changed.

## Never

- upload or post anything
- change or delete the creator's original files
- add music the user did not provide
- run an install command without the user's yes
