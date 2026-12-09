<p align="center">
  <img src="assets/hero.svg" width="100%" alt="Creator Crew Video: any script in, a finished video out">
</p>

<p align="center">
  <a href="#-get-started-in-60-seconds"><img src="https://img.shields.io/badge/Install-in%2060%20seconds-ec4899?style=for-the-badge" alt="Install in 60 seconds"></a>
  <a href="#-see-it-work"><img src="https://img.shields.io/badge/See%20it-work-1f2330?style=for-the-badge" alt="See it work"></a>
  <a href="#-meet-your-crew"><img src="https://img.shields.io/badge/Meet%20the-crew-1f2330?style=for-the-badge" alt="Meet the crew"></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/license-MIT-ec4899" alt="MIT">
  <img src="https://img.shields.io/badge/Claude-skills-0f9d8a" alt="Claude skills">
  <img src="https://img.shields.io/badge/API%20keys-none-2f6fe4" alt="No API keys">
  <img src="https://img.shields.io/badge/language-any-6d4aff" alt="Any language">
  <img src="https://img.shields.io/badge/tests-passing-22c55e" alt="Tests passing">
</p>

<p align="center"><b>Give it any script. Get a finished video with a natural voice, captions that pop as you speak,
and every format you need. Made on your own computer.</b></p>

<br>

## ✨ See it work

<p align="center"><img src="assets/demo.svg" width="100%" alt="Making a video from an approved script"></p>

<p align="center"><img src="assets/video-frames.png" width="100%" alt="Frames from a video made by Creator Crew Video"></p>

<p align="center"><sub>Real frames from a video rendered by this repo.</sub></p>

## 🚀 Make your first video

<p align="center"><img src="assets/steps.svg" width="100%" alt="Install, pick a voice, give a script, get the video"></p>

```
/plugin marketplace add Dhawansumit/creator-crew-video
```

```
/plugin install creator-crew-video@creator-crew-video
```

Then just ask:

> *"turn this joke into a Short: my Wi-Fi went down, so I had to talk to my family"*
>
> *"make a video from this script, as a Reel and a square post: ..."*
>
> *"let me hear three voices and pick one"*
>
> *"edit my recording: cut the pauses and add captions"*

The first time, the skill checks your computer, helps you install the free FFmpeg if needed, and offers the
natural voice (one-time setup).

## 🧑‍🤝‍🧑 What it can make

<p align="center"><img src="assets/crew.svg" width="100%" alt="Script sources, templates, formats, voices and captions"></p>

<details>
<summary><b>The storyboard format (the skill writes it for you)</b></summary>

```
# template: joke              joke | tips | story | quote | explainer
# size: short,square          short | wide | square | portrait
# captions: word              word | phrase | none
# background: gradient        gradient | #hex | photo.jpg | clip.mp4
# music: my-track.mp3         your own track
# say: SaaS = sass         pronunciation fix
My Wi-Fi went down for five minutes.
So I had to talk to my family.
[pause 0.7]
!They seem like nice people.
```

`!` marks the punchline, `## ` starts a section title, `1.` lines become numbered tips. A plain script with no
settings works too: each sentence becomes a scene.
</details>

## 🤝 Works with the other Creator Crew packs

Write and approve a script in the Instagram or YouTube pack, then say *"make the video"*. The script is saved
for you and picked up here automatically. Your voice choice, pronunciations, brand colour and handle come from
the same shared profile.

## 💡 Why creators pick it

<table>
<tr><td width="33%" valign="top"><h3>🗣️ Voices that sound human</h3>54 natural voices in 9 languages, calm by default, free and offline.</td><td width="33%" valign="top"><h3>💬 Captions that pop</h3>Each word lights up as it is spoken, or clean phrase captions.</td><td width="33%" valign="top"><h3>📐 Every format at once</h3>Short, Reel, YouTube, square and portrait from one script.</td></tr>
<tr><td width="33%" valign="top"><h3>🧩 Works with any script</h3>From a crew skill, pasted text, a file or a one-line idea.</td><td width="33%" valign="top"><h3>✂️ Auto-edits your recording</h3>Pauses, filler and retakes cut, captions burned in.</td><td width="33%" valign="top"><h3>🔒 Runs on your computer</h3>No API keys, nothing uploaded, Windows, Mac and Linux.</td></tr>
</table>

## 🖥️ Where it works

| Where | Works? |
|---|---|
| **Claude Code** in the terminal, the Claude desktop app (Code tab), VS Code or JetBrains, on **Windows, Mac or Linux** | ✅ Everything, including your saved profile and **video making** (needs the free FFmpeg; the skill helps you install it) |
| **Claude Code on the web** (claude.ai/code) | ⚠️ Add the plugin from your claude.ai plugin settings. Writing and checks work; your profile is not kept on your computer. Video making needs Claude Code on your own computer |
| **Claude chat** in the browser or desktop app (upload skills as a ZIP) | ⚠️ Writing and checks work; your profile is not remembered between chats. Video making needs Claude Code on your own computer |
| **Phone apps** | ❌ Not supported for setup |

<sub>Windows: Claude Code runs natively; installing Git for Windows is recommended. Python 3.8+ is needed for the built-in checks.</sub>

## ❓ FAQ

<details>
<summary><b>Does it upload for me?</b></summary>

No. You get the files and upload them yourself.
</details>

<details>
<summary><b>What do I need installed?</b></summary>

The free FFmpeg (one command; the skill shows you the right one for your computer) and, for the natural voice,
a one-time `video.py setup` of about 400 MB. Without the voice you can still make captions-only videos.
</details>

<details>
<summary><b>Which languages can it speak?</b></summary>

English (US and UK), Hindi, Spanish, French, Italian, Portuguese, Japanese and Chinese. Captions work in any language.
</details>

<details>
<summary><b>A word sounds wrong. Can I fix it?</b></summary>

Yes. Add it under `## Pronunciation` in your Creator Crew profile (`SaaS = sass`), or put `# say: SaaS = sass`
in the storyboard. The captions keep the real spelling.
</details>

<details>
<summary><b>Can I use my own music, photos or clips?</b></summary>

Yes: `background:` takes an image or a video clip, and `music:` takes your own track, mixed under the voice.
</details>

## 🛠️ Under the hood

`skills/crew-video/video.py` with `doctor`, `setup`, `voices`, `sample`, `make` and `edit`. Plain Python plus
FFmpeg; the voice is the open Kokoro model through the light ONNX runtime, installed in its own folder.
Run `python3 -m unittest discover tests` for the test suite.

## 📺 Tutorials

Video walkthroughs are coming soon and will be linked here.

<br>

<p align="center"><sub>You are responsible for the content you create and publish, including rights to any music,
footage or text you use. MIT licensed. See <a href="LICENSE">LICENSE</a>.</sub></p>
