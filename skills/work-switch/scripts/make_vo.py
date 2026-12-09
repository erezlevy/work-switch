"""Step 1: the voice-over, one wav per beat (local Kokoro TTS), and vo.json with each line's length and per-frame
loudness (drives Clawd's mouth and hops).

Usage: python make_vo.py <project>

project.json "lines" holds the caption text per beat; "say" maps words to respellings Kokoro pronounces better
(e.g. {"Siobhan": "Shiv-awn"}). Check the result with check.py --vo.
"""
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

from common import FPS, KOKORO, load


def main():
    p = load(sys.argv[1])
    root = Path(p["root"])
    (root / "vo").mkdir(exist_ok=True)
    from kokoro_onnx import Kokoro
    kokoro = Kokoro(str(KOKORO[0]), str(KOKORO[1]))
    out = []
    for beat in p["beats"]:
        text = p["lines"][beat]
        said = text
        for a, b in p.get("say", {}).items():
            said = said.replace(a, b)
        x, sr = kokoro.create(said, voice=p["voice"]["voice"], speed=p["voice"]["speed"], lang="en-us")
        wav = root / "vo" / f"{beat}.wav"
        sf.write(wav, x, sr)
        x = x if x.ndim == 1 else x.mean(1)
        n = int(np.ceil(len(x) / sr * FPS))
        env = [float(np.sqrt(np.mean(x[int(k * sr / FPS):int((k + 1) * sr / FPS)] ** 2) + 1e-12)) for k in range(n)]
        out.append({"beat": beat, "text": text, "wav": f"vo/{beat}.wav", "dur": len(x) / sr, "env": env})
        print(f"{beat}: {len(x) / sr:.2f}s  {text}")
    peak = max(max(line["env"]) for line in out)
    for line in out:
        line["env"] = [round(min(1, e / peak * 1.3), 3) for e in line["env"]]
    (root / "vo.json").write_text(json.dumps({"fps": FPS, "lines": out}, indent=1))


if __name__ == "__main__":
    main()
