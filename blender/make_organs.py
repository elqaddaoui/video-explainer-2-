"""Extract brain, lungs and heart from the Z-Anatomy FBX files into .work/organs.blend.
Z-Anatomy (based on BodyParts3D), CC BY-SA 4.0.

First import NervousSystem100 / VisceralSystem100 / CardioVascular41 .fbx from
.work/assets/ (done here if .work/anatomy_all.blend is missing), then run:
    blender -b -P blender/make_organs.py
"""
import bpy, os, re
from mathutils import Vector

W = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".work")
SRC = os.path.join(W, "anatomy_all.blend")
if os.path.exists(SRC):
    bpy.ops.wm.open_mainfile(filepath=SRC)
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for f in ("NervousSystem100", "VisceralSystem100", "CardioVascular41"):
        bpy.ops.import_scene.fbx(filepath=os.path.join(W, "assets", f + ".fbx"))
    bpy.ops.wm.save_as_mainfile(filepath=SRC)

GROUPS = {
    "brain": r"gyrus|gyri|cerebellum|^Midbrain|^Pons|Medulla oblongata|lobule",
    "lungs": r"lobe of (left|right) lung|^Trachea|main bronchus",
    "heart": r"^(Left|Right) (ventricle|atrium)|^Ascending aorta|^Arch of aorta|^Pulmonary trunk",
}
new = []
for g, rx in GROUPS.items():
    objs = [o for o in bpy.data.objects if o.type == "MESH" and re.search(rx, o.name) and len(o.data.polygons) > 30]
    verts, faces = [], []
    for o in objs:
        n = len(verts)
        verts += [o.matrix_world @ v.co for v in o.data.vertices]
        faces += [[n + i for i in p.vertices] for p in o.data.polygons]
    lo = Vector([min(v[i] for v in verts) for i in range(3)])
    hi = Vector([max(v[i] for v in verts) for i in range(3)])
    c, size = (lo + hi) / 2, hi - lo
    me = bpy.data.meshes.new("organ_" + g)
    me.from_pydata([(v - c) / size.x for v in verts], [], faces)  # unit width, centred
    ob = bpy.data.objects.new("organ_" + g, me)
    bpy.context.scene.collection.objects.link(ob)
    if len(faces) > 30000:
        ob.modifiers.new("d", "DECIMATE").ratio = 30000 / len(faces)
        dm = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        ob.modifiers.clear()
        ob.data = dm
    ob.data.name = "organ_" + g
    for p in ob.data.polygons:
        p.use_smooth = True
    new.append(ob)
    print("ORGAN", g, len(objs), len(ob.data.polygons))
bpy.data.libraries.write(os.path.join(W, "organs.blend"), set(new))
