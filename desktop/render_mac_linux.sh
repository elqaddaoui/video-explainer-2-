#!/bin/sh
cd "$(dirname "$0")" || exit 1
if [ -z "$BLENDER" ]; then
  BLENDER=blender
  [ -x /Applications/Blender.app/Contents/MacOS/Blender ] && BLENDER=/Applications/Blender.app/Contents/MacOS/Blender
fi
"$BLENDER" -b --factory-startup -P make_video.py -- "$@"
