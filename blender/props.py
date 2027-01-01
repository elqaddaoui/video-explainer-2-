"""Sets, props, thought bubbles, icons and x-ray organs."""
import bmesh
import bpy, math, os, random
import numpy as np
from mathutils import Vector, Matrix
from common import *


# ------------------------------------------------------------ materials
def flat(color, strength=1.0, alpha=1.0):
    """Unlit colour (exact on screen with the Standard view transform)."""
    m = bpy.data.materials.new("flat")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*lin(color), 1)
    e.inputs["Strength"].default_value = strength
    out = nt.nodes["Material Output"]
    if alpha < 1:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mx = nt.nodes.new("ShaderNodeMixShader")
        mx.inputs["Fac"].default_value = alpha
        nt.links.new(tr.outputs[0], mx.inputs[1])
        nt.links.new(e.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], out.inputs["Surface"])
        m.surface_render_method = "BLENDED"
    else:
        nt.links.new(e.outputs[0], out.inputs["Surface"])
    return m


def xray_mat(color="#35d6ff", base=0.05, rim=0.75):
    m = bpy.data.materials.new("xray")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.25
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = base
    mr.inputs["To Max"].default_value = rim
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*lin(color), 1)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lw.outputs["Facing"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], mx.inputs["Fac"])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(e.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    m.surface_render_method = "BLENDED"
    m.use_backface_culling = True
    return m


def img_mat(path, emit=True):
    m = flat("#ffffff") if emit else mat("#ffffff", 0.6)
    nt = m.node_tree
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(path)
    t.extension = "EXTEND"
    n = nt.nodes["Emission"] if emit else nt.nodes["Principled BSDF"]
    nt.links.new(t.outputs["Color"], n.inputs["Color" if emit else "Base Color"])
    return m


def quad(w, h, material, loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    """UV-mapped rectangle in the XY plane."""
    me = bpy.data.meshes.new("quad")
    me.from_pydata([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for i, c in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv.data[i].uv = c
    me.materials.append(material)
    o = bpy.data.objects.new("quad", me)
    bpy.context.scene.collection.objects.link(o)
    o.location, o.rotation_euler, o.parent = loc, rot, parent
    return o


def text(body, size, material, loc=(0, 0, 0), rot=(0, 0, 0), parent=None, extrude=0.004):
    c = bpy.data.curves.new("t", "FONT")
    c.body, c.size, c.extrude = body, size, extrude
    c.align_x, c.align_y = "CENTER", "CENTER"
    c.offset = size * 0.02
    c.materials.append(material)
    o = bpy.data.objects.new("t", c)
    bpy.context.scene.collection.objects.link(o)
    o.location, o.rotation_euler, o.parent = loc, rot, parent
    return o


# ------------------------------------------------------------ screen anchored things
def frame_size(cam, d):
    h = d * 36 / cam.data.lens
    return h * 9 / 16, h


def to_screen(o, cam, sx, sy, d, s=1.0):
    """Place o (built in its XY plane) at screen position sx, sy (-0.5..0.5), distance d."""
    w, h = frame_size(cam, d)
    q = cam.rotation_quaternion
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = q
    o.location = Vector(cam.location) + q @ Vector((sx * w, sy * h, -d))
    k = s * w  # unit = one screen width
    o.scale = (k, k, k)


def visible(root, on):
    for o in [root, *root.children_recursive]:
        o.hide_render = not on


# ------------------------------------------------------------ icons (unit ~1 wide)
def poly(points, material, parent=None, z=0.0):
    me = bpy.data.meshes.new("poly")
    me.from_pydata([(x, y, z) for x, y in points], [], [list(range(len(points)))])
    me.materials.append(material)
    o = bpy.data.objects.new("poly", me)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    return o


def disc(r, material, parent, x=0, y=0, z=0.0, n=48):
    return poly([(x + r * math.cos(a), y + r * math.sin(a)) for a in (2 * math.pi * i / n for i in range(n))],
                material, parent, z)


def moon_icon():
    e = empty(name="moon")
    outer = [(0.5 * math.cos(a), 0.5 * math.sin(a)) for a in (math.radians(55 + i * 250 / 40) for i in range(41))]
    p0, p1 = Vector((*outer[-1], 0)), Vector((*outer[0], 0))
    inner = []
    for i in range(1, 30):
        u = i / 30
        p = p0.lerp(p1, u)
        inner.append((p.x - 0.36 * math.sin(math.pi * u), p.y))
    poly(outer + inner, flat("#ffe9a6"), e)
    return e


def zzz_icon(crossed=True):
    e = empty(name="zzz")
    white = flat("#ffffff")
    for ch, x, y, s in (("z", -0.28, -0.22, 0.4), ("z", 0.0, 0.0, 0.55), ("Z", 0.32, 0.25, 0.72)):
        text(ch, s, white, (x, y, 0), parent=e)
    if crossed:
        red = flat("#ff4157")
        for a in (45, -45):
            b = box((1.05, 0.08, 0.01), (0, 0, 0.03), red, bevel=0, rot=(0, 0, math.radians(a)), parent=e)
    return e


def clock_icon(label, color="#ffffff"):
    e = empty(name="clock")
    w, h, r = 1.0, 0.44, 0.14
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180),
                       (w / 2 - r, -h / 2 + r, 270)):
        pts += [(cx + r * math.cos(math.radians(a0 + i * 15)), cy + r * math.sin(math.radians(a0 + i * 15)))
                for i in range(7)]
    poly(pts, flat("#0b1a24"), e)
    text(label, 0.34, flat(color), (0, 0, 0.01), parent=e)
    return e


# ------------------------------------------------------------ cloud bubble and sheep
def cloud(color="#f4fbff"):
    e = empty(name="cloud")
    m = flat(color)
    disc(0.36, m, e, z=-0.02)
    random.seed(4)
    for i in range(13):
        a = 2 * math.pi * i / 13
        disc(0.13 + random.random() * 0.04, m, e, 0.34 * math.cos(a) * 1.08, 0.34 * math.sin(a) * 0.86, -0.021 - i * 1e-4)
    return e


def sheep(parent, x, y, s):
    e = empty((x, y, 0.02), "sheep", parent)
    wool, line, dark = flat("#e4ebf3"), flat("#6f86a3"), flat("#2b2f3a")
    for lx in (-0.13, -0.04, 0.07, 0.15):
        box((0.05, 0.14, 0.001), (lx, -0.17, -0.001), dark, bevel=0, parent=e)
    puffs = ((-0.14, 0, .13), (0, 0.06, .16), (0.14, 0, .13), (0, -0.04, .15))
    for i, (dx, dy, r) in enumerate(puffs):
        disc(r + 0.025, line, e, dx, dy, 0.0002 * i)
        disc(r, wool, e, dx, dy, 0.002 + 0.0002 * i)
    disc(0.1, dark, e, 0.23, 0.07, 0.004)
    disc(0.075, dark, e, 0.28, 0.03, 0.0045)
    disc(0.045, dark, e, 0.15, 0.14, 0.005)
    disc(0.028, flat("#ffffff"), e, 0.255, 0.095, 0.006)
    disc(0.013, dark, e, 0.262, 0.095, 0.007)
    e.scale = (s, s, s)
    return e


# ------------------------------------------------------------ picture-in-bubble (portal)
def bubble_mask_png(path, size=(360, 640)):
    from array import array
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = (xx / w - 0.5) * 2, (yy / h - 0.5) * 2
    random.seed(7)
    circles = [(0, 0, 0.74, 0.62)]
    for i in range(12):
        a = 2 * math.pi * i / 12
        circles.append((0.64 * math.cos(a), 0.56 * math.sin(a), 0.31, 0.22))
    d = np.full((h, w), 9.0, np.float32)
    for cx, cy, rx, ry in circles:
        d = np.minimum(d, (np.sqrt(((u - cx) / rx) ** 2 + ((v - cy) / ry) ** 2) - 1) * min(rx, ry))
    inside = np.clip(0.5 - (d + 0.045) * 90, 0, 1)
    outer = np.clip(0.5 - d * 90, 0, 1)
    img = bpy.data.images.new("mask", w, h, alpha=True)
    px = np.stack([inside, outer, outer * 0, np.ones_like(d)], -1)
    img.pixels.foreach_set(px.astype(np.float32).ravel())
    img.filepath_raw, img.file_format = path, "PNG"
    img.save()


def portal(picture):
    """9:16 picture inside a cloud outline, 1 unit wide. Returns (object, set_open(p))."""
    mask = os.path.join(WORK, "bubble_mask.png")
    bubble_mask_png(mask)
    m = bpy.data.materials.new("portal")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])

    def tex(p, data=False):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(p)
        t.extension = "EXTEND"
        if data:
            t.image.colorspace_settings.name = "Non-Color"
        return t

    pic, msk = tex(picture), tex(mask, True)
    uv = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    nt.links.new(uv.outputs["UV"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], pic.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(msk.outputs["Color"], sep.inputs["Color"])
    col = nt.nodes.new("ShaderNodeMix")
    col.data_type = "RGBA"
    col.inputs["A"].default_value = (0.92, 0.97, 1, 1)
    nt.links.new(sep.outputs["Red"], col.inputs["Factor"])
    nt.links.new(pic.outputs["Color"], col.inputs["B"])
    e = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(col.outputs["Result"], e.inputs["Color"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(sep.outputs["Green"], mx.inputs["Fac"])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(e.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    m.surface_render_method = "BLENDED"
    o = quad(1, 16 / 9, m)

    def set_open(size):
        """size: width of the bubble in screen widths; above 1 the picture stops growing."""
        k = max(1.0, size)
        mp.inputs["Scale"].default_value = (k, k, 1)
        mp.inputs["Location"].default_value = (0.5 - 0.5 * k, 0.5 - 0.5 * k, 0)

    return o, set_open


def thought_dots(n=3, color="#f4fbff"):
    return [disc(0.5, flat(color), empty(name="dot")) .parent for _ in range(n)]


# ------------------------------------------------------------ x-ray organs
def fill_core(me, size=0.9):
    """Adds a shrunken convex hull inside a mesh made of separate pieces, so the gaps don't show through."""
    bm = bmesh.new()
    for v in me.vertices:
        bm.verts.new(v.co)
    hull = bmesh.ops.convex_hull(bm, input=bm.verts)
    inner = [e for e in hull["geom_interior"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.delete(bm, geom=inner, context="VERTS")
    centre = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
    for v in bm.verts:
        v.co = centre + (v.co - centre) * size
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.from_mesh(me)
    bm.to_mesh(me)
    bm.free()


class Organs:
    # rest-pose position (armature space), width, parent bone
    SPEC = {"brain": ((0, -0.014, 1.728), 0.13, "head", "#ff6f86"),
            "lungs": ((0, 0.005, 1.355), 0.27, "spine02", "#ffa9b8"),
            "heart": ((0.035, -0.11, 1.31), 0.125, "spine02", "#e8001c")}

    def __init__(self, human, names):
        self.h = human
        with bpy.data.libraries.load(os.path.join(WORK, "organs.blend")) as (src, dst):
            dst.objects = ["organ_" + n for n in names]
        self.obj = {}
        for n, o in zip(names, dst.objects):
            bpy.context.scene.collection.objects.link(o)
            color = self.SPEC[n][3]
            m = mat(color, 0.45, emit=0.35)
            o.data.materials.clear()
            o.data.materials.append(m)
            o.rotation_mode = "QUATERNION"
            self.obj[n] = o
            if n == "brain":
                fill_core(o.data)

    def update(self, name, pulse=1.0, glow=0.35):
        pos, width, bone, _ = self.SPEC[name]
        h = self.h
        bpy.context.view_layer.update()
        M = h.rig.matrix_world @ h.pb[bone].matrix @ h.rest[bone].inverted() @ Matrix.Translation(pos)
        o = self.obj[name]
        loc, rot, _s = M.decompose()
        o.location, o.rotation_quaternion = loc, rot
        o.scale = (width * pulse,) * 3
        o.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = glow


# ------------------------------------------------------------ blanket draped over a body
def blanket(objs, x=(-0.72, 0.72), y=(-1.12, 0.2), base=0.57, color=("#d9e6ee", "#cbdce8"), nx=56, ny=72):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    top = np.full((ny, nx), -10.0)
    for ob in objs:
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        M = np.array(ev.matrix_world)
        co = co @ M[:3, :3].T + M[:3, 3]
        ev.to_mesh_clear()
        i = np.round((co[:, 0] - x[0]) / (x[1] - x[0]) * (nx - 1)).astype(int)
        j = np.round((co[:, 1] - y[0]) / (y[1] - y[0]) * (ny - 1)).astype(int)
        ok = (i >= 0) & (i < nx) & (j >= 0) & (j < ny)
        np.maximum.at(top, (j[ok], i[ok]), co[ok, 2])

    def shift_max(a, k):
        out = a.copy()
        for ax in (0, 1):
            b = out.copy()
            for s in range(-k, k + 1):
                b = np.maximum(b, np.roll(out, s, ax))
            out = b
        return out

    z = np.maximum(shift_max(top, 2) + 0.035, base)
    sm = z.copy()
    for _ in range(14):
        p = np.pad(sm, 1, mode="edge")
        sm = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:] + p[1:-1, 1:-1]) / 5
        sm = np.maximum(sm, shift_max(top, 1) + 0.025)
    verts = []
    for j in range(ny):
        for i in range(nx):
            px = x[0] + (x[1] - x[0]) * i / (nx - 1)
            py = y[0] + (y[1] - y[0]) * j / (ny - 1)
            zz = sm[j, i] + 0.006 * math.sin(px * 17 + py * 9) + 0.004 * math.sin(py * 23)
            edge = max(0.0, abs(px) - (x[1] - 0.09)) / 0.09
            verts.append((px, py, zz - 0.24 * edge ** 2))
    faces = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i)
             for j in range(ny - 1) for i in range(nx - 1)]
    me = bpy.data.meshes.new("blanket")
    me.from_pydata(verts, [], faces)
    me.materials.append(noise_mat(color[0], color[1], scale=40, rough=0.95, bump=0.4))
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new("blanket", me)
    bpy.context.scene.collection.objects.link(o)
    sd = o.modifiers.new("s", "SOLIDIFY")
    sd.thickness = 0.025
    # turned-down top edge: the last rows get the white sheet colour
    me.materials.append(mat("#eef4f8", 0.95))
    for k, p in enumerate(me.polygons):
        if k // (nx - 1) >= ny - 8:
            p.material_index = 1
    return o


# ------------------------------------------------------------ bedroom
def bedroom(dark=False):
    world_color("#123845", 0.55 if not dark else 0.4)
    wall = noise_mat("#1e5f74", "#1b566a", scale=3, rough=0.95)
    wood = noise_mat("#5a3a28", "#6b4630", scale=6, rough=0.55)
    sheet = noise_mat("#8fb4c9", "#86abc1", scale=30, rough=0.95, bump=0.3)
    box((7, 0.1, 4), (0, 1.45, 1.6), wall, bevel=0)
    box((0.1, 7, 4), (-3.0, -1.5, 1.6), wall, bevel=0)
    box((0.1, 7, 4), (3.0, -1.5, 1.6), wall, bevel=0)
    box((7, 7, 0.1), (0, -1.5, -0.05), noise_mat("#3c2a22", "#47322a", scale=2.5, rough=0.5), bevel=0)
    box((3.0, 2.4, 0.02), (0, -0.4, 0.01), noise_mat("#7d4a55", "#8a5560", scale=50, rough=1), bevel=0)
    box((1.72, 2.4, 0.22), (0, -0.02, 0.2), wood)
    box((1.62, 2.28, 0.25), (0, -0.04, 0.43), sheet, bevel=0.09)
    box((1.8, 0.12, 1.15), (0, 1.25, 0.6), wood, bevel=0.06)
    box((0.92, 0.46, 0.15), (0, 0.86, 0.6), mat("#eef4f8", 0.95), bevel=0.07)
    # nightstand + lamp
    box((0.46, 0.44, 0.56), (-1.18, 0.95, 0.28), wood)
    cyl(0.07, 0.03, (-1.18, 0.98, 0.58), mat("#d9a441", 0.3, 0.8))
    cyl(0.012, 0.3, (-1.18, 0.98, 0.72), mat("#d9a441", 0.3, 0.8))
    cyl(0.15, 0.2, (-1.18, 0.98, 0.93), flat("#ffd9a0", 0.95 if not dark else 0.28), verts=24)
    area((-1.1, 0.75, 1.15), (0, 0.3, 0.6), 14 if not dark else 4, "#ffc27a", size=0.35)
    # window with moon
    box((0.9, 0.06, 1.05), (0.72, 1.39, 1.95), mat("#e8eef2", 0.6))
    box((0.8, 0.02, 0.95), (0.72, 1.355, 1.95), flat("#0d2147"), bevel=0)
    disc(0.13, flat("#fff3c4"), None, 0, 0).matrix_world = Matrix.Translation((0.86, 1.34, 2.18)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    random.seed(2)
    for _ in range(18):
        sphere(0.007, (0.72 + random.uniform(-.36, .36), 1.342, 1.95 + random.uniform(-.43, .43)), flat("#dfe9ff"), sub=1)
    box((0.025, 0.02, 0.95), (0.72, 1.33, 1.95), mat("#e8eef2", 0.6), bevel=0)
    for x in (0.19, 1.25):
        for i in range(4):
            cyl(0.05, 1.6, (x + (i - 1.5) * 0.055, 1.36, 1.75), noise_mat("#2d7f8f", "#2a7686", 9), verts=10)
    # picture frame and shelf
    box((0.42, 0.04, 0.55), (-0.72, 1.39, 1.95), wood)
    box((0.34, 0.02, 0.47), (-0.72, 1.365, 1.95), flat("#3b93a6", 0.8), bevel=0)
    disc(0.09, flat("#f3b562"), None).matrix_world = Matrix.Translation((-0.72, 1.35, 1.9)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    sun((38, -25, 0), 0.9 if not dark else 0.65, "#9cc4ff")
    area((0.6, -1.4, 2.6), (0, 0.3, 0.6), 30 if not dark else 14, "#bfe2ff", size=2.0, shadow=False)


def phone(screen="#bfe6ff", label=None, strength=1.0):
    """Phone lying in its XY plane, screen towards +Z."""
    e = empty(name="phone")
    box((0.082, 0.165, 0.012), (0, 0, 0), mat("#101216", 0.25, 0.6), bevel=0.01, parent=e)
    quad(0.072, 0.152, flat(screen, strength), (0, 0, 0.0075), parent=e)
    if label:
        text(label, 0.026, flat("#ffffff"), (0, 0.035, 0.009), parent=e, extrude=0)
    else:
        for i, c in enumerate(("#ff6b81", "#ffd166", "#4ecdc4", "#ffffff")):
            quad(0.06, 0.028, flat(c), (0, 0.05 - i * 0.034, 0.0085), parent=e)
    return e


def face_to(o, target, roll_up=(0, 0, 1)):
    d = (Vector(target) - o.location).normalized()
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")


# ------------------------------------------------------------ bright studio
def calendar_png():
    from subprocess import check_output
    p = os.path.join(WORK, "calendar.png")
    if not os.path.exists(p):
        raise RuntimeError("run scripts/make_calendar.py first")
    return p


def studio():
    world_color("#bfeaf5", 0.55)
    box((9, 0.1, 5), (0, 1.6, 2), noise_mat("#35b8d6", "#33b1cf", scale=2, rough=0.9), bevel=0)
    box((9, 8, 0.1), (0, -2.4, -0.05), noise_mat("#e9d7b8", "#dfcaa6", scale=3, rough=0.6), bevel=0)
    box((2.6, 2.2, 0.02), (0, -0.2, 0.012), noise_mat("#f28c5b", "#ef8250", scale=60, rough=1), bevel=0)
    sun((45, 0, 28), 2.6, "#fff1da", angle=8)
    area((-2, -2, 2.4), (0, 0, 1.0), 45, "#ffffff", size=2, shadow=False)
    # plant
    cyl(0.16, 0.3, (1.05, 1.25, 0.15), mat("#f4f4f0", 0.5))
    random.seed(9)
    leaf = noise_mat("#2f9e5b", "#37ad66", 8)
    for _ in range(16):
        sphere(0.09, (1.05 + random.uniform(-.17, .17), 1.25 + random.uniform(-.1, .1), 0.45 + random.uniform(0, .5)),
               leaf, (1, 0.5, 1.5), sub=2)


def couch(loc=(0.0, 0.75, 0.0)):
    e = empty(loc, "couch")
    fab = noise_mat("#f2b134", "#ecaa2c", scale=45, rough=0.95, bump=0.3)
    box((1.5, 0.75, 0.24), (0, 0, 0.2), fab, bevel=0.07, parent=e)
    box((1.34, 0.66, 0.16), (0, -0.05, 0.38), fab, bevel=0.07, parent=e)
    box((1.5, 0.22, 0.62), (0, 0.36, 0.64), fab, bevel=0.1, parent=e)
    for s in (-1, 1):
        box((0.2, 0.75, 0.42), (s * 0.76, 0, 0.42), fab, bevel=0.09, parent=e)
        cyl(0.03, 0.08, (s * 0.65, -0.28, 0.04), mat("#5a3a28", 0.5), parent=e)
    return e


def dumbbell():
    e = empty(name="dumbbell")
    metal = mat("#30343c", 0.35, 0.85)
    cyl(0.017, 0.22, (0, 0, 0), mat("#c9ced6", 0.25, 1), rot=(0, math.pi / 2, 0), parent=e)
    for s in (-1, 1):
        cyl(0.07, 0.05, (s * 0.09, 0, 0), metal, rot=(0, math.pi / 2, 0), parent=e, verts=8)
        cyl(0.052, 0.03, (s * 0.128, 0, 0), metal, rot=(0, math.pi / 2, 0), parent=e, verts=8)
    return e


# ------------------------------------------------------------ outdoors
def tree(x, y, s=1.0, seed=0):
    random.seed(seed)
    cyl(0.09 * s, 1.5 * s, (x, y, 0.75 * s), noise_mat("#6b4a32", "#5c3f2a", 12), verts=10)
    leaf = [mat(c, 0.9) for c in ("#3f9c46", "#55b04c", "#2f8a45")]
    for i in range(9):
        sphere((0.34 + random.random() * 0.2) * s,
               (x + random.uniform(-.45, .45) * s, y + random.uniform(-.45, .45) * s, (1.75 + random.uniform(-.25, .5)) * s),
               leaf[i % 3], sub=2)


def bench(loc, yaw=0.0):
    e = empty(loc, "bench")
    wood = noise_mat("#a9713f", "#9a6536", 7, rough=0.6)
    metal = mat("#22252b", 0.4, 0.8)
    for i in range(3):
        box((1.5, 0.13, 0.04), (0, -0.16 + i * 0.16, 0.45), wood, parent=e)
    for i in range(2):
        box((1.5, 0.04, 0.13), (0, 0.27, 0.68 + i * 0.18), wood, parent=e)
    for s in (-1, 1):
        box((0.06, 0.5, 0.06), (s * 0.68, 0.02, 0.41), metal, parent=e)
        box((0.06, 0.06, 0.42), (s * 0.68, -0.17, 0.21), metal, parent=e)
        box((0.06, 0.06, 0.98), (s * 0.68, 0.29, 0.49), metal, parent=e)
    e.rotation_euler = (0, 0, math.radians(yaw))
    return e


def park():
    world_color("#a8daff", 0.75)
    box((40, 40, 0.1), (0, 0, -0.06), noise_mat("#6db74f", "#5ea844", scale=60, rough=1), bevel=0)
    box((1.7, 40, 0.02), (0.1, 0, 0.0), noise_mat("#d8c7a3", "#cdbb95", scale=90, rough=1), bevel=0)
    sun((42, 0, 40), 3.0, "#fff0d2", angle=6)
    area((2.5, -2, 2.5), (0, 0, 1), 30, "#cfe4ff", size=2, shadow=False)
    random.seed(11)
    spots = [(-3.4 - random.random() * 2.5, -9 + i * 1.7 + random.random(), 0.9 + random.random() * .5) for i in range(11)]
    spots += [(3.6 + random.random() * 2.5, -9 + i * 2.2 + random.random(), 0.9 + random.random() * .5) for i in range(8)]
    for k, (x, y, s) in enumerate(spots):
        tree(x, y, s, k)
    bush = mat("#4a9a3f", 0.95)
    for i in range(34):
        sphere(0.18 + random.random() * .14, (-2.3 - random.random() * .5, -8 + i * 0.48, 0.1), bush, sub=2)
        if i % 3 == 0:
            sphere(0.03, (-1.55 - random.random() * .4, -8 + i * 0.5, 0.05), flat(("#ffd166", "#ff7b92")[i % 2], 0.9), sub=1)
    for x, y, s in ((-6, 3, 1), (-7, -4, 1.3), (5, 9, 1.2), (-2, 12, 1)):
        for i in range(4):
            sphere(0.6 * s, (x + i * 0.55 * s, y + 9, 5.0 + (i % 2) * 0.25), flat("#ffffff", 0.95), (1, 0.6, 0.7), sub=2)


def finish_arch(y, x=0.1):
    pole = mat("#eceff3", 0.3, 0.6)
    for s in (-1, 1):
        cyl(0.045, 2.5, (x + s * 0.95, y, 1.25), pole)
        sphere(0.07, (x + s * 0.95, y, 2.53), mat("#ff5a5f", 0.4))
    n = 16
    for i in range(n):
        for j in range(2):
            quad(1.9 / n, 0.12, flat("#16181d" if (i + j) % 2 else "#ffffff"),
                 (x - 0.95 + 1.9 * (i + 0.5) / n, y, 2.34 - j * 0.12), (math.pi / 2, 0, 0))


class Tape:
    """Finish tape in two halves hinged on the poles."""

    def __init__(self, y, z, x=0.1):
        red = flat("#ff2d3d")
        self.parts = []
        for s in (-1, 1):
            e = empty((x + s * 0.95, y, z))
            q = quad(0.95, 0.09, red, (-s * 0.475, 0, 0), (math.pi / 2, 0, 0), parent=e)
            self.parts.append((s, e))

    def update(self, p):
        """p: 0 taut, 1 fully broken."""
        for s, e in self.parts:
            e.rotation_euler = (0, -s * 1.35 * p * p, -s * 1.1 * math.sin(min(1, p * 1.4) * math.pi * 0.5))


# ------------------------------------------------------------ x-ray window in skin / clothes
def add_xray(objs, color="#35d6ff"):
    """Returns set(amount, zlo, zhi): fades the band zlo..zhi (rest height) to a glowing x-ray."""
    controls, mats = [], []
    for o in objs:
        me = o.data
        attr = me.attributes.get("restz") or me.attributes.new("restz", "FLOAT", "POINT")
        attr.data.foreach_set("value", np.array([c.z for c in mixed_co(o)], np.float32))
        for m in me.materials:
            nt = m.node_tree
            out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
            src = out.inputs["Surface"].links[0].from_socket
            a = nt.nodes.new("ShaderNodeAttribute")
            a.attribute_name = "restz"

            def ramp(to0, to1):
                n = nt.nodes.new("ShaderNodeMapRange")
                n.inputs["To Min"].default_value, n.inputs["To Max"].default_value = to0, to1
                nt.links.new(a.outputs["Fac"], n.inputs["Value"])
                return n

            def mul(x, y):
                n = nt.nodes.new("ShaderNodeMath")
                n.operation = "MULTIPLY"
                nt.links.new(x, n.inputs[0])
                if y is not None:
                    nt.links.new(y, n.inputs[1])
                return n

            lo, hi = ramp(0, 1), ramp(1, 0)
            amt = mul(mul(lo.outputs[0], hi.outputs[0]).outputs[0], None)
            lw = nt.nodes.new("ShaderNodeLayerWeight")
            lw.inputs["Blend"].default_value = 0.3
            mr = nt.nodes.new("ShaderNodeMapRange")
            mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 0.08, 0.85
            nt.links.new(lw.outputs["Facing"], mr.inputs["Value"])
            em = nt.nodes.new("ShaderNodeEmission")
            em.inputs["Color"].default_value = (*lin(color), 1)
            tr = nt.nodes.new("ShaderNodeBsdfTransparent")
            glow = nt.nodes.new("ShaderNodeMixShader")
            nt.links.new(mr.outputs[0], glow.inputs["Fac"])
            nt.links.new(tr.outputs[0], glow.inputs[1])
            nt.links.new(em.outputs[0], glow.inputs[2])
            final = nt.nodes.new("ShaderNodeMixShader")
            nt.links.new(amt.outputs[0], final.inputs["Fac"])
            nt.links.new(src, final.inputs[1])
            nt.links.new(glow.outputs[0], final.inputs[2])
            nt.links.new(final.outputs[0], out.inputs["Surface"])
            controls.append((lo, hi, amt))
            mats.append((m, m.surface_render_method, m.use_backface_culling))

    def set_(amount, zlo=0.0, zhi=3.0):
        for lo, hi, amt in controls:
            lo.inputs["From Min"].default_value, lo.inputs["From Max"].default_value = zlo - 0.025, zlo + 0.025
            hi.inputs["From Min"].default_value, hi.inputs["From Max"].default_value = zhi - 0.025, zhi + 0.025
            amt.inputs[1].default_value = amount
        for m, method, cull in mats:
            m.surface_render_method = "BLENDED" if amount > 0.01 else method
            m.use_backface_culling = True if amount > 0.01 else cull
            m.use_transparency_overlap = amount <= 0.01

    set_(0)
    return set_
