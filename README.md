<p align="center">
  <img src="assets/hero.svg" width="100%" alt="Creator Crew Video: edit, caption and finish your videos">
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

<p align="center"><b>Cut your recording. Join AI clips with a voice-over. Add captions. Get every format.<br>
The finishing room for your videos, running on your own computer.</b></p>

<br>

## ✨ See it work

<p align="center"><img src="assets/demo.svg" width="100%" alt="Joining AI clips with a voice-over into finished videos"></p>

## 🚀 Get started

<p align="center"><img src="assets/steps.svg" width="100%" alt="Install, bring footage, say what you want, get every format"></p>

**🖥️ In the Claude desktop app**

1. Copy this page's address: `https://github.com/Dhawansumit/creator-crew-video`
2. In Claude, open **Plugins** → **Add** → **Add marketplace**
3. Paste the address and click **Sync**
4. Click **Install** next to *Creator crew video*

> Typing `/plugin` in a normal chat does not work. Use the Plugins screen, or the Code tab below.

**⌨️ In Claude Code** (the terminal, or the Code tab in the desktop app)

```
/plugin marketplace add Dhawansumit/creator-crew-video
```

```
/plugin install creator-crew-video@creator-crew-video
```

Then just ask:

> *"cut the pauses from my recording and add captions"*
>
> *"join these Higgsfield clips with my ElevenLabs voice-over, as a Short and a YouTube video"*
>
> *"make a vertical version of this video for Reels"*
>
> *"make a podcast clip from 12:40 to 13:20 of my episode"*

The first time, the skill checks your computer and helps you install the free FFmpeg if needed.

## 🧰 What it does

| Tool | What you get |
|---|---|
| **edit** | Your recording with pauses, "um"s and retakes cut, captions burned in, sound levelled, optional vertical crop |
| **join** | Clips from any AI video tool or camera joined with crossfades, a voice-over, captions, music, every format |
| **format** | Any video as a Short, Reel, YouTube video, square or portrait post, cropped or on a blurred fill |
| **captions** | Word-by-word or phrase captions on any video, from its transcript |
| **podcast** | A clip of your audio with a moving waveform, cover image, title and captions |
| **make** | A quick captioned voice video from a script, when you have no footage |

<p align="center"><img src="assets/crew.svg" width="100%" alt="What you bring, the tools, formats and sound"></p>

## 🎬 Cinematic AI footage, start to finish

1. **Plan:** ask the Creator Crew Instagram or YouTube pack for a script. It also writes a **shot list with prompts**
   for Higgsfield, Google Flow or Veo, Kling or Runway (same character and look in every shot) and the
   **voice-over text** for ElevenLabs.
2. **Generate:** create the clips and the voice in those tools (or through their Claude connectors, if you have them).
3. **Finish:** say *"join these clips with my voice-over"*. Creator Crew Video stitches them into one film with
   captions, your brand style and every format.

## 💡 Why creators pick it

<table>
<tr><td width="33%" valign="top"><h3>✂️ Clean edits in seconds</h3>Pauses, filler and retakes cut from your recording, sound levelled.</td><td width="33%" valign="top"><h3>🎬 AI clips into one film</h3>Higgsfield, Flow, Veo or Kling shots joined with crossfades.</td><td width="33%" valign="top"><h3>🗣️ Any voice-over</h3>Your ElevenLabs file, your own voice, or a free natural voice.</td></tr>
<tr><td width="33%" valign="top"><h3>💬 Captions that pop</h3>Each word lights up as it is spoken, or clean phrase captions.</td><td width="33%" valign="top"><h3>📐 Every format at once</h3>Short, Reel, YouTube, square and portrait from one command.</td><td width="33%" valign="top"><h3>🔒 Runs on your computer</h3>Free, no API keys, nothing uploaded. Windows, Mac and Linux.</td></tr>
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
<summary><b>Does it create AI footage like Higgsfield or Google Flow?</b></summary>

No, and it does not try to. Use those tools for the footage. The Creator Crew writing skills plan it for you
(shot list, prompts that keep the same look and character, voice-over text), and this skill finishes it:
joins the clips, adds the voice-over, captions and every format.
</details>

<details>
<summary><b>Does it upload for me?</b></summary>

No. You get the files and upload them yourself.
</details>

<details>
<summary><b>What do I need installed?</b></summary>

The free FFmpeg (one command; the skill shows the right one for your computer; on Mac it is `ffmpeg-full`).
The natural voice is optional: only needed if you want a script read aloud (`video.py setup`, once, about 400 MB).
</details>

<details>
<summary><b>Can I use my own voice-over, music or footage?</b></summary>

Yes. `--voice-file` takes any voice recording or ElevenLabs export, `--music` your own track, and `join` takes
clips from any tool or camera.
</details>

## 🛠️ Under the hood

`skills/crew-video/video.py` with `doctor`, `setup`, `voices`, `sample`, `edit`, `join`, `format`, `captions` and
`make`. Plain Python plus FFmpeg; the optional voice is the open Kokoro model through the light ONNX runtime,
installed in its own folder. Run `python3 -m unittest discover tests` for the test suite.

## 📺 Tutorials

Video walkthroughs are coming soon and will be linked here.

<br>

<p align="center"><sub>You are responsible for the content you create and publish, including rights to any music,
footage or text you use. MIT licensed. See <a href="LICENSE">LICENSE</a>.</sub></p>
