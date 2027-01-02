#!/usr/bin/env python3
"""Soundtrack: voiceover + the effects on assets/audio/timeline.json. No music.

prepare() writes levelled copies of the sounds to .work/audio/ (the browser player uses the
same files); mix() writes .work/mix.wav. Never more than MAX_AT_ONCE effects play together."""
import json, pathlib, subprocess, wave
import numpy as np

SR, LENGTH, MAX_AT_ONCE = 48000, 20.0, 2
root = pathlib.Path(__file__).resolve().parents[1]
audio, out = root / "assets" / "audio", root / ".work" / "audio"


def decode(path, *filters):
    chain = ["-af", ",".join(filters)] if filters else []
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), *chain, "-ac", "1", "-ar", str(SR),
                          "-f", "f32le", "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def write(path, a):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((a.clip(-1, 1) * 32767).astype("<i2").tobytes())


def fade(a, head=0.005, tail=0.06):
    h, t = min(len(a), int(head * SR)), min(len(a), int(tail * SR))
    a[:h] *= np.linspace(0, 1, h)
    a[len(a) - t:] *= np.linspace(1, 0, t)
    return a


def prepare():
    out.mkdir(parents=True, exist_ok=True)
    for f in sorted((audio / "sfx").glob("*.mp3")):
        a = decode(f)
        peak = np.abs(a).max()
        start = max(0, int(np.argmax(np.abs(a) > 0.04 * peak)) - int(0.01 * SR))  # cut lead-in silence
        write(out / f"{f.stem}.wav", fade(a[start:] * (0.5 / peak)))
    write(out / "voice.wav", decode(audio / "voice.wav", "highpass=f=70", "aresample=48000",
                                    "acompressor=threshold=-20dB:ratio=3:attack=8:release=150", "volume=8.5dB",
                                    "alimiter=limit=0.82:attack=3:release=60:level=false"))
    return out


def audible(clips):
    """Clips that play: by priority, skipping any that would be a third effect at the same time."""
    kept = []
    for c in sorted((c for c in clips if not c.get("muted")), key=lambda c: (c["priority"], c["start"])):
        a, b = c["start"], c["start"] + c["length"]
        points = [a] + [k["start"] for k in kept if a < k["start"] < b]
        if all(sum(k["start"] <= p < k["start"] + k["length"] for k in kept) < MAX_AT_ONCE for p in points):
            kept.append(c)
    return kept


def mix():
    prepare()
    total = int(LENGTH * SR)
    result = np.zeros(total, np.float32)
    voice = decode(out / "voice.wav")[:total]
    result[:len(voice)] += voice
    clips = json.loads((audio / "timeline.json").read_text())["clips"]
    for c in audible(clips):
        s = decode(out / f"{c['sound']}.wav")[int(c["offset"] * SR):][:int(c["length"] * SR)]
        at = int(c["start"] * SR)
        s = fade(s, 0.005, 0.08)[:total - at]
        result[at:at + len(s)] += c["volume"] * s
    peak = np.abs(result).max()
    if peak > 0.97:
        result *= 0.97 / peak
    path = root / ".work" / "mix.wav"
    write(path, result)
    return path


if __name__ == "__main__":
    print(mix())
