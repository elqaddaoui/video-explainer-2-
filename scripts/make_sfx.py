#!/usr/bin/env python3
"""Synthesized sound effects (original, no licence needed), timed to the picture -> .work/sfx.wav."""
import pathlib, wave
import numpy as np

SR, LENGTH = 48000, 20.0
root = pathlib.Path(__file__).resolve().parents[1]
out = np.zeros(int(SR * (LENGTH + 2)))
rng = np.random.default_rng(3)


def add(start, sound, gain):
    i = int(SR * start)
    out[i:i + len(sound)] += gain * sound[:len(out) - i]


def t_(dur):
    return np.arange(int(SR * dur)) / SR


def whoosh(dur=0.36):
    t = t_(dur)
    n = rng.standard_normal(len(t))
    k = np.linspace(60, 8, len(t)).astype(int)            # the filter opens as it passes
    c = np.concatenate([[0], np.cumsum(n)])
    i = np.arange(len(t))
    low = (c[i + 1] - c[np.maximum(0, i + 1 - k)]) / np.sqrt(k)
    return low * np.sin(np.pi * t / dur) ** 2.5 * 0.5


def pop(f=520):
    t = t_(0.11)
    return np.sin(2 * np.pi * (f * t + f * 5 * t * t)) * np.exp(-t * 38) * np.minimum(1, t / 0.003)


def thump():
    t = t_(0.22)
    return np.sin(2 * np.pi * (70 * t - 60 * t * t)) * np.exp(-t * 16) * np.minimum(1, t / 0.004)


def chime(f=1320):
    t = t_(0.9)
    return sum(np.sin(2 * np.pi * f * m * t) * np.exp(-t * (4 + m)) for m in (1, 1.5, 2.0)) / 3 * np.minimum(1, t / 0.004)


for cut in (2.50, 3.72, 5.24, 7.52, 9.78, 11.02, 12.96, 14.52, 15.80, 17.46):
    add(cut - 0.18, whoosh(), 0.55)
for s in (0.30, 0.55, 1.45):                               # icons
    add(s, pop(660), 0.5)
for i, s in enumerate((2.52, 2.80, 3.02, 3.18, 3.32, 3.44, 3.54)):   # the thoughts pile up
    add(s, pop(430 + 60 * i), 0.55 + 0.05 * i)
for s in (4.05, 4.48, 4.80, 5.04):                         # racing heart
    add(s, thump(), 0.9)
    add(s + 0.13, thump(), 0.55)
add(6.55, whoosh(0.95), 0.35)                              # slow breath
add(8.75, chime(880), 0.35)
add(9.86, pop(700), 0.5)
add(12.45, thump(), 0.8)
add(13.95, chime(1320), 0.55)
add(15.18, pop(900), 0.5)
add(18.86, whoosh(0.3), 0.8)
for i, f in enumerate((1047, 1319, 1568, 2093)):           # finish line
    add(18.92 + i * 0.08, chime(f), 0.45)

out = out[:int(SR * LENGTH)]
out *= 0.8 / np.abs(out).max()
(root / ".work").mkdir(exist_ok=True)
with wave.open(str(root / ".work" / "sfx.wav"), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((out * 32767).astype("<i2").tobytes())
print(root / ".work" / "sfx.wav")
