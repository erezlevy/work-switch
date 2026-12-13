"""Step 3: build the scene in Blender (headless) and render it.

Usage:
    python render.py <project> --preview   # ~10 stills at key moments -> preview/sheet.png and preview.gif
    python render.py <project> --draft     # the whole video at half size, 16 samples -> render/draft_raw.mp4
    python render.py <project> --final     # full size, 64 samples -> render/final_raw.mp4 (about 5-8 s a frame)

Then finish.py burns the captions. Blender is found via $BLENDER, PATH or the usual install folders.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

from common import SCRIPTS, blender


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    mode = ap.add_mutually_exclusive_group(required=True)
    for m in ("preview", "draft", "final"):
        mode.add_argument(f"--{m}", action="store_true")
    a = ap.parse_args()
    root = Path(a.project).resolve()
    exe = blender()
    if not exe:
        sys.exit("Blender not found: run preflight.py")
    m = "preview" if a.preview else "draft" if a.draft else "final"
    cmd = [exe, "-b", "--python", str(SCRIPTS / "build_scene.py"), "--", str(root), "--mode", m]
    if a.preview:
        tl = json.loads((root / "timeline.json").read_text())
        ev, ln = tl["ev"], tl["lines"]
        frames = [ev["enter"][0] + 40, ev["pick"][1] + 30, ln["walk"] + 20, ev["walk1"][1] - 10]
        if tl["side"]:
            frames += [ev["grab"][0] - 6, ev["grab"][1] + 4, ev["walk2"][0] + 60]
        frames += [ev["sign_on"][1] + 10, ev["place"][0] + 10, ev["cheer"][0] + 40, ev["card"][0] + 60]
        cmd += ["--stills", ",".join(str(f) for f in frames)]
    else:
        cmd += ["--animate"]
    log = root / "render" / f"{m}.log"
    log.parent.mkdir(exist_ok=True)
    print("running Blender:", m, "(log:", log, ")", flush=True)
    with open(log, "w") as fh:
        rc = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT).returncode
    tail = log.read_text().splitlines()[-15:]
    if rc != 0 or any("Traceback" in t or "Error:" in t for t in tail):
        sys.exit("Blender failed:\n" + "\n".join(tail))
    if a.preview:
        stills = ["-pattern_type", "glob", "-i", str(root / "preview" / "f*.png")]
        sheet, gif = root / "preview" / "sheet.png", root / "preview" / "preview.gif"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *stills, "-vf", "scale=360:-1,tile=6x2",
                        "-frames:v", "1", "-update", "1", str(sheet)], check=True)
        # The key moments in order, a second each: the storyboard the user approves before any rendering
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", "1", *stills, "-vf",
                        "scale=480:-1:flags=lanczos,split[a][b];[a]palettegen=stats_mode=full[p];"
                        "[b][p]paletteuse=dither=sierra2_4a", "-loop", "0", str(gif)], check=True)
        print("preview:", sheet)
        print("preview gif:", gif)
    else:
        print("rendered:", root / "render" / f"{m}_raw.mp4")


if __name__ == "__main__":
    main()
