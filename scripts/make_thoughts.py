#!/usr/bin/env python3
"""Thought bubbles with shaped Arabic text (PIL + raqm) for shot 2 -> .work/thought_N.png."""
import pathlib
from PIL import Image, ImageDraw, ImageFont

root = pathlib.Path(__file__).resolve().parents[1]
W, H = 900, 380
STYLES = [("#ffffff", "#14202b", "خاصني ننعس"), ("#ffe45c", "#14202b", "خاصني ننعس"),
          ("#ff9f1c", "#14202b", "خاصني ننعس!"), ("#ff3b47", "#ffffff", "خاصني ننعس!!")]

font = ImageFont.truetype(str(root / "assets" / "fonts" / "Cairo.ttf"), 132)
font.set_variation_by_name("Black")
(root / ".work").mkdir(exist_ok=True)
for i, (fill, ink, words) in enumerate(STYLES):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([12, 16, W - 4, H - 60], 140, fill=(0, 0, 0, 90))          # shadow
    d.rounded_rectangle([4, 4, W - 12, H - 72], 140, fill=fill)
    d.polygon([(250, H - 90), (370, H - 90), (230, H - 4)], fill=fill)             # tail
    d.text(((W - 8) / 2, (H - 68) / 2), words, font=font, fill=ink, anchor="mm", direction="rtl", language="ar")
    im.save(root / ".work" / f"thought_{i}.png")
print("thoughts ok")


# ---------------------------------------------------------------- drink labels (no brands)
def label(name, text, sub, bg, fg, stripe):
    w, h = 1600, 640
    im = Image.new("RGB", (w, h), bg)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 40, w, 62), fill=stripe)
    d.rectangle((0, h - 62, w, h - 40), fill=stripe)
    font = lambda size: _cairo(size)
    for cx in (w // 2, 0, w):          # front, and split across the back seam
        d.text((cx, 270), text, font=font(220), fill=fg, anchor="mm", direction="rtl")
        d.text((cx, 470), sub, font=font(80), fill=fg, anchor="mm", direction="rtl")
    im.save(root / ".work" / name)


def _cairo(size):
    f = ImageFont.truetype(str(root / "assets" / "fonts" / "Cairo.ttf"), size, layout_engine=ImageFont.Layout.RAQM)
    f.set_variation_by_name("Black")
    return f


label("label_soda.png", "مونادا", "سكر بزاف", (200, 22, 36), (255, 255, 255), (255, 196, 60))
label("label_water.png", "الما", "طبيعي", (245, 250, 255), (14, 100, 190), (60, 180, 245))
print("labels ok")


# ---------------------------------------------------------------- a generic short-video feed for the phone screen
def feed():
    w, h = 576, 1216
    top, bottom = (36, 24, 74), (232, 86, 112)
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        d.line((0, y, w, y), fill=tuple(int(a + (b - a) * y / h) for a, b in zip(top, bottom)))
    d.ellipse((140, 330, 436, 626), fill=(255, 196, 92))
    d.polygon([(250, 405), (250, 551), (372, 478)], fill=(255, 255, 255))
    for i, c in enumerate([(255, 70, 100), (255, 255, 255), (255, 255, 255)]):
        d.ellipse((470, 690 + i * 120, 544, 764 + i * 120), fill=c)
    d.ellipse((36, 990, 112, 1066), fill=(255, 255, 255))
    for i, n in enumerate((300, 390, 240)):
        d.rounded_rectangle((36, 1092 + i * 36, 36 + n, 1114 + i * 36), 11, fill=(255, 255, 255))
    d.rectangle((0, 1200, w * 0.6, 1216), fill=(255, 255, 255))
    d.text((w // 2, 100), "شوف كثر", font=_cairo(64), fill=(255, 255, 255), anchor="mm", direction="rtl")
    im.save(root / ".work" / "phone_feed.png")


feed()
