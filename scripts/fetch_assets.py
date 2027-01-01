#!/usr/bin/env python3
"""Download the CC0 Poly Haven textures and sky used by the scenes -> .work/assets/ph/."""
import json, pathlib, urllib.request

root = pathlib.Path(__file__).resolve().parents[1]
dest = root / ".work" / "assets" / "ph"
TEXTURES = ["wood_floor_worn", "rough_linen", "painted_plaster_wall", "cotton_jersey",
            "leafy_grass", "asphalt_track", "wood_floor"]
HDRIS = ["sunny_vondelpark", "kiara_interior"]
MODELS = ["Sofa_01", "potted_plant_01", "ClassicNightstand_01", "painted_wooden_bench", "street_lamp_01",
          "shrub_03", "shrub_04", "food_apple_01", "food_pomegranate_01", "food_lime_01", "food_avocado_01"]
MAPS = {"Diffuse": "diff", "nor_gl": "nor", "Rough": "rough"}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "video-explainer"}), timeout=90).read()


def save(url, path):
    if not path.exists():
        path.write_bytes(get(url))
        print(path.name, path.stat().st_size // 1024, "KB")


dest.mkdir(parents=True, exist_ok=True)
for name in TEXTURES:
    files = json.loads(get(f"https://api.polyhaven.com/files/{name}"))
    for key, short in MAPS.items():
        if key in files:
            save(files[key]["1k"]["jpg"]["url"], dest / f"{name}_{short}.jpg")
for name in HDRIS:
    files = json.loads(get(f"https://api.polyhaven.com/files/{name}"))
    save(files["hdri"]["4k"]["hdr"]["url"], dest / f"{name}.hdr")
for name in MODELS:
    entry = json.loads(get(f"https://api.polyhaven.com/files/{name}"))["blend"]["1k"]["blend"]
    folder = dest / name
    folder.mkdir(exist_ok=True)
    save(entry["url"], folder / f"{name}.blend")
    for rel, f in entry.get("include", {}).items():
        (folder / rel).parent.mkdir(parents=True, exist_ok=True)
        save(f["url"], folder / rel)
