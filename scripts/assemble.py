#!/usr/bin/env python3
"""Rendered shots + captions + voice + music + effects -> out/final.mp4 (1080x1920, 24 fps).

Transitions that need two shots or extra blur are made here: the whip into shot 2
and the cross-dissolve from shot 9 to shot 10.
"""
import pathlib, shutil, subprocess, sys
import numpy as np
from PIL import Image, ImageFilter

root = pathlib.Path(__file__).resolve().parents[1]
work, out = root / ".work", root / "out"
FPS, TOTAL = 24, 480
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from make_captions import Captions
STARTS = {1: 0.0, 2: 2.50, 3: 3.72, 4: 5.24, 5: 7.52, 6: 8.70, 7: 9.78, 8: 11.02, 9: 12.96,
          10: 14.52, 11: 15.80, 12: 17.46}
ENDS = {n: STARTS.get(n + 1, TOTAL / FPS) for n in STARTS}
ENDS[9] = 14.80  # overlaps shot 10 for the dissolve
# frame -> horizontal blur length in pixels (of the 900-wide render)
WHIP = {56: 18, 57: 42, 58: 76, 59: 112, 60: 100, 61: 56, 62: 20}
# punch-ins: (time, extra zoom, seconds to settle)
PUNCH = [(s, 0.07, 0.30) for s in (3.72, 5.24, 7.52, 8.70, 9.78, 11.02, 12.96, 15.80, 17.46)]
PUNCH += [(t, 0.05, 0.40) for t in (3.02, 4.45, 12.30, 13.95, 15.22, 18.92)]


def finish(a, t, captions):
    """Punch-in, brighten the night shots, sharpen, draw captions -> 1080x1920."""
    im = Image.fromarray(a.clip(0, 255).astype(np.uint8))
    zoom = 1.0 + sum(z * (1 - (t - s) / d) ** 2 for s, z, d in PUNCH if s <= t < s + d)
    w, h = im.size
    cw, ch = w / zoom, h / zoom
    left, top = (w - cw) / 2, (h - ch) * 0.45
    im = im.resize((1080, 1920), Image.LANCZOS, box=(left, top, left + cw, top + ch))
    if t < 11.02:
        im = im.point([round(255 * (v / 255) ** (1 / 1.12)) for v in range(256)] * 3)
    im = im.filter(ImageFilter.UnsharpMask(radius=1.6, percent=55, threshold=2))
    return captions.draw(im.convert("RGBA"), t).convert("RGB")


def path(shot, f):
    return work / "frames" / f"s{shot:02d}" / f"{f:04d}.png"


def load(shot, f):
    return np.asarray(Image.open(path(shot, f)).convert("RGB"), np.float32)


def blur_x(a, k):
    pad = np.pad(a, ((0, 0), (k // 2 + 1, k // 2), (0, 0)), mode="edge")
    c = np.cumsum(pad, axis=1)
    return ((c[:, k:] - c[:, :-k]) / k)[:, :a.shape[1]]


def check_audio(path, length):
    """Fails the build if the decoded soundtrack is shorter than the video."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "8000",
                          "-f", "s16le", "-"], check=True, capture_output=True).stdout
    got = len(raw) / 16000
    if got < length - 0.1:
        sys.exit(f"audio is incomplete: {got:.2f} s of {length:.2f} s")


def mix_audio():
    """Voice + music + effects -> .work/mix.wav"""
    length = TOTAL / FPS
    subprocess.run([sys.executable, str(root / "scripts" / "make_sfx.py")], check=True)
    subprocess.run([sys.executable, str(root / "scripts" / "make_music.py")], check=True)
    # The soundtrack is mixed in its own pass: mixing it inside the video encode
    # silently lost about 9 s of audio.
    voice = str(root / "assets" / "audio" / "voice.wav")
    mix = str(work / "mix.wav")
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", voice, "-i", str(work / "music.wav"), "-i", str(work / "sfx.wav"),
        "-filter_complex",
        "[0:a]highpass=f=70,aresample=48000,acompressor=threshold=-20dB:ratio=3:attack=8:release=150,apad[vo];"
        "[1:a]aresample=48000,volume=0.13[m];"
        "[2:a]aresample=48000,volume=0.16[fx];"
        "[vo][m][fx]amix=inputs=3:duration=shortest:normalize=0,volume=8.5dB,"
        "alimiter=limit=0.82:attack=3:release=60:level=false[a]",
        "-map", "[a]", "-t", str(length), "-ar", "48000", "-ac", "2", mix], check=True, cwd=root)
    return work / "mix.wav"


def main():
    ranges = {n: range(round(STARTS[n] * FPS), round(ENDS[n] * FPS)) for n in STARTS}
    missing = [str(path(n, f)) for n, r in ranges.items() for f in r if not path(n, f).exists()]
    if missing:
        sys.exit(f"{len(missing)} frames missing, first: {missing[0]}")
    seq = work / "seq"
    shutil.rmtree(seq, ignore_errors=True)
    seq.mkdir(parents=True)
    captions = Captions()
    for f in range(TOTAL):
        shots = [n for n, r in ranges.items() if f in r]
        dst = seq / f"{f:04d}.png"
        a = load(shots[0], f)
        if len(shots) == 2:
            r = ranges[shots[0]].stop - ranges[shots[1]].start
            w = (f - ranges[shots[1]].start + 1) / (r + 1)
            a = a * (1 - w) + load(shots[1], f) * w
        if f in WHIP:
            a = blur_x(a, WHIP[f])
        finish(a, f / FPS, captions).save(dst, compress_level=1)

    out.mkdir(exist_ok=True)
    length = TOTAL / FPS
    mix = str(mix_audio())
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(seq / "%04d.png"),
        "-i", mix,
        "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "17",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", str(length),
        "-movflags", "+faststart", "out/final.mp4"], check=True, cwd=root)
    check_audio(out / "final.mp4", length)
    print(out / "final.mp4")


if __name__ == "__main__":
    main()
