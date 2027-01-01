"""Export one baked shot for the browser player.

  blender -b .work/pack/shots/s03.blend -P blender/export_web.py -- 3

web/assets/s03.glb   meshes, skeletons and all transform animation
web/assets/s03.json  what glTF can't carry: camera, lights, materials, visibility, sky
web/assets/tex/      textures
"""
import bpy, json, math, os, re, shutil, sys
import numpy as np
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "web", "assets")
TEX = os.path.join(ASSETS, "tex")
N = int(sys.argv[sys.argv.index("--") + 1])
sc = bpy.context.scene
FRAMES = list(range(sc.frame_start, sc.frame_end + 1))
UP = Matrix.Rotation(-math.pi / 2, 4, "X")          # Blender Z-up -> glTF Y-up
os.makedirs(TEX, exist_ok=True)


def r(x, n=5):
    return round(float(x), n)


def vec(v, n=5):
    return [r(x, n) for x in v]


def yup(v):
    return [r(v[0]), r(v[2]), r(-v[1])]


# ------------------------------------------------------------ textures
def texture(img):
    """Web copy of a Blender image (EXR and very large files are converted); returns the file name."""
    src = bpy.path.abspath(img.filepath)
    if not os.path.isfile(src):
        return None
    base, ext = os.path.splitext(os.path.basename(src))
    ext = ext.lower()
    if ext in (".jpg", ".jpeg", ".png") and max(img.size) <= 2048:
        name = base + ext
        if not os.path.exists(os.path.join(TEX, name)):
            shutil.copyfile(src, os.path.join(TEX, name))
        return name
    name = base + ".png"
    dst = os.path.join(TEX, name)
    if not os.path.exists(dst):
        copy = img.copy()
        if max(copy.size) > 2048:
            k = 2048 / max(copy.size)
            copy.scale(int(copy.size[0] * k), int(copy.size[1] * k))
        else:
            len(copy.pixels) and copy.pixels[0]
        if copy.is_float:                                  # data maps (normal / rough) stored as EXR
            w, h = copy.size
            px = np.empty(w * h * 4, np.float32)
            img.pixels.foreach_get(px)
            out = bpy.data.images.new("conv", w, h, alpha=True)
            out.colorspace_settings.name = "Non-Color"
            out.pixels.foreach_set(np.clip(px, 0, 1))
            out.filepath_raw, out.file_format = dst, "PNG"
            out.save()
        else:
            copy.filepath_raw, copy.file_format = dst, "PNG"
            copy.save()
    return name


def upstream_images(socket, seen=None, channel=None):
    """[(image node, output name, separate-colour channel)] feeding a socket, plus multiply tints."""
    found, tint = [], [1.0, 1.0, 1.0]
    todo, seen = [(l, None) for l in socket.links], set()
    while todo:
        link, ch = todo.pop(0)
        node = link.from_node
        if node.type == "TEX_IMAGE":
            found.append((node, link.from_socket.name, ch))
            continue
        if node.name in seen:
            continue
        seen.add(node.name)
        if node.type == "SEPARATE_COLOR":
            ch = link.from_socket.name
        if node.type == "MIX" and node.data_type == "RGBA" and node.blend_type == "MULTIPLY":
            b = [s for s in node.inputs if s.name == "B" and s.type == "RGBA"][0]
            if not b.is_linked:
                tint = [t * v for t, v in zip(tint, b.default_value[:3])]
        for s in node.inputs:
            todo += [(l, ch) for l in s.links]
    return found, tint


def describe(m):
    """Blender material -> small description the player turns into a three.js material."""
    nt = m.node_tree
    nodes = list(nt.nodes)
    kinds = {n.type for n in nodes}
    out = next(n for n in nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
    bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
    images = [n for n in nodes if n.type == "TEX_IMAGE" and n.image]
    if not bsdf and "EMISSION" not in kinds:            # plant materials wrap their shader in a node group
        d = {"kind": "std", "color": [1, 1, 1], "rough": 0.8, "metal": 0.0, "emissive": [0, 0, 0], "emit": 0.0,
             "alpha": 1.0, "coat": 0.0, "doubleSided": True}
        for n in images:
            name = n.image.name.lower()
            for tag, key in (("_diff", "map"), ("_alpha", "alphaMap"), ("_nor", "normalMap"), ("_rough", "roughMap")):
                if tag in name:
                    d[key] = texture(n.image)
        return d
    if not bsdf:
        em = next(n for n in nodes if n.type == "EMISSION")
        color = vec(em.inputs["Color"].default_value[:3])
        strength = r(em.inputs["Strength"].default_value)
        if "LAYER_WEIGHT" in kinds:
            mr = next(n for n in nodes if n.type == "MAP_RANGE")
            return {"kind": "xray", "color": color, "base": r(mr.inputs["To Min"].default_value),
                    "rim": r(mr.inputs["To Max"].default_value)}
        if len(images) == 2:
            mask = next(n for n in images if "mask" in n.image.name.lower())
            pic = next(n for n in images if n != mask)
            mp = next(n for n in nodes if n.type == "MAPPING")
            return {"kind": "portal", "map": texture(pic.image), "mask": texture(mask.image),
                    "scale": r(mp.inputs["Scale"].default_value[0]), "offset": r(mp.inputs["Location"].default_value[0])}
        if images:
            return {"kind": "sticker", "map": texture(images[0].image),
                    "blend": "BSDF_TRANSPARENT" in kinds}
        mix = next((n for n in nodes if n.type == "MIX_SHADER"), None)
        return {"kind": "flat", "color": [r(c * strength) for c in color],
                "alpha": r(mix.inputs["Fac"].default_value) if mix else 1.0}
    if any(n.type == "TEX_IMAGE" and n.projection == "BOX" for n in nodes):
        mp = next(n for n in nodes if n.type == "MAPPING")
        maps = {re.search(r"_(diff|nor|rough)\.", n.image.filepath).group(1): texture(n.image) for n in images}
        scale = next((n for n in nodes if n.type == "VECT_MATH" and n.operation == "SCALE"), None)
        nm = next(n for n in nodes if n.type == "NORMAL_MAP")
        rough = bsdf.inputs["Roughness"]
        return {"kind": "triplanar", "maps": maps, "tile": r(1 / mp.inputs["Scale"].default_value[0]),
                "tint": vec(scale.inputs[0].default_value) if scale else None,
                "bump": r(nm.inputs["Strength"].default_value),
                "rough": None if rough.is_linked else r(rough.default_value)}
    inp = bsdf.inputs
    d = {"kind": "std", "color": vec(inp["Base Color"].default_value[:3]),
         "rough": r(inp["Roughness"].default_value), "metal": r(inp["Metallic"].default_value),
         "emissive": vec(inp["Emission Color"].default_value[:3]),
         "emit": r(inp["Emission Strength"].default_value), "alpha": r(inp["Alpha"].default_value),
         "coat": r(inp["Coat Weight"].default_value), "doubleSided": not m.use_backface_culling}
    if "TEX_NOISE" in kinds:
        ramp = next(n for n in nodes if n.type == "VALTORGB").color_ramp.elements
        d["color"] = vec([(a + b) / 2 for a, b in zip(ramp[0].color[:3], ramp[1].color[:3])])
    elif inp["Base Color"].is_linked:
        found, tint = upstream_images(inp["Base Color"])
        d["color"] = vec(tint)
        for node, _, _ in found:
            key = "ao" if re.search(r"(_ao|_ao_\w+)\.", node.image.name.lower()) else "map"
            d.setdefault(key, texture(node.image))
    for name, key in (("Roughness", "roughMap"), ("Metallic", "metalMap"), ("Normal", "normalMap"),
                      ("Emission Color", "emissiveMap")):
        if inp[name].is_linked:
            found, _ = upstream_images(inp[name])
            if name == "Normal":
                found = [f for f in found if "nor" in f[0].image.name.lower()] or []
            if found:
                node, _, ch = found[0]
                d[key] = texture(node.image)
                if ch:
                    d[key + "Channel"] = ch
                if name in ("Roughness", "Metallic"):
                    d["rough" if name == "Roughness" else "metal"] = 1.0
    if inp["Alpha"].is_linked:
        found, _ = upstream_images(inp["Alpha"])
        if found:
            node, output, _ = found[0]
            if output == "Alpha" and texture(node.image) == d.get("map"):
                d["cutout"] = True
            else:
                d["alphaMap"] = texture(node.image)
            d["alpha"] = 1.0
    attr = next((n for n in nodes if n.type == "ATTRIBUTE" and n.attribute_name == "restz"), None)
    if attr:                                           # the x-ray window drawn over skin / clothes
        d["window"] = window(nt)
    return d


def window(nt):
    ramps = [n for n in nt.nodes if n.type == "MAP_RANGE" and n.inputs["Value"].is_linked
             and n.inputs["Value"].links[0].from_node.type == "ATTRIBUTE"]
    lo = next(n for n in ramps if n.inputs["To Max"].default_value > n.inputs["To Min"].default_value)
    hi = next(n for n in ramps if n != lo)
    amt = next(n for n in nt.nodes if n.type == "MATH" and not n.inputs[1].is_linked)
    em = [n for n in nt.nodes if n.type == "EMISSION"][-1]
    return {"amount": r(amt.inputs[1].default_value), "color": vec(em.inputs["Color"].default_value[:3]),
            "lo": r((lo.inputs["From Min"].default_value + lo.inputs["From Max"].default_value) / 2),
            "hi": r((hi.inputs["From Min"].default_value + hi.inputs["From Max"].default_value) / 2)}


# ------------------------------------------------------------ sample every frame
cam = sc.camera
lights = [o for o in sc.objects if o.type == "LIGHT"]
meshes = [o for o in sc.objects if o.type in ("MESH", "FONT")]
mats = {}
for o in meshes:
    for s in o.material_slots:
        if s.material and s.material.use_nodes:
            mats[s.material.name] = s.material
camera = {"pos": [], "quat": [], "lens": [], "focus": []}
light_data = [{"type": o.data.type, "name": o.name, "color": vec(o.data.color), "shadow": o.data.use_shadow,
               "size": r(getattr(o.data, "size", 0)), "energy": [], "pos": [], "dir": []} for o in lights]
hidden = {o.name: [] for o in meshes}
series = {k: [] for k in mats}
for f in FRAMES:
    sc.frame_set(f)
    M = cam.matrix_world
    q = (UP @ M).to_quaternion()
    camera["pos"].append(yup(M.translation))
    camera["quat"].append([r(q.x, 6), r(q.y, 6), r(q.z, 6), r(q.w, 6)])
    camera["lens"].append(r(cam.data.lens, 3))
    camera["focus"].append(r(cam.data.dof.focus_distance, 3))
    for o, d in zip(lights, light_data):
        d["energy"].append(r(o.data.energy, 4))
        d["pos"].append(yup(o.matrix_world.translation))
        d["dir"].append(yup(o.matrix_world.to_quaternion() @ Vector((0, 0, -1))))
    for o in meshes:
        hidden[o.name].append(int(o.hide_render))
    for k, m in mats.items():
        nt = m.node_tree
        if any(n.type == "ATTRIBUTE" for n in nt.nodes):
            w = window(nt)
            series[k].append({"amount": w["amount"], "lo": w["lo"], "hi": w["hi"]})
            continue
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        mp = next((n for n in nt.nodes if n.type == "MAPPING"), None)
        if bsdf:
            series[k].append({"emit": r(bsdf.inputs["Emission Strength"].default_value, 4)})
        elif mp:
            series[k].append({"scale": r(mp.inputs["Scale"].default_value[0]),
                              "offset": r(mp.inputs["Location"].default_value[0])})
sc.frame_set(FRAMES[0])

materials = {k: describe(m) for k, m in mats.items()}
for k, values in series.items():
    if values and any(v != values[0] for v in values):
        materials[k]["anim"] = {p: [v[p] for v in values] for p in values[0] if any(v[p] != values[0][p] for v in values)}

# ------------------------------------------------------------ sky / ambient
world = sc.world.node_tree
bg = world.nodes["Background"]
env = next((n for n in world.nodes if n.type == "TEX_ENVIRONMENT"), None)
if env:
    yaw = next(n for n in world.nodes if n.type == "MAPPING").inputs["Rotation"].default_value[2]
    img = env.image
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    a = np.roll(px.reshape(h, w, 4), round(yaw / (2 * math.pi) * w), axis=1)   # bake the yaw into the pixels
    a = (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4
    small = bpy.data.images.new("sky", a.shape[1], a.shape[0], alpha=True, float_buffer=True)
    small.pixels.foreach_set(a.astype(np.float32).ravel())
    small.filepath_raw, small.file_format = os.path.join(TEX, f"sky_s{N:02d}.hdr"), "HDR"
    small.save()
    sky = {"hdr": f"sky_s{N:02d}.hdr", "strength": r(bg.inputs["Strength"].default_value)}
else:
    sky = {"color": vec(bg.inputs["Color"].default_value[:3]), "strength": r(bg.inputs["Strength"].default_value)}

info = {"first": FRAMES[0], "last": FRAMES[-1], "camera": camera,
        "fstop": r(cam.data.dof.aperture_fstop) if cam.data.dof.use_dof else None,
        "lights": light_data, "materials": materials, "sky": sky,
        "hidden": {k: v for k, v in hidden.items() if any(v)}}
with open(os.path.join(ASSETS, f"s{N:02d}.json"), "w") as fh:
    json.dump(info, fh, separators=(",", ":"))

# ------------------------------------------------------------ geometry + animation
for o in sc.objects:
    ad = o.animation_data
    if ad and ad.action:                                 # visibility keys would hide objects from the exporter
        for layer in ad.action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in [c for c in bag.fcurves if c.data_path.startswith("hide_")]:
                        bag.fcurves.remove(fc)
    o.hide_viewport = o.hide_render = False
fonts = [o for o in sc.objects if o.type == "FONT"]
if fonts:
    bpy.ops.object.select_all(action="DESELECT")
    for o in fonts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = fonts[0]
    bpy.ops.object.convert(target="MESH")
for o in sc.objects:
    if o.type != "MESH":
        continue
    me = o.data
    if me.shape_keys:                                    # freeze the body shape so modifiers can be applied
        kb = me.shape_keys.key_blocks
        base = np.array([d.co for d in kb[0].data], np.float32)
        co = base.copy()
        for k in kb[1:]:
            if k.value:
                co += (np.array([d.co for d in k.data], np.float32) - base) * k.value
        o.shape_key_clear()
        me.vertices.foreach_set("co", co.ravel())
    if "restz" in me.attributes:
        values = np.empty(len(me.vertices), np.float32)
        me.attributes["restz"].data.foreach_get("value", values)
        me.attributes.new("_RESTZ", "FLOAT", "POINT").data.foreach_set("value", values)
    for md in o.modifiers:
        if md.type == "SUBSURF":
            md.levels = md.render_levels
for m in bpy.data.materials:                             # the player builds materials from the JSON
    if m.use_nodes:
        m.surface_render_method = "DITHERED"
bpy.ops.export_scene.gltf(
    filepath=os.path.join(ASSETS, f"s{N:02d}.glb"), export_format="GLB", export_materials="EXPORT",
    export_image_format="NONE", export_apply=True, export_yup=True, export_attributes=True,
    export_cameras=False, export_lights=False, export_animations=True, export_animation_mode="SCENE",
    export_force_sampling=True, export_anim_slide_to_zero=False, export_morph=False, export_extras=False)
print(f"EXPORTED shot {N}: {os.path.getsize(os.path.join(ASSETS, f's{N:02d}.glb')) / 1e6:.1f} MB")
