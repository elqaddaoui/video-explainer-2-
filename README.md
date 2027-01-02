# Darija explainer: "دير براسك ناعس"

Vertical 9:16 explainer (20 s), built and animated entirely by script in Blender,
following the editing blueprint of the reference explainer.

- `docs/reference-breakdown.md`: what the reference does (shots, camera, transitions, captions, audio)
- `docs/storyboard.md`: the script mapped shot by shot, timed to the voiceover
- `blender/`: `common.py` (character, posing, camera), `props.py` (sets, bubbles, x-ray),
  `shots.py` (the 12 shots), `render.py`, `make_organs.py`
- `scripts/`: asset download, on-screen art, captions, soundtrack, render-all, final assembly
- `assets/audio/voice.wav`: voiceover

## Setup
1. [Blender 5.2 LTS](https://www.blender.org/download/), `ffmpeg`, Python with Pillow (built with raqm,
   for Arabic shaping) and NumPy.
2. In Blender, install the **MPFB 2** extension and its CC0 **MakeHuman system assets** pack.
3. Download `NervousSystem100.fbx`, `VisceralSystem100.fbx` and `CardioVascular41.fbx` from
   [Z-Anatomy](https://www.z-anatomy.com) into `.work/assets/`.

## Build
    blender -b -P blender/make_organs.py
    sh scripts/render_all.sh            # assets + all 12 shots; resumes if interrupted
    python3 scripts/assemble.py         # -> out/final.mp4

`render_all.sh` first runs `fetch_assets.py` (Poly Haven textures, skies, furniture and props) and
`make_calendar.py`, `make_thoughts.py`, `make_outfits.py` (on-screen art, drink labels, phone screen,
clothing colours). `assemble.py` adds word-by-word captions (`captions.json`, one start time per word),
punch-ins, voiceover and the sound effects on `assets/audio/timeline.json` (`scripts/sound.py`; no music).

Finished frames are skipped, so after changing a scene delete `.work/frames/sNN/` for that shot.

Preview single moments without a full render:

    blender -b -P blender/render.py -- --shot 4 --stills 6.9,7.3

Frames are EEVEE at 900x1600, 6 samples, 24 fps, upscaled to 1080x1920 (chosen so that it renders on
a 2-core CPU). On a GPU machine use `--res 1080 --samples 32` in `render_all.sh` for a sharper master.

## Render on a desktop computer
    python3 scripts/make_pack.py        # -> out/blender_pack.zip

The pack holds the 12 shots as keyframed `.blend` files with their textures. Unzip it and run
`render_windows.bat` or `sh render_mac_linux.sh`; only Blender is needed (see `desktop/README.txt`).
The shots are baked first with `blender -b -P blender/bake.py -- N` (N = 1..12).

## Browser player
    npm install
    python3 scripts/build_web.py        # from the baked shots -> web/assets, out/web_player.zip
    python3 web/serve.py                # http://localhost:8000

Real-time three.js playback of the same models and animation, with a "Download video" button (MP4,
1080x1920, rendered in the browser; use Chrome or Edge), a sound-effect timeline editor, captions on/off
with five styles, and a vocal-background control (put vocal tracks in `assets/audio/beds/` or add them in the page). `--no-export` redoes only the sound,
captions, libraries and zip. Lighting, shadows and the x-ray effect are approximations of the
Blender render, and there is no ambient occlusion.

## Credits
- Brain, lungs and heart: **Z-Anatomy** (based on BodyParts3D, (c) The Database Center for Life
  Science), licensed **CC BY-SA 4.0**. Credit it when you publish the video; share-alike applies
  to the adapted anatomy.
- Character, skin, hair, clothes, shoes: MakeHuman / MPFB assets (CC0).
- Textures, skies, furniture and props: Poly Haven (CC0).
- Caption font: Cairo (SIL OFL, `assets/fonts/OFL.txt`).
- Sound effects: generated with ElevenLabs (`assets/audio/sfx/`). No music.
