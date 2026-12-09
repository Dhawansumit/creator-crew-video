"""Voice for Creator Crew Video.

Natural voice: Kokoro (open model, Apache 2.0) through the light ONNX runtime,
installed once into its own folder so it never touches the user's Python:

    ~/.cache/creator-crew/voice/            (override with CREW_VOICE_DIR)
        .venv/                              kokoro-onnx + soundfile
        kokoro-v1.0.onnx, voices-v1.0.bin   the model, about 340 MB
        cache/                              one WAV per spoken sentence

Speech is produced one sentence at a time. Every finished sentence is kept in
the cache under a fingerprint of what was said and how (voice name, pace and
language), so editing one line of a script and rendering again only re-records
that line.

Fallbacks: the computer's built-in voice (only when asked for, because it
sounds robotic) or no voice at all (captions only).
"""

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import urllib.request

MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
MODEL_FILES = ("kokoro-v1.0.onnx", "voices-v1.0.bin")
DEFAULT_SPEED = 0.88

# language -> (kokoro-onnx language code, default voice, a few good alternatives)
LANGS = {
    "en": ("en-us", "af_heart", ["af_bella", "am_michael", "bf_emma", "bm_george"]),
    "en-us": ("en-us", "af_heart", ["af_bella", "am_michael", "am_adam"]),
    "en-gb": ("en-gb", "bf_emma", ["bm_george", "bf_isabella", "bm_lewis"]),
    "es": ("es", "ef_dora", ["em_alex"]),
    "fr": ("fr-fr", "ff_siwis", []),
    "hi": ("hi", "hf_alpha", ["hf_beta", "hm_omega"]),
    "it": ("it", "if_sara", ["im_nicola"]),
    "pt": ("pt-br", "pf_dora", ["pm_alex"]),
    "ja": ("ja", "jf_alpha", ["jm_kumo"]),
    "zh": ("cmn", "zf_xiaobei", ["zm_yunjian"]),
}
VOICE_PREFIX_LANG = {"a": "en-us", "b": "en-gb", "e": "es", "f": "fr-fr", "h": "hi", "i": "it", "p": "pt-br",
                     "j": "ja", "z": "cmn"}

WORKER = r"""
import sys, json, numpy as np, soundfile as sf
from kokoro_onnx import Kokoro
job = json.loads(sys.stdin.read())
k = Kokoro(job["model"], job["voices"])
if job.get("list"):
    print(json.dumps(sorted(k.get_voices()))); sys.exit(0)
for it in job["items"]:
    samples, sr = k.create(it["text"], voice=job["voice"], speed=job["speed"], lang=job["lang"])
    a = np.asarray(samples, dtype=np.float32)
    loud = np.where(np.abs(a) > 0.004)[0]
    if len(loud):
        a = a[max(0, loud[0] - int(sr * 0.03)): min(len(a), loud[-1] + int(sr * 0.06))]
    sf.write(it["out"], a, sr)
print("ok")
"""


# ------------------------------------------------------------------ places

def voice_dir():
    return os.environ.get("CREW_VOICE_DIR") or os.path.join(os.path.expanduser("~"), ".cache", "creator-crew", "voice")


def venv_python():
    d = os.path.join(voice_dir(), ".venv")
    exe = os.path.join(d, "Scripts", "python.exe") if platform.system() == "Windows" else os.path.join(d, "bin", "python")
    return exe if os.path.exists(exe) else None


def model_paths():
    return [os.path.join(voice_dir(), f) for f in MODEL_FILES]


def kokoro_ready():
    return bool(venv_python()) and all(os.path.exists(p) and os.path.getsize(p) > 1000 for p in model_paths())


def system_engine():
    sysname = platform.system()
    if sysname == "Darwin" and shutil.which("say"):
        return "say"
    if sysname == "Windows" and shutil.which("powershell"):
        return "sapi"
    for name in ("espeak-ng", "espeak"):
        if shutil.which(name):
            return name
    return None


def available():
    out = []
    if kokoro_ready():
        out.append("kokoro")
    if system_engine():
        out.append("system")
    out.append("none")
    return out


# ------------------------------------------------------------------- setup

def _download(url, dest):
    tmp = dest + ".part"
    with urllib.request.urlopen(url, timeout=60) as r, open(tmp, "wb") as fh:
        total = int(r.headers.get("Content-Length") or 0)
        got, last = 0, -1
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            fh.write(chunk)
            got += len(chunk)
            pct = int(got * 100 / total) if total else 0
            if pct // 10 != last:
                last = pct // 10
                print(f"    {os.path.basename(dest)}: {pct}%", flush=True)
    os.replace(tmp, dest)


def setup():
    """Install the natural voice once. Returns True when ready."""
    d = voice_dir()
    os.makedirs(d, exist_ok=True)
    if not venv_python():
        print("  creating a private Python environment for the voice...")
        subprocess.run([sys.executable, "-m", "venv", os.path.join(d, ".venv")], check=True)
    py = venv_python()
    print("  installing kokoro-onnx and soundfile (one time)...")
    subprocess.run([py, "-m", "pip", "install", "-q", "--upgrade", "pip"], check=True)
    subprocess.run([py, "-m", "pip", "install", "-q", "kokoro-onnx", "soundfile"], check=True)
    for name, path in zip(MODEL_FILES, model_paths()):
        if not (os.path.exists(path) and os.path.getsize(path) > 1000):
            print(f"  downloading {name}...")
            _download(MODEL_URL + name, path)
    return kokoro_ready()


# ------------------------------------------------------------------- words

def split_sentences(text):
    parts = re.split(r"(?<=[.!?।。])\s+", text.strip())
    return [p for p in parts if p.strip()]


def spoken(text, pronounce):
    """Swap in sound-alike spellings for the voice only; captions keep the real words.
    One pass with a single pattern, so a replacement is never replaced again."""
    if not pronounce:
        return text
    keys = sorted(pronounce, key=lambda k: -len(k))
    pattern = re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, keys)) + r")(?![\w-])")
    return pattern.sub(lambda m: pronounce[m.group(1)], text)


def lang_settings(lang, voice=None):
    key = (lang or "en").lower()
    key = key if key in LANGS else key.split("-")[0]
    code, default_voice, _ = LANGS.get(key, LANGS["en"])
    v = voice or default_voice
    return VOICE_PREFIX_LANG.get(v[:1], code), v


# -------------------------------------------------------------- synthesis

def _run_worker(job):
    r = subprocess.run([venv_python(), "-c", WORKER], input=json.dumps(job), capture_output=True, text=True, timeout=3600)
    if r.returncode != 0:
        raise RuntimeError("Kokoro failed: " + (r.stderr.strip().splitlines() or ["unknown error"])[-1])
    return r.stdout


def list_voices():
    model, voices = model_paths()
    return json.loads(_run_worker({"model": model, "voices": voices, "list": True}).strip().splitlines()[-1])


def synth_kokoro(sentences, lang="en", voice=None, speed=DEFAULT_SPEED):
    """sentences: list of spoken strings. Returns list of WAV paths (cached)."""
    code, v = lang_settings(lang, voice)
    cache = os.path.join(voice_dir(), "cache")
    os.makedirs(cache, exist_ok=True)
    outs, todo = [], []
    for s in sentences:
        key = hashlib.sha1(f"{v}|{speed}|{code}|{s}".encode("utf-8")).hexdigest()[:16]
        out = os.path.join(cache, f"{key}.wav")
        outs.append(out)
        if not os.path.exists(out):
            todo.append({"text": s, "out": out})
    if todo:
        model, voices = model_paths()
        _run_worker({"model": model, "voices": voices, "voice": v, "speed": speed, "lang": code, "items": todo})
    return outs


def synth_system(sentences, workdir, lang="en", wpm=165):
    eng = system_engine()
    outs = []
    for i, text in enumerate(sentences):
        out = os.path.join(workdir, f"sys{i:03d}.wav")
        txt = out + ".txt"
        with open(txt, "w", encoding="utf-8") as fh:
            fh.write(text)
        if eng == "say":
            aiff = out + ".aiff"
            subprocess.run(["say", "-r", str(int(wpm)), "-o", aiff, "-f", txt], check=True, capture_output=True)
            from .render import FFMPEG
            subprocess.run([FFMPEG or "ffmpeg", "-y", "-loglevel", "error", "-i", aiff, out], check=True, capture_output=True)
            os.remove(aiff)
        elif eng == "sapi":
            rate = max(-10, min(10, int((wpm - 165) / 15)))
            ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                  f"$s.Rate = {rate}; $s.SetOutputToWaveFile('{out}'); "
                  f"$s.Speak([IO.File]::ReadAllText('{txt}')); $s.Dispose()")
            subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, capture_output=True)
        elif eng:
            cmd = [eng, "-s", str(int(wpm)), "-w", out, "-f", txt]
            if lang and not lang.startswith("en"):
                cmd += ["-v", lang.split("-")[0]]
            subprocess.run(cmd, check=True, capture_output=True)
        os.remove(txt)
        outs.append(out)
    return outs


def install_help():
    return ["Natural voice (recommended, free, offline after setup):",
            "  python3 video.py setup        (about 400 MB, one time; Windows: py video.py setup)"]
