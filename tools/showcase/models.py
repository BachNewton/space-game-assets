"""python models.py [--deploy] : gathers every finished model into downloads/models, with models.json, the list the showcase page reads.

New models appear on the page by themselves once this has run with --deploy. The host is a Cloudflare Worker that only holds files (no code,
no R2), so it can't cost anything on the free plan. Its limits are 20,000 files of 25 MiB: larger models are cut into pieces the viewer joins.
Left out: the plain officers the human crew is built from, and the loose clothing parts of the people kits. The lighter versions for a distance
(_LOD1 and so on) are only named, under the model they belong to; the releases hold the files.
The sky goes along too, with sky.json as its list: the stars, the galaxy's band as a picture small enough for the web, and the nebulae as flat tiles.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "downloads", "models")
SKIP = {".git", ".github", "tools", "officer-base", "downloads", "renders", "video", "raw", "parts", "clothes", "field", "__pycache__"}
PIECE, FILES = 24 * 2 ** 20, 20000
sys.path.insert(0, HERE)
from data import CIVIL, SETS                                        # noqa: E402

SMALL = {"of", "the", "at", "on", "and", "in", "to", "aa"}
nice = lambda s: " ".join(w if w in SMALL and i else w[:1].upper() + w[1:] for i, w in enumerate(s.replace("-", "_").replace("_s_", "'s_").split("_")))
MAIN = {s[0]: s[8] for s in SETS}
CLASS = [("_bridge", "Bridge"), ("_engine_room", "Engine room"), ("_medical_bay", "Medical bay"), ("_ward", "Hospital ward"),
         ("_briefing", "Briefing room"), ("_security", "Security"), ("_officer_quarters", "Officer quarters"), ("_crew_quarters", "Crew quarters"), ("_transporter", "Transporter room"), ("_hallways", "Hallways"),
         ("_science_lab", "Science lab"), ("_commons", "Commons"), ("_cargo", "Cargo bay"), ("_promenade", "Promenade"), ("_arrivals", "Arrivals"), ("_missing", "Register of the Missing")]


def describe(path):
    """name, group and kind of a model, from where it lies and what it is called."""
    d, f = os.path.split(path[:-4])
    top, sub = d.split("/")[0], d.split("/")[1:]
    place = "/".join(sub)
    if place.startswith("people-kit"):
        return "People from the kit" + (f": {nice(sub[1])}" if len(sub) > 1 else ": " + nice(f[:-4]) if top == "made-people" else ""), "People", "kit"
    if place == "home-system/bodies":
        return nice(f), "Worlds", "world"
    if top == "plants":
        return nice(f), "Plants", "thing"
    if place == "capital":
        return "Capital city", "Worlds", "city"
    if place == "crew":
        return nice(f), "People", "person"
    if place == "civilians":
        return nice(f.split("_", 1)[1]), "People", "person"
    if place == "equipment":
        return nice(f), "Equipment", "thing"
    if place == "effects":
        return nice(f), "Effects", "effect"
    if place == "explosions":
        return nice(f), "Explosions", "effect"
    if place in ("damage", "space", "asteroids", "debris"):
        return nice(f), {"damage": "Damage and wreck", "space": "In space"}.get(place, nice(place)), "thing"
    if top in ("trade", "mining") and sub:                              # crates by people and size, deposits by what is left in them
        group = {"containers": "Crates and containers", "loads": "Crate loads", "market": "At the market", "materials": "Raw materials", "tags": "Tags for crates"}.get(sub[0], nice(sub[0]))
        if m := re.match(r"(\w+)_crate_(s|m|l|xl)$", f):
            return f"{nice(m[1])} crate, {dict(s='small', m='medium', l='large', xl='walk-in')[m[2]]}", group, "thing"
        if m := re.match(r"(crate|tank)_(\w+)$", f):
            return f"{nice(m[2])} {m[1]}", group, "thing"
        if m := re.match(r"(\w+)_(ground|asteroid)_(whole|half|empty)$", f):
            return f"{nice(m[1])} {dict(ground='in the ground', asteroid='in an asteroid')[m[2]]}, {dict(whole='whole', half='half mined', empty='used up')[m[3]]}", group, "thing"
        if sub[0] == "tags":
            return f"{nice(f[:-4])} tag", group, "thing"
        if m := re.match(r"load_(\w+)_(cold|fragile)$", f):
            return f"{nice(m[1])}, for the {m[2]} crate", group, "thing"
        return nice(f[5:] if sub[0] == "loads" else f) + (", packed" if sub[0] == "materials" and not f.endswith("_pieces") else ""), group, "thing"
    if f.startswith("rogue_"):
        names = dict(rogue_planet="Rogue planet", rogue_moon="Its moon", rogue_planet_crack="The crack, with a way down", rogue_planet_dark="The dark plain")
        return names[f], "Rogue planet", "world" if f in ("rogue_planet", "rogue_moon") else "ground"
    if sub:
        return nice(f), nice(sub[-1]), "thing"
    ship, craft, station = MAIN.get(top, ("", "", ""))
    if f in (ship, craft, station):
        return {ship: "Ship", craft: f"Small craft: {nice(craft)}", station: f"Station: {nice(station)}"}[f], "Outside", "thing"
    for end, name in CLASS:
        if f.endswith(end):
            return (name if top in MAIN else f"{nice(f[:-len(end)])}: {name.lower()}"), "Inside", "room"
    if "airlock" in f:
        return "Airlock" + (" 2" if f.endswith("02") else ""), "Inside", "room"
    if re.search(r"_eva$", f):
        return "Spacesuit" if top in MAIN else nice(f[:-4]) + " spacesuit", "People", "person"
    if re.search(r"_(crew|civilian|small)$", f):
        return ("Crew" if f.count("_") == 1 and top in MAIN else nice(f)), "People", "person"
    if f in CIVIL:
        return CIVIL[f], "Outside", "thing"
    if re.search(r"_(damaged|derelict)$", f):
        return nice(f), "Damage and wreck", "thing"
    return nice(f), "Outside" if top == "civilian-ships" else "Equipment", "thing"


def people(folder):
    """The kit's ready-rolled people, as the parts to show and the colors to give them."""
    kit, rolled = (json.load(open(os.path.join(folder, n), encoding="utf-8")) for n in ("kit.json", "people.json"))
    out = []
    for group, crowd in rolled.items():
        for p in crowd:
            tone = kit["skin_tones"][p["skin_tone"]]
            show = [kit["outfits"][p["outfit"]]["node"], "Face_" + p["face"]] + [f"Extra_{e}_{p['face']}" for e in p["face_extras"]] + ["Gear_" + g for g in p["gear"]]
            show += [f"Rank_{p['outfit']}_{i + 1}" for i in range(p["rank"])]
            if p["hair"] and kit["hair"][p["hair"]]["node"]:
                show.append(f"Hair_{p['hair']}_{p['face']}")
            out.append(dict(group=nice(group), show=show, head=tone["pictures"][p["hair_color"]], skin=tone["skin_linear"],
                            dyes={m: kit["dye_colors"][c] for m, c in p["dyes"].items()}, shape=p["shape"], height=p["height"]))
    return out


found, wanted = [], {"models.json", "_headers"}


def copy(src, rel):
    dst = os.path.join(OUT, rel)
    wanted.add(rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if not os.path.exists(dst) or os.path.getmtime(dst) != os.path.getmtime(src) or os.path.getsize(dst) != os.path.getsize(src):
        shutil.copy2(src, dst)


HOLD = os.path.join(ROOT, "tools", "slots", "hold")                       # models still being made: one path or start of a path on each line, and they stay off the site
held = tuple(open(HOLD, encoding="utf-8").read().split()) if os.path.exists(HOLD) else ()
for a, ds, fs in os.walk(ROOT):
    ds[:] = sorted(d for d in ds if d not in SKIP)
    for f in sorted(fs):
        if not f.endswith(".glb") or re.search(r"_LOD\d\.glb$|_flythrough\.glb$|_sections\.glb$", f):       # lighter versions belong to their full model, which lists them; the page shows nebulae as volumes; breakaway sections need a game that hides what is whole or hurt
            continue
        src = os.path.join(a, f)
        rel = os.path.relpath(src, ROOT).replace(os.sep, "/")
        if held and rel.startswith(held):
            continue
        size, when = os.path.getsize(src), os.path.getmtime(src)
        name, group, kind = describe(rel)
        item = dict(set=rel.split("/")[0], file=rel, name=name, group=group, kind=kind, size=size, sum=hashlib.md5(open(src, "rb").read()).hexdigest()[:12])
        lighter = [n for n in (f"{f[:-4]}_LOD{k}.glb" for k in (1, 2, 3)) if n in fs]
        if lighter:
            item["lighter"] = lighter
        if size > PIECE:
            item["pieces"] = -(-size // PIECE)
            with open(src, "rb") as s:
                for i in range(item["pieces"]):
                    part, data = f"{rel}.{i}", s.read(PIECE)
                    dst = os.path.join(OUT, part)
                    wanted.add(part)
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    if not os.path.exists(dst) or os.path.getmtime(dst) != when or os.path.getsize(dst) != len(data):
                        with open(dst, "wb") as o:
                            o.write(data)
                        os.utime(dst, (when, when))
        else:
            copy(src, rel)
        if kind == "kit":
            item["people"] = os.path.dirname(rel) + "/looks.json"
            looks = people(a)
            for p in {x["head"] for x in looks}:
                copy(os.path.join(a, p), os.path.dirname(rel) + "/" + p)
            wanted.add(item["people"])
            json.dump(looks, open(os.path.join(OUT, item["people"]), "w", encoding="utf-8"), separators=(",", ":"))
        found.append(item)

md5 = lambda f: hashlib.md5(open(f, "rb").read()).hexdigest()[:12]


def web_band(width):
    """The band as a JPEG. It is stored bright, and the page darkens it: a dark JPEG would show steps."""
    rel, src = f"shared/sky/band_{width}.jpg", os.path.join(ROOT, "shared", "sky", "galaxy_band.exr")
    dst = os.path.join(OUT, rel)
    wanted.add(rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src):
        os.environ["OPENCV_IO_ENABLE_OPENEXR"] = "1"
        import cv2
        import numpy as np
        a = cv2.resize(cv2.imread(src, cv2.IMREAD_UNCHANGED)[..., :3], (width, width // 2), interpolation=cv2.INTER_AREA).clip(0, 1)
        a = np.where(a < .0031308, a * 12.92, 1.055 * np.maximum(a, 1e-8) ** (1 / 2.4) - .055) * 255
        cv2.imwrite(dst, np.round(a).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 92, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444])
    return rel


def sky():
    """What the page needs for the sky: where each culture's star is, the files, and every nebula with its numbers."""
    here = lambda *a: os.path.join(ROOT, "shared", *a)
    stars, volumes = (json.load(open(here(*f), encoding="utf-8")) for f in (("sky", "stars.json"), ("nebulae", "volumes", "volumes.json")))
    for f in ("sky/stars.bin", "sky/nebula.glsl", "nebulae/volumes/detail_atlas.png"):
        copy(here(*f.split("/")), "shared/" + f)
    clouds = []
    for name, n in volumes["nebulae"].items():
        files = [f"shared/nebulae/volumes/{name}{e}" for e in ("_atlas.png", "_light_atlas.png")]
        for f in files:
            copy(os.path.join(ROOT, f), f)
        sizes = [os.path.getsize(os.path.join(ROOT, f)) for f in files]
        clouds.append(dict(set="shared", file=f"shared/nebulae/volumes/{name}", name=nice(name), group="Nebulae", kind="nebula", size=sum(sizes), sizes=sizes,
                           sum=md5(os.path.join(ROOT, files[0])) + md5(os.path.join(ROOT, files[1])), files=files, size_m=volumes["size_m"], scale=[n["gas_scale"], n["dust_scale"], n["light_scale"]], stars=n["stars"]))
    out = dict(stars="shared/sky/stars.bin", count=stars["count"], bytes_per_star=stars["bytes_per_star"], bands={w: web_band(w) for w in (8192, 4096)},
               systems={s["folder"]: dict(name=s["name"], xyz=s["xyz"], index=s["index"]) for s in stars["systems"]},
               shader="shared/sky/nebula.glsl", detail=dict(file="shared/nebulae/volumes/detail_atlas.png", size=os.path.getsize(here("nebulae", "volumes", "detail_atlas.png"))), nebulae=clouds)
    out["sums"] = {f: md5(os.path.join(OUT, f)) for f in [out["stars"], out["shader"], out["detail"]["file"], *out["bands"].values()]}
    wanted.add("sky.json")
    json.dump(out, open(os.path.join(OUT, "sky.json"), "w", encoding="utf-8"), separators=(",", ":"))


sky()
order = ["Outside", "Inside", "People", "Equipment", "Worlds", "Damage and wreck", "In space", "Effects"]
first = lambda m: (0 if m["name"] in ("Ship", "Bridge", "Crew", "Capital city") else 1 if m["name"].startswith("Small craft") else 2 if m["name"].startswith("Station") else 3)
found.sort(key=lambda m: (m["set"], order.index(m["group"]) if m["group"] in order else 50, m["group"], first(m), m["name"]))
json.dump(found, open(os.path.join(OUT, "models.json"), "w", encoding="utf-8"), separators=(",", ":"))
open(os.path.join(OUT, "_headers"), "w", newline="\n").write("/*\n  Access-Control-Allow-Origin: *\n  X-Robots-Tag: noindex\n")
for a, _, fs in os.walk(OUT):                                       # models that no longer exist
    for f in fs:
        if os.path.relpath(os.path.join(a, f), OUT).replace(os.sep, "/") not in wanted:
            os.remove(os.path.join(a, f))
big = max(os.path.getsize(os.path.join(OUT, f)) for f in wanted)
print(f"MODELS {len(found)} in {len(wanted)} files, {sum(m['size'] for m in found) / 1e9:.2f} GB, {sum('pieces' in m for m in found)} in pieces, largest file {big / 2 ** 20:.1f} MiB", flush=True)
assert len(wanted) < FILES and big <= 25 * 2 ** 20
if "--deploy" in sys.argv:
    if any([subprocess.run([sys.executable, os.path.join(ROOT, "tools", n), *a]).returncode for n, *a in (["clips.py"], ["interface.py"], ["ports.py"], ["grips.py"], ["zfight.py", "--published"])]):
        sys.exit("NOT PUBLISHED: run tools/finish.py on the models above, then try again")
    npx = shutil.which("npx")
    sys.exit(subprocess.run([npx, "--yes", "wrangler@4.172.0", "deploy", "--config", os.path.join(HERE, "host", "wrangler.jsonc")], env=dict(os.environ, WRANGLER_SEND_METRICS="false")).returncode)
