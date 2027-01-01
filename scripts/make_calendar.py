#!/usr/bin/env python3
"""Calendar texture with a circled date and shaped Arabic text (PIL + raqm)."""
import pathlib, subprocess
from PIL import Image, ImageDraw, ImageFont

root = pathlib.Path(__file__).resolve().parents[1]
font_path = subprocess.check_output(["fc-match", "-f", "%{file}", "Noto Sans Arabic:bold"], text=True)
W, H = 600, 720
im = Image.new("RGB", (W, H), "#fffdf7")
d = ImageDraw.Draw(im)
d.rectangle([0, 0, W, 170], fill="#e5484d")
f = ImageFont.truetype(font_path, 74)
d.text((W / 2, 88), "خاصني نولّي فورمة", font=f, fill="white", anchor="mm", direction="rtl", language="ar")
num = ImageFont.truetype(font_path, 44)
for i in range(31):
    r, c = divmod(i + 3, 7)
    x, y = 60 + c * 80, 245 + r * 92
    d.text((x, y), str(i + 1), font=num, fill="#2b2f38", anchor="mm")
    if i + 1 == 15:
        for k in range(3):
            d.ellipse([x - 44 - k * 3, y - 40 + k * 2, x + 44 + k * 2, y + 42 - k], outline="#e5484d", width=6)
(root / ".work").mkdir(exist_ok=True)
im.save(root / ".work" / "calendar.png")
print(root / ".work" / "calendar.png")
