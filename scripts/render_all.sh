#!/bin/sh
# Render every shot. Safe to re-run: finished frames are skipped.
# BLENDER=/path/to/blender scripts/render_all.sh
cd "$(dirname "$0")/.." || exit 1
BLENDER=${BLENDER:-blender}
[ -x .work/run.sh ] && RUN=".work/run.sh" || RUN="$BLENDER -b --python-exit-code 1 -P"
[ -f .work/tex/arm.png ] || $RUN blender/render.py -- --textures || exit 1
for n in 1 2 3 4 5 6 7 8 9 10 11 12; do
  $RUN blender/render.py -- --shot "$n" || echo "SHOT $n FAILED"
done
echo ALLDONE
