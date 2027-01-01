"""Turn one scripted shot into a plain, self-contained .blend: every frame is keyframed and
the images sit next to it, so it opens and renders in Blender without scripts or add-ons.

  blender -b -P blender/bake.py -- 3        -> .work/pack/shots/s03.blend + textures/
"""
import bpy, os, re, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import shots

PACK = os.path.join(WORK, "pack")
TEX = os.path.join(PACK, "shots", "textures")


def plain(v):
    return v if isinstance(v, (int, float, bool, str)) else tuple(v)


def channels():
    """(key, owner, property) for everything a shot's update() is able to change."""
    sc = bpy.context.scene
    for o in sc.objects:
        rot = "rotation_quaternion" if o.rotation_mode == "QUATERNION" else "rotation_euler"
        for p in ("location", rot, "scale", "hide_render"):
            yield (o.name, p), o, p
        if o.type == "ARMATURE":
            for b in o.pose.bones:
                for p in ("location", "rotation_quaternion"):
                    yield (o.name, b.name, p), b, p
        elif o.type == "LIGHT":
            yield (o.name, "energy"), o.data, "energy"
        elif o.type == "CAMERA":
            yield (o.name, "lens"), o.data, "lens"
            yield (o.name, "focus"), o.data.dof, "focus_distance"
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        for p in ("surface_render_method", "use_backface_culling", "use_transparency_overlap"):
            yield (m.name, p), m, p
        for n in m.node_tree.nodes:
            for i, s in enumerate(n.inputs):
                if not s.is_linked and hasattr(s, "default_value"):
                    yield (m.name, n.name, i), s, "default_value"


def bake(n):
    start, end, build = shots.SHOTS[n]
    update = build()
    first, last = round(start * FPS), round(end * FPS) - 1
    frames = range(first, last + 1)
    chans = list(channels())
    log = {k: [] for k, _, _ in chans}
    for f in frames:
        update(f / FPS)
        for k, owner, prop in chans:
            log[k].append(plain(getattr(owner, prop)))
    moving = [c for c in chans if any(v != log[c[0]][0] for v in log[c[0]])]
    for i, f in enumerate(frames):
        for k, owner, prop in moving:
            setattr(owner, prop, log[k][i])
            owner.keyframe_insert(prop, frame=f)
            if prop == "hide_render":                      # so the viewport preview matches the render
                owner.hide_viewport = log[k][i]
                owner.keyframe_insert("hide_viewport", frame=f)
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = first, last
    sc.frame_set(first)
    print(f"BAKED shot {n}: frames {first}-{last}, {len(moving)} animated channels")


def localise_images():
    """Copy (or write out) every used image next to the .blend and point at it relatively."""
    os.makedirs(TEX, exist_ok=True)
    bpy.data.orphans_purge(do_recursive=True)
    for img in list(bpy.data.images):
        if img.source not in ("FILE", "GENERATED") or not img.users:
            continue
        src = bpy.path.abspath(img.filepath) if img.filepath else ""
        if img.source == "FILE" and os.path.isfile(src):
            name = os.path.basename(src)
            dst = os.path.join(TEX, name)
            if os.path.exists(dst) and os.path.getsize(dst) != os.path.getsize(src):
                name = os.path.basename(os.path.dirname(src)) + "_" + name
                dst = os.path.join(TEX, name)
            shutil.copyfile(src, dst)
        else:
            if img.source == "FILE" and not img.packed_file:   # a downloaded model names a file it doesn't ship
                print("SKIPPED missing image", img.name)
                continue
            hdr = img.is_float
            name = f"{re.sub(r'[^A-Za-z0-9]+', '_', img.name)}_s{SHOT:02d}" + (".hdr" if hdr else ".png")
            img.filepath_raw = os.path.join(TEX, name)
            img.file_format = "HDR" if hdr else "PNG"
            img.save()
            img.source = "FILE"
        img.filepath = "//textures/" + name


if __name__ == "__main__":
    SHOT = int(sys.argv[sys.argv.index("--") + 1])
    bake(SHOT)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
    sc.render.resolution_percentage = 100
    sc.eevee.taa_render_samples = 64
    sc.render.filepath = f"//../frames/s{SHOT:02d}/"
    sc.render.image_settings.file_format = "PNG"
    for o in sc.objects:
        if o.type == "CAMERA":
            sc.camera = o
    localise_images()
    os.makedirs(os.path.join(PACK, "shots"), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(PACK, "shots", f"s{SHOT:02d}.blend"), compress=True,
                                relative_remap=False)
