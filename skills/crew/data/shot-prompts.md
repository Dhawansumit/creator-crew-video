# Writing prompts for AI video tools

Used by the Creator Crew writing skills when the creator wants cinematic AI footage
(Higgsfield, Google Flow / Veo, Kling, Runway, Luma, Sora or any similar tool), and
an AI voice (ElevenLabs or similar). The crew plans; the tool renders; Creator Crew
Video (`crew-video`) stitches the clips with the voice-over and captions.

## 1. Lock the look once (the style block)

Write one short block and paste it into every shot, word for word. Consistency
across clips comes from repeating the same words, not from the tool remembering.

```
STYLE: cinematic, 35mm film look, soft golden-hour light, shallow depth of field,
gentle film grain, warm teal-and-amber grade, vertical 9:16
CHARACTER: Maya, late 20s, short curly black hair, mustard wool coat, silver hoop earrings
```

- Name the character and describe 4 or 5 fixed visual details (hair, clothes,
  one accessory). Never change them between shots.
- Name the aspect ratio: 9:16 for Reels and Shorts, 16:9 for YouTube.
- If the tool supports a reference image or a saved character, tell the user to use
  the same one for every shot.

## 2. One shot per spoken beat

Each line of the script gets one shot of 3 to 8 seconds. Write every shot in this order:

```
SHOT 3 (5s) | Maya pushes open a café door, steam rising from the counter behind her |
inside a small Paris café at dawn | slow dolly-in at eye level, 35mm |
warm window light from the left | calm, hopeful | + STYLE + CHARACTER
```

1. **Subject and action**: who does what, one action only
2. **Setting**: where and when
3. **Camera**: movement (static, slow push-in, pull-back, pan, orbit, crane up, handheld)
   and lens or framing (wide, medium, close-up, macro)
4. **Light**: direction and quality
5. **Mood**: one or two words
6. The style and character block

Keep each shot to one idea. Two actions in one prompt usually produce neither.

## 3. A shot list that edits well

- Open on the strongest image: the hook is visual first.
- Vary framing every shot: wide, then medium, then close-up.
- Match each shot's length to how long its line takes to say (the timing tool in the
  writing skills gives this).
- End on a shot that can loop back into the first for Shorts and Reels.

## 4. The voice-over script (for ElevenLabs or any AI voice)

- One sentence per line, written the way it is spoken.
- Punctuation makes the pauses: commas for short breaks, full stops for longer ones.
  Many voice tools also accept a pause marker such as `<break time="0.8s" />`;
  check the tool before using one.
- Spell tricky words the way they sound for the voice only (`SaaS` as `sass`); keep the
  real spelling in the captions.
- Export the voice as MP3 or WAV, then join it with the clips (step 5).

## 5. Put it together

```bash
python3 ../crew-video/video.py join shots/ --voice-file voiceover.mp3 --script script.txt --size short
```

Clips are joined in file-name order (name them `01.mp4`, `02.mp4`...), crossfaded,
fitted to the format, with the voice-over, captions and the creator's brand style.
Add `--keep-audio` when the AI clips have their own sound worth keeping.

## Connectors

If a video-generation or voice tool is connected in this session, offer to send the
prompts to it, shot by shot, after the user approves the shot list and the cost.
Show what each call will generate before making it. If none is connected, hand over
the prompts ready to paste into the tool's website.
