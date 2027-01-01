#!/usr/bin/env python3
"""Rendered shots + captions + voice + music -> out/final.mp4 (1080x1920, 24 fps).

Transitions that need two shots or extra blur are made here: the whip into shot 2
and the cross-dissolve from shot 9 to shot 10.
"""
import pathlib, shutil, subprocess, sys
import numpy as np
from PIL import Image

root = pathlib.Path(__file__).resolve().parents[1]
work, out = root / ".work", root / "out"
FPS, TOTAL = 24, 480
STARTS = {1: 0.0, 2: 2.50, 3: 3.72, 4: 5.24, 5: 7.52, 6: 8.70, 7: 9.78, 8: 11.02, 9: 12.96,
          10: 14.52, 11: 15.80, 12: 17.46}
ENDS = {n: STARTS.get(n + 1, TOTAL / FPS) for n in STARTS}
ENDS[9] = 14.80  # overlaps shot 10 for the dissolve
# frame -> horizontal blur length in pixels (of the 720-wide render)
WHIP = {56: 14, 57: 34, 58: 60, 59: 90, 60: 80, 61: 44, 62: 16}


def path(shot, f):
    return work / "frames" / f"s{shot:02d}" / f"{f:04d}.png"


def load(shot, f):
    return np.asarray(Image.open(path(shot, f)).convert("RGB"), np.float32)


def blur_x(a, k):
    pad = np.pad(a, ((0, 0), (k // 2 + 1, k // 2), (0, 0)), mode="edge")
    c = np.cumsum(pad, axis=1)
    return ((c[:, k:] - c[:, :-k]) / k)[:, :a.shape[1]]


def main():
    ranges = {n: range(round(STARTS[n] * FPS), round(ENDS[n] * FPS)) for n in STARTS}
    missing = [str(path(n, f)) for n, r in ranges.items() for f in r if not path(n, f).exists()]
    if missing:
        sys.exit(f"{len(missing)} frames missing, first: {missing[0]}")
    seq = work / "seq"
    shutil.rmtree(seq, ignore_errors=True)
    seq.mkdir(parents=True)
    for f in range(TOTAL):
        shots = [n for n, r in ranges.items() if f in r]
        dst = seq / f"{f:04d}.png"
        if len(shots) == 1 and f not in WHIP:
            dst.symlink_to(path(shots[0], f))
            continue
        a = load(shots[0], f)
        if len(shots) == 2:
            r = ranges[shots[0]].stop - ranges[shots[1]].start
            w = (f - ranges[shots[1]].start + 1) / (r + 1)
            a = a * (1 - w) + load(shots[1], f) * w
        if f in WHIP:
            a = blur_x(a, WHIP[f])
        Image.fromarray(a.clip(0, 255).astype(np.uint8)).save(dst)

    subprocess.run([sys.executable, str(root / "scripts" / "make_captions.py")], check=True)
    subprocess.run([sys.executable, str(root / "scripts" / "make_music.py")], check=True)
    out.mkdir(exist_ok=True)
    length = TOTAL / FPS
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(seq / "%04d.png"),
        "-i", str(root / "assets" / "audio" / "voice.wav"), "-i", str(work / "music.wav"),
        "-filter_complex",
        "[0:v]scale=1080:1920:flags=lanczos,unsharp=5:5:0.4,ass=out/captions.ass[v];"
        "[1:a]aresample=48000,apad[vo];[2:a]volume=0.13[m];"
        "[vo][m]amix=inputs=2:duration=shortest:normalize=0,loudnorm=I=-14:TP=-1.5[a]",
        "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "slow", "-crf", "19",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", str(length),
        "-movflags", "+faststart", "out/final.mp4"], check=True, cwd=root)
    print(out / "final.mp4")


if __name__ == "__main__":
    main()
