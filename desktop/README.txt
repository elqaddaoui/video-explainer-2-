Render the video on your computer
=================================

1. Install Blender 5.2 LTS or newer (https://www.blender.org/download/). Nothing else is needed.
2. Unzip this folder.
3. Windows: double-click render_windows.bat
   macOS:   open Terminal in this folder and run:  sh render_mac_linux.sh
   Linux:   sh render_mac_linux.sh
4. The result is out/final.mp4 (1080x1920, 24 fps, with sound and captions).

Test first (a few minutes):   render_windows.bat --draft      or  sh render_mac_linux.sh --draft
More realistic (much slower): render_windows.bat --cycles     or  sh render_mac_linux.sh --cycles

Rendering needs a graphics card to be fast. It can be stopped and started again; finished frames are kept.
If you change a shot, delete its folder in frames/ and run again.

Editing: open shots/s01.blend ... s12.blend in Blender. Every frame is already keyframed
(characters, camera, lights, props). Rendering a shot from inside Blender gives the picture only;
captions, transitions and sound are added by make_video.py.
