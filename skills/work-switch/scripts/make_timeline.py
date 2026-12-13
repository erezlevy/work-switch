"""Step 2: the timeline (timeline.json), the music bed (music.wav) and, with a side quest, the phone screen.

Usage: python make_timeline.py <project>

Every event time comes from the voice-over lengths, so any lines work. The music's drop lands on the big moment:
the phone grab when there's a side quest, otherwise the new company's sign lighting up.
project.json "music":
- a generated bed: a style name ("trance", the default, "house", "synthwave", "lofi", "cinematic", "upbeat") or
  {"style": "lofi", "bpm": 80, "key": "D", "seed": 2}; music_gen.py makes it (see its --help for the choices);
- the user's own track: {"file": "music/song.mp3", "drop": 61.2}, where "drop" (optional) is the second in the
  track to land on the moment; without it the biggest lift in energy is used, printed so it can be checked;
- "none".
"""
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np

from common import FPS, SCRIPTS, load


def F(t):
    return round(t * FPS) + 1


def music(root, spec, drop, end_at_least):
    """Generate the bed (music_gen.py: bars 0-8 groove, 8-10 build, 10 drop, 14 final chord) and splice it so the
    drop lands at `drop` s and it runs at least `end_at_least` s. Groove bars 4-7 repeat before the build when the
    drop is late; drop bars 10-13 repeat after it (both keep the chords in step)."""
    spec = {"style": spec} if isinstance(spec, str) else dict(spec)
    track, meta_f = root / "bed.wav", root / "bed.json"
    meta = json.loads(meta_f.read_text()) if meta_f.exists() and track.exists() else {}
    want = {k: spec.get(k) for k in ("style", "bpm", "key", "seed") if spec.get(k) is not None}
    if not meta or any(meta.get(k) != (float(v) if k == "bpm" else v) for k, v in want.items()):
        args = [f"--{k}={v}" for k, v in want.items()]
        out = subprocess.run([sys.executable, str(SCRIPTS / "music_gen.py"), str(track), *args], check=True,
                             capture_output=True, text=True).stdout
        meta = json.loads(out.strip().splitlines()[-1])
        meta_f.write_text(json.dumps(meta))
    BAR = 240 / meta["bpm"]
    DROP_T, LOOP_END = 10 * BAR, 14 * BAR
    TRACK_END = LOOP_END + meta["tail"]
    print(f"music: {meta['style']}, {meta['bpm']:g} BPM in {meta['key']}, variation {meta['seed']}")
    pre, need = [(8 * BAR, DROP_T)], drop - 2 * BAR
    while need > 1e-6:
        take = min(need, 4 * BAR)
        pre.insert(0, (8 * BAR - take, 8 * BAR))
        need -= take
    if drop < 2 * BAR:
        pre = [(DROP_T - drop, DROP_T)]
    loops = max(1, math.ceil((end_at_least - drop - (TRACK_END - LOOP_END)) / (LOOP_END - DROP_T)))
    parts = pre + [(DROP_T, LOOP_END)] * loops + [(LOOP_END, TRACK_END)]
    ins = []
    for a, b in parts:
        ins += ["-ss", f"{a:.4f}", "-t", f"{b - a:.4f}", "-i", str(track)]
    flt = "".join(f"[{i}:a]" for i in range(len(parts))) + \
        f"concat=n={len(parts)}:v=0:a=1,afade=in:d=0.03,loudnorm=I=-16:TP=-1.5"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *ins, "-filter_complex", flt, "-ar", "48000",
                    str(root / "music.wav")], check=True)
    return drop + loops * (LOOP_END - DROP_T) + (TRACK_END - LOOP_END)


def lift(src, earliest):
    """The second in a track where the energy jumps most (a drop or a chorus), at or after `earliest`."""
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", src, "-ac", "1", "-ar", "8000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32)
    rms = np.sqrt(np.mean(x[:len(x) // 800 * 800].reshape(-1, 800) ** 2, axis=1))   # 0.1 s frames
    w = 40                                                                             # 4 s either side
    c = np.concatenate([[0], np.cumsum(rms)])
    ts = np.arange(max(w, round(earliest * 10)), len(rms) - w)
    if not len(ts):   # a short track: take its lift wherever it is (own_track then starts it late)
        ts = np.arange(w, len(rms) - w)
    if not len(ts):
        sys.exit(f"{src}: too short to use ({len(rms) / 10:.0f}s)")
    score = (c[ts + w] - c[ts]) - (c[ts] - c[ts - w])
    return float(ts[np.argmax(score)]) / 10


def own_track(root, m, drop, end):
    """The user's track, cut so its drop (given, or the biggest lift) lands at `drop` s; it fades out at the end."""
    length = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                   m["file"]], capture_output=True, text=True, check=True).stdout)
    t_drop = lift(m["file"], drop) if m.get("drop") is None else float(m["drop"])
    start, pad = max(0.0, t_drop - drop), max(0.0, drop - t_drop)   # a drop early in the track starts it late
    print(f"music: {Path(m['file']).name} from {start:.1f}s, its {t_drop:.1f}s lands on the moment"
          + ("" if m.get("drop") is not None else " (detected: set \"drop\" to change it)"))
    out = min(end, pad + length - start)
    if out < end:
        print(f"music: the track ends {end - out:.1f}s before the video does (it fades out there)")
    fades = ("afade=in:d=0.4," if start else "") + f"adelay={pad * 1000:.0f}:all=1,"
    fades += f"afade=out:st={max(0.0, out - 2.5):.2f}:d=2.5,"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{start:.3f}", "-t", f"{end - pad:.3f}", "-i",
                    m["file"], "-af", fades + "loudnorm=I=-16:TP=-1.5", "-ar", "48000", "-ac", "2",
                    str(root / "music.wav")], check=True)
    return end


def silence(root, end):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                    "-t", f"{end:.3f}", str(root / "music.wav")], check=True)
    return end


def screen(root, src, f_end, out):
    """What the side quest's phone shows: the clip looped (or a still) for the whole video, 780x1688."""
    fit = "scale=780:1688:force_original_aspect_ratio=decrease,pad=780:1688:(ow-iw)/2:(oh-ih)/2:color=0x0B0820," \
          f"fps={FPS},setsar=1,format=yuv420p"
    still = Path(src).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".svg")
    if Path(src).suffix.lower() == ".svg":
        return None   # an SVG logo can't feed ffmpeg; build_scene shows a glowing logo card instead
    inp = ["-loop", "1", "-i", src] if still else ["-stream_loop", "-1", "-i", src]
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *inp, "-vf", fit, "-frames:v", str(f_end), "-an",
                    "-c:v", "libx264", "-crf", "18", str(out)], check=True)
    return str(out)


def main():
    p = load(sys.argv[1])
    root = Path(p["root"])
    vo = {line["beat"]: line for line in json.loads((root / "vo.json").read_text())["lines"]}
    D = {b: vo[b]["dur"] for b in vo}
    L, ev = {"intro": 0.8}, {}
    ev["enter"], ev["pick"] = (0.0, 2.4), (2.6, 4.0)
    walk0 = max(6.2, L["intro"] + D["intro"] + 0.4)
    L["walk"] = walk0 + 1.2
    side = bool(p.get("side_quest"))
    if side:
        walk1_end = max(walk0 + 5.4, L["walk"] + D["walk"] + 1.6)
        L["side"] = walk1_end - 1.0
        grab = L["side"] + min(1.3, 0.4 * D["side"])
        ev["walk1"], ev["grab"] = (walk0, walk1_end), (grab - 0.25, grab + 0.15)
        w2 = grab + 0.4
        arrive = max(w2 + 6.7, L["side"] + D["side"] + 2.5)
        ev["walk2"] = (w2, arrive)
    else:
        arrive = max(walk0 + 9.0, L["walk"] + D["walk"] + 2.0)
        ev["walk1"] = (walk0, arrive)
    ev["sign_on"] = (arrive - 1.0, arrive)
    drop = grab if side else arrive - 0.5
    L["arrive"] = arrive + 0.6
    ev["place"] = (arrive + 1.4, arrive + 2.8)
    ev["cheer"] = (ev["place"][1] + 0.2, None)
    L["outro"] = max(L["arrive"] + D["arrive"] + 0.7, ev["place"][1] + 0.5)
    card = L["outro"] + D["outro"] + 0.3
    m = p.get("music") or "trance"
    if m == "none":
        total = silence(root, card + 5.0)
    elif isinstance(m, dict) and m.get("file"):
        total = own_track(root, m, drop, card + 5.0)
    else:
        total = music(root, m, drop, card + 5.0)
    f_end = F(total) - 1
    ev["cheer"] = (ev["cheer"][0], card)
    ev["card"] = (card, (f_end - 1) / FPS)
    f_drop = F(drop)
    taps = list(range(F(grab) + 6, F(ev["place"][0]), 5)) if side and p["companion"] == "clawd" else []
    scr = None
    if side:
        src = p["side_quest"].get("screen") or p["side_quest"].get("logo")
        if src:
            scr = screen(root, src, f_end, root / "screen.mp4")
    tl = dict(fps=FPS, f_end=f_end, f_drop=f_drop, side=side, taps=taps, screen=scr,
              lines={b: F(t) for b, t in L.items() if b in vo},
              ev={k: [F(a), F(b)] for k, (a, b) in ev.items()})
    (root / "timeline.json").write_text(json.dumps(tl, indent=1))
    order = [b for b in p["beats"]]
    for a, b in zip(order, order[1:]):
        assert L[a] + D[a] < L[b], f"the {a} line runs into the {b} line"
    print(f"{f_end} frames ({total:.1f}s), drop at {drop:.2f}s, card from {card:.1f}s")


if __name__ == "__main__":
    main()
