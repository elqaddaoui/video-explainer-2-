#!/usr/bin/env python3
"""Build out/captions.ass (1080x1920) from captions.json: [[start, end, text], ...]."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Noto Sans Arabic,112,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,6,3,5,40,40,0,-1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def stamp(seconds):
    cs = round(seconds * 100)
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def main():
    cues = json.loads((ROOT / "captions.json").read_text(encoding="utf-8"))
    previous_end = 0
    lines = []
    for start, end, text in cues:
        if not previous_end <= start < end:
            raise SystemExit(f"Bad or overlapping timing: {start}-{end} {text}")
        previous_end = end
        lines.append(f"Dialogue: 0,{stamp(start)},{stamp(end)},Cap,,0,0,0,,{{\\pos(540,1507)}}{text}")
    out = ROOT / "out" / "captions.ass"
    out.parent.mkdir(exist_ok=True)
    out.write_text(HEADER + "\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(lines)} cues -> {out}")


if __name__ == "__main__":
    main()
