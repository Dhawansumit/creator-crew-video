---
name: crew-video
description: >-
  Edits and finishes videos on the creator's own computer. Cuts pauses, filler
  and retakes from their recording and burns in captions; joins clips from any
  AI video tool (Higgsfield, Google Flow or Veo, Kling, Runway and similar) or a
  camera into one video with crossfades, a voice-over (an ElevenLabs or other
  voice file, or the free built-in natural voice reading a script), captions,
  music and the creator's brand style; converts any video to Short, Reel,
  YouTube, square or portrait; adds word-by-word or phrase captions to any
  video; makes podcast clips with a moving waveform; and turns a script into a
  simple captioned voice-over video. Use when the user says "edit my
  recording", "cut the pauses", "add captions", "join these clips", "stitch my
  Higgsfield clips", "put my Veo shots together", "add the voice-over",
  "make it vertical", "make a Short version", "resize for Instagram",
  "podcast clip", "audiogram", "make the video", "finish this video", or
  "change the voice".
---

# crew-video

**You get:** a finished, upload-ready video with captions, a thumbnail where
relevant, and every format the creator needs, made on their own computer.

Tool: `python3 video.py <command>` in this skill's folder (on Windows, use `py`
instead of `python3` if `python3` is not found). It reads the shared Creator
Crew profile from the `crew` skill next to it.

For cinematic AI footage, the AI tools do the filming; this skill does the
finishing. To plan the footage itself (shot list, prompts, voice-over text), use
the writing skills with `../crew/data/shot-prompts.md`.

## 1. First time only: check the tools

```bash
python3 video.py doctor
```

- **FFmpeg missing, or "cannot draw captions"** (required): the doctor prints the
  install command for this computer (`brew install ffmpeg-full` on Mac, because
  Homebrew's plain `ffmpeg` has no caption engine; `winget install --id Gyan.FFmpeg -e`
  on Windows; `sudo apt install ffmpeg` on Linux). Show it, offer to run it, and
  run it only after the user says yes.
- **Natural voice** (optional, only needed when the built-in voice reads a
  script): offer `python3 video.py setup` (about 400 MB, once, then offline).
  Not needed when the user brings their own voice file.

**Brand colour:** captions and progress bars use `brand_color` from the
profile. If `python3 ../crew/bin/crew.py profile get brand_color` is empty, ask
once ("What's your brand colour? A hex code or a colour name"), convert a name
to hex, show it and save it with `profile set brand_color #hex`.

## 2. What does the user want?

| They have | Command |
|---|---|
| their own recording, needs cleaning up | `edit` (step 3) |
| clips from an AI video tool or a camera | `join` (step 4) |
| one video, needs other formats | `format` (step 5) |
| a video that just needs captions | `captions` (step 6) |
| a podcast or interview recording | `make` with the podcast template (step 7) |
| only a script, wants a simple captioned voice video | `make` (step 8) |

## 3. Edit a recording

Needs the recording and a transcript with timestamps (`.srt`, `.vtt` or Whisper
`.json`; most editors and YouTube Studio can export one).

```bash
python3 ../crew/bin/crew.py cuts raw.srt
python3 video.py edit raw.mp4 --transcript raw.srt --captions
python3 video.py edit raw.mp4 --transcript raw.srt --captions --vertical --out short.mp4
```

Show the cut list first, then the before and after length. Sound is cleaned and
levelled too. The original file is never changed.

## 4. Join clips into one video

```bash
python3 video.py join shots/ --voice-file voiceover.mp3 --script script.txt --size short
python3 video.py join 01.mp4 02.mp4 03.mp4 --script script.txt --size short,wide
```

- Clips play in the order given, or in file-name order from a folder (`01.mp4`, `02.mp4`...).
- `--fit crop` (default) fills the frame; `--fit blur` keeps the whole clip on a
  blurred copy of itself, good for 16:9 clips in a 9:16 Short.
- `--fade 0.5` sets the crossfade; `--fade 0` for hard cuts.
- **Voice:** `--voice-file` takes any voice-over the user has (ElevenLabs, their
  own recording). Without one, `--script` is read by the built-in natural voice.
  `--no-voice` uses the script for captions only.
- **Captions:** from `--transcript` if given, otherwise timed from the script
  across the voice-over. `--captions word|phrase|none`.
- `--keep-audio` keeps the clips' own sound (lowered under the voice): use it for
  AI clips that come with sound. `--music` adds the user's own track.
- If the voice runs longer than the clips, the last frame holds until it ends.
  If it is much longer, suggest one or two more shots rather than a long hold.

If a video or voice tool is connected in this session and the user has not
made the clips yet, go back to the writing skill for the shot list first.

## 5. Make other formats

```bash
python3 video.py format video.mp4 --size short,square,wide
```

`--fit blur` (default) keeps the whole picture; `--fit crop` fills the frame.
Add `--transcript` to burn captions in at the same time.

## 6. Add captions to any video

```bash
python3 video.py captions video.mp4 --transcript video.srt
```

`--captions word` (each word lights up, best for Shorts) or `phrase` (clean
chunks, best for longer videos). The video's own sound is kept untouched.

## 7. Podcast clip

```
# template: podcast
# audio: episode.mp3
# image: cover.jpg
# transcript: episode.srt
# start: 1:20
# end: 1:58
Ep. 12: The editing trick
```

`python3 video.py make clip.txt --out clip.mp4`: the creator's audio with a
moving waveform, the cover image, the title and captions. `youtube-shorts` can
suggest the strongest start and end.

## 8. A simple captioned voice video from a script

For a quick video without footage: the script read by the natural voice over a
brand-colour background, with captions. Templates `joke`, `tips`, `story`,
`quote`, `explainer`; `# size: short,square` for several formats.

```bash
python3 video.py make script.txt --out video.mp4
python3 video.py make --text "Paste the script here." --size wide
```

With no file, `make` uses the script the user last approved in another crew
skill. For a more cinematic result, suggest AI footage with the shot-prompt guide
and `join` instead.

## 9. Voice choice and pronunciation

`python3 video.py sample "A line from their script." --out-dir voice-samples`
writes three voices for their language; ask which one they like and save it
with `profile set voice_name NAME`. Speed: `profile set voice_speed 0.82`.
Words the voice gets wrong go under `## Pronunciation` in the profile
(`SaaS = sass`); captions keep the real spelling.

## 10. Check, then hand over

Read the printed checks (size, length, loudness near -14 LUFS). Look at a frame
or the thumbnail: captions readable and inside the frame? Then:

```
VIDEO READY
files       finished-short.mp4 (1080x1920, 24.0s), finished-wide.mp4
captions    finished.srt
sound       voice-over + clip sound, levelled
next        title and caption from the platform's crew skill
```

Ask: **"Upload this, or change something?"** On yes, log it:
`python3 ../crew/bin/crew.py log add --platform youtube --format short --skill crew-video --first-line "..."`

## Never

- upload or post anything
- change or delete the creator's original files
- add music the user did not provide
- send anything to a paid AI tool without the user's yes on the shot list and cost
- run an install command without the user's yes
