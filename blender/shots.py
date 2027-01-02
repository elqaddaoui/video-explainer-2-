"""The 12 shots. Each builder creates its scene and returns update(t), t = seconds in the final video."""
import bpy, math, os
from mathutils import Vector, Matrix
from common import *
from props import *

TEX = os.path.join(WORK, "tex")
TEE_HOME = ("#e9e4d8", "#dcd6c6")
TEE_SPORT = ("#ff6a3d", "#f65c2c")
LIE_Y, LIE_Z = -0.86, 0.665  # rig origin when lying on the bed, head on the pillow


def hero(tee=TEE_HOME, shoes=None, sleeves=True, **kw):
    if not sleeves:
        h = Human(outfit=None, shoes=shoes, **kw)
        h.tshirt(tee, sleeves=False)
        h.shorts()
        return h
    h = Human(outfit="male_casualsuit06", shoes=shoes, **kw)
    return h.dress("sport" if tee == TEE_SPORT else "home")


def cam_keys(cam, t, table, roll=0.0):
    """table: [(time, pos, target, lens)]; adds a slow handheld drift so the camera never stops."""
    pos = keys(t, [(k[0], k[1]) for k in table])
    tgt = keys(t, [(k[0], k[2]) for k in table])
    lens = keys(t, [(k[0], k[3]) for k in table])
    drift = Vector((math.sin(t * 1.7) * 0.012, math.sin(t * 1.1 + 1) * 0.008, math.sin(t * 1.4 + 2) * 0.008))
    aim_cam(cam, pos + drift, tgt, lens, roll)


def icon(o, cam, sx, sy, s, t, start, d=0.6, wob=0.0):
    k = pop(t, start)
    visible(o, k > 0.01)
    if k > 0.01:
        to_screen(o, cam, sx, sy + math.sin(t * 3 + sx * 9) * wob, d, s * k)


# ------------------------------------------------------------ bed poses
def relaxed_legs(h):
    h.leg("L", (0.02, 0, -1), (0.02, 0.01, -1), (0.35, -0.6, -1))
    h.leg("R", (-0.02, 0, -1), (-0.02, 0.01, -1), (-0.35, -0.6, -1))


def arms_down(h):
    h.arm("L", (0.24, 0.02, -1), (0.06, -0.03, -1), (0.02, -0.02, -1))
    h.arm("R", (-0.24, 0.02, -1), (-0.06, -0.03, -1), (-0.02, -0.02, -1))
    h.fingers("L", 0.3)
    h.fingers("R", 0.3)


def lie_back(h):
    h.clear()
    h.place((0, LIE_Y, LIE_Z), (-90, 0, 0))
    relaxed_legs(h)
    arms_down(h)


def lie_side(h, breathe=0.0):
    h.clear()
    h.place((0.0, LIE_Y, 0.775), (-90, 90, 0))
    h.leg("L", (0.0, -0.45, -0.9), (0.02, 0.45, -0.9))
    h.leg("R", (0.06, -0.75, -0.66), (0.0, 0.55, -0.84))
    h.arm("L", (0.15, -0.9, -0.45), (-0.45, -0.2, 0.9), (-0.4, -0.1, 0.8))
    h.arm("R", (-0.05, -0.45, -0.9), (0.35, -0.95, 0.05), (0.4, -0.9, 0))
    h.fingers("L", 0.5)
    h.fingers("R", 0.35)
    h.spine(bend=8 + 1.5 * breathe)
    h.head(nod=10, tilt=-6)


def make_blanket(h, pose, y1=0.06):
    pose(h)
    h.deform(True)
    return blanket([h.body, h.parts["outfit"]], y=(-1.12, y1))


def done(h):
    h.deform(True)


# ============================================================ 1  can't sleep
def shot1():
    reset()
    bedroom()
    h = hero()
    make_blanket(h, lie_back)
    ph = phone()
    glow = area((0, 0, 1), (0, 0.8, 0.9), 2.5, "#9fd4ff", size=0.15, shadow=False)
    moon, clock, zzz = moon_icon(), clock_icon("02:00"), zzz_icon()
    cam = camera()

    def update(t):
        h.deform(False)
        lie_back(h)
        sit = keys(t, [(0, 58), (1.22, 55), (1.72, -3), (1.9, 2), (2.1, 0)])
        for b, f in (("spine05", 0.5), ("spine04", 0.28), ("spine03", 0.22)):
            h.rot(b, sit * f)
        u = ease(t, 1.15, 1.75)  # phone lowered, arms fall
        h.head(nod=mix(16, -4, u), turn=math.sin(t * 2.1) * 3 * (1 - u) + 10 * math.sin((t - 1.7) * 3) * ease(t, 1.7, 2.0),
               tilt=5 * math.sin(t * 1.3))
        h.eyes(closed=keys(t, [(0, 0.22), (0.45, 0.22), (0.55, 1), (0.66, 0.22), (1.6, 0.2), (1.9, 0)]),
               wide=ease(t, 1.7, 2.0))
        h.mouth(keys(t, [(1.3, 0), (1.65, 0.5), (2.0, 0.05)]))
        a = math.radians(max(sit, 0))
        axis, front = Vector((0, math.cos(a), math.sin(a))), Vector((0, -math.sin(a), math.cos(a)))
        # one relaxed right hand behind the phone; the left arm stays on the blanket
        hold = h.world("spine02") + front * 0.33 + axis * 0.06 + Vector((-0.06, 0, 0))
        screen = (h.world("head") + Vector((0, 0, 0.06)) - hold).normalized()
        across = (Vector((1, 0, 0)) - screen * screen.x).normalized()  # towards the character's left
        top = screen.cross(across).normalized()
        if top.dot(axis) < 0:
            top = -top
        fingers = (across * 0.92 + top * 0.4).normalized()
        wrist = hold - fingers * 0.072 - screen * 0.027 - top * 0.022
        arm = [h.pb[f"{n}.R"] for n in ("upperarm01", "lowerarm01", "lowerarm02", "wrist")]
        start = [b.rotation_quaternion.copy() for b in arm]

        def hand(at, point, palm):
            for b, q in zip(arm, start):
                b.rotation_quaternion, b.location, b.scale = q, (0, 0, 0), (1, 1, 1)
            h.reach("R", at, (-1, -0.35, -0.55))
            h.grip("R", point, palm)
            bpy.context.view_layer.update()
            return h.rig.matrix_world @ arm[-1].matrix

        # where the phone sits in the hand, measured in the holding pose; it then stays in that hand
        held = Matrix((screen.cross(-top), top, screen)).transposed().to_4x4()
        held = Matrix.Translation(hold) @ held
        offset = hand(wrist, fingers, screen).inverted() @ held
        rest = Vector((-0.33, LIE_Y + 0.9, 0.62))
        m = hand(wrist.lerp(rest, u), fingers.lerp(Vector((0, -1, 0.1)), u).normalized(),
                 screen.lerp(Vector((0, 0, 1)), u).normalized()) @ offset
        h.fingers("R", mix(0.42, 0.2, u))
        pp, turn, _ = m.decompose()
        ph.location, ph.rotation_mode, ph.rotation_quaternion = pp, "QUATERNION", turn
        d = turn @ Vector((0, 0, 1))
        glow.location = pp + d * 0.04
        glow.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        glow.data.energy = 2.5 * (1 - 0.8 * u)
        done(h)
        cam_keys(cam, t, [(0, (1.55, -1.55, 1.9), (0, 0.22, 1.0), 38),
                          (1.2, (1.15, -1.05, 1.85), (0, 0.34, 1.02), 40),
                          (2.1, (0.42, -0.55, 2.35), (0, 0.6, 0.74), 40),
                          (2.28, (0.55, -0.5, 2.3), (0, 0.6, 0.74), 39),
                          (2.5, (2.3, -0.1, 1.9), (0, 0.5, 0.8), 34)])
        icon(moon, cam, -0.29, 0.36, 0.2, t, 0.3, wob=0.004)
        icon(clock, cam, 0.2, 0.36, 0.36, t, 0.55, wob=0.004)
        icon(zzz, cam, 0.24, 0.23, 0.27, t, 1.45, wob=0.005)

    return update


# ============================================================ 2  "I need to sleep" piles up
def shot2():
    reset()
    bedroom(dark=True)
    h = hero()
    make_blanket(h, lie_side)
    face = area((1.1, 0.5, 1.35), (0.0, 0.8, 0.8), 5, "#bcd8ff", size=0.5, shadow=False)
    # (picture, screen x, screen y, width, start): each one bigger trouble than the last
    plan = [(0, -0.03, 0.27, 0.60, 2.52), (0, -0.23, 0.375, 0.44, 2.80), (1, 0.22, 0.17, 0.52, 3.02),
            (1, -0.20, 0.10, 0.54, 3.18), (2, 0.20, 0.34, 0.58, 3.32), (2, -0.18, 0.23, 0.60, 3.44),
            (3, 0.02, 0.22, 0.88, 3.54)]
    thoughts = [sticker(os.path.join(WORK, f"thought_{p[0]}.png")) for p in plan]
    clocks = [(2.50, clock_icon("02:00")), (2.90, clock_icon("02:47")), (3.22, clock_icon("03:31", "#ffd166")),
              (3.50, clock_icon("04:15", "#ff5a5f"))]
    cam = camera()

    def update(t):
        h.deform(False)
        lie_side(h, math.sin(t * 5.0))
        h.head(nod=10 - 6 * ease(t, 3.0, 3.5), tilt=-6, turn=7 * math.sin((t - 2.5) * 7) * ease(t, 2.9, 3.4))
        h.eyes(closed=keys(t, [(2.5, 1), (2.62, 1), (2.75, 0), (3.72, 0)]), wide=ease(t, 2.75, 3.4))
        h.mouth(keys(t, [(2.78, 0), (2.9, 0.4), (3.02, 0.1), (3.2, 0.45), (3.5, 0.2), (3.6, 0.7)]))
        head = h.world("head")
        rest = h.world("wrist.R")
        up = ease(t, 2.95, 3.3)
        h.reach("R", rest.lerp(head + Vector((0.13, 0.02, 0.10)), up), (0.5, -0.4, 0.6),
                hand=Vector((0.2, -0.6, -0.2)).lerp(Vector((-0.5, 0.7, -0.1)), up))
        h.fingers("R", mix(0.35, 0.7, up))
        done(h)
        jolt = Vector((0, math.sin(t * 60), math.cos(t * 47))) * 0.012 * ease(t, 3.5, 3.6)
        cam_keys(cam, t, [(2.5, (2.45, -0.35, 1.45), (0, 0.46, 1.02), 40),
                          (3.0, (2.2, 0.1, 1.6), (0, 0.55, 1.02), 44),
                          (3.72, (1.75, 0.3, 1.75), (0, 0.68, 0.98), 48)])
        cam.location += jolt
        for i, (o, (_, sx, sy, w, start)) in enumerate(zip(thoughts, plan)):
            k = pop(t, start, 0.25)
            visible(o, k > 0.01)
            if k > 0.01:
                to_screen(o, cam, sx, sy + 0.004 * math.sin(t * 9 + i), 0.5 - i * 0.004, w * k)
        for i, (start, c) in enumerate(clocks):
            end = clocks[i + 1][0] if i + 1 < len(clocks) else 9.0
            visible(c, start <= t < end)
            if start <= t < end:
                to_screen(c, cam, 0.22, 0.445, 0.45, 0.34 * (1 + 0.25 * (1 - ease(t, start, start + 0.15))))

    return update


# ============================================================ 3  brain gets more awake
def shot3():
    reset()
    bedroom(dark=True)
    h = hero()
    make_blanket(h, lie_back)
    xr = add_xray([h.body])
    org = Organs(h, ["brain"])
    flash = area((0, 0.2, 1.5), (0, 0.8, 0.7), 0.0, "#ff8a4c", size=0.6, shadow=False)
    sparks = [torus(1, 0.007, (0, 0, 0), flat(c, 1.0)) for c in ("#ffd166", "#ff7b54", "#ffd166")]
    cam = camera()

    def update(t):
        h.deform(False)
        lie_back(h)
        h.head(nod=-3, turn=keys(t, [(3.72, 0), (4.5, 0), (4.65, -5), (5.24, 4)]))
        h.eyes(closed=keys(t, [(3.72, 1), (4.42, 1), (4.52, 0)]), wide=ease(t, 4.45, 4.6))
        done(h)
        a = keys(t, [(3.72, 0), (3.78, 0), (4.15, 0.93)])
        xr(a, 1.715, 3.0)
        h.parts["hair"].hide_render = a > 0.25
        x = t - 3.72
        phase = 2 * math.pi * (1.3 * x + 1.4 * x * x)  # pulses faster and faster
        beat = max(0.0, math.sin(phase)) ** 3
        h.deform(False)
        org.update("brain", pulse=1.0 + 0.09 * beat, glow=0.55 + 0.9 * beat)
        done(h)
        flash.data.energy = 4 * beat
        cam_keys(cam, t, [(3.72, (0.75, 0.15, 1.75), (0, 0.76, 0.74), 52),
                          (4.35, (0.78, 0.55, 1.36), (0, 0.86, 0.74), 62),
                          (5.24, (0.76, 0.74, 1.36), (0, 0.875, 0.74), 72)],
                 roll=keys(t, [(3.72, -4), (5.24, 3)]))
        for i, o in enumerate(sparks):
            u = (x * (1.1 + x * 0.7) + i / 3) % 1.0
            icon(o, cam, 0, 0.03, 0.45 + 0.7 * u, t, 4.0 + i * 0.05, d=0.5)
            o.hide_render = o.hide_render or u > 0.72

    return update


# ============================================================ 4  close eyes, breathe
def shot4():
    reset()
    bedroom(dark=True)
    h = hero()
    make_blanket(h, lie_back)
    xr = add_xray([h.body, h.parts["outfit"]])
    org = Organs(h, ["lungs", "heart"])
    cam = camera()

    def update(t):
        breath = keys(t, [(5.24, 0), (6.1, 0), (6.52, 0.05), (7.25, 1.0), (7.52, 0.8)])
        h.deform(False)
        lie_back(h)
        h.spine(bend=-2.5 * breath)
        h.head(nod=keys(t, [(5.24, -3), (6.5, 4)]))
        h.eyes(closed=keys(t, [(5.24, 0), (5.45, 0), (5.95, 1)]), wide=1 - ease(t, 5.24, 5.5))
        h.mouth(0.25 * ease(t, 6.9, 7.3))
        h.smile(0.5 * ease(t, 5.9, 6.6))
        done(h)
        a = keys(t, [(6.15, 0), (6.6, 0.94)])
        xr(a, 1.14, 1.53)
        h.deform(False)
        org.update("lungs", pulse=1.0 + 0.16 * breath, glow=0.15 + 0.5 * breath)
        beat = max(0.0, math.sin(2 * math.pi * 1.25 * t)) ** 6
        org.update("heart", pulse=1.0 + 0.12 * beat, glow=0.9 + 1.2 * beat)
        done(h)
        for o in org.obj.values():
            o.hide_render = a < 0.02
        cam_keys(cam, t, [(5.24, (0.16, 0.12, 1.66), (0, 0.80, 0.74), 48),
                          (5.95, (0.28, 0.02, 1.76), (0, 0.79, 0.74), 46),
                          (6.6, (0.42, -0.5, 1.98), (0, 0.46, 0.70), 46),
                          (7.52, (0.22, -0.42, 2.02), (0, 0.48, 0.70), 52)])

    return update


# ============================================================ 5  pretend to be asleep
def sleep_pose(h, t):
    lie_back(h)
    h.head(nod=5, turn=12, tilt=4)
    h.spine(bend=-1.5 * math.sin(t * 2.2))
    h.eyes(closed=1)
    h.smile(0.6)


def shot5():
    reset()
    bedroom(dark=True)
    h = hero()
    make_blanket(h, lie_back)
    bubble, _ = portal(os.path.join(TEX, "sleep.png"))
    dots = [disc(0.5, flat("#f4fbff"), empty(name="dot")).parent for _ in range(3)]
    cam = camera()

    def update(t):
        h.deform(False)
        sleep_pose(h, t)
        done(h)
        cam_keys(cam, t, [(7.52, (0.3, -0.25, 2.0), (0, 0.62, 0.75), 46),
                          (8.70, (1.05, -1.45, 2.45), (0, 0.38, 0.92), 38)])
        icon(bubble, cam, 0.04, 0.22, 0.6, t, 7.72, d=0.7, wob=0.004)
        for j, d in enumerate(dots):
            icon(d, cam, -0.17 + j * 0.035, -0.085 + j * 0.045, 0.03 + j * 0.018, t, 7.56 + j * 0.06)

    return update


# ============================================================ 6 / 7  asleep
def sleeping_side(dark_phone=True):
    reset()
    bedroom(dark=True)
    h = hero()
    make_blanket(h, lie_side)
    ph = phone("#123a5a", label="02:05")
    ph.location = (0.47, 0.46, 0.573)
    ph.rotation_euler = (0, 0, math.radians(62))
    ph.scale = (1.35, 1.35, 1.35)
    zs = [text("z", 1.0, flat("#ffffff"), parent=empty(name="zroot")).parent for _ in range(3)]
    cam = camera()

    def pose(t):
        h.deform(False)
        lie_side(h, math.sin(t * 2.6))
        h.eyes(closed=1)
        h.smile(0.5)
        done(h)

    def zzz(t, start):
        for i, z in enumerate(zs):
            u = ((t - start) * 0.75 + i / 3) % 1.0
            icon(z, cam, -0.14 + 0.16 * u + 0.03 * math.sin(u * 7), 0.06 + 0.24 * u, 0.05 + 0.08 * u, t, start + i * 0.2)

    return h, cam, pose, zzz


def shot6():
    h, cam, pose, zzz = sleeping_side()

    def update(t):
        pose(t)
        cam_keys(cam, t, [(8.70, (1.35, -0.85, 1.9), (0.05, 0.52, 0.72), 44),
                          (9.78, (2.15, 0.35, 1.38), (0.02, 0.55, 0.8), 46)])
        zzz(t, 8.8)

    return update


def shot7():
    h, cam, pose, zzz = sleeping_side()
    bubble, set_open = portal(os.path.join(TEX, "studio.png"))
    dots = [disc(0.5, flat("#f4fbff"), empty(name="dot")).parent for _ in range(3)]

    def update(t):
        pose(t)
        cam_keys(cam, t, [(9.78, (2.15, 0.35, 1.38), (0.02, 0.55, 0.9), 46),
                          (11.02, (1.75, 0.5, 1.35), (0.0, 0.62, 0.95), 50)])
        zzz(t, 8.8)
        u = ease(t, 10.35, 10.96)
        k = pop(t, 9.86)
        visible(bubble, k > 0.01)
        if k > 0.01:
            # stays a thought, then swallows the screen: the "portal" transition
            size = mix(0.64 * k, 2.4, u ** 1.5)
            to_screen(bubble, cam, mix(0.02, 0.0, u), mix(0.21, 0.0, u), 0.5, size)
            set_open(size)
        for j, d in enumerate(dots):
            icon(d, cam, -0.18 + j * 0.035, -0.09 + j * 0.043, 0.03 + j * 0.018, t, 9.8 + j * 0.05, d=0.55)
            d.hide_render = d.hide_render or u > 0.05

    return update


# ============================================================ studio poses
def sit(h, u=0.0, flop=0.0):
    """u: 0 sitting on the couch, 1 standing."""
    h.clear()
    hip = Vector((0, 0.56, 0.56)).lerp(Vector((0, 0.24, 0.955)), u)
    hip.z += -0.05 * math.sin(math.pi * u)
    h.place(hip - Vector((0, 0, 0.976)))
    h.spine(bend=mix(8, 0, u) + 34 * math.sin(math.pi * u) - 24 * flop)
    for s, k in (("L", 1), ("R", -1)):
        h.step(s, (0.17 * k, 0.11, 0.076), pole=(0.25 * k, -1, 0.2), foot=(0.18 * k, -1, -0.42))


# ============================================================ 8  "I should get fit"
def shot8():
    reset()
    studio()
    couch()
    h = hero(TEE_SPORT, shoes="shoes06")
    db = dumbbell()
    cal = quad(1, 1.2, img_mat(os.path.join(WORK, "calendar.png")))
    sweat = [sphere(1, (0, 0, 0), flat("#8fe3ff"), (1, 1, 1.5), sub=2) for _ in range(2)]
    cam = camera()

    def update(t):
        flop = keys(t, [(12.18, 0), (12.5, 1.15), (12.68, 0.95), (12.96, 1)])
        f = clamp(flop)
        h.deform(False)
        sit(h, 0.0, flop)
        curl = keys(t, [(11.02, 0.05), (11.35, 0.08), (11.85, 0.62), (11.98, 0.55), (12.18, 0.05)])
        fore = Vector((-0.06, -1, -0.5)).lerp(Vector((0.1, -0.45, 0.85)), curl)
        h.warm("R", Vector((-0.28, -0.08, -1)).lerp(Vector((-0.9, 0.15, -0.5)), f),
               fore.lerp(Vector((-0.75, -0.45, -0.55)), f))
        h.fingers("R", 0.9 - 0.5 * f)
        h.warm("L", Vector((0.25, -0.1, -1)).lerp(Vector((0.9, 0.15, -0.45)), f),
               Vector((-0.12, -0.9, -0.5)).lerp(Vector((0.75, -0.45, -0.55)), f))
        h.fingers("L", 0.25)
        h.head(nod=keys(t, [(11.02, 10), (11.5, 14), (12.1, 8), (12.5, -22), (12.96, -18)]),
               turn=keys(t, [(11.4, 0), (11.75, 18), (12.1, 16), (12.4, 0)]), tilt=8 * f)
        h.eyes(closed=keys(t, [(11.02, 0.35), (12.2, 0.4), (12.5, 1)]))
        h.mouth(keys(t, [(11.7, 0), (12.0, 0.55), (12.2, 0.1), (12.55, 0.8), (12.96, 0.5)]))
        wrist, hand = h.world("wrist.R"), h.world("finger3-1.R")
        done(h)
        grab = wrist.lerp(hand, 0.9) + Vector((0, 0, -0.015))
        fall = ease(t, 12.28, 12.62)
        db.location = grab.lerp(Vector((-0.55, 0.02, 0.07)), fall * fall)
        db.rotation_euler = (0, 0, math.radians(-25 * fall))
        cam_keys(cam, t, [(11.02, (0.0, -3.25, 1.38), (0, 0.4, 0.9), 40),
                          (12.0, (-0.55, -3.0, 1.3), (0, 0.42, 0.9), 42),
                          (12.96, (-0.25, -3.05, 1.55), (0, 0.48, 0.85), 42)])
        icon(cal, cam, 0.23, 0.325, 0.36, t, 11.52, d=0.8, wob=0.005)
        for i, s in enumerate(sweat):
            u = ((t - 11.5) * 1.3 + i * 0.5) % 1.0
            head = h.world("head")
            s.location = head + Vector(((-1) ** i * (0.13 + 0.05 * u), -0.06, 0.08 - 0.16 * u))
            s.scale = (0.014,) * 3
            s.hide_render = not (11.5 < t < 12.25)

    return update


# ============================================================ 9  act like an athlete
def shot9():
    reset()
    studio()
    couch()
    h = hero(TEE_SPORT, shoes="shoes06", muscle=0.6)
    db = dumbbell()
    db.location = (-0.55, 0.02, 0.07)
    db.rotation_euler = (0, 0, math.radians(-25))
    bubble, _ = portal(os.path.join(TEX, "arm.png"))
    stars = []
    for _ in range(5):
        e = empty(name="star")
        poly([((0.5 if i % 2 == 0 else 0.1) * math.cos(i * math.pi / 4 + math.pi / 2),
               (0.5 if i % 2 == 0 else 0.1) * math.sin(i * math.pi / 4 + math.pi / 2)) for i in range(8)], flat("#fff07a"), e)
        stars.append(e)
    cam = camera()

    def update(t):
        u = ease(t, 13.02, 13.62)
        flex = keys(t, [(13.62, 0), (13.95, 1.12), (14.1, 1.0)])
        f = clamp(flex)
        h.deform(False)
        sit(h, u, flop=1 - ease(t, 12.96, 13.15))
        for s, k in (("L", 1), ("R", -1)):
            low_u = Vector((0.22 * k, -0.05, -1))
            low_f = Vector((0.0, -0.8, -0.6)).lerp(Vector((0.05 * k, -0.1, -1)), u)
            h.warm(s, low_u.lerp(Vector((1 * k, -0.22, -0.18 + 0.08 * flex)), f), low_f.lerp(Vector((-0.28 * k, -0.18, 1)), f))
            h.fingers(s, 0.3 + 0.7 * f)
        h.head(nod=keys(t, [(12.96, -12), (13.4, 6), (13.95, -6)]), turn=keys(t, [(13.9, 0), (14.2, -14), (14.52, -6)]))
        h.eyes(closed=0.15 * ease(t, 13.9, 14.1))
        h.smile(ease(t, 13.5, 14.0))
        done(h)
        cam_keys(cam, t, [(12.96, (-0.25, -3.05, 1.55), (0, 0.48, 0.9), 42),
                          (13.7, (0.1, -3.2, 1.15), (0, 0.3, 1.25), 42),
                          (14.52, (0.12, -2.45, 1.3), (0, 0.26, 1.36), 46),
                          (14.8, (0.12, -2.25, 1.32), (0, 0.26, 1.38), 48)])
        icon(bubble, cam, 0.25, 0.3, 0.42, t, 13.3, d=0.8, wob=0.004)
        for i, s in enumerate(stars):
            sx, sy = [(-0.36, 0.1), (-0.3, 0.34), (-0.1, 0.4), (0.36, 0.06), (-0.4, -0.06)][i]
            icon(s, cam, sx, sy, 0.1, t, 13.85 + i * 0.07, d=0.7)

    return update


def arm_still():
    """Picture for the bubble in shot 9: a very muscular arm."""
    reset()
    world_color("#ffd9a8", 0.8)
    h = hero(TEE_SPORT, sleeves=False, muscle=1.0, weight=0.62)
    h.deform(False)
    h.warm("L", (1, -0.05, 0.08), (-0.22, -0.15, 1))
    h.warm("R", (-0.25, 0, -1), (-0.1, -0.1, -1))
    h.fingers("L", 1.0)
    done(h)
    sun((55, 0, 35), 3.2, "#fff1da")
    area((-1.5, -1.5, 2), (0, 0, 1.4), 20, "#ffffff", shadow=False)
    cam = camera()
    el = h.world("lowerarm01.L")
    aim_cam(cam, el + Vector((-0.12, -1.6, 0.04)), el + Vector((-0.16, 0, 0.02)), 55)


# ============================================================ 10  water, not soda
def lathe(profile, material, parent=None, loc=(0, 0, 0), n=48, uv_span=None):
    """Surface of revolution from (radius, z) pairs; uv_span wraps a picture round it, centred on +Y."""
    verts = [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z)
             for r, z in profile for i in range(n + 1)]
    m = n + 1
    faces = [(j * m + i, j * m + i + 1, (j + 1) * m + i + 1, (j + 1) * m + i)
             for j in range(len(profile) - 1) for i in range(n)]
    me = bpy.data.meshes.new("lathe")
    me.from_pydata(verts, [], faces)
    if uv_span:
        uv = me.uv_layers.new()
        z0, z1 = profile[0][1], profile[-1][1]
        for poly in me.polygons:
            for li in poly.loop_indices:
                j, i = divmod(me.loops[li].vertex_index, m)
                uv.data[li].uv = (0.5 + (i / n - 0.25) * uv_span, (profile[j][1] - z0) / (z1 - z0))
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(material)
    o = bpy.data.objects.new("lathe", me)
    bpy.context.scene.collection.objects.link(o)
    o.parent, o.location = parent, loc
    return o


def bottle(x, y, z, kind):
    """kind: 'water' or 'soda'. About 27 cm tall, origin at the base."""
    e = empty((x, y, z), "bottle")
    soda = kind == "soda"
    body = mat("#3a0d07" if soda else "#8fd8ff", 0.04 if soda else 0.06, alpha=1.0 if soda else 0.62,
               emit=None if soda else 0.08)
    body.node_tree.nodes["Principled BSDF"].inputs["Coat Weight"].default_value = 1.0
    lathe([(0.001, 0.006), (0.030, 0.0), (0.043, 0.004), (0.047, 0.018), (0.044, 0.028), (0.047, 0.040),
           (0.047, 0.150), (0.043, 0.162), (0.047, 0.174), (0.045, 0.188), (0.034, 0.210), (0.020, 0.232),
           (0.0165, 0.243), (0.0165, 0.256), (0.020, 0.258), (0.020, 0.261), (0.015, 0.262)], body, e)
    art = mat("#ffffff", 0.35)
    nt = art.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(os.path.join(WORK, f"label_{kind}.png"), check_existing=True)
    b = nt.nodes["Principled BSDF"]
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 0.05 if kind == "water" else 0.18
    lathe([(0.0478, 0.052), (0.0478, 0.140)], art, e, uv_span=1.35)
    cap = mat("#d81f2a" if soda else "#1668c4", 0.35)
    ridged = [(0.0185, 0.260)] + [(0.0195 - 0.0012 * (i % 2), 0.262 + 0.003 * i) for i in range(8)]
    lathe(ridged + [(0.0165, 0.286), (0.001, 0.287)], cap, e, n=32)
    return e


KITCHEN_YAW = 0


def shot10():
    reset()
    sky("kiara_interior", yaw=KITCHEN_YAW, strength=0.75, blur=4)
    white = mat("#eef3f6", 0.35)
    for x in (-0.47, 0.47):
        box((0.06, 0.75, 1.2), (x, 0.24, 1.3), white)
        box((0.07, 0.04, 1.2), (x, -0.13, 1.3), mat("#cfd8de", 0.3, 0.5))
    box((1.0, 0.75, 0.06), (0, 0.24, 1.93), white)
    box((0.9, 0.5, 0.018), (0, 0.06, 1.0), mat("#bfe9ff", 0.08, alpha=0.45))
    box((0.9, 0.025, 0.035), (0, -0.19, 1.0), mat("#c9ced6", 0.25, 1))
    box((1.0, 0.75, 0.06), (0, 0.24, 0.72), white)
    for i, n in enumerate(("apple", "lime", "pomegranate", "avocado", "apple")):
        model(f"food_{n}_01", (-0.3 + i * 0.15, 0.02, 0.75), yaw=70 * i, scale=1.15)
    water = bottle(-0.085, 0.02, 1.01, "water")
    soda = bottle(0.14, 0.04, 1.01, "soda")
    h = hero(TEE_SPORT, shoes="shoes06")
    area((0, 0.2, 1.86), (0, -0.2, 1.0), 9, "#eaf7ff", size=0.5)
    area((0, 0.55, 1.4), (0, -0.5, 1.4), 5, "#ffffff", size=0.6, shadow=False)
    area((0.8, -1.2, 2.4), (0, -0.5, 1.4), 20, "#ffd9a8", size=1.0, shadow=False)
    halo = area((-0.085, 0.14, 1.12), (-0.085, 0.0, 1.12), 0.6, "#37c8ff", size=0.15, shadow=False)
    cam = shallow(camera(), 4.0)

    def update(t):
        reach = ease(t, 14.72, 15.1)
        pull = ease(t, 15.2, 15.72)
        h.deform(False)
        h.clear()
        h.place((0, -0.57, -0.07), (0, 0, 180))
        h.spine(bend=10 + 5 * reach * (1 - pull))
        h.head(nod=keys(t, [(14.52, 14), (15.0, 18), (15.72, 4)]),
               turn=keys(t, [(14.52, 12), (14.75, -12), (15.0, 8), (15.4, 0)]))
        h.warm("R", (0.28, 0, -1), (0.1, 0.25, -1))
        idle = Vector((-0.31, -0.42, 0.92))
        grab = Vector((-0.13, -0.075, 1.09))
        out = Vector((-0.2, -0.27, 1.27))
        wrist = idle.lerp(grab, reach).lerp(out, pull)
        h.reach("L", wrist, (-0.8, -0.3, -0.6), hand=(0.35, 0.9, 0.1))
        h.fingers("L", 0.15 + 0.65 * ease(t, 15.05, 15.2))
        h.smile(ease(t, 15.3, 15.6))
        hand = h.world("finger3-1.L")
        done(h)
        w = ease(t, 15.16, 15.24)
        held = Vector((hand.x + 0.035, hand.y + 0.03, hand.z - 0.1))
        water.location = Vector((-0.085, 0.02, 1.01)).lerp(held, w)
        halo.location = water.location + Vector((0, 0.12, 0.11))
        halo.data.energy = 0.2 + 0.2 * math.sin(t * 8) ** 2
        cam_keys(cam, t, [(14.52, (0.05, 0.66, 1.4), (0, -0.4, 1.33), 22),
                          (15.25, (0.0, 0.52, 1.38), (-0.02, -0.4, 1.32), 24),
                          (15.80, (-0.06, 0.4, 1.4), (-0.08, -0.4, 1.34), 27)])

    return update


# ============================================================ walking / running
def gait(h, phase, stride, lift, x0, y, bob, lean, arm_swing, elbow, rise=0.0):
    """Feet stay planted while the body travels: distance per cycle = 2 * stride."""
    h.clear()
    h.place((x0, y, -0.035 + bob * math.cos(4 * math.pi * phase)))
    h.spine(bend=lean, twist=6 * math.sin(2 * math.pi * phase))
    for s, k, off in (("L", 1, 0.0), ("R", -1, 0.5)):
        p = (phase + off) % 1.0
        if p < 0.5:
            fy, fz, toe = -stride / 2 + stride * p / 0.5, 0.0, -0.4
        else:
            u = (p - 0.5) / 0.5
            fy = stride / 2 - stride * (u * u * (3 - 2 * u))
            fz = lift * math.sin(math.pi * u) ** 0.8
            toe = -0.4 - 0.9 * math.sin(math.pi * u) * (1 - u)
        h.step(s, (x0 + 0.105 * k, y + fy - 0.02, 0.078 + fz), foot=(0.06 * k, -1, toe))
        swing = math.cos(2 * math.pi * p)  # opposite to the same-side leg
        up = Vector((0.2 * k, arm_swing * -swing, -1))
        fore = Vector((0.04 * k, arm_swing * -swing - elbow, -0.75 + rise))
        h.warm(s, up, fore)
        h.fingers(s, 0.5)


def shot11():
    reset()
    park()
    model("painted_wooden_bench", (-1.14, 0.0, 0.0), yaw=90, scale=0.85)
    h = hero(TEE_SPORT, shoes="shoes06")
    m = Human(name="sitter", outfit="male_casualsuit06", shoes="shoes05", hair="short02", weight=1.0, muscle=0.3)
    m.dress("sitter")
    m.deform(False)
    m.clear()
    m.place((-1.12, 0.0, 0.66 - 0.976), (0, 0, 90))
    m.spine(bend=18)
    for s, k in (("L", 1), ("R", -1)):
        m.step(s, (-0.62, 0.19 * k, 0.08), pole=(1, 0.3 * k, 0.4), foot=(1, 0.2 * k, -0.4))
    m.head(nod=30)
    ph = phone("feed")
    ph.scale = (1.15,) * 3
    pp = Vector((-0.66, 0.0, 1.035))
    for s, k in (("L", 1), ("R", -1)):
        m.reach(s, pp + Vector((-0.07, 0.085 * k, -0.075)), (-0.4, k, -0.5), hand=(0.6, -0.55 * k, 0.55))
        m.fingers(s, 0.55)
    head = m.world("head") + Vector((0.08, 0, 0.06))
    m.deform(True)
    ph.location = pp
    ph.rotation_mode = "QUATERNION"
    ph.rotation_quaternion = (head - pp).normalized().to_track_quat("Z", "Y")
    glow = area(pp + Vector((0.02, 0, 0.06)), head, 0.8, "#9fd4ff", size=0.12, shadow=False)
    cam = shallow(camera(), 1.0)
    v, stride = 1.15, 0.62

    def update(t):
        y = 0.95 - v * (t - 15.8)
        h.deform(False)
        gait(h, (v * (t - 15.8)) / (2 * stride), stride, 0.11, 0.08, y, 0.014, 3, 0.35, 0.3)
        h.head(nod=-4, turn=keys(t, [(16.2, 0), (16.55, -28), (16.95, 0)]))
        h.smile(0.5)
        done(h)
        u = ease(t, 16.82, 17.22)
        side_pos = Vector((3.25, y - 0.85, 1.38))
        side_tgt = Vector((-0.25, y + 0.02, 1.0))
        arc = Vector((0, -0.9, 0.45)) * math.sin(math.pi * u)  # swing clear of the walker's head
        aim_cam(cam, side_pos.lerp(head + Vector((-0.02, -0.42, 0.34)), u) + arc, side_tgt.lerp(pp, u), mix(38, 45, u))
        ph.location = pp + Vector((0, 0, 0.004 * math.sin(t * 9)))

    return update


def shot12():
    reset()
    park()
    finish_arch(-1.36)
    tape = Tape(-1.33, 1.08)
    h = hero(TEE_SPORT, shoes="shoes06", muscle=0.6)
    confetti = []
    random.seed(5)
    cols = [flat(c) for c in ("#ff5a5f", "#ffd166", "#4ecdc4", "#7c6cff", "#ffffff")]
    for i in range(70):
        q = quad(0.035, 0.022, cols[i % 5])
        confetti.append((q, Vector((random.uniform(-0.9, 1.1), random.uniform(-1.9, -0.6), random.uniform(2.3, 3.3))),
                         random.uniform(0.5, 1.1), random.uniform(0, 6)))
    cam = shallow(camera(), 0.9)
    v, stride, t0, t1, t2 = 2.5, 0.78, 17.46, 18.92, 19.46

    def dist(t):
        if t <= t1:
            return v * (t - t0)
        u = min(t, t2) - t1
        return v * (t1 - t0) + v * (u - u * u / (2 * (t2 - t1)))

    def update(t):
        y = 2.45 - dist(t)
        stop = ease(t, 19.02, 19.5)
        yc = 2.45 - dist(min(t, t1 + 0.18))
        back = keys(t, [(17.46, 2.65), (18.5, 2.9), (19.2, 2.55), (20.0, 2.15)])
        aim_cam(cam, (keys(t, [(17.46, 0.85), (18.6, 0.45), (20.0, 0.1)]), mix(yc, y, stop) - back,
                      keys(t, [(17.46, 1.9), (17.95, 1.85), (18.45, 1.45), (18.9, 1.25), (20.0, 1.38)])),
                (0.08, mix(yc, y, stop), keys(t, [(17.46, 1.1), (19.0, 1.2), (20.0, 1.32)])), keys(t, [(19.0, 38), (20.0, 44)]))
        h.deform(False)
        gait(h, dist(t) / (2 * stride), stride * (1 - 0.6 * stop), 0.26 * (1 - stop), 0.1, y,
             0.05 * (1 - stop), 13 * (1 - stop), 0.85 * (1 - stop), 1.0 * (1 - stop), 0.65 * (1 - stop))
        if stop > 0:
            for s, k in (("L", 1), ("R", -1)):
                foot = h.world(f"foot.{s}")
                h.step(s, foot.lerp(Vector((0.1 + 0.15 * k, y - 0.02, 0.078)), stop), foot=(0.15 * k, -1, -0.4))
        p = ease(t, 19.18, 19.5)
        if p > 0:
            sh = h.world("upperarm01.R")
            to_cam = (cam.location - sh).normalized()
            up = Vector((-0.2, 0, -1)).lerp(Vector((-0.18, -0.75, -0.35)) , p)
            fore = Vector((0, -0.5, -0.8)).lerp(to_cam + Vector((0.0, 0, 0.05)), p)
            h.warm("R", up, fore, fore + Vector((0.17, 0, 0.13)))
            h.fingers("R", 0.95, point=True)
            h.warm("L", (0.22, 0, -1), Vector((0.05, -0.6, -0.7)).lerp(Vector((0.02, -0.05, -1)), p))
        h.head(nod=mix(-2, 5, p), turn=0, tilt=-6 * ease(t, 19.5, 19.9))
        h.eyes(closed=keys(t, [(19.4, 0), (19.62, 1), (19.75, 1), (19.9, 0.1)]) * 0.35)
        h.smile(ease(t, 18.9, 19.3))
        h.mouth(0.35 * ease(t, 19.15, 19.4))
        done(h)
        tape.update(clamp((t - 18.86) / 0.45))
        for q, start, fall, ph_ in confetti:
            u = t - 18.9
            q.hide_render = u < 0
            if u >= 0:
                q.location = start + Vector((0.08 * math.sin(u * 5 + ph_), 0, -fall * u * 1.4))
                q.rotation_euler = (u * 5 + ph_, u * 3, ph_)

    return update


import random

SHOTS = {  # number: (start s, end s, builder)
    1: (0.0, 2.50, shot1), 2: (2.50, 3.72, shot2), 3: (3.72, 5.24, shot3), 4: (5.24, 7.52, shot4),
    5: (7.52, 8.70, shot5), 6: (8.70, 9.78, shot6), 7: (9.78, 11.02, shot7), 8: (11.02, 12.96, shot8),
    9: (12.96, 14.80, shot9), 10: (14.52, 15.80, shot10), 11: (15.80, 17.46, shot11), 12: (17.46, 20.0, shot12),
}
