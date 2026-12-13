"""Original background music for work-switch videos, synthesized from scratch (no samples: safe to post).

Usage: python music_gen.py out.wav [--style trance] [--bpm 138] [--key A] [--seed 0]

Styles: trance, house, synthwave, lofi, cinematic, upbeat. Every style has the same form so make_timeline.py can
splice any of them: bars 0-8 groove (the hook enters at bar 4), 8-10 the build (the drums drop out in bar 9), 10 the
drop, 10-14 the full section, 14 the final chord, then a short tail. The chords cycle every 4 bars, so bars 4-8 and
10-14 loop cleanly. --seed varies the hook and the voicing; 0 is each style's designed hook.
Synthesized at 2x and decimated so the saws don't alias. Prints the track's JSON metadata.
"""
import argparse
import json
import wave

import numpy as np
from scipy import signal

OS, SR_OUT = 2, 48000
SR = SR_OUT * OS
TAIL = 2.5                     # seconds of the final chord after bar 14
NAMES = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8,
         "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}
MINOR, MAJOR = [0, 2, 3, 5, 7, 8, 10], [0, 2, 4, 5, 7, 9, 11]

# Drum parts: name -> (16th steps in a bar, velocity, first bar). Motifs: (index into the chord-tone ladder or None
# for a rest, length in eighths), eight eighths a bar.
STYLES = {
    "trance": dict(
        bpm=138, key="A", scale=MINOR, prog=[0, 5, 2, 6], sevenths=False,
        drums={"kick": ([0, 4, 8, 12], 1.0, 0), "ohat": ([2, 6, 10, 14], 1.0, 0),
               "hat": ([1, 3, 5, 7, 9, 11, 13, 15], 0.8, 2), "clap": ([4, 12], 1.0, 4)},
        kick="punch", roll="snare", bass=("rolling", "saw"), chords=("gate", "supersaw"), pad=True,
        lead=("supersaw", 74), motif=[(0, 1), (1, 1), (2, 1), (1, 1), (3, 1), (2, 1), (1, 1), (2, 1)],
        octave_lead=True, pump=0.85, verb=0.22, fx=1.0, swing=0.0, master_lp=None),
    "house": dict(
        bpm=124, key="F", scale=MINOR, prog=[0, 3, 5, 4], sevenths=True,
        drums={"kick": ([0, 4, 8, 12], 1.0, 0), "clap": ([4, 12], 0.9, 2), "ohat": ([2, 6, 10, 14], 0.9, 2),
               "hat": ([0, 1, 3, 4, 5, 7, 8, 9, 11, 12, 13, 15], 0.45, 4)},
        kick="punch", roll="snare", bass=("offbeat", "saw"), chords=("stab", "piano"), pad=False,
        lead=("pluck", 72), motif=[(0, 1), (None, 1), (1, 1), (2, 1), (None, 1), (1, 1), (3, 2)],
        octave_lead=False, pump=0.6, verb=0.2, fx=0.7, swing=0.0, master_lp=None),
    "synthwave": dict(
        bpm=100, key="E", scale=MINOR, prog=[0, 5, 6, 4], sevenths=False,
        drums={"kick": ([0, 8, 10], 1.0, 0), "gsnare": ([4, 12], 0.9, 0),
               "hat": ([0, 2, 4, 6, 8, 10, 12, 14], 0.55, 2)},
        kick="deep", roll="snare", bass=("eighths", "saw"), chords=("pad", "pad"), pad=False,
        lead=("square", 71), motif=[(0, 2), (1, 2), (2, 3), (1, 1)],
        octave_lead=True, pump=0.3, verb=0.35, fx=0.8, swing=0.0, master_lp=None),
    "lofi": dict(
        bpm=82, key="C", scale=MAJOR, prog=[0, 5, 1, 4], sevenths=True,
        drums={"kick": ([0, 7, 10], 0.9, 0), "rim": ([4, 12], 0.8, 0),
               "hat": ([0, 2, 4, 6, 8, 10, 12, 14], 0.45, 2)},
        kick="soft", roll="rim", bass=("lofi", "sine"), chords=("ep", "ep"), pad=False,
        lead=("flute", 72), motif=[(2, 2), (None, 1), (1, 1), (0, 3), (None, 1)],
        octave_lead=False, pump=0.0, verb=0.25, fx=0.35, swing=0.3, master_lp=3800),
    "cinematic": dict(
        bpm=90, key="D", scale=MINOR, prog=[0, 5, 2, 6], sevenths=False,
        drums={"boom": ([0], 1.0, 0), "tom": ([0, 3, 6, 8, 11, 14], 0.7, 4), "hit": ([4, 12], 0.55, 10)},
        kick="boom", roll="tom", bass=("ostinato", "saw"), chords=("pad", "strings"), pad=False,
        lead=("brass", 62), motif=[(0, 4), (1, 2), (2, 2)],
        octave_lead=False, pump=0.0, verb=0.4, fx=1.0, swing=0.0, master_lp=None),
    "upbeat": dict(
        bpm=118, key="G", scale=MAJOR, prog=[0, 4, 5, 3], sevenths=False,
        drums={"kick": ([0, 4, 8, 12], 0.85, 0), "clap": ([4, 12], 0.8, 2),
               "shaker": (list(range(16)), 0.5, 0)},
        kick="punch", roll="snare", bass=("pop", "round"), chords=("offbeat", "piano"), pad=False,
        lead=("marimba", 74), motif=[(0, 1), (1, 1), (2, 1), (None, 1), (3, 1), (2, 1), (1, 2)],
        octave_lead=False, pump=0.35, verb=0.18, fx=0.6, swing=0.0, master_lp=None),
}
BASS_STEPS = {  # (step, length in 16ths)
    "rolling": [(s + q, 1) for s in (0, 4, 8, 12) for q in (1, 2, 3)],
    "offbeat": [(s, 2) for s in (2, 6, 10, 14)],
    "eighths": [(s, 2) for s in range(0, 16, 2)],
    "lofi": [(0, 6), (10, 5)],
    "ostinato": [(s, 1) for s in range(0, 16, 2)],
    "pop": [(0, 2), (3, 2), (6, 2), (8, 2), (11, 2), (14, 2)],
}
CHORD_STEPS = {
    "gate": [(s, 1) for s, g in enumerate([1, 0, 1, 1, 0, 1, 1, 0, 1, 0, 1, 1, 0, 1, 1, 1]) if g],
    "stab": [(3, 1), (6, 2), (10, 1), (13, 2)],
    "pad": [(0, 16)],
    "ep": [(0, 10), (10, 6)],
    "offbeat": [(2, 2), (6, 2), (10, 2), (14, 2)],
}


def note(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def env(n, a=0.003, d=0.2, s=0.0, hold=None, r=0.03):
    t = np.arange(n) / SR
    hold = n / SR if hold is None else hold
    e = np.where(t < a, t / max(a, 1e-6), s + (1 - s) * np.exp(-(t - a) / max(d, 1e-6)))
    e = e * (1 - np.clip((t - hold) / max(r, 1e-6), 0, 1))
    return e * np.clip((n - 1 - np.arange(n)) / (0.004 * SR), 0, 1)   # always land on zero


def lowpass(x, fc):
    return signal.sosfilt(signal.butter(2, min(fc, SR * 0.45), btype="low", fs=SR, output="sos"), x)


def highpass(x, fc):
    return signal.sosfilt(signal.butter(2, fc, btype="high", fs=SR, output="sos"), x)


def sweep_lp(x, f0, f1, block=512):
    """Lowpass whose cutoff glides exponentially from f0 to f1 across x."""
    out, zi = np.empty_like(x), np.zeros((1, 2))
    nb = int(np.ceil(len(x) / block))
    for i in range(nb):
        fc = f0 * (f1 / f0) ** (i / max(nb - 1, 1))
        sos = signal.butter(2, min(fc, SR * 0.45), btype="low", fs=SR, output="sos")
        seg = x[i * block:(i + 1) * block]
        out[i * block:i * block + len(seg)], zi = signal.sosfilt(sos, seg, zi=zi)
    return out


class Synth:
    def __init__(self, seed):
        self.rng = np.random.default_rng(seed + 138)

    def saw(self, f, n, phase=None):
        ph = ((self.rng.random() if phase is None else phase) + f * np.arange(n) / SR) % 1
        return 2 * ph - 1

    def supersaw(self, f, n, voices=7, spread=0.012):
        out = sum(self.saw(f * (1 + d), n) for d in np.linspace(-spread, spread, voices)) / voices
        return out + 0.3 * np.sin(2 * np.pi * f / 2 * np.arange(n) / SR)

    def pulse(self, freqs, n):
        ph = np.cumsum(np.broadcast_to(freqs, (n,))) / SR + self.rng.random()
        return np.sign(np.sin(2 * np.pi * ph))

    def noise(self, n):
        return self.rng.standard_normal(n)

    # ---- pitched voices: (midi, samples) -> signal
    def voice(self, kind, m, n):
        f, t = note(m), np.arange(n) / SR
        if kind == "supersaw":
            return lowpass(self.supersaw(f, n), 4800) * env(n, 0.002, 0.06, 0.5, hold=n / SR - 0.01, r=0.008)
        if kind == "pad":
            return lowpass(self.supersaw(f, n, 5, 0.01), 1800) * env(n, 0.25, 9, 1, hold=n / SR - 0.15, r=0.15)
        if kind == "strings":
            vib = 1 + 0.003 * np.sin(2 * np.pi * 5 * t)
            s = sum(self.pulse(f * vib * (1 + d), n) for d in (-0.006, 0, 0.006)) / 3
            return lowpass(s, 1500) * env(n, 0.35, 9, 1, hold=n / SR - 0.25, r=0.25)
        if kind == "piano":
            s = sum(np.sin(2 * np.pi * f * k * (1 + 0.0004 * k * k) * t) / k ** 1.3 * np.exp(-t * (1.2 + 1.4 * k))
                    for k in range(1, 7))
            return s * env(n, 0.002, 9, 1, r=0.04)
        if kind == "ep":
            trem = 1 - 0.15 * (1 + np.sin(2 * np.pi * 4.5 * t)) / 2
            s = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 3) \
                + 0.12 * np.sin(2 * np.pi * 3.01 * f * t) * np.exp(-t * 8)
            return s * trem * np.exp(-t * 0.9) * env(n, 0.004, 9, 1, r=0.08)
        if kind == "pluck":
            return sweep_lp(self.saw(f, n) + 0.5 * self.saw(f * 1.004, n), 6000, 500) * env(n, 0.002, 0.18)
        if kind == "square":
            vib = 1 + 0.006 * np.sin(2 * np.pi * 5.5 * t) * np.clip(t / 0.2 - 0.5, 0, 1)
            s = (self.pulse(f * vib, n) + self.pulse(f * 1.004 * vib, n)) / 2
            return lowpass(s, 3200) * env(n, 0.01, 0.4, 0.6, hold=n / SR - 0.03, r=0.03)
        if kind == "flute":
            vib = 1 + 0.004 * np.sin(2 * np.pi * 5 * t)
            ph = np.cumsum(f * vib) / SR
            s = np.sin(2 * np.pi * ph) + 0.12 * np.sin(4 * np.pi * ph) + 0.03 * lowpass(self.noise(n), 3000)
            return s * env(n, 0.06, 0.5, 0.7, hold=n / SR - 0.08, r=0.08)
        if kind == "brass":
            s = sum(self.saw(f * (1 + d), n) for d in (-0.004, 0, 0.004)) / 3
            return sweep_lp(s, 500, 2600, 256) * env(n, 0.08, 0.8, 0.8, hold=n / SR - 0.1, r=0.1)
        if kind == "marimba":
            s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 3.9 * f * t) * np.exp(-t * 25)
            return s * np.exp(-t * 5) * env(n, 0.001, 9, 1, r=0.02)
        if kind == "saw":       # bass
            s = self.saw(f, n) + 0.5 * self.saw(f * 1.003, n)
            return lowpass(s, 900) * env(n, 0.002, 0.05, 0.3, hold=n / SR - 0.012, r=0.01)
        if kind == "sine":      # round sub bass
            return (np.sin(2 * np.pi * f * t) + 0.15 * np.sin(4 * np.pi * f * t)) * env(n, 0.01, 0.6, 0.6,
                                                                                         hold=n / SR - 0.05, r=0.05)
        if kind == "round":
            return lowpass(self.pulse(f, n), 700) * env(n, 0.003, 0.12, 0.4, hold=n / SR - 0.02, r=0.02)
        raise ValueError(kind)

    # ---- drums
    def drum(self, kind):
        def length(s):
            return int(s * SR)
        if kind in ("punch", "deep"):
            n = length(0.42 if kind == "punch" else 0.55)
            t = np.arange(n) / SR
            f = (48 if kind == "punch" else 42) + 170 * np.exp(-t / 0.022)
            body = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.0008, 0.2 if kind == "punch" else 0.3)
            click = highpass(self.noise(n), 2500) * env(n, 0.0003, 0.003) * 0.4
            return np.tanh(2.2 * (body + click)) * 0.9
        if kind == "soft":
            n = length(0.35)
            t = np.arange(n) / SR
            body = np.sin(2 * np.pi * np.cumsum(46 + 90 * np.exp(-t / 0.03)) / SR) * env(n, 0.002, 0.16)
            return np.tanh(1.3 * body) * 0.85
        if kind == "boom":
            n = length(1.4)
            t = np.arange(n) / SR
            body = np.sin(2 * np.pi * np.cumsum(36 + 60 * np.exp(-t / 0.08)) / SR) * env(n, 0.002, 0.6)
            return np.tanh(1.8 * (body + lowpass(self.noise(n), 400) * env(n, 0.002, 0.2) * 0.4)) * 0.95
        if kind == "clap":
            n = length(0.3)
            nz = signal.sosfilt(signal.butter(2, [900, 6000], btype="band", fs=SR, output="sos"), self.noise(n))
            bursts = sum(env(n, 0.0005, 0.006) * (np.arange(n) >= int(k * SR)) for k in (0, 0.009, 0.018))
            return nz * (0.6 * bursts + env(n, 0.001, 0.11)) * 0.55
        if kind in ("snare", "gsnare"):
            n = length(0.16 if kind == "snare" else 0.42)
            t = np.arange(n) / SR
            tone = np.sin(2 * np.pi * 190 * t) * env(n, 0.0008, 0.03)
            nz = highpass(self.noise(n), 1500) * (env(n, 0.0008, 0.05) if kind == "snare"
                                                 else env(n, 0.0008, 9, 0.55, hold=0.34, r=0.02))
            return (0.5 * tone + nz) * 0.5
        if kind == "rim":
            n = length(0.18)
            t = np.arange(n) / SR
            tone = np.sin(2 * np.pi * 420 * t) * env(n, 0.0005, 0.02)
            nz = lowpass(highpass(self.noise(n), 900), 5000) * env(n, 0.001, 0.06)
            return (0.4 * tone + 0.8 * nz) * 0.4
        if kind == "tom":
            n = length(0.6)
            t = np.arange(n) / SR
            body = np.sin(2 * np.pi * np.cumsum(70 + 50 * np.exp(-t / 0.05)) / SR) * env(n, 0.001, 0.25)
            return np.tanh(1.6 * (body + lowpass(self.noise(n), 1200) * env(n, 0.001, 0.05) * 0.5)) * 0.8
        if kind == "hit":
            n = length(0.9)
            body = np.sin(2 * np.pi * np.cumsum(np.full(n, 55.0)) / SR) * env(n, 0.001, 0.35)
            return np.tanh(1.5 * (body + lowpass(self.noise(n), 2200) * env(n, 0.001, 0.12) * 0.5)) * 0.7
        if kind in ("hat", "ohat"):
            n = length(0.22 if kind == "ohat" else 0.045)
            return highpass(self.noise(n), 8000 if kind == "ohat" else 9500) * \
                env(n, 0.0008, 0.09 if kind == "ohat" else 0.012) * (0.28 if kind == "ohat" else 0.2)
        if kind == "shaker":
            n = length(0.07)
            nz = signal.sosfilt(signal.butter(2, [3500, 11000], btype="band", fs=SR, output="sos"), self.noise(n))
            return nz * env(n, 0.006, 0.02) * 0.22
        raise ValueError(kind)


def make(style, bpm=None, key=None, seed=0):
    st = STYLES[style]
    bpm = float(bpm or st["bpm"])
    key = key or st["key"]
    syn = Synth(seed)
    B = 60 / bpm
    BAR = 4 * B
    S16 = B / 4
    BUILD0, DROP, FINAL = 9 * BAR, 10 * BAR, 14 * BAR
    LEN = FINAL + TAIL
    N = int(SR * LEN)

    def at(bar, step=0.0):   # step in 16ths; swing pushes the off-beat 16ths late
        swing = st["swing"] * S16 if int(round(step)) % 2 == 1 else 0.0
        return bar * BAR + step * S16 + swing

    class Bus:
        def __init__(self):
            self.x = np.zeros(N + 3 * SR)

        def add(self, t, sig, gain=1.0):
            i = int(round(t * SR))
            if 0 <= i < len(self.x):
                sig = sig[:len(self.x) - i]
                self.x[i:i + len(sig)] += sig * gain

    # harmony: the key's scale, a chord per bar, voiced around middle C
    root = NAMES[key]
    sc = st["scale"]

    def chord(deg):
        tones = [sc[(deg + k) % 7] + 12 * ((deg + k) // 7) for k in (0, 2, 4) + ((6,) if st["sevenths"] else ())]
        base = 48 + root + tones[0]
        while base > 59:
            base -= 12
        return [base + x - tones[0] for x in tones]

    CH = [chord(d) for d in st["prog"]]
    rng = np.random.default_rng(seed)
    motif = st["motif"]
    if seed:   # a new hook in the same rhythm: a gentle walk on the chord-tone ladder
        idx, new = 1, []
        for i, ln in motif:
            if i is None:
                new.append((None, ln))
                continue
            idx = int(np.clip(idx + rng.choice([-2, -1, 1, 1, 2]), 0, 4))
            new.append((idx, ln))
        motif = new

    def ladder(ch, lo):
        pcs = {m % 12 for m in ch}
        return [m for m in range(lo, lo + 30) if m % 12 in pcs]

    drums, bass, synth, lead, sfx = Bus(), Bus(), Bus(), Bus(), Bus()
    in_build = lambda bar: bar == 9   # noqa: E731

    # ---- drums
    kits = {name: syn.drum(st["kick"] if name == "kick" else name) for name in st["drums"]}
    kicks = []
    for bar in range(14):
        if in_build(bar):
            continue
        for name, (steps, vel, first) in st["drums"].items():
            if bar < first:
                continue
            accent = name == "shaker" or (name == "hat" and st["swing"])   # a human push on the beat
            for s in steps:
                drums.add(at(bar, s), kits[name], vel * (0.65 + 0.35 * (s % 4 == 0)) if accent else vel)
                if name in ("kick", "boom"):
                    kicks.append(at(bar, s))
    if "kick" in kits or "boom" in kits:   # the last downbeat lands with the final chord
        drums.add(FINAL, kits.get("kick", kits.get("boom")), 1.0)
    # roll into the drop: 8ths in bar 8, 16ths then 32nds in bar 9, rising; beat 4 of bar 9 is the silent gap
    R = syn.drum(st["roll"])
    for i in range(8):
        drums.add(at(8, i * 2), R, 0.35 + 0.03 * i)
    for i in range(8):
        drums.add(9 * BAR + i * S16, R, 0.55 + 0.025 * i)
    for i in range(8):
        drums.add(9 * BAR + 2 * B + i * S16 / 2, R, 0.78 + 0.02 * i)

    # sidechain pump from the kicks
    pump = np.ones(len(drums.x))
    if st["pump"]:
        for kt in kicks:
            i, n = int(kt * SR), int(B * SR)
            seg = 1 - st["pump"] * np.exp(-np.arange(n) / (0.09 * SR))
            j = min(len(pump), i + n)
            pump[i:j] = np.minimum(pump[i:j], seg[:j - i])

    # ---- bass
    kind_b = st["bass"][1]
    for bar in range(14):
        if in_build(bar):
            continue
        r = CH[bar % 4][0] - 12
        while r > 45:
            r -= 12
        for k, (s, ln) in enumerate(BASS_STEPS[st["bass"][0]]):
            m = r + (12 if st["bass"][0] == "eighths" and k % 2 else 0)
            n = int(ln * S16 * SR)
            bass.add(at(bar, s), syn.voice(kind_b, m, n), 0.5)
    n = int((BAR - B) * SR)   # build: one held note under a rising filter
    bass.add(BUILD0, sweep_lp(syn.saw(note(CH[0][0] - 12), n), 200, 2500) * env(n, 0.01, 10, 1, r=0.05), 0.25)

    # ---- chords (and a quiet pad under the gated styles)
    kind_c = st["chords"][1]
    for bar in range(14):
        if in_build(bar):
            continue
        for s, ln in CHORD_STEPS[st["chords"][0]]:
            n = int(ln * S16 * SR * (0.92 if ln == 1 else 1.0))
            sig = sum(syn.voice(kind_c, m, n) for m in CH[bar % 4]) / len(CH[bar % 4])
            if kind_c == "supersaw":
                sig = lowpass(sig, 2200 if bar < 4 else 3200 if bar < 8 else 4800)
            synth.add(at(bar, s), sig, 0.32 if kind_c == "supersaw" else 0.3)
        if st["pad"]:
            n = int((BAR + 0.2) * SR)
            s = sum(syn.supersaw(note(m - 12), n, 5, 0.008) for m in CH[bar % 4]) / 3
            synth.add(bar * BAR, lowpass(s, 1400 if bar < 10 else 2200) * env(n, 0.15, 10, 1, hold=BAR, r=0.2), 0.16)
    n = int(2 * BAR * SR)   # build: the chord swells through bars 8-9 with an opening filter
    swell = sum(syn.supersaw(note(m), n, 7, 0.016) for m in CH[0]) / len(CH[0])
    synth.add(8 * BAR, sweep_lp(swell, 300, 9000) * np.linspace(0.2, 1, n) ** 2
              * env(n, 0.05, 99, 1, hold=2 * BAR - B - 0.02, r=0.02), 0.3 * (0.6 if st["master_lp"] else 1))

    # ---- lead hook: bars 4-8 and 10-14
    kind_l, lo = st["lead"]
    for bar in list(range(4, 8)) + list(range(10, 14)):
        lad = ladder(CH[bar % 4], lo)
        pos = 0
        for i, ln in motif:
            if i is not None:
                n = int(ln * 2 * S16 * SR * 0.9)
                sig = syn.voice(kind_l, lad[i], n)
                lead.add(at(bar, pos * 2), sig, 0.3 if bar >= 10 else 0.22)
                if bar >= 10 and st["octave_lead"]:
                    lead.add(at(bar, pos * 2), lowpass(syn.voice(kind_l, lad[i] + 12, n), 7000), 0.1)
            pos += ln

    # ---- sfx, in key
    def impact(strength=1.0):
        n = int(0.8 * SR)
        t = np.arange(n) / SR
        body = np.sin(2 * np.pi * np.cumsum(36 + 120 * np.exp(-t / 0.04)) / SR) * env(n, 0.0008, 0.3)
        return np.tanh(1.5 * (body + lowpass(syn.noise(n), 3000) * env(n, 0.001, 0.15) * 0.5)) * strength

    fx = st["fx"]
    if fx >= 0.8:
        sfx.add(0.0, impact(1.0), 0.5 * fx)
    rn = int((2 * BAR - B) * SR)                       # riser into the drop
    rt = np.linspace(0, 1, rn)
    riser = sweep_lp(syn.noise(rn), 300, 12000) * rt ** 2.5 * 0.5
    riser += np.sign(np.sin(2 * np.pi * np.cumsum(note(CH[0][0]) * 2 ** (2 * rt)) / SR)) * rt ** 3 * 0.06
    sfx.add(8 * BAR, riser, 0.5 * fx)
    sfx.add(DROP, impact(1.2), 0.62 * fx)
    n = int(0.5 * SR)
    sfx.add(DROP, sweep_lp(syn.noise(n), 9000, 500) * np.sin(np.linspace(0, np.pi, n)) ** 2 * 0.6, 0.3 * fx)
    # final chord, its bass and a bell
    n = int((TAIL + 1.0) * SR)
    fin = CH[0] + [CH[0][0] + 12]
    if kind_c in ("supersaw", "pad", "strings"):
        fsig = sum(syn.supersaw(note(m), n, 7, 0.014) for m in fin) / len(fin)
        synth.add(FINAL, lowpass(fsig, 4000) * env(n, 0.003, 0.5, 0.3), 0.45)
    else:
        synth.add(FINAL, sum(syn.voice(kind_c, m, n) for m in fin) / len(fin), 0.5)
    bass.add(FINAL, lowpass(syn.saw(note(CH[0][0] - 24 if CH[0][0] >= 57 else CH[0][0] - 12), n), 600)
             * env(n, 0.003, 0.5), 0.6)
    sfx.add(FINAL, impact(1.1), 0.5 * fx)
    tt = np.arange(int(2 * SR)) / SR
    bell = sum(np.sin(2 * np.pi * note(m) * tt) + 0.25 * np.sin(2 * np.pi * note(m) * 2.01 * tt)
               for m in (fin[0] + 12, fin[2] + 12, fin[0] + 24)) / 3 * env(len(tt), 0.002, 0.8)
    sfx.add(FINAL, bell, 0.25)

    # ---- mix
    L = len(drums.x)
    p = pump[:L]
    tgrid = np.arange(L) / SR

    def contour(points):
        xs, ys = zip(*points)
        return np.interp(tgrid, xs, ys)

    music_g = contour([(0, .62), (4 * BAR - .05, .62), (4 * BAR, .8), (8 * BAR, .82), (DROP - .01, .9), (DROP, 1.0),
                       (LEN + 3, 1.0)])
    drum_g = contour([(0, .82), (4 * BAR - .05, .82), (4 * BAR, .92), (DROP - .01, .92), (DROP, 1.0), (LEN + 3, 1.0)])
    # the beat before the drop is a breath: drum tails, chords and the reverb fall silent
    breath = contour([(0, 1), (DROP - B - .05, 1), (DROP - B + .05, 0), (DROP - .01, 0), (DROP, 1), (LEN + 3, 1)])
    drums.x *= drum_g * breath
    for bus in (bass, synth, lead):
        bus.x *= music_g
    g0, g1 = int((DROP - B) * SR), int(DROP * SR)
    synth.x[g0:g1] *= np.linspace(1, 0, g1 - g0) ** 3
    d = int(0.75 * B * SR)                                # dotted-eighth echo on the lead
    lead_d = lead.x.copy()
    for k in range(1, 5):
        lead_d[d * k:] += lead.x[:-d * k] * 0.35 ** (k - 1) * 0.28
    dry = drums.x * 0.95 + bass.x * p * 0.95 + synth.x * p * 0.9 + lead_d * (0.35 + 0.65 * p) + sfx.x * (0.7 + 0.3 * p)
    n = int(1.8 * SR)
    ir = syn.rng.standard_normal((n, 2)) * np.exp(-np.arange(n) / (0.35 * SR))[:, None]
    ir = np.stack([lowpass(ir[:, 0], 7000), lowpass(ir[:, 1], 7000)], axis=1)
    ir /= np.sqrt(np.sum(ir ** 2, axis=0))
    send = synth.x * p * 0.9 + lead_d * 0.8 + sfx.x * 0.4 + (drums.x * 0.3 if st["verb"] >= 0.35 else 0)
    wet = np.stack([signal.fftconvolve(send, ir[:, c])[:L] for c in (0, 1)], axis=1) * st["verb"]
    wet *= breath[:, None]
    stereo = np.stack([dry, dry], axis=1) + wet
    hd = int(0.011 * SR)                                  # Haas width on the synths
    wide = np.zeros(L)
    wide[hd:] = (synth.x * p + lead_d)[:-hd]
    stereo[:, 1] += (wide - (synth.x * p + lead_d)) * 0.18
    if st["master_lp"]:                                   # lo-fi: a dull top end and vinyl crackle
        stereo = np.stack([lowpass(stereo[:, c], st["master_lp"]) for c in (0, 1)], axis=1)
        crackle = (syn.rng.random(L) < 18 / SR) * syn.rng.standard_normal(L) * 0.25
        hiss = highpass(syn.rng.standard_normal(L), 3000) * 0.004
        stereo += (lowpass(crackle, 6000) + hiss)[:, None]

    stereo = signal.resample_poly(stereo[:N], 1, OS, axis=0)
    fade = int(0.25 * SR_OUT)
    stereo[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 2
    stereo /= np.max(np.abs(stereo)) / 0.9               # light glue; loudness is set later by ffmpeg
    stereo = np.tanh(stereo * 0.9) / np.tanh(0.9) * 0.9
    return stereo, dict(style=style, bpm=bpm, key=key, seed=seed, bars=14, tail=TAIL)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--style", default="trance", choices=sorted(STYLES))
    ap.add_argument("--bpm", type=float)
    ap.add_argument("--key", choices=sorted(NAMES))
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    x, meta = make(a.style, a.bpm, a.key, a.seed)
    with wave.open(a.out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR_OUT)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
