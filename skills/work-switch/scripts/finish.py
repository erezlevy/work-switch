"""Step 4: captions (the spoken lines, one short bite at a time) and the end card, burned onto the render, with the
loudness set to -14 LUFS (peaks under -1 dBFS) for social feeds.

Usage: python finish.py <project> [--draft]    # render/{final,draft}_raw.mp4 -> render/{final,draft}.mp4
"""
import json
import re
import subprocess
import sys
from pathlib import Path

from common import FONT, FPS, FORMATS, load


def ts(t):
    t = max(0.0, t)
    return f"{int(t // 3600)}:{int(t // 60) % 60:02d}:{t % 60:05.2f}"


def bgr(hexcol):
    h = hexcol.lstrip("#")
    return f"&H{h[4:6]}{h[2:4]}{h[0:2]}&".upper()


def chunks(text):
    """Short bites: split at sentence and comma breaks, merge tiny ones (not across an ellipsis)."""
    out = []
    for c in (c.strip() for c in re.split(r"(?<=[!?.,])\s+", text)):
        if out and len(out[-1]) + len(c) < 26 and not out[-1].endswith("..."):
            out[-1] += " " + c
        else:
            out.append(c)
    return out


def ass(p, root):
    w, h = FORMATS[p["format"]]
    base = 110 if p["format"] == "4:5" else 700      # 9:16: clear of the Reels/Stories buttons
    tl = json.loads((root / "timeline.json").read_text())
    vo = json.loads((root / "vo.json").read_text())["lines"]
    colour = {}
    for k in ("from", "to", "side_quest"):
        sec = p.get(k) or {}
        name = sec.get("company") or sec.get("name")
        if name:
            colour[name] = bgr(sec.get("color") or sec.get("neon") or "#FFD84D")

    def paint(text):
        for word, col in colour.items():
            text = text.replace(word, f"{{\\c{col}}}{word}{{\\c&HFFFFFF&}}")
        return text

    ev = []
    for line in vo:
        t = (tl["lines"][line["beat"]] - 1) / FPS
        bites = chunks(line["text"])
        total = sum(len(c) for c in bites)
        for i, c in enumerate(bites):
            d = line["dur"] * len(c) / total
            hold = 0.12 if i == len(bites) - 1 else 0.0
            words = c.split()
            if len(c) > 28:   # two rows as two events with a gap: libass draws wrapped rows' descenders into the next
                cut = min(range(1, len(words)), key=lambda j: abs(len(" ".join(words[:j])) - len(c) / 2))
                rows = [(" ".join(words[:cut]), base + 80), (" ".join(words[cut:]), base)]
            else:
                rows = [(c, base)]
            for text, mv in rows:
                ev.append(f"Dialogue: 0,{ts(t)},{ts(t + d + hold)},Cap,,0,0,{mv},,"
                          rf"{{\fad(60,80)\fscx86\fscy86\t(0,140,\fscx100\fscy100)}}{paint(text)}")
            t += d
    c0, c1 = ((f - 1) / FPS for f in tl["ev"]["card"])
    card = p.get("card", {})
    y = h - base - 160 if p["format"] == "4:5" else h - base - 60
    ev.append(rf"Dialogue: 1,{ts(c0 + 0.4)},{ts(c1)},Name,,0,0,0,,{{\fad(300,0)\pos({w // 2},{y})}}{card.get('title', p['name'])}")
    if card.get("subtitle"):
        ev.append(rf"Dialogue: 1,{ts(c0 + 0.8)},{ts(c1)},Role,,0,0,0,,{{\fad(300,0)\pos({w // 2},{y + 90})}}"
                  f"{paint(card['subtitle'])}")
    style = "&H00FFFFFF,&H00FFFFFF,&H00401020,&H90000000,-1,0,0,0,100,100"
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Fredoka,60,{style},0,0,1,6,3,2,70,70,{base},1
Style: Name,Fredoka,104,{style},1,0,1,7,4,5,40,40,0,1
Style: Role,Fredoka,58,{style},0,0,1,6,3,5,40,40,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + "\n".join(ev) + "\n"


def loudness(path):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    i = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1])
    peak = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r)[-1])
    return i, peak


def main():
    p = load(sys.argv[1])
    root = Path(p["root"])
    m = "draft" if "--draft" in sys.argv else "final"
    (root / "captions.ass").write_text(ass(p, root))
    raw, tmp, out = root / f"render/{m}_raw.mp4", root / f"render/{m}_cap.mp4", root / f"render/{m}.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(raw), "-vf",
                    f"subtitles={root / 'captions.ass'}:fontsdir={FONT.parent}", "-c:v", "libx264", "-crf", "17",
                    "-preset", "slow", "-pix_fmt", "yuv420p", "-c:a", "copy", str(tmp)], check=True)
    i, _ = loudness(tmp)
    # Gain to -14 LUFS, then a limiter keeps the peaks under -1 dBFS (a punchy track would otherwise cap the gain).
    # It runs oversampled to catch peaks between samples, with headroom for the AAC encoder's overshoot.
    # The encoder's overshoot varies by mix, so measure the result and tighten the limit until the peak fits.
    limit = -2.5
    for _ in range(4):
        af = (f"volume={-14.0 - i:.2f}dB,aresample=192000,"
              f"alimiter=limit={10 ** (limit / 20):.3f}:attack=5:release=60:level=disabled,aresample=48000")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(tmp), "-c:v", "copy", "-af", af,
                        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)], check=True)
        i2, peak = loudness(out)
        if peak <= -1.0:
            break
        limit -= peak + 1.0 + 0.3
    tmp.unlink()
    print(f"wrote {out} ({i:.1f} LUFS -> {i2:.1f}, peak {peak:.1f} dBFS)")


if __name__ == "__main__":
    main()
