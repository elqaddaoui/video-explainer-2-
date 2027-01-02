"""Shared helpers: characters (MPFB), posing, camera, materials, render setup."""
import bpy, math, os, random
from mathutils import Vector, Matrix, Euler, Quaternion
from bl_ext.user_default.mpfb.services.humanservice import HumanService
from bl_ext.user_default.mpfb.services.targetservice import TargetService
from bl_ext.user_default.mpfb.services.locationservice import LocationService

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, ".work")
OUT = os.path.join(ROOT, "out")
FPS = 24
DATA = LocationService.get_user_data()


def V(*a):
    return Vector(a)


def reset(samples=8, res=(720, 1280)):
    bpy.ops.wm.read_homefile(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = samples
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.fps = FPS
    sc.view_settings.view_transform = "Standard"
    sc.render.image_settings.file_format = "PNG"
    sc.render.film_transparent = False
    w = bpy.data.worlds.new("w")
    sc.world = w
    return sc


def world_color(rgb, strength=1.0):
    bg = bpy.context.scene.world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*lin(rgb), 1)
    bg.inputs["Strength"].default_value = strength


def lin(hexstr):
    """'#rrggbb' -> linear rgb."""
    if not isinstance(hexstr, str):
        return hexstr
    c = [int(hexstr[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


# ---------------------------------------------------------------- materials
def mat(color, rough=0.6, metal=0.0, emit=None, alpha=1.0, name="m"):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*lin(color), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*lin(color), 1)
        b.inputs["Emission Strength"].default_value = emit
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    return m


def noise_mat(c1, c2, scale=8.0, rough=0.8, bump=0.0, coords="Object"):
    m = mat(c1, rough)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = 4
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].position = 0.38
    r.color_ramp.elements[0].color = (*lin(c1), 1)
    r.color_ramp.elements[1].position = 0.62
    r.color_ramp.elements[1].color = (*lin(c2), 1)
    nt.links.new(tc.outputs[coords], n.inputs["Vector"])
    nt.links.new(n.outputs["Fac"], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], b.inputs["Base Color"])
    if bump:
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.02
        nt.links.new(n.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


PH = os.path.join(WORK, "assets", "ph")


def pbr(name, tile=1.0, color=None, bump=1.0, rough=None):
    """Photo texture (Poly Haven, CC0), box projected in metres; color recolours it but keeps the detail."""
    import numpy as np
    m = mat("#ffffff", 0.8, name=name)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc, mp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / tile,) * 3
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    def tex(kind, data):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(PH, f"{name}_{kind}.jpg"), check_existing=True)
        t.projection, t.projection_blend = "BOX", 0.25
        if data:
            t.image.colorspace_settings.name = "Non-Color"
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
        return t

    diff = tex("diff", False)
    if color is None:
        nt.links.new(diff.outputs["Color"], b.inputs["Base Color"])
    else:
        px = np.empty(len(diff.image.pixels), np.float32)
        diff.image.pixels.foreach_get(px)
        mean = lin("#%02x%02x%02x" % ((int(px[0::4].mean() * 255),) * 3))[0]
        bw = nt.nodes.new("ShaderNodeRGBToBW")
        nt.links.new(diff.outputs["Color"], bw.inputs["Color"])
        mul = nt.nodes.new("ShaderNodeVectorMath")
        mul.operation = "SCALE"
        mul.inputs[0].default_value = tuple(c / max(mean, 0.02) for c in lin(color))
        nt.links.new(bw.outputs["Val"], mul.inputs["Scale"])
        nt.links.new(mul.outputs["Vector"], b.inputs["Base Color"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = bump
    nt.links.new(tex("nor", True).outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if rough is None:
        nt.links.new(tex("rough", True).outputs["Color"], b.inputs["Roughness"])
    else:
        b.inputs["Roughness"].default_value = rough
    return m


def model(name, loc=(0, 0, 0), yaw=0.0, scale=1.0):
    """Append a Poly Haven model and hang it on an empty."""
    with bpy.data.libraries.load(os.path.join(PH, name, name + ".blend")) as (src, dst):
        dst.objects = src.objects
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
        if not o.parent:
            o.parent = root
    root.location, root.rotation_euler, root.scale = loc, (0, 0, math.radians(yaw)), (scale,) * 3
    return root


# ---------------------------------------------------------------- primitives
def _finish(o, material, parent=None, smooth=True):
    if material:
        o.data.materials.append(material)
    if smooth and o.type == "MESH":
        for p in o.data.polygons:
            p.use_smooth = True
    if parent:
        o.parent = parent
    return o


def box(size, loc, material, bevel=0.02, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.data.transform(Matrix.Diagonal((*size, 1)))
    if bevel:
        md = o.modifiers.new("b", "BEVEL")
        md.width = bevel
        md.segments = 3
    _finish(o, material, parent, smooth=bool(bevel))
    return o


def sphere(r, loc, material, scale=(1, 1, 1), parent=None, sub=3):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=r, location=loc)
    o = bpy.context.object
    o.scale = scale
    return _finish(o, material, parent)


def cyl(r, depth, loc, material, rot=(0, 0, 0), parent=None, verts=32, bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, location=loc, rotation=rot, vertices=verts)
    o = bpy.context.object
    _finish(o, material, parent, smooth=False)
    o.data.set_sharp_from_angle(angle=math.radians(40))
    for p in o.data.polygons:
        p.use_smooth = True
    if bevel:
        md = o.modifiers.new("b", "BEVEL")
        md.width = bevel
    return o


def torus(R, r, loc, material, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, location=loc, rotation=rot,
                                     major_segments=48, minor_segments=10)
    return _finish(bpy.context.object, material, parent)


def empty(loc=(0, 0, 0), name="e", parent=None):
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    o.parent = parent
    return o


# ---------------------------------------------------------------- lights / camera
def sun(rot, energy, color="#ffffff", angle=20):
    l = bpy.data.lights.new("sun", "SUN")
    l.energy, l.color, l.angle = energy, lin(color), math.radians(angle)
    o = bpy.data.objects.new("sun", l)
    bpy.context.scene.collection.objects.link(o)
    o.rotation_euler = [math.radians(a) for a in rot]
    return o


def area(loc, target, energy, color="#ffffff", size=1.5, shadow=True):
    l = bpy.data.lights.new("area", "AREA")
    l.energy, l.color, l.size = energy, lin(color), size
    l.use_shadow = shadow
    o = bpy.data.objects.new("area", l)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


def camera():
    c = bpy.data.cameras.new("cam")
    c.clip_start = 0.03
    o = bpy.data.objects.new("cam", c)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.scene.camera = o
    o.rotation_mode = "QUATERNION"
    return o


def shallow(cam, fstop):
    """Soft background. Only for shots without screen icons, which sit close to the lens."""
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = fstop
    return cam


def aim_cam(cam, pos, target, lens=35, roll=0.0, frame=None):
    d = Vector(target) - Vector(pos)
    q = d.to_track_quat("-Z", "Y")
    if roll:
        q = q @ Euler((0, 0, math.radians(roll))).to_quaternion()
    cam.location = pos
    if cam.data.dof.use_dof:
        cam.data.dof.focus_distance = d.length          # keep whatever we look at sharp
    cam.rotation_quaternion = q
    cam.data.lens = lens
    if frame is not None:
        cam.keyframe_insert("location", frame=frame)
        cam.keyframe_insert("rotation_quaternion", frame=frame)
        cam.data.keyframe_insert("lens", frame=frame)


# ---------------------------------------------------------------- easing
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(t, a, b):
    """Smooth 0..1 ramp while t goes from a to b."""
    x = clamp((t - a) / (b - a))
    return x * x * (3 - 2 * x)


def pop(t, start, dur=0.35):
    """Overshooting pop-in scale."""
    x = clamp((t - start) / dur)
    if x <= 0:
        return 0.0
    c = 1.9
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def mix(a, b, w):
    if isinstance(a, (int, float)):
        return a + (b - a) * w
    return Vector(a).lerp(Vector(b), w)


def keys(t, table):
    """Interpolate [(time, value), ...] with smooth easing; values float or 3-tuple."""
    if t <= table[0][0]:
        v = table[0][1]
        return v if isinstance(v, (int, float)) else Vector(v)
    for (t0, v0), (t1, v1) in zip(table, table[1:]):
        if t <= t1:
            return mix(v0, v1, ease(t, t0, t1))
    v = table[-1][1]
    return v if isinstance(v, (int, float)) else Vector(v)


# ---------------------------------------------------------------- characters
def _asset(*p):
    return os.path.join(DATA, *p)


def _tint(obj, rgb):
    """Multiply every colour texture of an object by rgb."""
    for m in obj.data.materials:
        if not m or not m.use_nodes:
            continue
        nt = m.node_tree
        for b in [n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"]:
            inp = b.inputs["Base Color"]
            if not inp.is_linked:
                inp.default_value = (*lin(rgb), 1)
                continue
            src = inp.links[0].from_socket
            mx = nt.nodes.new("ShaderNodeMix")
            mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
            mx.inputs["Factor"].default_value = 1
            nt.links.new(src, mx.inputs["A"])
            mx.inputs["B"].default_value = (*lin(rgb), 1)
            nt.links.new(mx.outputs["Result"], inp)


def mixed_co(ob):
    """Vertex positions with the character's shape keys (body morphs) applied."""
    co = [v.co.copy() for v in ob.data.vertices]
    if ob.data.shape_keys:
        kb = ob.data.shape_keys.key_blocks
        base = [d.co.copy() for d in kb[0].data]
        co = [c.copy() for c in base]
        for k in kb[1:]:
            if k.value:
                for i, d in enumerate(k.data):
                    co[i] += (d.co - base[i]) * k.value
    return co


class Human:
    def __init__(self, name="hero", muscle=0.55, weight=0.45, outfit="male_casualsuit04",
                 shoes=None, hair="short01", tint=None, age=0.5, bald=False):
        d = TargetService.get_default_macro_info_dict()
        d.update(gender=1.0, age=age, muscle=muscle, weight=weight, height=0.55, proportions=0.7)
        d["race"] = {"caucasian": 0.75, "african": 0.25, "asian": 0.0}
        body = HumanService.create_human(macro_detail_dict=d)
        self.body = body
        self.rig = HumanService.add_builtin_rig(body, "default")
        HumanService.set_character_skin(_asset("skins", "young_caucasian_male", "young_caucasian_male.mhmat"),
                                        body, skin_type="MAKESKIN")

        def add(kind, folder, item, mtype="MAKESKIN", sub=0):
            return HumanService.add_mhclo_asset(_asset(folder, item, item + ".mhclo"), body, asset_type=kind,
                                                subdiv_levels=sub, material_type=mtype)

        self.parts = {}
        eyes = add("Eyes", "eyes", "high-poly")
        self.parts["eyes"] = eyes
        self._eye_material(eyes)
        self.parts["brows"] = add("Eyebrows", "eyebrows", "eyebrow001")
        self.parts["lashes"] = add("Eyelashes", "eyelashes", "eyelashes01")
        if not bald:
            self.parts["hair"] = add("Hair", "hair", hair)
        if outfit:
            self.parts["outfit"] = add("Clothes", "clothes", outfit)
        if shoes:
            self.parts["shoes"] = add("Clothes", "clothes", shoes)
        _tint(body, "#e7c2a8")
        if tint and outfit:
            _tint(self.parts["outfit"], tint)
        for o in [body, *self.parts.values()]:
            for p in o.data.polygons:
                p.use_smooth = True
        for m in body.data.materials:
            b = m.node_tree.nodes.get("Principled BSDF")
            if b:
                b.inputs["Subsurface Weight"].default_value = 0.35
                b.inputs["Subsurface Scale"].default_value = 0.012
                b.inputs["Roughness"].default_value = 0.48
        for key, o in [("body", body), *self.parts.items()]:
            if key in ("body", "outfit", "shoes"):
                md = o.modifiers.new("smooth", "SUBSURF")
                md.levels, md.render_levels = 0, 1
        self.rig.name = name
        self.rig.rotation_mode = "XYZ"
        self.pb = self.rig.pose.bones
        self.rest = {b.name: b.matrix_local.copy() for b in self.rig.data.bones}
        for b in self.pb:
            b.rotation_mode = "QUATERNION"
        self.touched = set()

    def _eye_material(self, eyes):
        img = bpy.data.images.load(_asset("eyes", "materials", "brown_eye.png"), check_existing=True)
        m = mat("#ffffff", 0.15, name="eye")
        nt = m.node_tree
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = img
        nt.links.new(t.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
        nt.links.new(t.outputs["Alpha"], nt.nodes["Principled BSDF"].inputs["Alpha"])
        eyes.data.materials.clear()
        eyes.data.materials.append(m)

    def garment(self, color, cuts, offset=0.009, name="cloth", rough=0.9, skip=()):
        """Fitted clothing cut from the body mesh.
        cuts: [(point, normal), ...] planes; geometry on the normal side is removed."""
        import bmesh
        src = self.body
        names = {g.index: g.name for g in src.vertex_groups}
        bones = set(self.rest)
        body_idx = src.vertex_groups["body"].index
        co = mixed_co(src)
        sel = []
        for v in src.data.vertices:
            gs = [(g.weight, names[g.group]) for g in v.groups if names[g.group] in bones]
            in_body = any(g.group == body_idx for g in v.groups)
            sel.append(bool(in_body and gs and not max(gs)[1].startswith(skip)))
        ob = src.copy()
        ob.data = src.data.copy()
        bpy.context.scene.collection.objects.link(ob)
        if ob.data.shape_keys:
            ob.shape_key_clear()
        for v in ob.data.vertices:
            v.co = co[v.index]
        for md in list(ob.modifiers):
            if md.type != "ARMATURE":
                ob.modifiers.remove(md)
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not sel[v.index]], context="VERTS")
        for point, normal, *only in cuts:
            geom = [*bm.verts, *bm.edges, *bm.faces]
            if only:
                geom = [g for g in geom if all(only[0](v.co) for v in (g.verts if hasattr(g, "verts") else [g]))]
            bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector(point), plane_no=Vector(normal).normalized(),
                                   clear_outer=True)
        bm.normal_update()
        for v in bm.verts:
            v.co += v.normal * offset
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.materials.clear()
        ob.data.materials.append(noise_mat(color[0], color[1], scale=120, rough=rough, bump=0.15))
        for p in ob.data.polygons:
            p.use_smooth = True
        ob.name = name
        self.parts[name] = ob
        return ob

    def dress(self, style):
        """Put a recoloured texture (scripts/make_outfits.py) on the tee-and-trousers outfit."""
        img = bpy.data.images.load(os.path.join(WORK, f"outfit_{style}.png"), check_existing=True)
        for m in self.parts["outfit"].data.materials:
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image and "diffuse" in n.image.name:
                    n.image = img
            b = m.node_tree.nodes["Principled BSDF"]
            b.inputs["Roughness"].default_value = 0.85
        return self

    def height(self, bone):
        return self.rest[bone].translation.z

    def tshirt(self, color=("#2f6fae", "#3579ba"), sleeves=True):
        neck = self.height("neck01") - 0.012
        low = self.height("spine05") - 0.045
        cuts = [((0, 0, neck), (0, -0.45, 1)), ((0, 0, low), (0, 0, -1))]
        for s, k in (("L", 1), ("R", -1)):
            a = self.rest[f"upperarm01.{s}"].translation
            b = self.rest[f"lowerarm01.{s}"].translation
            d = (b - a).normalized()
            side = lambda co, k=k, x=abs(a.x): co.x * k > x * 0.85
            if sleeves:
                cuts.append((a.lerp(b, 0.55), d, side))
            else:
                cuts.append(((a.x - 0.012 * k, 0, a.z), (k, 0, 0.18), side))
        skip = ("lowerarm", "wrist", "finger", "metacarpal", "lowerleg", "foot", "toe", "head")
        if not sleeves:
            skip += ("upperarm",)
        return self.garment(color, cuts, 0.01, "shirt", skip=skip)

    def shorts(self, color=("#14161c", "#1c1f27")):
        top = self.height("spine05") + 0.03
        low = self.height("lowerleg01.L") + 0.08
        skip = ("upperarm", "lowerarm", "wrist", "finger", "metacarpal", "foot", "toe", "head", "neck")
        return self.garment(color, [((0, 0, top), (0, 0, 1)), ((0, 0, low), (0, 0, -1))], 0.014, "shorts", skip=skip)

    def anchor(self, bone, target):
        """Translate the rig so that the head of `bone` sits at world point `target`."""
        bpy.context.view_layer.update()
        self.rig.location = Vector(self.rig.location) + (Vector(target) - self.world(bone))

    def deform(self, on):
        """Disable mesh deformation while baking keys (much faster)."""
        for o in [self.body, *self.parts.values()]:
            for md in o.modifiers:
                md.show_viewport = on

    # ---- posing (all directions / eulers are in armature space; character faces -Y, left is +X)
    def clear(self):
        for b in self.pb:
            b.rotation_quaternion = (1, 0, 0, 0)
            b.location = (0, 0, 0)
            b.scale = (1, 1, 1)

    def rot(self, bone, rx=0, ry=0, rz=0):
        R0 = self.rest[bone].to_3x3()
        R = Euler((math.radians(rx), math.radians(ry), math.radians(rz))).to_matrix()
        self.pb[bone].rotation_quaternion = (R0.inverted() @ R @ R0).to_quaternion()
        self.touched.add(bone)

    def aim(self, bone, end, direction):
        """Point the chain bone.head -> end.head along direction (armature space)."""
        bpy.context.view_layer.update()
        pb = self.pb[bone]
        cur = (self.pb[end].head - pb.head).normalized()
        q = cur.rotation_difference(Vector(direction).normalized())
        head = pb.head.copy()
        pb.matrix = Matrix.Translation(head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-head) @ pb.matrix
        self.touched.add(bone)

    def arm(self, side, upper, fore, hand=None):
        s = side
        self.aim(f"upperarm01.{s}", f"lowerarm01.{s}", upper)
        self.aim(f"lowerarm01.{s}", f"wrist.{s}", fore)
        if hand:
            self.aim(f"wrist.{s}", f"finger3-1.{s}", hand)

    def leg(self, side, thigh, shin, foot=(0, -1, -0.45)):
        s = side
        self.aim(f"upperleg01.{s}", f"lowerleg01.{s}", thigh)
        self.aim(f"lowerleg01.{s}", f"foot.{s}", shin)
        self.aim(f"foot.{s}", f"toe1-1.{s}", foot)

    def spine(self, bend=0, twist=0, side=0):
        for b in ("spine04", "spine03", "spine02", "spine01"):
            self.rot(b, bend / 4, side / 4, twist / 4)

    def head(self, nod=0, tilt=0, turn=0):
        self.rot("neck01", nod * 0.3, tilt * 0.3, turn * 0.3)
        self.rot("head", nod * 0.7, tilt * 0.7, turn * 0.7)

    def eyes(self, closed=0.0, wide=0.0):
        for s in "LR":
            self.rot(f"orbicularis03.{s}", 27 * closed - 9 * wide)
            self.rot(f"orbicularis04.{s}", -5 * closed)

    def mouth(self, open_=0.0):
        self.rot("jaw", 9 * open_)

    def fingers(self, side, curl, point=False):
        for f in range(1, 6):
            for j in range(1, 4):
                name = f"finger{f}-{j}.{side}"
                if name not in self.pb:
                    continue
                c = curl * (0.4 if f == 1 else 1.0)
                if point and f == 2:
                    c = 0
                q = Euler((math.radians(55 * c), 0, 0)).to_quaternion()
                self.pb[name].rotation_quaternion = q
                self.touched.add(name)

    def grip(self, side, fingers, palm):
        """Turn the hand (world directions): fingers along `fingers`, palm facing `palm`.
        Half of the roll goes into the forearm twist bone so the wrist does not pinch."""
        def frame(d, n):
            d = d.normalized()
            n = (n - d * n.dot(d)).normalized()
            return Matrix((d, n, d.cross(n))).transposed()

        w = f"wrist.{side}"
        at = lambda b: self.rest[f"{b}.{side}"].translation
        d0 = at("finger3-1") - at("wrist")
        n0 = d0.cross(at("finger2-1") - at("finger5-1"))
        if n0.x * (1 if side == "L" else -1) > 0:  # at rest the palm faces the body
            n0 = -n0
        Ri = self._R().inverted()
        d1, n1 = Ri @ Vector(fingers), Ri @ Vector(palm)
        goal = frame(d1, n1) @ frame(d0, n0).transposed() @ self.rest[w].to_3x3()
        twist_bone = f"lowerarm02.{side}"
        for bone, share in ((twist_bone, 0.5), (w, 1.0)):
            bpy.context.view_layer.update()
            pb = self.pb[bone]
            cur = self.pb[w].matrix.to_3x3()
            q = (goal @ cur.inverted()).to_quaternion()
            if share < 1:  # only the part of the turn that is a roll about the forearm
                axis = (self.pb[w].head - pb.head).normalized()
                part = Vector((q.x, q.y, q.z)).dot(axis)
                angle = 2 * math.atan2(part, q.w)
                angle = (angle + math.pi) % (2 * math.pi) - math.pi
                q = Quaternion(axis, angle * share)
            head = pb.head.copy()
            pb.matrix = Matrix.Translation(head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-head) @ pb.matrix
            pb.location, pb.scale = (0, 0, 0), (1, 1, 1)  # a turn only: never let stretch build up
            self.touched.add(bone)

    def place(self, loc=(0, 0, 0), rot=(0, 0, 0)):
        self.rig.location = loc
        self.rig.rotation_euler = [math.radians(a) for a in rot]

    def key(self, frame):
        self.rig.keyframe_insert("location", frame=frame)
        self.rig.keyframe_insert("rotation_euler", frame=frame)
        for n in self.touched:
            self.pb[n].keyframe_insert("rotation_quaternion", frame=frame)
            self.pb[n].keyframe_insert("location", frame=frame)

    def world(self, bone, tail=False):
        bpy.context.view_layer.update()
        b = self.pb[bone]
        return self.rig.matrix_world @ (b.tail if tail else b.head)

    # ---- world-space posing helpers (call after place())
    def _R(self):
        return self.rig.rotation_euler.to_matrix()

    def warm(self, side, upper, fore, hand=None):
        Ri = self._R().inverted()
        self.arm(side, Ri @ Vector(upper), Ri @ Vector(fore), Ri @ Vector(hand) if hand else None)

    def wleg(self, side, thigh, shin, foot=(0, -1, -0.45)):
        Ri = self._R().inverted()
        self.leg(side, Ri @ Vector(thigh), Ri @ Vector(shin), Ri @ Vector(foot))

    def _ik(self, top, mid, end, target, pole):
        S = self.world(top)
        L1 = (self.rest[mid].translation - self.rest[top].translation).length
        L2 = (self.rest[end].translation - self.rest[mid].translation).length
        d = Vector(target) - S
        dist = clamp(d.length, abs(L1 - L2) + 1e-3, L1 + L2 - 1e-3)
        n = d.normalized()
        p = Vector(pole) - n * Vector(pole).dot(n)
        p.normalize()
        ca = clamp((L1 * L1 + dist * dist - L2 * L2) / (2 * L1 * dist), -1, 1)
        E = S + n * (L1 * ca) + p * (L1 * math.sqrt(1 - ca * ca))
        Ri = self._R().inverted()
        self.aim(top, mid, Ri @ (E - S))
        self.aim(mid, end, Ri @ (S + n * dist - E))

    def reach(self, side, target, pole, hand=None):
        """Put the wrist at world point target, elbow towards pole direction."""
        self._ik(f"upperarm01.{side}", f"lowerarm01.{side}", f"wrist.{side}", target, pole)
        if hand:
            self.aim(f"wrist.{side}", f"finger3-1.{side}", self._R().inverted() @ Vector(hand))

    def step(self, side, target, pole=(0, -1, 0), foot=(0, -1, -0.45)):
        """Put the ankle at world point target, knee towards pole direction."""
        self._ik(f"upperleg01.{side}", f"lowerleg01.{side}", f"foot.{side}", target, pole)
        self.aim(f"foot.{side}", f"toe1-1.{side}", self._R().inverted() @ Vector(foot))

    def smile(self, w=1.0):
        for side, k in (("L", 1), ("R", -1)):
            for name, off in ((f"levator05.{side}", (0.005 * k, 0.004, 0.009)), (f"oris03.{side}", (0.003 * k, 0.003, 0.006)),
                              (f"oris07.{side}", (0.003 * k, 0.003, 0.004))):
                self.pb[name].location = self.rest[name].to_3x3().inverted() @ (Vector(off) * w)
                self.touched.add(name)
