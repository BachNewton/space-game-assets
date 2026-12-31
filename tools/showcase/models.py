"""python models.py [--deploy] : gathers every finished model into downloads/models, with models.json, the list the showcase page reads.

New models appear on the page by themselves once this has run with --deploy. The host is a Cloudflare Worker that only holds files (no code,
no R2), so it can't cost anything on the free plan. Its limits are 20,000 files of 25 MiB: larger models are cut into pieces the viewer joins.
Left out: the plain officers the human crew is built from, and the loose clothing parts of the people kits.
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
CLASS = [("_bridge", "Bridge"), ("_engine_room", "Engine room"), ("_medical_bay", "Medical bay"), ("_ward", "Hospital ward")]


def describe(path):
    """name, group and kind of a model, from where it lies and what it is called."""
    d, f = os.path.split(path[:-4])
    top, sub = d.split("/")[0], d.split("/")[1:]
    place = "/".join(sub)
    if place.startswith("people-kit"):
        return "People from the kit" + (f": {nice(sub[1])}" if len(sub) > 1 else ": " + nice(f[:-4]) if top == "made-people" else ""), "People", "kit"
    if place == "home-system/bodies":
        return nice(f), "Worlds", "world"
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
    if place == "nebulae":
        return nice(f.replace("_flythrough", "")), "Nebulae", "nebula"
    if place in ("damage", "space", "asteroids", "debris"):
        return nice(f), {"damage": "Damage and wreck", "space": "In space"}.get(place, nice(place)), "thing"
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
    if "LOD" in f:
        return "Ship, simpler copy " + f[-1], "Outside", "thing"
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


for a, ds, fs in os.walk(ROOT):
    ds[:] = sorted(d for d in ds if d not in SKIP)
    for f in sorted(fs):
        if not f.endswith(".glb"):
            continue
        src = os.path.join(a, f)
        rel = os.path.relpath(src, ROOT).replace(os.sep, "/")
        size, when = os.path.getsize(src), os.path.getmtime(src)
        name, group, kind = describe(rel)
        item = dict(set=rel.split("/")[0], file=rel, name=name, group=group, kind=kind, size=size, sum=hashlib.md5(open(src, "rb").read()).hexdigest()[:12])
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

order = ["Outside", "Inside", "People", "Equipment", "Worlds", "Damage and wreck", "In space", "Effects"]
first = lambda m: (0 if m["name"] in ("Ship", "Bridge", "Crew", "Capital city") else 1 if m["name"].startswith("Small craft") else 2 if m["name"].startswith("Station") else 3)
found.sort(key=lambda m: (m["set"], order.index(m["group"]) if m["group"] in order else 50, m["group"], first(m), m["name"]))
json.dump(found, open(os.path.join(OUT, "models.json"), "w", encoding="utf-8"), separators=(",", ":"))
open(os.path.join(OUT, "_headers"), "w", newline="\n").write("/*\n  Access-Control-Allow-Origin: *\n  X-Robots-Tag: noindex\n")
for a, ds, fs in os.walk(OUT):                                      # models that no longer exist; web.py looks after the films
    ds[:] = [d for d in ds if d != "films"]
    for f in fs:
        if os.path.relpath(os.path.join(a, f), OUT).replace(os.sep, "/") not in wanted:
            os.remove(os.path.join(a, f))
big = max(os.path.getsize(os.path.join(OUT, f)) for f in wanted)
print(f"MODELS {len(found)} in {len(wanted)} files, {sum(m['size'] for m in found) / 1e9:.2f} GB, {sum('pieces' in m for m in found)} in pieces, largest file {big / 2 ** 20:.1f} MiB", flush=True)
assert len(wanted) < FILES and big <= 25 * 2 ** 20
if "--deploy" in sys.argv:
    if any([subprocess.run([sys.executable, os.path.join(ROOT, "tools", n), *a]).returncode for n, *a in (["clips.py"], ["interface.py"], ["ports.py"], ["zfight.py", "--published"])]):
        sys.exit("NOT PUBLISHED: run tools/finish.py on the models above, then try again")
    npx = shutil.which("npx")
    sys.exit(subprocess.run([npx, "--yes", "wrangler@4.172.0", "deploy", "--config", os.path.join(HERE, "host", "wrangler.jsonc")], env=dict(os.environ, WRANGLER_SEND_METRICS="false")).returncode)
