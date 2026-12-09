"""Shared paths and project loading for the work-switch scripts (plain Python, not Blender)."""
import json
import os
import platform
import shutil
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
SCRIPTS = SKILL / "scripts"
FONT = SKILL / "assets/fonts/Fredoka-Bold.ttf"
CACHE = Path(os.environ.get("WORK_SWITCH_HOME", Path.home() / ".cache/work-switch"))
MODELS = CACHE / "models"
KOKORO = (MODELS / "kokoro-v1.0.onnx", MODELS / "voices-v1.0.bin")
KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"
WHISPER_MODEL = MODELS / "ggml-base.en.bin"
WHISPER_URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.en.bin"
FPS = 30
FORMATS = {"4:5": (1080, 1350), "9:16": (1080, 1920)}
BEATS = ["intro", "walk", "side", "arrive", "outro"]


def load(project):
    """The project folder's project.json, with paths made absolute and the beats that apply."""
    root = Path(project).resolve()
    p = json.loads((root / "project.json").read_text())
    p["root"] = str(root)
    for k in ("from", "to", "side_quest"):
        sec = p.get(k)
        if not sec:
            continue
        for f in ("logo", "screen"):
            if sec.get(f):
                sec[f] = str((root / sec[f]).resolve())
    p["beats"] = [b for b in BEATS if b != "side" or p.get("side_quest")]
    p.setdefault("format", "4:5")
    p.setdefault("companion", "clawd")
    p.setdefault("voice", {"voice": "am_michael", "speed": 1.12})
    return p


def blender():
    """The Blender executable: $BLENDER, then PATH, then the usual install locations."""
    cands = [os.environ.get("BLENDER"), shutil.which("blender")]
    if platform.system() == "Darwin":
        cands.append("/Applications/Blender.app/Contents/MacOS/Blender")
    elif platform.system() == "Windows":
        base = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Blender Foundation"
        cands += sorted((str(p) for p in base.glob("Blender*/blender.exe")), reverse=True)
    else:
        cands += ["/snap/bin/blender", "/usr/bin/blender"]
    return next((c for c in cands if c and Path(c).exists()), None)


def whisper():
    """whisper.cpp's CLI and model, if both are present (optional: used to check the voice-over)."""
    exe = shutil.which("whisper-cli") or shutil.which("whisper-cpp")
    return (exe, WHISPER_MODEL) if exe and WHISPER_MODEL.exists() else None
