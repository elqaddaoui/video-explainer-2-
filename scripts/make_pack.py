#!/usr/bin/env python3
"""Desktop pack: baked .blend shots + soundtrack + caption images + one-click script.

Run after blender/bake.py has baked all 12 shots into .work/pack/shots:
  python3 scripts/make_pack.py          -> out/blender_pack.zip
"""
import json, shutil, subprocess, sys
from pathlib import Path

from PIL import Image

root = Path(__file__).resolve().parents[1]
work, pack = root / ".work", root / ".work" / "pack"
sys.path.insert(0, str(root / "scripts"))
from assemble import mix_audio
from make_captions import Captions, CENTRE_Y

FPS, TOTAL = 24, 480


def caption_images():
    d = pack / "captions"
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    captions, frames, seen = Captions(), {}, {}
    for f in range(TOTAL):
        canvas = captions.draw(Image.new("RGBA", (1080, 1920), (0, 0, 0, 0)), f / FPS)
        box = canvas.getbbox()
        if not box:
            continue
        part = canvas.crop(box)
        key = (box, part.tobytes())
        if key not in seen:
            seen[key] = f"c{len(seen):03d}.png"
            part.save(d / seen[key])
        frames[f] = [seen[key], box[0], box[1]]
    (d / "frames.json").write_text(json.dumps(frames))


def main():
    for n in range(1, 13):
        if not (pack / "shots" / f"s{n:02d}.blend").exists():
            sys.exit(f"shot {n} is not baked: run blender/bake.py")
    (pack / "audio").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(mix_audio(), pack / "audio" / "soundtrack.wav")
    caption_images()
    for f in (root / "desktop").iterdir():
        if f.is_file():
            shutil.copy(f, pack / f.name)
    shutil.copyfile(root / "assets" / "fonts" / "OFL.txt", pack / "OFL.txt")
    (root / "out").mkdir(exist_ok=True)
    target = root / "out" / "blender_pack.zip"
    target.unlink(missing_ok=True)
    subprocess.run(["zip", "-qr", str(target), ".", "-x", "frames/*", "out/*"], cwd=pack, check=True)
    print(target, f"{target.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
