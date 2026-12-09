"""Checks before hand-off, or of the voice-over alone.

Usage:
    python check.py <project> --vo                 # Whisper transcript of each line (catches mispronounced names)
    python check.py <project> [--draft]            # the finished video: format, loudness, contact sheet, transcript

Look at every image it writes; it doesn't judge the picture for you.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from common import FORMATS, load, whisper


def transcribe(path):
    w = whisper()
    if not w:
        return "(whisper not installed: listen to it instead)"
    with tempfile.TemporaryDirectory() as tmp:
        wav = f"{tmp}/a.wav"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(path), "-ar", "16000", "-ac", "1", wav], check=True)
        r = subprocess.run([w[0], "-m", str(w[1]), "-l", "en", "-nt", "-np", "-f", wav], capture_output=True, text=True)
        return " ".join(r.stdout.split())


def main():
    p = load(sys.argv[1])
    root = Path(p["root"])
    if "--vo" in sys.argv:
        for line in json.loads((root / "vo.json").read_text())["lines"]:
            print(f"{line['beat']}: wrote  {line['text']}\n{' ' * len(line['beat'])}  heard  {transcribe(root / line['wav'])}")
        return
    m = "draft" if "--draft" in sys.argv else "final"
    out = root / f"render/{m}.mp4"
    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                       "stream=codec_name,width,height,r_frame_rate:format=duration", "-of", "json",
                                       str(out)], capture_output=True, text=True).stdout)
    v = next(s for s in probe["streams"] if s.get("width"))
    want = FORMATS[p["format"]] if m == "final" else tuple(x // 2 for x in FORMATS[p["format"]])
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
    print("heard:", transcribe(out))


if __name__ == "__main__":
    main()
