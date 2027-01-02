#!/usr/bin/env python3
"""Browser player: export the baked shots, shrink them, add libraries and sound, zip.

  npm install && python3 scripts/build_web.py        (BLENDER=/path/to/blender if not on PATH)
"""
import hashlib, json, os, shutil, subprocess, sys
from pathlib import Path

from PIL import Image

root = Path(__file__).resolve().parents[1]
work, web = root / ".work", root / "web"
assets, tex, vendor = web / "assets", web / "assets" / "tex", web / "vendor"
BLENDER = os.environ.get("BLENDER", "blender")
sys.path.insert(0, str(root / "scripts"))


def export():
    shutil.rmtree(assets, ignore_errors=True)
    for n in range(1, 13):
        subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "1",
                        str(work / "pack" / "shots" / f"s{n:02d}.blend"), "-P", str(root / "blender" / "export_web.py"),
                        "--", str(n)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("exported shot", n, flush=True)


def textures():
    """Everything to WebP (max 2048, furniture/plants 1024); identical skies stored once."""
    rename = {}
    for f in sorted(tex.iterdir()):
        if f.suffix.lower() in (".png", ".jpg", ".jpeg"):
            im = Image.open(f)
            im = im.convert("RGBA" if "A" in im.getbands() or "transparency" in im.info else "RGB")
            limit = 2048 if f.name.startswith(("young_", "outfit_", "male_", "short0", "thought_")) else 1024
            im.thumbnail((limit, limit), Image.LANCZOS)
            target = f.with_suffix(".webp")
            if target.exists():
                target = f.with_name(f.stem + "_" + f.suffix[1:] + ".webp")
            im.save(target, quality=92, method=4)
            rename[f.name] = target.name
            f.unlink()
    seen = {}
    for f in sorted(tex.glob("*.hdr")):
        digest = hashlib.md5(f.read_bytes()).hexdigest()
        if digest in seen:
            rename[f.name] = seen[digest]
            f.unlink()
        else:
            seen[digest] = f.name

    def walk(x):
        if isinstance(x, dict):
            return {k: walk(v) for k, v in x.items()}
        if isinstance(x, str):
            return rename.get(x, x)
        return x

    for f in assets.glob("s*.json"):
        d = json.loads(f.read_text())
        d["materials"], d["sky"] = walk(d["materials"]), walk(d["sky"])
        f.write_text(json.dumps(d, separators=(",", ":")))


def extras():
    from sound import prepare
    (assets / "soundtrack.wav").unlink(missing_ok=True)
    for d in ("sfx", "beds"):
        shutil.rmtree(assets / d, ignore_errors=True)
        (assets / d).mkdir(parents=True)
    sounds = []
    for f in sorted(prepare().glob("*.wav")):
        shutil.copy(f, assets / "sfx")
        if f.stem != "voice":
            sounds.append(f.stem)
    beds = []  # vocal background variations: any audio file put in assets/audio/beds/
    for f in sorted((root / "assets" / "audio" / "beds").glob("*.*")):
        shutil.copy(f, assets / "beds")
        beds.append({"name": f.stem.replace("_", " "), "file": f"beds/{f.name}"})
    (assets / "sounds.json").write_text(json.dumps({"sounds": sounds, "beds": beds}))
    shutil.copyfile(root / "assets" / "audio" / "timeline.json", assets / "timeline.json")
    shutil.copyfile(root / "captions.json", assets / "captions.json")
    shutil.copyfile(root / "assets" / "fonts" / "Cairo.ttf", assets / "Cairo.ttf")
    shutil.copyfile(root / "assets" / "fonts" / "OFL.txt", assets / "OFL.txt")
    modules = root / "node_modules"
    shutil.rmtree(vendor, ignore_errors=True)
    (vendor / "addons" / "libs").mkdir(parents=True)
    for name in ("three.module.js", "three.core.js"):
        shutil.copy(modules / "three" / "build" / name, vendor / name)
    jsm = modules / "three" / "examples" / "jsm"
    for d in ("loaders", "postprocessing", "shaders", "lights", "utils", "math"):
        shutil.copytree(jsm / d, vendor / "addons" / d)
    shutil.copy(jsm / "libs" / "meshopt_decoder.module.js", vendor / "addons" / "libs")
    shutil.copy(modules / "mp4-muxer" / "build" / "mp4-muxer.mjs", vendor)
    shutil.copy(modules / "three" / "LICENSE", vendor / "three-LICENSE")
    shutil.copy(modules / "mp4-muxer" / "LICENSE", vendor / "mp4-muxer-LICENSE")


def main():
    if "--no-export" not in sys.argv:
        export()
        subprocess.run(["node", str(root / "scripts" / "optimize_glb.mjs"), str(assets)], check=True)
        textures()
    extras()
    out = root / "out" / "web_player.zip"
    out.parent.mkdir(exist_ok=True)
    out.unlink(missing_ok=True)
    subprocess.run(["zip", "-qr", str(out), "."], cwd=web, check=True)
    size = sum(f.stat().st_size for f in assets.rglob("*") if f.is_file()) / 1e6
    print(f"{out}  {out.stat().st_size / 1e6:.0f} MB (assets {size:.0f} MB)")


if __name__ == "__main__":
    main()
