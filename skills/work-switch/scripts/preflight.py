"""What work-switch needs, what each piece is for, what is missing, and how this machine installs software.

Usage:
    python preflight.py                 # the report (exit 1 if something is missing)
    python preflight.py --get-models    # download the Kokoro voice model (~340 MB) into the cache folder

It installs nothing by itself. The report gives the facts; the agent works out the user's way of installing
software (their instructions, a Nix or dotfiles config, a Brewfile, a project environment), proposes a plan, and
installs only what the user approves.
"""
import argparse
import importlib.util
import os
import platform
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

from common import CACHE, KOKORO, KOKORO_URL, MODELS, blender

OS = platform.system()
HOME = Path.home()

# What each piece is, why the skill needs it, and roughly how big it is
NEEDS = {
    "python": ("Python 3.10+", "runs the skill's scripts", "-"),
    "packages": ("kokoro-onnx, soundfile, numpy, scipy", "speech synthesis and audio maths", "~60 MB"),
    "ffmpeg": ("ffmpeg with libass", "music, captions, loudness and the final encode", "~80 MB"),
    "blender": ("Blender 4.2+", "builds and renders the 3D scene, without opening its window", "~1 GB"),
    "voice": ("Kokoro voice model", f"the narrator's voice, run locally (into {MODELS})", "~340 MB"),
}
# The usual command per package manager; the agent picks the one that matches how this machine is managed
INSTALL = {
    "ffmpeg": {"nix": "add `ffmpeg` to the user's Nix packages (home-manager, nix-darwin or the project's flake)",
               "brew": "brew install ffmpeg", "port": "sudo port install ffmpeg +libass",
               "apt": "sudo apt install ffmpeg", "dnf": "sudo dnf install ffmpeg", "pacman": "sudo pacman -S ffmpeg",
               "winget": "winget install Gyan.FFmpeg", "scoop": "scoop install ffmpeg", "choco": "choco install ffmpeg"},
    "blender": {"nix": "add Blender to the user's Nix config (the `blender` cask through nix-homebrew on macOS, "
                       "`pkgs.blender` on Linux)",
                "brew": "brew install --cask blender", "apt": "sudo snap install blender --classic",
                "dnf": "sudo dnf install blender", "pacman": "sudo pacman -S blender",
                "winget": "winget install BlenderFoundation.Blender", "scoop": "scoop install blender",
                "choco": "choco install blender", "any": "download from https://www.blender.org/download/"},
}
PY_DEPS = {"kokoro_onnx": "kokoro-onnx", "soundfile": "soundfile", "numpy": "numpy", "scipy": "scipy"}


def row(ok, key, detail):
    what, why, size = NEEDS[key]
    print(f"[{'OK' if ok else 'MISSING'}] {what}: {detail}")
    if not ok:
        print(f"        for: {why}; size {size}")
    return ok


def machine():
    """How this machine and this project manage software: facts for the agent to read, not a decision."""
    facts, managers = [], []
    if Path("/nix").exists() or shutil.which("nix"):
        managers.append("nix")
        kinds = [k for k, p in (("nix-darwin", "/run/current-system/darwin-version"),
                                ("NixOS", "/etc/NIXOS")) if Path(p).exists()]
        if (HOME / ".config/home-manager").exists() or shutil.which("home-manager"):
            kinds.append("home-manager")
        facts.append("Nix" + (f" ({', '.join(kinds)})" if kinds else ""))
    for d in (".dotfiles", "dotfiles", ".config/nix-darwin", ".config/home-manager"):
        p = HOME / d
        if p.exists():
            facts.append(f"a config folder at {p.resolve()} (read its README or AGENTS.md before changing it)")
            break
    for tool in ("brew", "port", "apt", "dnf", "pacman", "winget", "scoop", "choco"):
        if shutil.which(tool):
            managers.append(tool)
    brewfile = next((p for p in (HOME / "Brewfile", HOME / ".Brewfile") if p.exists()), None)
    if brewfile:
        facts.append(f"a Brewfile at {brewfile}")
    cwd = Path.cwd()
    shells = [f for f in ("flake.nix", "shell.nix", "devbox.json", ".envrc", "mise.toml", ".tool-versions",
                          "environment.yml", "pyproject.toml", "requirements.txt") if (cwd / f).exists()]
    if shells:
        facts.append(f"this project ({cwd}) has {', '.join(shells)}")
    if sys.prefix != sys.base_prefix:
        facts.append(f"Python runs in a virtualenv: {sys.prefix}")
    elif os.environ.get("CONDA_PREFIX"):
        facts.append(f"Python runs in a conda env: {os.environ['CONDA_PREFIX']}")
    elif sys.executable.startswith("/nix/store"):
        facts.append("Python comes from the Nix store (read-only: packages go in a virtualenv or the Nix config)")
    else:
        facts.append(f"Python is {sys.executable}, outside any virtualenv")
    if shutil.which("uv"):
        facts.append("uv is available")
    return facts, managers


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--get-models", action="store_true")
    a = ap.parse_args()
    if a.get_models:
        MODELS.mkdir(parents=True, exist_ok=True)
        for path in KOKORO:
            if not path.exists():
                print("downloading", f"{KOKORO_URL}/{path.name}")
                urllib.request.urlretrieve(f"{KOKORO_URL}/{path.name}", path)
        print("models in", MODELS)
        return

    facts, managers = machine()
    print(f"machine: {OS}; package managers: {', '.join(managers) or 'none found'}")
    for f in facts:
        print(f"  - {f}")
    print()
    ok = row(sys.version_info >= (3, 10), "python", f"{sys.version.split()[0]} at {sys.executable}")
    missing = [pkg for mod, pkg in PY_DEPS.items() if importlib.util.find_spec(mod) is None]
    ok &= row(not missing, "packages", "all present" if not missing else "missing " + " ".join(missing))
    ff = shutil.which("ffmpeg") if shutil.which("ffprobe") else None
    if ff:
        filters = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
        ok &= row(" subtitles " in filters, "ffmpeg",
                  ff if " subtitles " in filters else f"{ff} has no libass (subtitles filter); captions need it")
    else:
        ok &= row(False, "ffmpeg", "not found")
    b = blender()
    if b:
        v = subprocess.run([b, "--version"], capture_output=True, text=True).stdout.split("\n")[0]
        num = tuple(int(x) for x in v.split()[1].split(".")[:2]) if len(v.split()) > 1 else (0, 0)
        ok &= row(num >= (4, 2), "blender", f"{v} at {b}")
    else:
        ok &= row(False, "blender", "not found (if it is installed somewhere unusual, set $BLENDER to it)")
    have = all(p.exists() for p in KOKORO)
    ok &= row(have, "voice", str(MODELS) if have else f"not downloaded (cache folder: {CACHE})")

    if not ok:
        print("\nways to install what's missing (pick the one that matches how this machine is managed):")
        if sys.version_info < (3, 10):
            print("  python: a newer Python from the same place the user gets their tools, or `uv venv --python 3.12`")
        if missing:
            print(f"  packages: into the Python environment the user works in, e.g. `uv pip install "
                  f"{' '.join(missing)}` or `python -m pip install {' '.join(missing)}` inside a virtualenv; "
                  f"or the project's requirements file if it has one")
        for key, found in (("ffmpeg", ff), ("blender", b)):
            if not found:
                opts = [f"{m}: {INSTALL[key][m]}" for m in managers if m in INSTALL[key]]
                opts = opts or [INSTALL[key].get("any", "see the tool's website")]
                print(f"  {key}: " + "; ".join(opts))
        if not have:
            print(f"  voice: {sys.executable} {__file__} --get-models  (downloads from {KOKORO_URL})")
    print("READY" if ok else "NOT READY")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
