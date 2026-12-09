# Changelog

## 1.1.0 (2026-12)

Refocused on editing and finishing.

- `video.py join`: clips from any AI video tool (Higgsfield, Flow, Veo, Kling, Runway) or a camera joined with
  crossfades or hard cuts, fitted to every format (crop or blurred fill), with a voice-over (any voice file such as
  an ElevenLabs export, or the built-in natural voice reading a script), captions, the clips' own sound and music.
- `video.py format`: one video into Short, Reel, YouTube, square and portrait at once.
- `video.py captions`: word-by-word or phrase captions on any video from its transcript.
- Podcast clips: your audio with a moving waveform, cover image, title and captions.
- Brand-colour gradients by default, and the skill asks for your brand colour once.
- FFmpeg 8 and 9 support; prefers an FFmpeg with captions (Homebrew `ffmpeg-full` on Mac).

## 1.0.0 (2026-12)

First release of Creator Crew Video.

- `video.py make`: any script (storyboard, pasted text, or the latest script approved in another crew skill) into a finished MP4.
- Natural voice with Kokoro (54 voices, 9 languages), installed once with `video.py setup`; `video.py sample` to pick a voice.
- Pronunciation fixes from your profile or the storyboard; captions keep the real spelling.
- Captions: word pop or clean phrases, balanced line breaks, no flicker.
- Templates: joke, tips, story, quote, explainer. Formats: short, wide, square, portrait, several at once.
- Backgrounds: animated gradient, colour, image with slow zoom, video clip; your own music, ducked under the voice.
- Sound clean-up: high-pass, gentle compression, stereo, loudness levelled to about -14 LUFS, limiter.
- `video.py edit`: cut pauses, filler and retakes from your recording, burn in captions, crop to vertical.
- Tests run on Windows, macOS and Linux.
