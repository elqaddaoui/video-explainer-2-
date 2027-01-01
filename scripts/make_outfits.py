#!/usr/bin/env python3
"""Recolour MakeHuman's CC0 tee-and-trousers texture (and remove its logo) -> .work/outfit_*.png."""
import pathlib
import numpy as np
from PIL import Image, ImageFilter

root = pathlib.Path(__file__).resolve().parents[1]
work = root / ".work"
src = next(work.glob("buser/**/male_casualsuit06/male_casualsuit06_diffuse.png"))
SPLIT = 0.434                     # the shirt is above this fraction of the texture, trousers below
LOGOS = [(200, 112, 300, 170), (452, 132, 645, 196), (745, 150, 782, 192)]  # boxes on a 1024 grid
STYLES = {  # shirt, trousers
    "home": ((226, 222, 212), (58, 66, 84)),
    "sport": ((255, 100, 52), (34, 36, 44)),
    "sitter": ((110, 112, 128), (70, 84, 112)),
}

a = np.asarray(Image.open(src).convert("RGB").resize((2048, 2048)), np.float32).copy()
for x0, y0, x1, y1 in LOGOS:                       # fill each logo by blending its left and right edges
    x0, y0, x1, y1 = x0 * 2, y0 * 2, x1 * 2, y1 * 2
    w = np.linspace(0, 1, x1 - x0)[None, :, None]
    a[y0:y1, x0:x1] = a[y0:y1, x0 - 6:x0].mean(1, keepdims=True) * (1 - w) + a[y0:y1, x1:x1 + 6].mean(1, keepdims=True) * w
lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
cut = int(2048 * SPLIT)
top = np.clip(lum[:cut] / np.percentile(lum[:cut], 60), 0, 1.12)
bottom = np.clip((lum[cut:] / np.median(lum[cut:]) - 1) * 0.35 + 1, 0.6, 1.35)
for name, (shirt, trousers) in STYLES.items():
    out = np.empty_like(a)
    out[:cut] = top[..., None] * np.array(shirt, np.float32)
    out[cut:] = bottom[..., None] * np.array(trousers, np.float32)
    Image.fromarray(out.clip(0, 255).astype(np.uint8)).save(work / f"outfit_{name}.png")
print("outfits ok")
