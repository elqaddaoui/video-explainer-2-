Live 3D player
==============

Run it on your computer (needs Python 3 and Google Chrome or Microsoft Edge):
  Windows:      double-click start_windows.bat
  macOS/Linux:  open Terminal in this folder and run:  python3 serve.py
Then open http://localhost:8000. Opening index.html directly from the folder does not work.

Controls
  Quality         Ultra / High (default) / Smooth. Pick Smooth if playback stutters.
  Download video  Renders every frame at Ultra, 1080x1920, then saves an MP4. Keep the tab
                  visible until it finishes. Choose 24, 30 or 60 fps first.

  Sound timeline  Drag to move, drag edges to trim; select a clip to replace, mute, delete or
                  change volume. At most two effects play at once. Edits are kept in this browser.
  Captions        On/off and 5 styles.
  Vocals          On/off, variation and volume. No vocal tracks are included: add your own.
  The downloaded video uses your edits.

Use a computer with a graphics card for smooth playback.

Credits
  Brain, lungs and heart: Z-Anatomy (based on BodyParts3D, (c) The Database Center for Life
  Science), CC BY-SA 4.0. Credit it when you publish the video; share-alike applies to the
  adapted anatomy.
  Character, skin, hair, clothes, shoes: MakeHuman / MPFB (CC0).
  Textures, skies, furniture, props: Poly Haven (CC0).
  Sound effects: ElevenLabs.
  Font: Cairo (SIL OFL). Libraries: three.js, mp4-muxer (MIT).
