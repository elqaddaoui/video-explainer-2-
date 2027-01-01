# Darija explainer: "دير براسك ناعس"

Vertical 9:16 explainer, about 29 s, adapted from the style of "The Effort Paradox".

- `docs/reference-breakdown.md`: what the reference video does (shots, camera, transitions, captions, audio)
- `docs/storyboard.md`: your script mapped shot by shot
- `captions.json` + `scripts/make_captions.py`: Darija captions with correct Arabic shaping

## Stack

**Blender, not Three.js.** The reference is lit, semi-realistic character animation with cloth,
anatomy cutaways and motion blur. Blender has these built in; in Three.js you would rebuild them.

| Job | Tool |
|---|---|
| 3D, animation, render | Blender 5.2 LTS, EEVEE, 1080x1920, 30 fps |
| Character | MPFB 2 (MakeHuman extension) |
| Body motion | Mixamo (walk, jog, sit, curl); hand-key the bed poses |
| Brain, lungs, heart | Z-Anatomy (CC BY-SA 4.0: credit it, share-alike applies) |
| Textures, skies | Poly Haven |
| Voice | Your own recording (most natural Darija), or an ElevenLabs Darija voice |
| Captions, transitions, mix | ffmpeg + libass |

Rendering needs a machine with a GPU.

### Faster alternative: AI image-to-video
Make one character sheet and a keyframe per shot, animate each with an image-to-video model,
then assemble with ffmpeg. Much less work than Blender, but less exact camera control and
the character can drift between shots.

## Blender build order
1. Record the voiceover first. Every timing follows it.
2. Block all shots with a mannequin and cameras; render a playblast against the audio.
3. Build 4 sets only: bedroom, cyan studio, fridge, park/finish.
4. One character, 3 outfits. No lip sync: the narrator talks, the character does not.
5. Thought bubble: render the inner scene to an image sequence, put it on a plane with an
   animated noisy cloud mask, then fly the camera into it.
6. X-ray: animate a mask that fades the face material to reveal the organ mesh.
7. Render clean frames (no captions), then add captions and audio in ffmpeg.

Arabic inside the 3D scene (calendar) must be a pre-rendered PNG texture, not a Blender text object.

## Captions
    python3 scripts/make_captions.py
    ffmpeg -i render.mp4 -i voice.wav -i music.mp3 -filter_complex \
      "[0:v]ass=out/captions.ass[v];[2:a]volume=0.15[m];[1:a][m]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14[a]" \
      -map "[v]" -map "[a]" -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac -ar 48000 -shortest out/final.mp4

Needs the Noto Sans Arabic font. Timings in `captions.json` are estimates until the voice exists.
