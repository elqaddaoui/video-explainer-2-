"""Render every shot and build out/final.mp4. Needs only Blender (5.2 or newer).

  blender -b --factory-startup -P make_video.py                    full quality, 1080x1920
  blender -b --factory-startup -P make_video.py -- --draft         quick low-res test
  blender -b --factory-startup -P make_video.py -- --cycles        path traced (slower, more realistic)
  options: --samples N   --scale PERCENT   --shots 3,4
Finished frames are skipped, so a stopped render can simply be started again.
"""
import bpy, json, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = lambda name, default: argv[argv.index(name) + 1] if name in argv else default
DRAFT, CYCLES = "--draft" in argv, "--cycles" in argv
SCALE = int(opt("--scale", 33 if DRAFT else 100))
SAMPLES = int(opt("--samples", 8 if DRAFT else (96 if CYCLES else 64)))
TAG = f"{'cycles' if CYCLES else 'eevee'}_{SCALE}_{SAMPLES}"
FRAMES = os.path.join(HERE, "frames", TAG)
SEQ = os.path.join(HERE, "frames", TAG + "_final")
FPS, TOTAL, W, H = 24, 480, 1080, 1920
RANGES = {1: (0, 60), 2: (60, 89), 3: (89, 126), 4: (126, 180), 5: (180, 209), 6: (209, 235), 7: (235, 264),
          8: (264, 311), 9: (311, 355), 10: (348, 379), 11: (379, 419), 12: (419, 480)}
WHIP = {56: 18, 57: 42, 58: 76, 59: 112, 60: 100, 61: 56, 62: 20}
PUNCH = [(s, 0.07, 0.30) for s in (3.72, 5.24, 7.52, 8.70, 9.78, 11.02, 12.96, 15.80, 17.46)]
PUNCH += [(t, 0.05, 0.40) for t in (3.02, 4.45, 12.30, 13.95, 15.22, 18.92)]


def frame_path(shot, f):
    return os.path.join(FRAMES, f"s{shot:02d}", f"{f:04d}.png")


def use_gpu():
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            return kind
    return None


def render_shot(n):
    todo = [f for f in range(*RANGES[n]) if not os.path.exists(frame_path(n, f))]
    if not todo:
        return
    bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "shots", f"s{n:02d}.blend"))
    sc = bpy.context.scene
    sc.render.resolution_percentage = SCALE
    if CYCLES:
        sc.render.engine = "CYCLES"
        sc.cycles.samples = SAMPLES
        sc.cycles.use_denoising = True
        sc.cycles.transparent_max_bounces = 32
        sc.cycles.device = "GPU" if use_gpu() else "CPU"
    else:
        sc.eevee.taa_render_samples = SAMPLES
        sc.eevee.shadow_ray_count, sc.eevee.shadow_step_count = 2, 8
        sc.eevee.shadow_resolution_scale = 1.0
        if n != 10:                                    # same lighting balance as the preview renders
            for o in sc.objects:
                if o.type == "LIGHT" and o.data.type == "AREA":
                    o.data.use_shadow = False
    os.makedirs(os.path.dirname(frame_path(n, 0)), exist_ok=True)
    for f in todo:
        t0 = time.time()
        sc.frame_set(f)
        tmp = frame_path(n, f)[:-4] + ".tmp.png"
        sc.render.filepath = tmp
        bpy.ops.render.render(write_still=True)
        os.replace(tmp, frame_path(n, f))
        print(f"SHOT {n} frame {f} of {RANGES[n][1] - 1}: {time.time() - t0:.1f}s", flush=True)


def load(path):
    """Image file -> float array, top row first, values exactly as stored."""
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)[::-1]


def save(rgb, path):
    h, w = rgb.shape[:2]
    img = bpy.data.images.new("out", w, h, alpha=True)
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = rgb[::-1]
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw, img.file_format = path, "PNG"
    img.save()
    bpy.data.images.remove(img)


def blur_x(a, k):
    pad = np.pad(a, ((0, 0), (k // 2 + 1, k // 2), (0, 0)), mode="edge")
    c = np.cumsum(pad, axis=1, dtype=np.float64)
    return ((c[:, k:] - c[:, :-k]) / k)[:, :a.shape[1]].astype(np.float32)


def resample(a, left, top, cw, ch):
    """Bilinear crop (left, top, cw, ch) of a, stretched to 1080x1920."""
    h, w = a.shape[:2]
    x = np.clip(left + (np.arange(W) + 0.5) * cw / W - 0.5, 0, w - 1)
    y = np.clip(top + (np.arange(H) + 0.5) * ch / H - 0.5, 0, h - 1)
    x0, y0 = x.astype(int), y.astype(int)
    x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
    fx, fy = (x - x0).astype(np.float32)[None, :, None], (y - y0).astype(np.float32)[:, None, None]
    rows = a[y0] * (1 - fy) + a[y1] * fy
    return rows[:, x0] * (1 - fx) + rows[:, x1] * fx


def sharpen(a, amount=0.55):
    blur = a.copy()
    for axis in (0, 1):
        blur = 0.5 * blur + 0.25 * (np.roll(blur, 1, axis) + np.roll(blur, -1, axis))
        blur = 0.5 * blur + 0.25 * (np.roll(blur, 2, axis) + np.roll(blur, -2, axis))
    return np.clip(a + amount * (a - blur), 0, 1)


def assemble():
    os.makedirs(SEQ, exist_ok=True)
    caps = json.load(open(os.path.join(HERE, "captions", "frames.json")))
    cache = {}
    for f in range(TOTAL):
        t = f / FPS
        shots = [n for n, r in RANGES.items() if r[0] <= f < r[1]]
        a = load(frame_path(shots[0], f))[..., :3]
        if len(shots) == 2:                            # cross-dissolve 9 -> 10
            w = (f - RANGES[shots[1]][0] + 1) / (RANGES[shots[0]][1] - RANGES[shots[1]][0] + 1)
            a = a * (1 - w) + load(frame_path(shots[1], f))[..., :3] * w
        h, w = a.shape[:2]
        if f in WHIP:
            a = blur_x(a, max(1, round(WHIP[f] * w / 900)))
        zoom = 1.0 + sum(z * (1 - (t - s) / d) ** 2 for s, z, d in PUNCH if s <= t < s + d)
        cw, ch = w / zoom, h / zoom
        a = resample(a, (w - cw) / 2, (h - ch) * 0.45, cw, ch)
        if t < 11.02:
            a = np.clip(a, 0, 1) ** (1 / 1.12)
        a = sharpen(a)
        cap = caps.get(str(f))
        if cap:
            name, x, y = cap
            if name not in cache:
                cache[name] = load(os.path.join(HERE, "captions", name))
            c = cache[name]
            ch_, cw_ = c.shape[:2]
            x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + cw_, W), min(y + ch_, H)
            c = c[y0 - y:y1 - y, x0 - x:x1 - x]
            a[y0:y1, x0:x1] = a[y0:y1, x0:x1] * (1 - c[..., 3:]) + c[..., :3] * c[..., 3:]
        save(a, os.path.join(SEQ, f"{f:04d}.png"))
        if f % 48 == 0:
            print(f"assembling {f}/{TOTAL}", flush=True)


def encode():
    bpy.ops.wm.read_homefile(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps, sc.frame_start, sc.frame_end = FPS, 1, TOTAL
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
    sc.view_settings.view_transform = "Standard"
    ed = sc.sequence_editor_create()
    strip = ed.strips.new_image("frames", os.path.join(SEQ, "0000.png"), 2, 1)
    for f in range(1, TOTAL):
        strip.elements.append(f"{f:04d}.png")
    ed.strips.new_sound("sound", os.path.join(HERE, "audio", "soundtrack.wav"), 1, 1)
    r = sc.render
    r.image_settings.media_type = "VIDEO"
    r.image_settings.file_format = "FFMPEG"
    r.ffmpeg.format, r.ffmpeg.codec = "MPEG4", "H264"
    r.ffmpeg.constant_rate_factor, r.ffmpeg.ffmpeg_preset = "PERC_LOSSLESS", "GOOD"
    r.ffmpeg.audio_codec, r.ffmpeg.audio_bitrate = "AAC", 192
    r.ffmpeg.audio_mixrate, r.ffmpeg.audio_channels = 48000, "STEREO"
    out = os.path.join(HERE, "out", f"final{'' if TAG == 'eevee_100_64' else '_' + TAG}.mp4")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    r.filepath = out
    bpy.ops.render.render(animation=True)
    print("DONE ->", out)


only = [int(x) for x in opt("--shots", "").split(",") if x]
for n in only or RANGES:
    render_shot(n)
if not only:
    assemble()
    encode()
