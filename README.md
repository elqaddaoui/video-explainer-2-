# Darija explainer: "دير براسك ناعس"

Vertical 9:16 explainer (20 s), built and animated entirely by script in Blender,
following the editing blueprint of the reference explainer.

- `docs/reference-breakdown.md`: what the reference does (shots, camera, transitions, captions, audio)
- `docs/storyboard.md`: the script mapped shot by shot, timed to the voiceover
- `blender/`: `common.py` (character, posing, camera), `props.py` (sets, bubbles, x-ray),
  `shots.py` (the 12 shots), `render.py`, `make_organs.py`
- `scripts/`: calendar texture, captions, music bed, render-all, final assembly
- `assets/audio/voice.wav`: voiceover

## Setup
1. [Blender 5.2 LTS](https://www.blender.org/download/), plus `ffmpeg` with libass, Python with
   Pillow (raqm) and NumPy, and the Noto Sans Arabic font.
2. In Blender, install the **MPFB 2** extension and its CC0 **MakeHuman system assets** pack.
3. Download `NervousSystem100.fbx`, `VisceralSystem100.fbx` and `CardioVascular41.fbx` from
   [Z-Anatomy](https://www.z-anatomy.com) into `.work/assets/`.

## Build
    python3 scripts/make_calendar.py
    blender -b -P blender/make_organs.py
    sh scripts/render_all.sh            # resumes if interrupted
    python3 scripts/assemble.py         # -> out/final.mp4

Preview single moments without a full render:

    blender -b -P blender/render.py -- --shot 4 --stills 6.9,7.3

Frames are EEVEE at 720x1280, 6 samples, 24 fps, upscaled to 1080x1920 (chosen so that it
renders on a 2-core CPU). On a GPU machine use `--res 1080 --samples 32` in `render_all.sh`
for a sharper master.

## Credits
- Brain, lungs and heart: **Z-Anatomy** (based on BodyParts3D, © The Database Center for Life
  Science), licensed **CC BY-SA 4.0**. Credit it when you publish the video; share-alike applies
  to the adapted anatomy.
- Character, skin, hair, shoes: MakeHuman / MPFB assets (CC0).
- Music bed: synthesized by `scripts/make_music.py`.

## Assets and build steps (current)

`scripts/render_all.sh` first downloads and generates what the scenes need, then renders all 12 shots:

- `scripts/fetch_assets.py` - Poly Haven textures, skies and furniture/props (CC0)
- `scripts/make_calendar.py`, `scripts/make_thoughts.py`, `scripts/make_outfits.py` - on-screen art, drink labels, phone screen, clothing colours

Then `python3 scripts/assemble.py` adds word-by-word captions (`captions.json`, one start time per word),
punch-ins, voiceover, music and synthesized effects (`scripts/make_sfx.py`) and writes `out/final.mp4`.

Credits: Poly Haven (CC0); MakeHuman / MPFB assets (CC0); Cairo font (SIL OFL, `assets/fonts/OFL.txt`);
Z-Anatomy organ models (CC BY-SA 4.0 - credit them and share alike when publishing).
