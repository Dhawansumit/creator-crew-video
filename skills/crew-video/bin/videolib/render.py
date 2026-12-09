"""Storyboard or plain script -> finished MP4(s); raw recording -> edited MP4.

Script sources, in order: a file you pass, --text "...", or the latest
storyboard the other Creator Crew skills saved (~/.claude/creator/storyboards/latest.txt).

Storyboard format (plain text). Lines starting with "# key: value" are settings,
every other line is one scene that is spoken and shown:

    # template: joke              joke | tips | story | quote | explainer
    # size: short                 short | wide | square | portrait  (comma-separate for several)
    # captions: word              word (pop as spoken) | phrase (clean chunks) | none
    # background: gradient        gradient | #hex | image file | video clip
    # music: my-track.mp3         your own track, mixed under the voice
    # say: SaaS = sass         pronunciation fix (captions keep the spelling)
    My Wi-Fi went down for five minutes.
    So I had to talk to my family.
    [pause 0.7]
    !They seem like nice people.

"!" marks a punchline or key line. "## " starts a section title. "1. " lines are
numbered tips. Any other [bracketed] line is a note and is not shown.
A plain script with no settings works too: each sentence becomes a scene.
"""

import array
import json
import math
import os
import platform
import re
import shutil
import subprocess
import tempfile
import wave

from . import common_bridge as cb
from . import voice

SIZES = {"short": (1080, 1920), "wide": (1920, 1080), "square": (1080, 1080), "portrait": (1080, 1350)}
RATE = 48000
FPS = 30

TEMPLATES = {
    "podcast":   {"size": 76, "y": 0.76, "captions": "word"},
    #            font size, caption height (share of frame), default caption mode
    "joke":      {"size": 112, "y": 0.50, "captions": "word"},
    "story":     {"size": 92, "y": 0.64, "captions": "phrase"},
    "tips":      {"size": 90, "y": 0.58, "captions": "word"},
    "quote":     {"size": 92, "y": 0.48, "captions": "phrase"},
    "explainer": {"size": 80, "y": 0.66, "captions": "phrase"},
}


# ------------------------------------------------------------------ helpers

def _has_ass(ffmpeg):
    try:
        out = subprocess.run([ffmpeg, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=30).stdout
        return re.search(r"\sass\s", out) is not None
    except (OSError, subprocess.SubprocessError):
        return False


def _find_ffmpeg():
    """Pick an FFmpeg that can draw captions (libass). Order: CREW_FFMPEG folder, Homebrew's
    ffmpeg-full (keg-only, so not on PATH), then whatever `ffmpeg` is on PATH."""
    folders = [os.environ.get("CREW_FFMPEG"), "/opt/homebrew/opt/ffmpeg-full/bin", "/usr/local/opt/ffmpeg-full/bin"]
    candidates = []
    for f in [x for x in folders if x]:
        exe = os.path.join(f, "ffmpeg.exe" if platform.system() == "Windows" else "ffmpeg")
        if os.path.exists(exe):
            candidates.append((exe, os.path.join(os.path.dirname(exe), os.path.basename(exe).replace("ffmpeg", "ffprobe"))))
    if shutil.which("ffmpeg"):
        candidates.append((shutil.which("ffmpeg"), shutil.which("ffprobe") or "ffprobe"))
    for ff, fp in candidates:
        if _has_ass(ff):
            return ff, fp
    return candidates[0] if candidates else (None, None)


FFMPEG, FFPROBE = _find_ffmpeg()


def ffmpeg_ok():
    return bool(FFMPEG and FFPROBE and (os.path.exists(FFPROBE) or shutil.which(FFPROBE)))


def ffmpeg_major():
    try:
        out = subprocess.run([FFMPEG, "-version"], capture_output=True, text=True, timeout=30).stdout
        m = re.search(r"ffmpeg version n?(\d+)", out)
        return int(m.group(1)) if m else 7
    except (OSError, subprocess.SubprocessError):
        return 7


def has_filter(name):
    try:
        r = subprocess.run([FFMPEG, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=30)
        return re.search(rf"\s{re.escape(name)}\s", r.stdout) is not None
    except (OSError, subprocess.SubprocessError):
        return False


def run(cmd, cwd=None, timeout=3600):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg failed:\n" + "\n".join(r.stderr.strip().splitlines()[-6:]))
    return r


def probe(path):
    return json.loads(run([FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path]).stdout)


def default_font():
    return {"Darwin": "Helvetica Neue", "Windows": "Arial"}.get(platform.system(), "DejaVu Sans")


def hex6(value, fallback):
    h = (value or "").strip().lstrip("#")
    return h.lower() if re.fullmatch(r"[0-9a-fA-F]{6}", h) else fallback


def ass_color(h):
    return f"&H00{h[4:6]}{h[2:4]}{h[0:2]}".upper()


def ass_time(t):
    t = max(0.0, t)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def srt_time(t):
    ms = int(round(max(0.0, t) * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def ass_escape(text):
    return text.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", " ")


def shade(h, factor):
    return "".join(f"{max(0, min(255, int(int(h[i:i + 2], 16) * factor))):02x}" for i in (0, 2, 4))


# -------------------------------------------------------------- the script

def parse_storyboard(text):
    meta, scenes, pronounce = {}, [], {}
    has_settings = bool(re.search(r"(?m)^#\s*[a-z_]+\s*:", text))
    for raw in text.replace("\r", "").split("\n"):
        line = raw.strip()
        if not line:
            continue
        m = re.match(r"^#\s*([a-z_]+)\s*:\s*(.*)$", line, re.I)
        if m and not line.startswith("##"):
            key, val = m.group(1).lower(), m.group(2).strip()
            if key == "say" and "=" in val:
                word, said = val.split("=", 1)
                pronounce[word.strip()] = said.strip()
            else:
                meta[key] = val
            continue
        m = re.match(r"^\[pause\s*([\d.]+)?\s*\]$", line, re.I)
        if m:
            if scenes:
                scenes[-1]["pause"] += float(m.group(1) or 0.6)
            continue
        if re.match(r"^\[[^\]]*\]$", line) or line.startswith("<!--"):
            continue
        pieces = [line] if has_settings or line.startswith(("!", "## ")) or re.match(r"^\d{1,2}[.)]\s", line) \
            else voice.split_sentences(line)
        for piece in pieces:
            scene = {"text": piece, "kind": "line", "emph": False, "pause": 0.3, "number": None}
            if piece.startswith("!"):
                scene["emph"], scene["text"] = True, piece[1:].strip()
            elif piece.startswith("## "):
                scene["kind"], scene["text"] = "heading", piece[3:].strip()
            m = re.match(r"^(\d{1,2})[.)]\s+(.+)$", scene["text"])
            if m:
                scene["number"], scene["text"] = m.group(1), m.group(2)
            scenes.append(scene)
    return meta, scenes, pronounce


def profile_pronunciations():
    prof = cb.load_profile()
    out = {}
    if prof:
        for line in prof["sections"].get("Pronunciation", "").splitlines():
            if "=" in line:
                w, s = line.lstrip("-* ").split("=", 1)
                if w.strip():
                    out[w.strip()] = s.strip()
    return out


def latest_storyboard():
    path = os.path.join(cb.home(), "storyboards", "latest.txt")
    return path if os.path.exists(path) else None


# ------------------------------------------------------------------- audio

def read_mono(path):
    tmp = path + ".n.wav"
    run([FFMPEG, "-y", "-loglevel", "error", "-i", path, "-ac", "1", "-ar", str(RATE), "-sample_fmt", "s16", tmp])
    with wave.open(tmp, "rb") as w:
        data = array.array("h", w.readframes(w.getnframes()))
    os.remove(tmp)
    return data


def silence(seconds):
    return array.array("h", bytes(int(RATE * max(0.0, seconds)) * 2))


def tick_sound(seconds=0.05):
    out = array.array("h")
    for i in range(int(RATE * seconds)):
        tt = i / RATE
        out.append(int(5000 * math.exp(-tt * 90) * math.sin(2 * math.pi * 1500 * tt)))
    return out


def pop_sound(seconds=0.16):
    out = array.array("h")
    n = int(RATE * seconds)
    for i in range(n):
        t = i / RATE
        out.append(int(7000 * math.exp(-t * 24) * math.sin(2 * math.pi * (900 - 520 * t / seconds) * t)))
    return out


def build_voice_track(scenes, engine, lang, voice_name, speed, wpm, pronounce, workdir):
    """Voice every sentence, place them on one track, and return per-sentence timings."""
    plan = []  # (scene index, caption text, spoken text)
    for si, sc in enumerate(scenes):
        said = sc.get("say", sc["text"])
        if not said:
            plan.append((si, "", ""))  # a silent beat (timers, votes)
            continue
        for sent in voice.split_sentences(said) or [said]:
            plan.append((si, sent, voice.spoken(sent, pronounce)))
    wavs = [None] * len(plan)
    used = "none"
    spoken_idx = [i for i, p in enumerate(plan) if p[2]]
    texts = [plan[i][2] for i in spoken_idx]
    made = []
    if texts and engine == "kokoro" and voice.kokoro_ready():
        try:
            made = voice.synth_kokoro(texts, lang, voice_name, speed)
            used = "kokoro"
        except Exception as exc:
            print(f"  note: {exc}")
    elif texts and engine == "system" and voice.system_engine():
        made = voice.synth_system(texts, workdir, lang, wpm)
        used = "system"
    for i, w in zip(spoken_idx, made):
        wavs[i] = w
    buf = silence(0.35)
    sentences = []  # (scene index, text, start, end)
    last_scene = -1
    for (si, text, _), wav in zip(plan, wavs):
        sc = scenes[si]
        if si != last_scene and last_scene >= 0:
            buf.extend(silence(scenes[last_scene]["pause"]))
        elif si == last_scene:
            buf.extend(silence(0.18))
        if sc["emph"] and si != last_scene:
            pre = silence(0.12)
            pop = pop_sound()
            for i in range(min(len(pre), len(pop))):
                pre[i] = pop[i]
            buf.extend(pre)
        if not text:  # silent beat, with optional ticks once a second
            clip = silence(sc.get("hold", 1.0))
            for k in range(int(sc.get("ticks", 0))):
                tk = tick_sound()
                off = int(k * RATE)
                for j in range(min(len(tk), len(clip) - off)):
                    clip[off + j] = tk[j]
        else:
            clip = read_mono(wav) if wav else silence(max(1.0, len(text.split()) / wpm * 60 + 0.25))
        start = len(buf) / RATE
        buf.extend(clip)
        sentences.append((si, text, start, len(buf) / RATE))
        last_scene = si
    if last_scene >= 0:
        buf.extend(silence(scenes[last_scene]["pause"]))
    buf.extend(silence(0.7))
    out = os.path.join(workdir, "voice.wav")
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(buf.tobytes())
    return out, sentences, len(buf) / RATE, used


# ---------------------------------------------------------------- captions

def _split_into(words, n):
    total = len(" ".join(words))
    target = total / n
    chunks, cur = [], ""
    for i, w in enumerate(words):
        cand = f"{cur} {w}".strip()
        remaining = len(words) - i
        if cur and len(chunks) < n - 1 and remaining > 1 and (
                len(cand) > target * 1.15 or (cur.endswith((",", ";", ":")) and len(cur) > target * 0.6)):
            chunks.append(cur)
            cur = w
        else:
            cur = cand
    chunks.append(cur)
    return chunks


def chunk(text, max_chars):
    """Split a sentence into as few caption chunks as fit, roughly equal in length,
    breaking after commas where possible, never leaving a lonely last word."""
    words = text.split()
    if len(text) <= max_chars or len(words) < 2:
        return [text]
    n = math.ceil(len(text) / max_chars)
    while True:
        chunks = _split_into(words, n)
        if max(len(c) for c in chunks) <= max_chars * 1.15 or n >= len(words):
            return chunks
        n += 1


def timed_chunks(text, start, end, max_chars):
    pieces = chunk(text, max_chars)
    total = sum(len(p) + 2 for p in pieces) or 1
    t, out = start, []
    for p in pieces:
        d = (end - start) * (len(p) + 2) / total
        out.append((p, t, t + d))
        t += d
    return out


def word_times(text, start, end):
    words = text.split()
    weights = [len(w) + 2 for w in words]
    total = sum(weights) or 1
    t, out = start, []
    for w, wt in zip(words, weights):
        d = (end - start) * wt / total
        out.append((w, t, t + d))
        t += d
    return out


def build_ass(scenes, sentences, total, size, template, mode, accent, highlight, font, handle, extra_events=None,
              caption_y=None):
    W, H = size
    tpl = dict(TEMPLATES[template])
    if caption_y:
        tpl["y"] = caption_y
    vertical = H > W
    scale = min(W, H) / 1080 * (0.9 if W > H else 1.0)
    fs = int(tpl["size"] * scale)
    max_chars = 26 if vertical else (34 if W == H else 46)
    hi, white = ass_color(highlight), ass_color("ffffff")
    outline = max(3, fs // 14)
    styles = [
        f"Style: Cap,{font},{fs},{white},{hi},&H00101010,&H90000000,-1,0,0,0,100,100,0,0,1,{outline},2,5,80,80,0,1",
        f"Style: Emph,{font},{int(fs * 1.25)},{hi},{white},&H00101010,&H90000000,-1,0,0,0,100,100,0,0,1,{outline + 1},3,5,70,70,0,1",
        f"Style: Head,{font},{int(fs * 1.3)},{white},{hi},&H00101010,&H90000000,-1,0,0,0,100,100,0,0,1,{outline + 1},3,5,70,70,0,1",
        f"Style: Num,{font},{int(fs * 2.5)},{hi},{white},&H00101010,&H90000000,-1,0,0,0,100,100,0,0,1,{outline + 2},3,5,70,70,0,1",
        f"Style: Quote,{font},{fs},{white},{hi},&H00101010,&H90000000,0,-1,0,0,100,100,0,0,1,{max(2, fs // 18)},2,5,100,100,0,1",
        f"Style: Handle,{font},{int(fs * 0.4)},&H40FFFFFF,{white},&H00101010,&H00000000,-1,0,0,0,100,100,1,0,1,2,0,5,40,40,0,1",
    ]
    head = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0",
            "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
            "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
            "MarginR, MarginV, Encoding"] + styles + [
            "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    ev = []
    cx, cy = W // 2, int(H * tpl["y"])
    pop = r"\fad(80,60)\fscx90\fscy90\t(0,120,\fscx104\fscy104)\t(120,200,\fscx100\fscy100)"
    soft = r"\fad(140,0)"
    # scene-level layers: headings, numbers, tips title
    scene_span = {}
    for si, _, s, e in sentences:
        a, b = scene_span.get(si, (s, e))
        scene_span[si] = (min(a, s), max(b, e))
    heading = None
    for si, sc in enumerate(scenes):
        if si not in scene_span:
            continue
        s, e = scene_span[si]
        end = e + sc["pause"]
        if sc["kind"] == "heading":
            heading = sc["text"]
            ev.append(f"Dialogue: 2,{ass_time(s)},{ass_time(end)},Head,,0,0,0,,{{\\pos({cx},{int(H * 0.42)}){pop}}}{ass_escape(heading)}")
        elif heading and template == "explainer":
            ev.append(f"Dialogue: 1,{ass_time(s)},{ass_time(end)},Head,,0,0,0,,{{\\pos({cx},{int(H * 0.24)})\\fscx68\\fscy68\\alpha&H30&}}{ass_escape(heading)}")
        if sc["number"]:
            ev.append(f"Dialogue: 1,{ass_time(s)},{ass_time(end)},Num,,0,0,0,,{{\\pos({cx},{int(H * 0.36)}){pop}}}{sc['number']}")
    # sentence captions
    for idx, (si, text, s, e) in enumerate(sentences):
        sc = scenes[si]
        if sc["kind"] == "heading" or mode == "none" or not text:
            continue
        next_start = sentences[idx + 1][2] if idx + 1 < len(sentences) else total
        hold = min(next_start, e + 0.5)
        if template == "tips" and si == 0 and not sc["number"]:
            ev.append(f"Dialogue: 1,{ass_time(s)},{ass_time(hold)},Head,,0,0,0,,{{\\pos({cx},{int(H * 0.45)}){pop}}}{ass_escape(text)}")
            continue
        style = "Emph" if sc["emph"] else ("Quote" if template == "quote" else "Cap")
        y = int(H * 0.5) if sc["emph"] else cy
        if sc["emph"]:
            ev.append(f"Dialogue: 1,{ass_time(s)},{ass_time(hold)},Emph,,0,0,0,,{{\\pos({cx},{y}){pop}}}{ass_escape(text)}")
            continue
        chunks = timed_chunks(text, s, e, max_chars)
        for ci, (ctext, cs, ce) in enumerate(chunks):
            c_end = chunks[ci + 1][1] if ci + 1 < len(chunks) else hold
            if mode == "phrase":
                fade = soft if ci == 0 else ""  # fade in once per sentence; later chunks swap in place, no flicker
                ev.append(f"Dialogue: 1,{ass_time(cs)},{ass_time(c_end)},{style},,0,0,0,,{{\\pos({cx},{y}){fade}}}{ass_escape(ctext)}")
                continue
            words = word_times(ctext, cs, ce)
            for wi, (w, ws, we) in enumerate(words):
                w_end = words[wi + 1][1] if wi + 1 < len(words) else c_end
                parts = []
                for wj, (w2, _, _) in enumerate(words):
                    piece = ass_escape(w2)
                    if wj == wi:
                        piece = f"{{\\c{hi}\\fscx108\\fscy108}}{piece}{{\\c{white}\\fscx100\\fscy100}}"
                    parts.append(piece)
                tag = f"\\pos({cx},{y})" + (pop if wi == 0 else "")
                ev.append(f"Dialogue: 1,{ass_time(ws)},{ass_time(w_end)},{style},,0,0,0,,{{{tag}}}{' '.join(parts)}")
    if handle:
        ev.append(f"Dialogue: 0,{ass_time(0)},{ass_time(total)},Handle,,0,0,0,,{{\\pos({cx},{int(H * (0.86 if vertical else 0.93))})}}{ass_escape(handle)}")
    ev.extend(extra_events or [])
    if vertical:  # progress bar along the bottom, drawn in the caption layer so it works on every FFmpeg version
        bar = ass_color(accent)
        ms = int(total * 1000)
        ev.append(f"Dialogue: 3,{ass_time(0)},{ass_time(total)},Cap,,0,0,0,,{{\\an7\\pos(0,{H - 12})\\bord0\\shad0\\1c{bar}"
                  f"\\clip(0,{H - 12},1,{H})\\t(0,{ms},\\clip(0,{H - 12},{W},{H}))\\p1}}m 0 0 l {W} 0 {W} 12 0 12{{\\p0}}")
    return "\n".join(head + ev) + "\n"


def build_srt(scenes, sentences, max_chars=42):
    out, n = [], 0
    for idx, (si, text, s, e) in enumerate(sentences):
        if scenes[si]["kind"] == "heading":
            continue
        for ctext, cs, ce in timed_chunks(text, s, e, max_chars):
            n += 1
            out += [str(n), f"{srt_time(cs)} --> {srt_time(ce)}", ctext, ""]
    return "\n".join(out)


# -------------------------------------------------------------- background

def background(spec, size, dur, accent):
    W, H = size
    spec = (spec or "gradient").strip()
    dim = ",drawbox=x=0:y=0:w=iw:h=ih:color=black@0.40:t=fill"
    if os.path.isfile(spec):
        path = os.path.abspath(spec)
        if os.path.splitext(spec)[1].lower() in (".jpg", ".jpeg", ".png", ".webp", ".bmp"):
            zw, zh = int(W * 1.25), int(H * 1.25)
            return (["-loop", "1", "-t", f"{dur:.2f}", "-i", path],
                    f"[0:v]scale={zw}:{zh}:force_original_aspect_ratio=increase,crop={zw}:{zh},"
                    f"zoompan=z='min(zoom+0.0007,1.18)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={int(dur * FPS) + FPS}:"
                    f"s={W}x{H}:fps={FPS}{dim},setsar=1[bg]")
        return (["-stream_loop", "-1", "-t", f"{dur:.2f}", "-i", path],
                f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS}{dim},setsar=1[bg]")
    if re.fullmatch(r"#?[0-9a-fA-F]{6}", spec):
        return (["-f", "lavfi", "-t", f"{dur:.2f}", "-i", f"color=c=0x{spec.lstrip('#')}:s={W}x{H}:r={FPS}"], "[0:v]setsar=1[bg]")
    if has_filter("gradients"):
        # three tones of the brand colour, deep to rich, drifting slowly; deep enough for white captions to read
        c0, c1, c2 = shade(accent, 0.28), shade(accent, 0.78), shade(accent, 0.48)
        return (["-f", "lavfi", "-t", f"{dur:.2f}", "-i",
                 f"gradients=s={W}x{H}:r={FPS}:c0=0x{c0}:c1=0x{c1}:c2=0x{c2}:nb_colors=3:"
                 f"speed=0.010:x0=0:y0=0:x1={W}:y1={H}"], "[0:v]setsar=1[bg]")
    return (["-f", "lavfi", "-t", f"{dur:.2f}", "-i", f"color=c=0x{shade(accent, 0.45)}:s={W}x{H}:r={FPS}"], "[0:v]setsar=1[bg]")


def audio_chain(music):
    voice_fx = ("[1:a]aresample=48000,highpass=f=80,acompressor=threshold=-20dB:ratio=2.5:attack=10:release=200:makeup=2,"
                "pan=stereo|c0=c0|c1=c0")
    master = "loudnorm=I=-14:TP=-1.5:LRA=9,alimiter=limit=0.89:level=disabled,aresample=48000"
    if music:
        return (f"{voice_fx},asplit[va][vb];[2:a]aresample=48000,volume=0.32[m];"
                f"[m][vb]sidechaincompress=threshold=0.03:ratio=10:attack=20:release=350[md];"
                f"[va][md]amix=inputs=2:duration=first:normalize=0,{master}[a]")
    return f"{voice_fx},{master}[a]"


def loudness(path):
    r = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", path, "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True, timeout=600)
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    return float(m[-1]) if m else None


# ------------------------------------------------------------------ podcast

def to_seconds(v):
    if not v:
        return None
    parts = [float(x) for x in str(v).replace(",", ".").split(":")]
    return sum(p * 60 ** i for i, p in enumerate(reversed(parts)))


def make_podcast(args, meta, title, out, sizes, mode, accent, highlight, font, handle):
    """Audiogram: the creator's own audio with a moving waveform, cover image, title and captions."""
    audio = args.audio or meta.get("audio")
    if not audio or not os.path.isfile(audio):
        print("The podcast template needs your audio: add `# audio: episode.mp3` (or --audio FILE).")
        return 1
    start = to_seconds(args.start or meta.get("start")) or 0.0
    end = to_seconds(args.end or meta.get("end"))
    work = tempfile.mkdtemp(prefix="crew-pod-")
    clip = os.path.join(work, "audio.wav")
    cut = ["-ss", f"{start:.3f}"] + (["-to", f"{end:.3f}"] if end else [])
    run([FFMPEG, "-y", "-loglevel", "error"] + cut + ["-i", os.path.abspath(audio), "-ac", "1", "-ar", str(RATE), clip])
    total = float(probe(clip)["format"]["duration"])
    sentences, scenes = [], [{"text": title or "", "kind": "line", "emph": False, "number": None, "pause": 0.0}]
    transcript = args.transcript or meta.get("transcript")
    if transcript and os.path.isfile(transcript):
        for s0, e0, txt in cb.load_transcript(transcript):
            s1, e1 = s0 - start, e0 - start
            if e1 > 0 and s1 < total:
                sentences.append((0, txt, max(0.0, s1), min(total, e1)))
    image = args.image or meta.get("image")
    image = os.path.abspath(image) if image and os.path.isfile(image) else None
    base = os.path.splitext(out)[0]
    results = []
    for size_name in sizes:
        W, H = SIZES[size_name]
        vertical = H > W
        suffix = "" if len(sizes) == 1 else f"-{size_name}"
        target = f"{base}{suffix}.mp4"
        U = min(W, H) / 1080
        title_ev = []
        if title:
            title_ev.append(f"Dialogue: 2,{ass_time(0)},{ass_time(total)},Cap,,0,0,0,,{{\\an5\\pos({W // 2},{int(H * (0.10 if vertical else 0.1))})"
                            f"\\fs{int(64 * U)}\\fad(200,0)}}{ass_escape(title)}")
        ass_path = os.path.join(work, f"cap-{size_name}.ass")
        with open(ass_path, "w", encoding="utf-8") as fh:
            fh.write(build_ass(scenes, sentences, total, (W, H), "podcast", mode, accent, highlight, font, handle,
                               extra_events=title_ev, caption_y=0.78 if vertical else 0.84))
        bg_in, bg_chain = background(args.background or meta.get("background"), (W, H), total, accent)
        inputs = bg_in + ["-i", clip] + (["-loop", "1", "-t", f"{total:.2f}", "-i", image] if image else [])
        side = int((520 if vertical else 420) * U)
        wave_w, wave_h = int(W * (0.84 if vertical else 0.6)), int((220 if vertical else 180) * U)
        img_y = int(H * (0.20 if vertical else 0.20))
        wave_y = int(H * (0.52 if vertical else 0.56)) if image else int(H * 0.40)
        chain = [bg_chain, "[1:a]asplit[w][m]",
                 # drawn at a third of the size and scaled up, so the lines stay bold after compression
                 f"[w]showwaves=s={wave_w // 3}x{wave_h // 3}:mode=cline:rate={FPS}:colors=white:draw=full,format=rgba,"
                 f"scale={wave_w}:{wave_h}:flags=neighbor,colorchannelmixer=aa=0.92[wave]"]
        cur = "bg"
        if image:
            chain.append(f"[2:v]scale={side}:{side}:force_original_aspect_ratio=increase,crop={side}:{side},setsar=1[img]")
            chain.append(f"[{cur}][img]overlay=x=(W-w)/2:y={img_y}[b1]")
            cur = "b1"
        chain.append(f"[{cur}][wave]overlay=x=(W-w)/2:y={wave_y}:shortest=1[b2]")
        chain.append(f"[b2]ass=filename={os.path.basename(ass_path)}[v]")
        chain.append("[m]aresample=48000,highpass=f=60,acompressor=threshold=-20dB:ratio=2:attack=10:release=200:makeup=1.5,"
                     "pan=stereo|c0=c0|c1=c0,loudnorm=I=-14:TP=-1.5:LRA=9,alimiter=limit=0.89:level=disabled,aresample=48000[a]")
        run([FFMPEG, "-y", "-loglevel", "error"] + inputs + ["-filter_complex", ";".join(chain), "-map", "[v]", "-map", "[a]",
             "-t", f"{total:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS),
             "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", target], cwd=work)
        thumb = f"{base}{suffix}-thumbnail.jpg"
        run([FFMPEG, "-y", "-loglevel", "error", "-ss", f"{min(total * 0.4, total - 0.2):.2f}", "-i", target,
             "-frames:v", "1", "-q:v", "2", thumb])
        results.append((size_name, target, W, H))
    with open(base + ".srt", "w", encoding="utf-8") as fh:
        fh.write(build_srt(scenes, sentences))
    if not args.keep_temp:
        shutil.rmtree(work, ignore_errors=True)
    print(f"VIDEO  podcast clip, {total:.1f}s" + (", captions from transcript" if sentences else ", no transcript (no captions)"))
    for name, target, W, H in results:
        print(f"  [  ok] {name:<8} {W}x{H}  -> {target}")
    return 0


# --------------------------------------------------------------------- make

def cmd_make(args):
    if not ffmpeg_ok():
        print("FFmpeg is not installed, so videos cannot be rendered yet. Run: video.py doctor")
        return 2
    if args.text:
        source, label = args.text, "--text"
    else:
        path = args.file or latest_storyboard()
        if not path:
            print("No script given. Pass a file, use --text \"...\", or approve a script in another crew skill first.")
            return 1
        with open(path, encoding="utf-8-sig") as fh:
            source, label = fh.read(), path
    meta, scenes, pronounce = parse_storyboard(source)
    if not scenes and (args.template or meta.get("template", "")).lower() != "podcast":
        print("The script has no lines to show.")
        return 1
    template = (args.template or meta.get("template") or "story").lower()
    template = template if template in TEMPLATES else "story"
    if template == "podcast":
        sizes_p = [x.strip() for x in (args.size or meta.get("size") or "short").lower().split(",") if x.strip() in SIZES] or ["short"]
        title = meta.get("title") or next((sc["text"] for sc in scenes), "")
        return make_podcast(args, meta, title, os.path.abspath(args.out or "podcast.mp4"), sizes_p,
                            (args.captions or meta.get("captions") or "word").lower(),
                            hex6(args.color or meta.get("color") or cb.profile_value("brand_color"), "6d4aff"),
                            hex6(args.highlight or meta.get("highlight") or cb.profile_value("caption_color"), "ffd43b"),
                            args.font or meta.get("font") or cb.profile_value("brand_font") or default_font(),
                            args.handle if args.handle is not None else (meta.get("handle") or cb.profile_value("handle_youtube")
                                                                         or cb.profile_value("handle_instagram") or ""))
    if template == "joke" and not any(s["emph"] for s in scenes) and len(scenes) > 1:
        scenes[-1]["emph"] = True
    sizes = [s.strip() for s in (args.size or meta.get("size") or "short").lower().split(",") if s.strip() in SIZES] or ["short"]
    mode = (args.captions or meta.get("captions") or TEMPLATES[template]["captions"]).lower()
    accent = hex6(args.color or meta.get("color") or cb.profile_value("brand_color"), "6d4aff")
    highlight = hex6(args.highlight or meta.get("highlight") or cb.profile_value("caption_color"), "ffd43b")
    font = args.font or meta.get("font") or cb.profile_value("brand_font") or default_font()
    lang = args.lang or meta.get("language") or cb.profile_value("language", "en")
    handle = args.handle if args.handle is not None else (meta.get("handle") or cb.profile_value("handle_youtube")
                                                          or cb.profile_value("handle_instagram") or "")
    try:
        speed = float(args.speed or meta.get("speed") or cb.profile_value("voice_speed") or voice.DEFAULT_SPEED)
    except ValueError:
        speed = voice.DEFAULT_SPEED
    try:
        wpm = float(cb.profile_value("speaking_wpm", 160) or 160)
    except ValueError:
        wpm = 160.0
    voice_name = args.voice_name or meta.get("voice_name") or cb.profile_value("voice_name")
    pron = {**profile_pronunciations(), **pronounce}
    requested = (args.voice or meta.get("voice") or "auto").lower()
    engine = ("kokoro" if voice.kokoro_ready() else "none") if requested == "auto" else requested

    work = tempfile.mkdtemp(prefix="crew-video-")
    voice_wav, sentences, total, used = build_voice_track(scenes, engine, lang, voice_name, speed, wpm, pron, work)
    out = os.path.abspath(args.out or "video.mp4")
    base = os.path.splitext(out)[0]
    music = args.music or meta.get("music")
    music = os.path.abspath(music) if music and os.path.isfile(music) else None
    results = []
    for size_name in sizes:
        size = SIZES[size_name]
        extra, cap_y = [], None
        suffix = "" if len(sizes) == 1 else f"-{size_name}"
        target = f"{base}{suffix}.mp4"
        ass_path = os.path.join(work, f"cap-{size_name}.ass")
        with open(ass_path, "w", encoding="utf-8") as fh:
            fh.write(build_ass(scenes, sentences, total, size, template, mode, accent, highlight, font, handle,
                               extra_events=extra, caption_y=cap_y))
        bg_in, bg_chain = background(args.background or meta.get("background"), size, total, accent)
        inputs = bg_in + ["-i", voice_wav] + (["-stream_loop", "-1", "-i", music] if music else [])
        graph = f"{bg_chain};[bg]ass=filename={os.path.basename(ass_path)}[v];{audio_chain(music)}"
        run([FFMPEG, "-y", "-loglevel", "error"] + inputs + [
            "-filter_complex", graph, "-map", "[v]", "-map", "[a]", "-t", f"{total:.2f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", target], cwd=work)
        emph = next((s for s in sentences if scenes[s[0]]["emph"]), None)
        t_thumb = (emph[2] + 0.6) if emph else total * 0.35
        thumb = f"{base}{suffix}-thumbnail.jpg"
        run([FFMPEG, "-y", "-loglevel", "error", "-ss", f"{min(t_thumb, total - 0.2):.2f}", "-i", target,
             "-frames:v", "1", "-q:v", "2", thumb])
        info = probe(target)
        vs = next(s for s in info["streams"] if s["codec_type"] == "video")
        results.append({"format": size_name, "video": target, "thumbnail": thumb, "width": vs["width"],
                        "height": vs["height"], "duration": round(float(info["format"]["duration"]), 2),
                        "loudness_lufs": loudness(target)})
    with open(base + ".srt", "w", encoding="utf-8") as fh:
        fh.write(build_srt(scenes, sentences))
    if not args.keep_temp:
        shutil.rmtree(work, ignore_errors=True)

    if args.json:
        cb.emit_json({"source": label, "template": template, "captions": mode, "voice": used, "speed": speed,
                      "outputs": results, "captions_file": base + ".srt",
                      "sentences": [{"text": t, "start": round(a, 2), "end": round(b, 2)} for _, t, a, b in sentences]})
        return 0
    voice_label = {"kokoro": f"Kokoro natural voice ({voice.lang_settings(lang, voice_name)[1]}, speed {speed})",
                   "system": "computer's built-in voice", "none": "none (captions only)"}[used]
    print(f"VIDEO  {template} template, {len(scenes)} scenes, {mode} captions")
    print(f"  voice     {voice_label}")
    for r in results:
        lufs = r["loudness_lufs"]
        ok_len = r["height"] <= r["width"] or r["duration"] <= 180
        ok_lufs = lufs is None or -16.5 <= lufs <= -11.5
        print(f"  [{'ok' if ok_len and ok_lufs else 'WARN':>4}] {r['format']:<8} {r['width']}x{r['height']}  "
              f"{r['duration']:.1f}s  {lufs:.1f} LUFS  -> {r['video']}")
    print(f"  captions  {base}.srt")
    if used == "none" and requested == "auto":
        print("\n  No natural voice installed yet, so this is captions only. Run `video.py setup` once to add it.")
    return 0


# --------------------------------------------------------------------- edit

def cmd_edit(args):
    if not ffmpeg_ok():
        print("FFmpeg is not installed. Run: video.py doctor")
        return 2
    src = os.path.abspath(args.file)
    duration = float(probe(src)["format"]["duration"])
    cues = cb.load_transcript(args.transcript) if args.transcript else []
    merged = []
    for a, b, _, _ in (cb.find_cuts(cues, args.floor) if cues else []):
        a, b = max(0.0, a), min(duration, b)
        if b - a < 0.08:
            continue
        if merged and a <= merged[-1][1] + 0.05:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    keep, t = [], 0.0
    for a, b in merged:
        if a > t:
            keep.append((t, a))
        t = b
    if t < duration:
        keep.append((t, duration))
    out = os.path.abspath(args.out or os.path.splitext(src)[0] + "-edited.mp4")
    work = tempfile.mkdtemp(prefix="crew-edit-")
    # cut each kept segment and join them: the standard method, stable across FFmpeg versions
    parts = []
    for i, (a, b) in enumerate(keep):
        parts.append(f"[0:v]trim=start={a:.3f}:end={b:.3f},setpts=PTS-STARTPTS[v{i}];"
                     f"[0:a]atrim=start={a:.3f}:end={b:.3f},asetpts=PTS-STARTPTS[a{i}];")
    joined = "".join(parts) + "".join(f"[v{i}][a{i}]" for i in range(len(keep))) + f"concat=n={len(keep)}:v=1:a=1[vj][aj]"
    vf = "fps=30"
    if args.vertical:
        vf += ",crop=w='min(iw,ih*9/16)':h=ih,scale=1080:1920,setsar=1"

    def removed_before(x):
        return sum(min(b, x) - a for a, b in merged if a < x)

    if cues and args.captions:
        lines, n = [], 0
        for s, e, text in cues:
            if any(a <= s and e <= b for a, b in merged):
                continue
            n += 1
            lines += [str(n), f"{srt_time(s - removed_before(s))} --> {srt_time(e - removed_before(e))}", text, ""]
        with open(os.path.join(work, "edited.srt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
        hi = ass_color(hex6(cb.profile_value("caption_color"), "ffd43b"))
        style = (f"Fontname={default_font()},Fontsize={15 if args.vertical else 20},Bold=1,PrimaryColour=&H00FFFFFF,"
                 f"SecondaryColour={hi},OutlineColour=&H00101010,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,"
                 f"MarginV={70 if args.vertical else 40}")
        vf += f",subtitles=filename=edited.srt:force_style='{style}'"
        shutil.copy(os.path.join(work, "edited.srt"), os.path.splitext(out)[0] + ".srt")
    af = ("highpass=f=80,acompressor=threshold=-20dB:ratio=2.5:attack=10:release=200:"
          "makeup=2,loudnorm=I=-14:TP=-1.5:LRA=9,alimiter=limit=0.89:level=disabled,aresample=48000")
    graph = f"{joined};[vj]{vf}[v];[aj]{af}[a]"
    if len(graph) < 7000:
        graph_args = ["-filter_complex", graph]
    else:  # very long cut lists go through a file; the option name changed in FFmpeg 7
        with open(os.path.join(work, "graph.txt"), "w", encoding="utf-8") as fh:
            fh.write(graph)
        graph_args = ["-/filter_complex", "graph.txt"] if ffmpeg_major() >= 7 else ["-filter_complex_script", "graph.txt"]
    run([FFMPEG, "-y", "-loglevel", "error", "-i", src] + graph_args + ["-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
         "-movflags", "+faststart", out], cwd=work)
    shutil.rmtree(work, ignore_errors=True)
    new = float(probe(out)["format"]["duration"])
    print(f"EDITED  {len(merged)} cuts   {duration:.1f}s -> {new:.1f}s  (saved {duration - new:.1f}s)")
    print(f"  video     {out}")
    if cues and args.captions:
        print(f"  captions  {os.path.splitext(out)[0]}.srt (also burned in)")
    if not cues:
        print("  note: no transcript given, so only the sound was cleaned. Add --transcript FILE.srt to cut pauses.")
    return 0


# -------------------------------------------------------------- doctor etc

def cmd_doctor(args):
    sysname = platform.system()
    ok_ff = ffmpeg_ok()
    caps = ok_ff and has_filter("ass")
    rows = [("FFmpeg", ok_ff, f"required: renders every video ({FFMPEG})" if ok_ff else "required: renders every video")]
    if ok_ff:
        rows += [("styled captions (libass)", caps, "required for captions"),
                 ("animated gradients", has_filter("gradients"), "optional; falls back to a solid colour")]
    rows += [("natural voice (Kokoro)", voice.kokoro_ready(), "recommended; run `video.py setup` once"),
             ("built-in system voice", bool(voice.system_engine()), "optional; sounds robotic")]
    print(f"VIDEO DOCTOR  ({sysname})")
    for name, ok, why in rows:
        print(f"  [{'ok' if ok else '--':>2}] {name:<26} {why}")
    install = {"Darwin": "brew install ffmpeg-full", "Windows": "winget install --id Gyan.FFmpeg -e",
               "Linux": "sudo apt install ffmpeg"}.get(sysname, "see ffmpeg.org/download.html")
    if not ok_ff:
        print(f"\n  Install FFmpeg: {install}")
    elif not caps:
        print(f"\n  This FFmpeg cannot draw captions (it was built without libass). Install a full build: {install}")
        if sysname == "Darwin":
            print("  (Homebrew's plain `ffmpeg` no longer includes captions; `ffmpeg-full` does, and this tool finds it.)")
    if not voice.kokoro_ready():
        print()
        for line in voice.install_help():
            print("  " + line)
    return 0 if (ok_ff and caps) else 2


def cmd_setup(args):
    print("SETUP  natural voice (Kokoro)")
    try:
        ready = voice.setup()
    except Exception as exc:
        print(f"  failed: {exc}")
        return 1
    print("  ready." if ready else "  not ready, see the messages above.")
    return 0 if ready else 1


def cmd_voices(args):
    if not voice.kokoro_ready():
        print("The natural voice is not installed yet. Run: video.py setup")
        return 2
    names = voice.list_voices()
    groups = {}
    for n in names:
        groups.setdefault(voice.VOICE_PREFIX_LANG.get(n[:1], "other"), []).append(n)
    print("VOICES  (first letter = language, second = f female / m male)")
    for lang, vs in sorted(groups.items()):
        print(f"  {lang:<6} {', '.join(vs)}")
    return 0


def cmd_sample(args):
    if not voice.kokoro_ready():
        print("The natural voice is not installed yet. Run: video.py setup")
        return 2
    lang = args.lang or cb.profile_value("language", "en")
    key = lang.lower() if lang.lower() in voice.LANGS else lang.lower().split("-")[0]
    _, default_voice, alts = voice.LANGS.get(key, voice.LANGS["en"])
    names = [v.strip() for v in (args.voices or ",".join([default_voice] + alts[:2])).split(",") if v.strip()]
    os.makedirs(args.out_dir, exist_ok=True)
    text = voice.spoken(args.text, profile_pronunciations())
    print(f"SAMPLES  \"{args.text}\"  at speed {args.speed}")
    for n in names:
        wav = voice.synth_kokoro([text], lang, n, args.speed)[0]
        dest = os.path.join(args.out_dir, f"voice-{n}.wav")
        shutil.copy(wav, dest)
        print(f"  {n:<12} {dest}")
    print("\n  Listen, pick one, then: crew.py profile set voice_name NAME")
    return 0
