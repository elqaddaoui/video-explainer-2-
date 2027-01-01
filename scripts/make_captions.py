#!/usr/bin/env python3
"""Word-by-word captions drawn over the finished 1080x1920 frames.

captions.json: [[start, end, "text", [start time of each word]], ...]
Run directly to check the timings; assemble.py uses Captions().draw(frame, t).
"""
import json
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "assets" / "fonts" / "Cairo.ttf"
SIZE, STROKE, GAP, MAX_WIDTH, CENTRE_Y = 100, 10, 28, 940, 1450
WHITE, ACTIVE, INK = (255, 255, 255), (255, 222, 40), (10, 10, 14)


@lru_cache(maxsize=None)
def font():
    f = ImageFont.truetype(str(FONT), SIZE, layout_engine=ImageFont.Layout.RAQM)
    f.set_variation_by_name("Black")
    return f


@lru_cache(maxsize=None)
def word_image(word, active):
    """One shaped Arabic word with outline and soft shadow; all images share the same baseline."""
    f = font()
    left, _, right, _ = f.getbbox(word, direction="rtl", anchor="ls", stroke_width=STROKE)
    pad, ascent, descent = 20, int(SIZE * 1.25), int(SIZE * 0.75)
    size = (int(right - left) + 2 * pad, ascent + descent)
    at = (pad - left, ascent)
    shadow = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).text((at[0], at[1] + 8), word, font=f, fill=(0, 0, 0, 170), anchor="ls",
                                direction="rtl", stroke_width=STROKE, stroke_fill=(0, 0, 0, 170))
    shadow = shadow.filter(ImageFilter.GaussianBlur(7))
    ImageDraw.Draw(shadow).text(at, word, font=f, fill=ACTIVE if active else WHITE, anchor="ls",
                                direction="rtl", stroke_width=STROKE, stroke_fill=INK)
    return shadow, int(right - left), pad


class Captions:
    def __init__(self):
        self.cues = json.loads((ROOT / "captions.json").read_text(encoding="utf-8"))
        previous_end = 0
        for start, end, text, times in self.cues:
            if not previous_end <= start < end:
                raise SystemExit(f"Bad or overlapping timing: {start}-{end} {text}")
            if len(text.split()) != len(times):
                raise SystemExit(f"Need one start time per word: {text}")
            previous_end = end

    @lru_cache(maxsize=None)
    def block(self, index, active):
        """The whole cue with word `active` highlighted, on a transparent 1080x520 layer."""
        words = self.cues[index][2].split()
        parts = [word_image(w, i == active) for i, w in enumerate(words)]
        lines = [parts]
        if sum(p[1] + GAP for p in parts) - GAP > MAX_WIDTH:
            def cost(k):                          # balanced halves; prefer to keep a «quoted phrase» together
                widest = max(sum(p[1] + GAP for p in half) for half in (parts[:k], parts[k:]))
                return widest - (260 if words[k].startswith("«") else 0)
            k = min(range(1, len(parts)), key=cost)
            lines = [parts[:k], parts[k:]]
        layer = Image.new("RGBA", (1080, 520), (0, 0, 0, 0))
        line_height = int(SIZE * 1.4)
        top = 260 - line_height * len(lines) // 2 - int(SIZE * 0.35)
        for n, line in enumerate(lines):
            x = 540 + (sum(p[1] for p in line) + GAP * (len(line) - 1)) / 2   # right edge: Arabic reads leftwards
            for image, width, pad in line:
                layer.alpha_composite(image, (int(x - width - pad), top + n * line_height))
                x -= width + GAP
        return layer

    def draw(self, frame, t):
        for index, (start, end, _, times) in enumerate(self.cues):
            if start <= t < end:
                active = max([i for i, s in enumerate(times) if s <= t + 0.02], default=0)
                layer = self.block(index, active)
                k = min(1.0, (t - start + 1 / 24) / 0.16)           # quick pop when the line appears
                if k < 1:
                    s = 0.82 + 0.18 * (1 - (1 - k) ** 2) + 0.06 * (1 - k) * k * 4
                    layer = layer.resize((int(1080 * s), int(520 * s)), Image.LANCZOS)
                frame.alpha_composite(layer, (540 - layer.width // 2, CENTRE_Y - layer.height // 2))
                break
        return frame


if __name__ == "__main__":
    print(f"{len(Captions().cues)} cues ok")
