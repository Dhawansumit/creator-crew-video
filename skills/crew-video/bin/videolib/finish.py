"""Finishing tools: put clips from any AI video tool (or your camera) together and make them ready to post.

  join      several clips -> one video, with crossfades, a voice-over (yours, an ElevenLabs file,
            or the built-in natural voice from a script), captions, music, every format
  format    one video -> Short / Reel / YouTube / square / portrait, cropped or with a blurred fill
  captions  burn word-by-word or phrase captions into any video from its transcript
"""

import os
import shutil
import tempfile

from . import common_bridge as cb
from . import render as R
from . import voice

VIDEO_EXT = (".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi")


# ------------------------------------------------------------------ helpers

def clip_list(paths):
    out = []
    for p in paths:
        if os.path.isdir(p):
            out += sorted(os.path.join(p, f) for f in os.listdir(p) if f.lower().endswith(VIDEO_EXT))
        elif os.path.isfile(p):
            out.append(p)
    return [os.path.abspath(p) for p in out]


def info(path):
    d = R.probe(path)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    a = any(s["codec_type"] == "audio" for s in d["streams"])
    return {"dur": float(d["format"]["duration"]), "w": int(v["width"]) if v else 0, "h": int(v["height"]) if v else 0,
            "audio": a}


def fit_chain(label_in, label_out, W, H, fit):
    """Scale a clip into W x H: crop to fill, or fit inside a blurred copy of itself."""
    if fit == "blur":
        return (f"[{label_in}]split[{label_out}a][{label_out}b];"
                f"[{label_out}a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:4,"
                f"eq=brightness=-0.08[{label_out}bg];"
                f"[{label_out}b]scale={W}:{H}:force_original_aspect_ratio=decrease[{label_out}fg];"
                f"[{label_out}bg][{label_out}fg]overlay=(W-w)/2:(H-h)/2,fps={R.FPS},setsar=1,format=yuv420p[{label_out}]")
    return (f"[{label_in}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={R.FPS},setsar=1,"
            f"format=yuv420p[{label_out}]")


def master(label_in, label_out):
    return (f"[{label_in}]aresample=48000,highpass=f=70,acompressor=threshold=-20dB:ratio=2.2:attack=10:release=200:"
            f"makeup=1.5,loudnorm=I=-14:TP=-1.5:LRA=9,alimiter=limit=0.89:level=disabled,aresample=48000[{label_out}]")


def captions_from(transcript, script_text, voice_dur, offset=0.0):
    """Timed sentences for captions: from a transcript if given, otherwise spread the script over the voice."""
    if transcript and os.path.isfile(transcript):
        return [(0, t, s + offset, e + offset) for s, e, t in cb.load_transcript(transcript)]
    if script_text and voice_dur:
        sents = [x for line in script_text.splitlines() if line.strip() and not line.strip().startswith(("#", "["))
                 for x in voice.split_sentences(line.lstrip("!").strip())]
        total_chars = sum(len(x) + 4 for x in sents) or 1
        t, out = 0.35 + offset, []
        span = max(voice_dur - 0.6, 0.5)
        for x in sents:
            d = span * (len(x) + 4) / total_chars
            out.append((0, x, t, t + d))
            t += d
        return out
    return []


def style_args(args, meta=None):
    meta = meta or {}
    return {"accent": R.hex6(getattr(args, "color", None) or cb.profile_value("brand_color"), "6d4aff"),
            "highlight": R.hex6(getattr(args, "highlight", None) or cb.profile_value("caption_color"), "ffd43b"),
            "font": getattr(args, "font", None) or cb.profile_value("brand_font") or R.default_font(),
            "handle": args.handle if getattr(args, "handle", None) is not None else (
                cb.profile_value("handle_youtube") or cb.profile_value("handle_instagram") or "")}


def write_ass(path, sentences, total, size, mode, st, template="story"):
    scenes = [{"text": "", "kind": "line", "emph": False, "number": None, "pause": 0.0}]
    sentences = [(0, t, a, b) for _, t, a, b in sentences]  # captions only: one plain scene
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(R.build_ass(scenes, sentences, total, size, template, mode, st["accent"], st["highlight"],
                             st["font"], st["handle"]))
    return scenes


def sizes_from(arg):
    return [s.strip() for s in (arg or "short").lower().split(",") if s.strip() in R.SIZES] or ["short"]


def report(title, results, extra=""):
    print(title)
    for name, target, W, H, dur in results:
        lufs = R.loudness(target)
        print(f"  [  ok] {name:<8} {W}x{H}  {dur:.1f}s  " + (f"{lufs:.1f} LUFS  " if lufs is not None else "") + f"-> {target}")
    if extra:
        print(extra)


# --------------------------------------------------------------------- join

def cmd_join(args):
    if not R.ffmpeg_ok():
        print("FFmpeg is not installed. Run: video.py doctor")
        return 2
    clips = clip_list(args.clips)
    if not clips:
        print("No video clips found. Pass clip files or a folder of clips (mp4, mov, webm...).")
        return 1
    infos = [info(c) for c in clips]
    fade = max(0.0, min(args.fade, min(i["dur"] for i in infos) / 3)) if len(clips) > 1 else 0.0
    vid_total = sum(i["dur"] for i in infos) - fade * (len(clips) - 1)
    work = tempfile.mkdtemp(prefix="crew-join-")
    st = style_args(args)

    # the voice: a file (e.g. ElevenLabs), the built-in voice reading a script, or none
    script_text = ""
    if args.script:
        with open(args.script, encoding="utf-8-sig") as fh:
            script_text = fh.read()
    voice_wav, voice_dur, sentences = None, 0.0, []
    if args.voice_file:
        voice_wav = os.path.join(work, "vo.wav")
        R.run([R.FFMPEG, "-y", "-loglevel", "error", "-i", os.path.abspath(args.voice_file), "-ac", "1", "-ar",
               str(R.RATE), voice_wav])
        voice_dur = float(R.probe(voice_wav)["format"]["duration"])
        sentences = captions_from(args.transcript, script_text, voice_dur)
    elif script_text and not args.no_voice:
        meta, scenes, pron = R.parse_storyboard(script_text)
        engine = "kokoro" if voice.kokoro_ready() else ("none" if not args.system_voice else "system")
        try:
            speed = float(cb.profile_value("voice_speed") or voice.DEFAULT_SPEED)
        except ValueError:
            speed = voice.DEFAULT_SPEED
        lang = cb.profile_value("language", "en")
        voice_wav, sentences, voice_dur, used = R.build_voice_track(
            scenes, engine, lang, cb.profile_value("voice_name"), speed, 160.0, {**R.profile_pronunciations(), **pron}, work)
        if used == "none":
            print("  note: no voice engine installed, so the script is shown as captions only (run `video.py setup`).")
            voice_wav = voice_wav if args.keep_audio else voice_wav
    elif args.transcript:
        sentences = captions_from(args.transcript, "", 0)
    total = max(vid_total, voice_dur + 0.4)
    hold = total - vid_total

    base = os.path.splitext(os.path.abspath(args.out or "joined.mp4"))[0]
    sizes = sizes_from(args.size)
    music = os.path.abspath(args.music) if args.music and os.path.isfile(args.music) else None
    results = []
    for size_name in sizes:
        W, H = R.SIZES[size_name]
        suffix = "" if len(sizes) == 1 else f"-{size_name}"
        target = f"{base}{suffix}.mp4"
        inputs, chain = [], []
        for i, c in enumerate(clips):
            inputs += ["-i", c]
            chain.append(fit_chain(f"{i}:v", f"v{i}", W, H, args.fit))
        # crossfade the clips into one stream (or plain cuts when the fade is ~0)
        if fade < 0.05:
            chain.append("".join(f"[v{i}]" for i in range(len(clips))) + f"concat=n={len(clips)}:v=1:a=0[cat]")
            cur = "cat"
        else:
            cur, offset = "v0", infos[0]["dur"]
            for i in range(1, len(clips)):
                out = f"x{i}"
                chain.append(f"[{cur}][v{i}]xfade=transition=fade:duration={fade:.3f}:offset={offset - fade:.3f}[{out}]")
                offset += infos[i]["dur"] - fade
                cur = out
        if hold > 0.05:  # voice runs longer than the clips: hold the last frame
            chain.append(f"[{cur}]tpad=stop_mode=clone:stop_duration={hold:.3f}[held]")
            cur = "held"
        mode = (args.captions or ("word" if size_name == "short" else "phrase")).lower()
        if sentences and mode != "none":
            ass = os.path.join(work, f"cap-{size_name}.ass")
            write_ass(ass, sentences, total, (W, H), mode, st)
            chain.append(f"[{cur}]ass=filename={os.path.basename(ass)}[vout]")
        else:
            chain.append(f"[{cur}]null[vout]")
        # audio: clip sound (crossfaded), voice, music
        a_labels = []
        n_in = len(clips)
        if args.keep_audio:
            parts = []
            for i, (c, inf) in enumerate(zip(clips, infos)):
                if inf["audio"]:
                    chain.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo[ca{i}]")
                else:
                    chain.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={inf['dur']:.3f}[ca{i}]")
                parts.append(f"ca{i}")
            if fade < 0.05:
                chain.append("".join(f"[{x}]" for x in parts) + f"concat=n={len(parts)}:v=0:a=1[cx]")
                acur = "cx"
            else:
                acur = parts[0]
                for i in range(1, len(parts)):
                    chain.append(f"[{acur}][{parts[i]}]acrossfade=d={fade:.3f}[cx{i}]")
                    acur = f"cx{i}"
            if voice_wav:
                chain.append(f"[{acur}]volume=0.35[clipa]")
                acur = "clipa"
            a_labels.append(acur)
        if voice_wav:
            inputs += ["-i", voice_wav]
            chain.append(f"[{n_in}:a]aresample=48000,pan=stereo|c0=c0|c1=c0[vo]")
            a_labels.append("vo")
            n_in += 1
        if music:
            inputs += ["-stream_loop", "-1", "-i", music]
            chain.append(f"[{n_in}:a]aresample=48000,volume=0.25[mu]")
            a_labels.append("mu")
            n_in += 1
        if a_labels:
            if len(a_labels) == 1:
                chain.append(f"[{a_labels[0]}]apad[amix]")
            else:
                chain.append("".join(f"[{l}]" for l in a_labels) + f"amix=inputs={len(a_labels)}:duration=longest:normalize=0,apad[amix]")
            chain.append(master("amix", "aout"))
            maps = ["-map", "[vout]", "-map", "[aout]"]
        else:
            maps = ["-map", "[vout]"]
        R.run([R.FFMPEG, "-y", "-loglevel", "error"] + inputs + ["-filter_complex", ";".join(chain)] + maps + [
            "-t", f"{total:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
            "-r", str(R.FPS), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", target], cwd=work)
        results.append((size_name, target, W, H, float(R.probe(target)["format"]["duration"])))
    if sentences:
        with open(base + ".srt", "w", encoding="utf-8") as fh:
            fh.write(R.build_srt([{"text": "", "kind": "line"}], [(0, t, a, b) for _, t, a, b in sentences]))
    shutil.rmtree(work, ignore_errors=True)
    report(f"JOINED  {len(clips)} clips" + (f", {fade:.1f}s crossfades" if fade else "")
           + (", voice-over" if voice_wav else "") + (", captions" if sentences else ""), results)
    return 0


# ------------------------------------------------------------------- format

def cmd_format(args):
    if not R.ffmpeg_ok():
        print("FFmpeg is not installed. Run: video.py doctor")
        return 2
    src = os.path.abspath(args.file)
    inf = info(src)
    base = os.path.splitext(os.path.abspath(args.out or src))[0]
    work = tempfile.mkdtemp(prefix="crew-fmt-")
    st = style_args(args)
    sentences = captions_from(args.transcript, "", 0) if args.transcript else []
    results = []
    for size_name in sizes_from(args.size):
        W, H = R.SIZES[size_name]
        target = f"{base}-{size_name}.mp4"
        chain = [fit_chain("0:v", "f", W, H, args.fit)]
        cur = "f"
        if sentences and (args.captions or "word") != "none":
            ass = os.path.join(work, f"cap-{size_name}.ass")
            write_ass(ass, sentences, inf["dur"], (W, H), (args.captions or ("word" if H > W else "phrase")), st)
            chain.append(f"[{cur}]ass=filename={os.path.basename(ass)}[vout]")
        else:
            chain.append(f"[{cur}]null[vout]")
        maps = ["-map", "[vout]"]
        if inf["audio"]:
            chain.append(master("0:a", "aout"))
            maps += ["-map", "[aout]"]
        R.run([R.FFMPEG, "-y", "-loglevel", "error", "-i", src, "-filter_complex", ";".join(chain)] + maps + [
            "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", target], cwd=work)
        results.append((size_name, target, W, H, float(R.probe(target)["format"]["duration"])))
    shutil.rmtree(work, ignore_errors=True)
    report(f"FORMATS  from {os.path.basename(src)} ({inf['w']}x{inf['h']}), fit: {args.fit}", results)
    return 0


# ----------------------------------------------------------------- captions

def cmd_captions(args):
    if not R.ffmpeg_ok():
        print("FFmpeg is not installed. Run: video.py doctor")
        return 2
    src = os.path.abspath(args.file)
    if not args.transcript or not os.path.isfile(args.transcript):
        print("Captions need a transcript with timestamps (.srt, .vtt or Whisper .json). Most editors and YouTube "
              "Studio can export one.")
        return 1
    inf = info(src)
    sentences = captions_from(args.transcript, "", 0)
    work = tempfile.mkdtemp(prefix="crew-cap-")
    st = style_args(args)
    size = (inf["w"], inf["h"])
    mode = args.captions or ("word" if inf["h"] > inf["w"] else "phrase")
    ass = os.path.join(work, "cap.ass")
    write_ass(ass, sentences, inf["dur"], size, mode, st)
    target = os.path.abspath(args.out or os.path.splitext(src)[0] + "-captioned.mp4")
    chain = [f"[0:v]ass=filename=cap.ass[vout]"]
    maps = ["-map", "[vout]"]
    if inf["audio"]:
        maps += ["-map", "0:a"]
    R.run([R.FFMPEG, "-y", "-loglevel", "error", "-i", src, "-filter_complex", ";".join(chain)] + maps + [
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "copy",
        "-movflags", "+faststart", target], cwd=work)
    shutil.rmtree(work, ignore_errors=True)
    report(f"CAPTIONS  {len(sentences)} lines, {mode} style", [("same", target, inf["w"], inf["h"], inf["dur"])])
    return 0
