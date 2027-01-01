"""Render shots. Existing frames are skipped, so an interrupted render can simply be restarted.

  blender -b -P blender/render.py -- --shot 3                      full frames -> .work/frames/s03/
  blender -b -P blender/render.py -- --shot 3 --stills 4.0,5.0     previews    -> .work/stills/
  blender -b -P blender/render.py -- --textures                    pictures used inside the bubbles
"""
import bpy, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import shots

argv = sys.argv[sys.argv.index("--") + 1:]


def opt(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default


def settings(res, samples, shot=0):
    sc = bpy.context.scene
    # CPU-only machine: cheap sun shadow, no area-light shadows (the kitchen has no sun, so it keeps them)
    sc.eevee.shadow_ray_count, sc.eevee.shadow_step_count, sc.eevee.shadow_resolution_scale = 1, 2, 0.5
    if shot != 10:
        for o in sc.objects:
            if o.type == "LIGHT" and o.data.type == "AREA":
                o.data.use_shadow = False
    sc.render.resolution_x, sc.render.resolution_y = res, res * 16 // 9
    sc.eevee.taa_render_samples = samples


def render(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def still(shot, t, path, res, samples):
    update = shots.SHOTS[shot][2]()
    settings(res, samples, shot)
    update(t)
    render(path)


if "--textures" in argv:
    os.makedirs(shots.TEX, exist_ok=True)
    still(8, 11.02, os.path.join(shots.TEX, "studio.png"), 720, 8)
    still(6, 9.5, os.path.join(shots.TEX, "sleep.png"), 360, 8)
    shots.arm_still()
    settings(360, 8)
    render(os.path.join(shots.TEX, "arm.png"))
else:
    n = int(opt("--shot"))
    start, end, build = shots.SHOTS[n]
    update = build()
    stills = opt("--stills")
    settings(int(opt("--res", 360 if stills else 720)), int(opt("--samples", 4 if stills else 6)), n)
    if stills:
        d = os.path.join(WORK, "stills")
        jobs = [(float(x), os.path.join(d, f"s{n:02d}_{float(x):05.2f}.png")) for x in stills.split(",")]
    else:
        d = os.path.join(WORK, "frames", f"s{n:02d}")
        jobs = [(f / FPS, os.path.join(d, f"{f:04d}.png")) for f in range(round(start * FPS), round(end * FPS))]
    os.makedirs(d, exist_ok=True)
    for t, path in jobs:
        if not stills and os.path.exists(path):
            continue
        t0 = time.time()
        update(t)
        tmp = path[:-4] + ".tmp.png"
        render(tmp)
        os.replace(tmp, path)
        print(f"FRAME {n} {t:.3f} {time.time() - t0:.1f}s", flush=True)
