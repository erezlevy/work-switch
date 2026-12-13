"""Check everything work-switch needs and say how to get what's missing.

Usage:
    python preflight.py                 # report (exit 1 if something required is missing)
    python preflight.py --get-models    # download the Kokoro voice (~340 MB) and, with --whisper, a Whisper model

It never installs system software by itself: it prints the usual command for this OS, and the agent asks the user
before running it. A machine that manages its software another way (Nix, MacPorts, a dotfiles repo) installs it
that way instead.
"""
import argparse
import importlib.util
import platform
import shutil
import subprocess
import sys
import urllib.request

from common import KOKORO, KOKORO_URL, MODELS, WHISPER_MODEL, WHISPER_URL, blender, whisper

OS = platform.system()
INSTALL = {   # what to suggest, per OS
    "ffmpeg": {"Darwin": "brew install ffmpeg", "Linux": "sudo apt install ffmpeg",
               "Windows": "winget install Gyan.FFmpeg"},
    "blender": {"Darwin": "brew install --cask blender", "Linux": "sudo snap install blender --classic",
                "Windows": "winget install BlenderFoundation.Blender"},
    "whisper": {"Darwin": "brew install whisper-cpp", "Linux": "build whisper.cpp: https://github.com/ggml-org/whisper.cpp",
                "Windows": "download whisper.cpp from https://github.com/ggml-org/whisper.cpp/releases"},
}
PY_DEPS = {"kokoro_onnx": "kokoro-onnx", "soundfile": "soundfile", "numpy": "numpy", "scipy": "scipy"}


def row(ok, name, detail, fix=None):
    print(f"[{'OK' if ok else 'MISSING' if fix else 'WARN'}] {name}: {detail}")
    if not ok and fix:
        print(f"        fix: {fix}")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--get-models", action="store_true")
    ap.add_argument("--whisper", action="store_true", help="with --get-models: also the Whisper base.en model")
    a = ap.parse_args()
    if a.get_models:
        MODELS.mkdir(parents=True, exist_ok=True)
        files = [(p, f"{KOKORO_URL}/{p.name}") for p in KOKORO] + ([(WHISPER_MODEL, WHISPER_URL)] if a.whisper else [])
        for path, url in files:
            if not path.exists():
                print("downloading", url)
                urllib.request.urlretrieve(url, path)
        print("models in", MODELS)
        return

    ok = row(sys.version_info >= (3, 10), "python", sys.version.split()[0], "Python 3.10 or newer")
    missing = [pkg for mod, pkg in PY_DEPS.items() if importlib.util.find_spec(mod) is None]
    ok &= row(not missing, "python packages", "all present" if not missing else ", ".join(missing),
              f"{sys.executable} -m pip install {' '.join(missing)}   (a virtualenv is a good idea)")
    ff = shutil.which("ffmpeg") if shutil.which("ffprobe") else None
    ok &= row(bool(ff), "ffmpeg", ff or "not found", INSTALL["ffmpeg"].get(OS))
    if ff:
        filters = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
        ok &= row(" subtitles " in filters, "ffmpeg libass", "subtitles filter" if " subtitles " in filters else "no libass",
                  "an ffmpeg build with libass (the Homebrew, apt and gyan.dev builds have it)")
    b = blender()
    if b:
        v = subprocess.run([b, "--version"], capture_output=True, text=True).stdout.split("\n")[0]
        num = tuple(int(x) for x in v.split()[1].split(".")[:2]) if len(v.split()) > 1 else (0, 0)
        ok &= row(num >= (4, 2), "blender", f"{v} at {b}", "Blender 4.2 or newer: " + INSTALL["blender"].get(OS, ""))
    else:
        ok &= row(False, "blender", "not found (set $BLENDER to its executable)", INSTALL["blender"].get(OS))
    have = all(p.exists() for p in KOKORO)
    ok &= row(have, "kokoro voice", str(MODELS) if have else "model files not downloaded",
              f"{sys.executable} {__file__} --get-models")
    w = whisper()
    row(bool(w), "whisper (optional)", "voice-over check enabled" if w else "skipped: the transcript check won't run",
        None)
    if not w:
        get = f"{sys.executable} {__file__} --get-models --whisper"
        has_cli = shutil.which("whisper-cli") or shutil.which("whisper-cpp")
        print(f"        optional: {get}" if has_cli else f"        optional: {INSTALL['whisper'].get(OS)}, then {get}")
    if not ok:
        print("Fixes show the usual installer for this OS; if this machine manages software another way "
              "(Nix, MacPorts, a dotfiles repo), install it that way.")
    print("READY" if ok else "NOT READY")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
