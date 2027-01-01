#!/usr/bin/env python3
"""Synthesize a soft piano-like bed (original, no licence needed) -> .work/music.wav."""
import pathlib, wave
import numpy as np

SR, LENGTH, SPORT = 48000, 20.0, 11.0
root = pathlib.Path(__file__).resolve().parents[1]
out = np.zeros(int(SR * (LENGTH + 4)))


def hz(midi):
    return 440 * 2 ** ((midi - 69) / 12)


def note(start, midi, dur, gain):
    t = np.arange(int(SR * dur)) / SR
    f = hz(midi)
    tone = sum(a * np.sin(2 * np.pi * f * k * t) * np.exp(-t * (1.1 + k * 0.9))
               for k, a in ((1, 1.0), (2, 0.35), (3, 0.12), (4, 0.05)))
    tone *= np.minimum(1, t / 0.012) * np.minimum(1, (dur - t) / 0.2)
    i = int(SR * start)
    n = min(len(tone), len(out) - i)
    out[i:i + n] += gain * tone[:n]


# calm half (bed): Am - F - C - G; brighter half (sport): C - G - Am - F, twice as many notes
for k, chord in enumerate(((57, 60, 64), (53, 57, 60), (48, 55, 64), (55, 59, 62))):
    t0 = k * SPORT / 4
    note(t0, chord[0] - 12, 3.2, 0.5)
    for j, m in enumerate((chord[0], chord[1], chord[2], chord[1] + 12)):
        note(t0 + j * SPORT / 16, m, 2.4, 0.28)
for k, chord in enumerate(((60, 64, 67), (55, 59, 62), (57, 60, 64), (53, 57, 60))):
    t0 = SPORT + k * (LENGTH - SPORT) / 4
    note(t0, chord[0] - 12, 2.6, 0.55)
    for j, m in enumerate((0, 1, 2, 1, 0, 2, 1, 2)):
        note(t0 + j * (LENGTH - SPORT) / 32, chord[m] + 12, 1.4, 0.2)

out = out[:int(SR * LENGTH)]
fade = int(SR * 1.2)
out[-fade:] *= np.linspace(1, 0, fade)
out *= 0.7 / np.abs(out).max()
(root / ".work").mkdir(exist_ok=True)
with wave.open(str(root / ".work" / "music.wav"), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((out * 32767).astype("<i2").tobytes())
print(root / ".work" / "music.wav")
