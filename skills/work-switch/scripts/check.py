"""Checks before hand-off, or of the voice-over alone.

Usage:
    python check.py <project> --vo                 # all the lines in one file, vo/all.m4a, for the user to listen to
    python check.py <project> [--draft]            # the finished video: format, loudness, contact sheet

Look at every image it writes; it doesn't judge the picture for you. The user is the ear: they listen to vo/all.m4a
and the video. (If whisper.cpp happens to be installed, a transcript is printed too.)
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from common import DRAFT, FORMATS, load, whisper


def transcribe(path):
    w = whisper()
    with tempfile.TemporaryDirectory() as tmp:
        wav = f"{tmp}/a.wav"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(path), "-ar", "16000", "-ac", "1", wav], check=True)
        r = subprocess.run([w[0], "-m", str(w[1]), "-l", "en", "-nt", "-np", "-f", wav], capture_output=True, text=True)
        return " ".join(r.stdout.split())


def main():
    p = load(sys.argv[1])
    root = Path(p["root"])
    if "--vo" in sys.argv:
        lines = json.loads((root / "vo.json").read_text())["lines"]
        for line in lines:
            print(f"{line['beat']} ({line['dur']:.1f}s): {line['text']}")
            if whisper():
                print(f"{' ' * len(line['beat'])}  heard: {transcribe(root / line['wav'])}")
        ins = [x for line in lines for x in ("-i", str(root / line["wav"]))]
        gaps = "".join(f"[{i}:a]apad=pad_dur=0.7[a{i}];" for i in range(len(lines)))
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *ins, "-filter_complex",
                        gaps + "".join(f"[a{i}]" for i in range(len(lines))) + f"concat=n={len(lines)}:v=0:a=1",
                        "-c:a", "aac", "-b:a", "128k", str(root / "vo/all.m4a")], check=True)
        print("listen:", root / "vo/all.m4a")
        return
    m = "draft" if "--draft" in sys.argv else "final"
    out = root / f"render/{m}.mp4"
    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                       "stream=codec_name,width,height,r_frame_rate:format=duration", "-of", "json",
                                       str(out)], capture_output=True, text=True).stdout)
    v = next(s for s in probe["streams"] if s.get("width"))
    want = (FORMATS if m == "final" else DRAFT)[p["format"]]
    print(f"video: {v['codec_name']} {v['width']}x{v['height']} @ {v['r_frame_rate']}, "
          f"{float(probe['format']['duration']):.1f}s {'OK' if (v['width'], v['height']) == want else 'UNEXPECTED SIZE'}")
    print("audio:", ", ".join(s["codec_name"] for s in probe["streams"] if not s.get("width")) or "MISSING")
    r = subprocess.run(["ffmpeg", "-nostats", "-i", str(out), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr.splitlines()
    print("loudness:", " ".join(x.strip() for x in r if x.strip().startswith(("I:", "Peak:"))))
    sheet = root / f"render/{m}_sheet.png"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(out), "-vf", "fps=1/2,scale=240:-1,tile=9x3",
                    "-frames:v", "1", "-update", "1", str(sheet)], check=True)
    print("contact sheet (one frame every 2 s):", sheet)
    if whisper():
        print("heard:", transcribe(out))


if __name__ == "__main__":
    main()
