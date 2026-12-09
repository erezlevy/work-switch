"""Original trance bed for work-switch videos (no samples, all synthesized: safe to publish).

138 BPM, A minor, Am-F-C-G. Bars 0-8 groove, 8-10 build, 10 drop, 14 final chord.
The riser, drop hits and final chord are pitched to the track and sit under the same sidechain pump.
Synthesized at 2x and decimated so supersaws don't alias.
Usage: python3 trance.py out.wav
"""
import sys
import wave
import numpy as np
from scipy import signal

OS = 2
SR_OUT = 48000
SR = SR_OUT * OS
B = 60 / 138
BAR = 4 * B
LEN = 25.0
N = int(SR * LEN)
rng = np.random.default_rng(138)


def at(bar, beat=0.0):
    return bar * BAR + beat * B


def note(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def env(n, a=0.003, d=0.2, s=0.0, hold=None, r=0.03):
    t = np.arange(n) / SR
    hold = n / SR if hold is None else hold
    e = np.where(t < a, t / max(a, 1e-6), s + (1 - s) * np.exp(-(t - a) / max(d, 1e-6)))
    e = e * (1 - np.clip((t - hold) / max(r, 1e-6), 0, 1))
    tail = np.clip((n - 1 - np.arange(n)) / (0.004 * SR), 0, 1)  # always land on zero
    return e * tail


def saw(f, n, phase=0.0):
    ph = (phase + f * np.arange(n) / SR) % 1
    return 2 * ph - 1


def supersaw(f, n, voices=7, spread=0.012):
    det = np.linspace(-spread, spread, voices)
    out = sum(saw(f * (1 + d), n, rng.random()) for d in det) / voices
    return out + 0.3 * np.sin(2 * np.pi * f / 2 * np.arange(n) / SR)  # sub for body


def lowpass(x, fc, q=0.707):
    sos = signal.butter(2, min(fc, SR * 0.45), btype="low", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def highpass(x, fc):
    sos = signal.butter(2, fc, btype="high", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def sweep_lp(x, f0, f1, block=512):
    """Lowpass whose cutoff glides exponentially from f0 to f1 across x."""
    out = np.empty_like(x)
    zi = np.zeros((1, 2))
    nb = int(np.ceil(len(x) / block))
    for i in range(nb):
        fc = f0 * (f1 / f0) ** (i / max(nb - 1, 1))
        sos = signal.butter(2, min(fc, SR * 0.45), btype="low", fs=SR, output="sos")
        seg = x[i * block:(i + 1) * block]
        out[i * block:i * block + len(seg)], zi = signal.sosfilt(sos, seg, zi=zi)
    return out


class Bus:
    def __init__(self, stereo=False):
        self.x = np.zeros((N + 3 * SR, 2)) if stereo else np.zeros(N + 3 * SR)

    def add(self, t, sig, gain=1.0):
        i = int(round(t * SR))
        if i >= len(self.x) or i < 0:
            return
        sig = sig[: len(self.x) - i]
        self.x[i:i + len(sig)] += sig * gain


CHORDS = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]  # Am F C G
ROOTS = [33, 29, 36, 31]                                          # A1 F1 C2 G1
LEAD = [  # 8 eighths per bar
    [76, 81, 84, 81, 88, 84, 81, 84],
    [77, 81, 84, 81, 89, 84, 81, 84],
    [76, 79, 84, 79, 88, 84, 79, 84],
    [74, 79, 83, 79, 86, 83, 79, 83],
]


def chord_i(t):
    return int(t // BAR + 1e-9) % 4


BUILD0, DROP, FINAL = at(9), at(10), at(14)

drums, bass, synth, lead, sfx = Bus(), Bus(), Bus(), Bus(), Bus()


# ---------- drums ----------
def kick():
    n = int(0.42 * SR)
    t = np.arange(n) / SR
    f = 48 + 170 * np.exp(-t / 0.022)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.0008, 0.2)
    click = highpass(rng.standard_normal(n), 2500) * env(n, 0.0003, 0.003) * 0.4
    return np.tanh(2.2 * (body + click)) * 0.9


def clap():
    n = int(0.3 * SR)
    noise = signal.sosfilt(signal.butter(2, [900, 6000], btype="band", fs=SR, output="sos"), rng.standard_normal(n))
    bursts = sum(env(n, 0.0005, 0.006) * (np.arange(n) >= int(k * SR)) for k in (0, 0.009, 0.018))
    return noise * (0.6 * bursts + env(n, 0.001, 0.11)) * 0.55


def hat(open_=False):
    n = int((0.22 if open_ else 0.045) * SR)
    return highpass(rng.standard_normal(n), 8000 if open_ else 9500) * env(n, 0.0008, 0.09 if open_ else 0.012) * (0.28 if open_ else 0.2)


def snare():
    n = int(0.16 * SR)
    t = np.arange(n) / SR
    tone = np.sin(2 * np.pi * 190 * t) * env(n, 0.0008, 0.03)
    noise = highpass(rng.standard_normal(n), 1500) * env(n, 0.0008, 0.05)
    return (0.5 * tone + noise) * 0.5


K, C, H, HO, SN = kick(), clap(), hat(), hat(True), snare()
kicks = []
beat = 0
t = 0.0
while t < LEN - 1e-6:
    in_build = BUILD0 - 1e-6 <= t < DROP - 1e-6
    if not in_build and t < FINAL + 1e-6:
        drums.add(t, K, 1.0)
        kicks.append(t)
    if not in_build and t < FINAL:
        drums.add(t + B / 2, HO, 1.0)
        if t >= at(2):
            for q in (0.25, 0.75):
                drums.add(t + q * B, H, 0.8)
        if t >= at(4) and beat % 2 == 1:
            drums.add(t, C, 1.0)
    beat += 1
    t += B

# snare roll build: 8ths in bar 8, 16ths then 32nds in bar 9, rising in pitch and level
for i in range(8):
    drums.add(at(8, i * 0.5), SN, 0.35 + 0.03 * i)
for i in range(8):  # 16ths over beats 1-2
    drums.add(at(9, i * 0.25), SN, 0.55 + 0.025 * i)
for i in range(8):  # 32nds over beat 3; beat 4 is silent: the drop gap
    drums.add(at(9, 2 + i * 0.125), SN, 0.78 + 0.02 * i)

# sidechain pump from the kicks
pump = np.ones(len(drums.x))
for kt in kicks:
    i = int(kt * SR)
    n = int(B * SR)
    seg = 1 - 0.85 * np.exp(-np.arange(n) / (0.09 * SR))
    j = min(len(pump), i + n)
    pump[i:j] = np.minimum(pump[i:j], seg[:j - i])

# ---------- rolling bass: 16ths 2-3-4 of each beat ----------
t = 0.0
while t < FINAL - 1e-6:
    if not (BUILD0 - 1e-6 <= t < DROP - 1e-6):
        r = ROOTS[chord_i(t)] + 12
        for q in (1, 2, 3):
            n = int(B / 4 * SR)
            s = saw(note(r), n) + 0.5 * saw(note(r) * 1.003, n)
            s = lowpass(s, 900) * env(n, 0.002, 0.05, 0.3, hold=B / 4 - 0.012, r=0.01)
            bass.add(t + q * B / 4, s, 0.5)
    t += B
# build bass: one held, rising-filter note under bar 9
n = int((BAR - B) * SR)
bass.add(BUILD0, sweep_lp(saw(note(45), n), 200, 2500) * env(n, 0.01, 10, 1, r=0.05), 0.25)

# ---------- supersaw stabs with trance gate (16ths) ----------
GATE = [1, 0, 1, 1, 0, 1, 1, 0, 1, 0, 1, 1, 0, 1, 1, 1]
for bar in range(15):
    t0 = at(bar)
    if t0 >= FINAL - 1e-6 or BUILD0 - 1e-6 <= t0 < DROP - 1e-6:
        continue
    cutoff = 2200 if bar < 4 else (3200 if bar < 8 else 4800)
    for step in range(16):
        if not GATE[step]:
            continue
        n = int(B / 4 * SR * 0.92)
        s = sum(supersaw(note(m), n) for m in CHORDS[bar % 4]) / 3
        s = lowpass(s, cutoff) * env(n, 0.002, 0.06, 0.5, hold=n / SR - 0.01, r=0.008)
        synth.add(t0 + step * B / 4, s, 0.32)
# wide pad under everything except the build gap
for bar in range(14):
    t0 = at(bar)
    if BUILD0 - 1e-6 <= t0 < DROP - 1e-6:
        continue
    n = int((BAR + 0.2) * SR)
    s = sum(supersaw(note(m - 12), n, 5, 0.008) for m in CHORDS[bar % 4]) / 3
    synth.add(t0, lowpass(s, 1400 if bar < 10 else 2200) * env(n, 0.15, 10, 1, hold=BAR, r=0.2), 0.16)
# build: the pad swells through bar 8-9 with an opening filter
n = int(2 * BAR * SR)
swell = sum(supersaw(note(m), n, 7, 0.016) for m in CHORDS[0]) / 3
synth.add(at(8), sweep_lp(swell, 300, 9000) * np.linspace(0.2, 1, n) ** 2 * env(n, 0.05, 99, 1, hold=2 * BAR - B - 0.02, r=0.02), 0.3)

# ---------- lead hook: bars 4-8 and 10-14 ----------
for bar in list(range(4, 8)) + list(range(10, 14)):
    for i, m in enumerate(LEAD[bar % 4]):
        n = int(B / 2 * SR * 0.9)
        s = supersaw(note(m), n, 7, 0.009)
        s = lowpass(s, 5200 if bar >= 10 else 3800) * env(n, 0.003, 0.12, 0.35, hold=n / SR - 0.02, r=0.015)
        lead.add(at(bar, i * 0.5), s, 0.3 if bar >= 10 else 0.22)
        if bar >= 10:  # the drop gets an octave-up layer on top of the hook
            s2 = lowpass(supersaw(note(m + 12), n, 5, 0.007), 7000) * env(n, 0.003, 0.08, 0.2, hold=n / SR - 0.02, r=0.015)
            lead.add(at(bar, i * 0.5), s2, 0.1)


# ---------- SFX, in key ----------
def impact(strength=1.0):
    n = int(0.8 * SR)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * np.cumsum(36 + 120 * np.exp(-t / 0.04)) / SR) * env(n, 0.0008, 0.3)
    air = lowpass(rng.standard_normal(n), 3000) * env(n, 0.001, 0.15) * 0.5
    return np.tanh(1.5 * (body + air)) * strength


def whoosh(length=0.3, up=True):
    n = int(length * SR)
    s = sweep_lp(rng.standard_normal(n), 500 if up else 9000, 9000 if up else 500)
    return s * np.sin(np.linspace(0, np.pi, n)) ** 2 * 0.6


def bell(ms, length=2.0):
    n = int(length * SR)
    tt = np.arange(n) / SR
    return sum((np.sin(2 * np.pi * note(m) * tt) + 0.25 * np.sin(2 * np.pi * note(m) * 2.01 * tt)) * env(n, 0.002, 0.8) for m in ms) / len(ms)


sfx.add(0.0, impact(1.0), 0.5)                                 # first frame hits
rn = int((2 * BAR - B) * SR)                                    # riser into the drop
rt = np.linspace(0, 1, rn)
riser = sweep_lp(rng.standard_normal(rn), 300, 12000) * rt ** 2.5 * 0.5
pitch = note(57) * 2 ** (2 * rt)                                # a two-octave climb
riser += np.sign(np.sin(2 * np.pi * np.cumsum(pitch) / SR)) * rt ** 3 * 0.06
sfx.add(at(8), riser, 0.5)
sfx.add(DROP, impact(1.2), 0.62)                                # the drop
sfx.add(DROP, whoosh(0.5, up=False), 0.3)
# final chord
n = int((LEN - FINAL + 1.0) * SR)
final = sum(supersaw(note(m), n, 7, 0.014) for m in [57, 60, 64, 69]) / 4
synth.add(FINAL, lowpass(final, 4000) * env(n, 0.003, 0.5, 0.3), 0.45)
bass.add(FINAL, lowpass(saw(note(33), n), 600) * env(n, 0.003, 0.5), 0.6)
sfx.add(FINAL, impact(1.1), 0.5)
sfx.add(FINAL, bell([69, 76, 81]), 0.25)


# ---------- effects ----------
def delay_dotted(x, fb=0.35, mix_=0.28):
    d = int(0.75 * B * SR)
    y = x.copy()
    for k in range(1, 5):
        y[d * k:] += x[:-d * k] * (fb ** k) * mix_ / fb
    return y


def reverb_ir(seconds=1.8):
    n = int(seconds * SR)
    ir = rng.standard_normal((n, 2)) * np.exp(-np.arange(n) / (0.35 * SR))[:, None]
    ir = np.stack([lowpass(ir[:, 0], 7000), lowpass(ir[:, 1], 7000)], axis=1)
    return ir / np.sqrt(np.sum(ir ** 2, axis=0))


IR = reverb_ir()


def verb(x, amount):
    wet = np.stack([signal.fftconvolve(x, IR[:, c])[: len(x)] for c in (0, 1)], axis=1)
    return wet * amount


L = len(drums.x)
p = pump[:L]


def section_gain(points):
    """Piecewise-linear gain over time from (seconds, gain) points."""
    tt = np.arange(L) / SR
    xs, ys = zip(*points)
    return np.interp(tt, xs, ys)


# energy contour: hook < verbs < build < drop
music_g = section_gain([(0, .62), (at(4) - .05, .62), (at(4), .8), (at(8), .82), (DROP - .01, .9), (DROP, 1.0), (LEN + 3, 1.0)])
drum_g = section_gain([(0, .82), (at(4) - .05, .82), (at(4), .92), (DROP - .01, .92), (DROP, 1.0), (LEN + 3, 1.0)])
drums.x *= drum_g
bass.x *= music_g
synth.x *= music_g
lead.x *= music_g
lead_d = delay_dotted(lead.x)
dry = drums.x * 0.95 + bass.x * p * 0.95 + synth.x * p * 0.9 + lead_d * (0.35 + 0.65 * p) + sfx.x * (0.7 + 0.3 * p)
wet = verb(synth.x * p * 0.9 + lead_d * 0.8 + sfx.x * 0.4, 0.22)
stereo = np.stack([dry, dry], axis=1) + wet
# Haas width on the synths
hd = int(0.011 * SR)
wide = np.zeros(L)
wide[hd:] = (synth.x * p + lead_d)[:-hd]
stereo[:, 1] += (wide - (synth.x * p + lead_d)) * 0.18

stereo = stereo[:N]
stereo = signal.resample_poly(stereo, 1, OS, axis=0)
fade = int(0.25 * SR_OUT)
stereo[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 2
# light glue only; final loudness and true peak are set by gain + limiter in ffmpeg
stereo /= np.max(np.abs(stereo)) / 0.9
stereo = np.tanh(stereo * 0.9) / np.tanh(0.9) * 0.9

with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR_OUT)
    w.writeframes((stereo * 32767).astype("<i2").tobytes())
print("wrote", sys.argv[1], f"{len(stereo) / SR_OUT:.2f}s")
