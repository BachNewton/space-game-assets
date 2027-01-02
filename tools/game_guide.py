"""Checks that building-a-game.md, the guide for agents that build a game with these assets, still says what is true.

    python tools/game_guide.py               compares it with the files, the catalog and every published model
    python tools/game_guide.py --reviewed    the same, and records that it was read against the guides as they are now

Publishing and releasing stop if something it says is no longer so. What a script can't judge is the meaning: when a guide it rests on
changes, this names that guide. Read what changed, correct building-a-game.md, then run it with --reviewed. Publishing only reminds; releasing stops.
Needs downloads/models/models.json, which tools/showcase/models.py makes.
"""
import hashlib
import json
import os
import re
import struct
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUIDE = "building-a-game.md"
SEEN = os.path.join(ROOT, "tools", "game_guide.json")
RESTS_ON = ["catalog/README.md", "catalog/versions.json", "interior-standard.md", "docking-standard.md", "people-kits.md", "effects/README.md", "ui/style.md",
            "shared/README.md", "shared/ground/README.md", "shared/sky/README.md", "changes.md", "LICENSE.md", "tools/release.py"]
SECTIONS = {3: "Weapons", 11: "Damage", 10: "Movement"}          # of universe-guide.md, as the guide names them


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def header(path):
    with open(path, "rb") as f:
        f.read(12)
        return json.loads(f.read(struct.unpack("<II", f.read(8))[0]))


def problems(text):
    bad = []
    tracked = set(subprocess.run(["git", "-C", ROOT, "ls-files"], capture_output=True, text=True, encoding="utf-8", check=True).stdout.split("\n"))
    for p in sorted(set(re.findall(r"`([\w./<>*-]+\.(?:md|json|py)|[\w-]+/[\w/<>*-]+)`", text))):
        like = re.compile(re.sub(r"<[^>]*>|\\\*", "[^/]+", re.escape(p).replace(r"\<", "<").replace(r"\>", ">")) + "$")
        if not any(like.match(t) for t in tracked):
            bad.append(f"names {p}, which isn't in Git")
    for a, b in (("AGENTS.md", "CLAUDE.md"), ("CLAUDE.md", GUIDE), (GUIDE, "CLAUDE.md")):          # whichever file an agent loads leads to the others
        if f"]({b})" not in "\n".join(read(a).split("\n")[:8]):
            bad.append(f"can't be found: {a} doesn't link to {b} at its top")
    for n, word in SECTIONS.items():
        if f"## {n}. {word}" not in read("universe-guide.md"):
            bad.append(f"points to section {n} of universe-guide.md for {word}")

    cat = json.loads(read("catalog/catalog.json"))
    entries, ship = cat["entries"], cat["entries"].get("human_ship")
    if not ship or not {"files", "size_m", "markers", "clips"} <= set(ship):
        return bad + ["uses the entry human_ship, which is gone or incomplete"]
    if cat["marker_directions"]["axis"] != [0, 0, 1] or cat["marker_directions"]["up"] != [0, 1, 0]:
        bad.append("says markers point along +Z with +Y up")
    if not all(m["position"][2] < 0 for k, m in ship["markers"].items() if re.fullmatch(r"Main_\d+", k)):
        bad.append("says the front is +Z and the Main markers are at the back")
    fields = {k for e in entries.values() for part in (e, e.get("values", {}), e.get("files", {})) for k in part} | set(cat) | {"planned"}
    for w in ("files", "size_m", "markers", "clips", "state", "model_lacks", "model_faults", "picture", "secret", "marker_directions"):
        if w not in fields:
            bad.append(f"explains the catalog field {w}, which nothing has")
    if "planned" not in {e["state"] for e in entries.values()}:
        bad.append("says some entries are only planned, but none is")

    used, needed, names, clips, outside = set(), set(), set(), set(), 0
    of = {e["files"]["model"]: e for e in entries.values() if "model" in e.get("files", {})}
    for m in json.loads(read("downloads/models/models.json")):
        j = header(os.path.join(ROOT, m["file"]))
        used |= set(j.get("extensionsUsed", []))
        needed |= set(j.get("extensionsRequired", []))
        here, moves = {n.get("name", "") for n in j.get("nodes", [])}, {a.get("name", "") for a in j.get("animations", [])}
        names |= here
        clips |= moves
        e = of.get(m["file"], {})
        gone = [x for x in e.get("markers", {}) if x not in here] + [x for x in e.get("clips", {}) if x not in moves]
        if gone:
            bad.append(f"tells people to compare models with the catalog, but {m['file']} has no {', '.join(gone[:4])}: run tools/catalog.py")
        outside += any("uri" in b for b in j.get("buffers", []) + j.get("images", []))
    for e in entries.values():                                            # not a model of their own, so models.json leaves them out
        f = os.path.join(ROOT, e.get("files", {}).get("sections", "-"))
        if os.path.exists(f):
            j = header(f)
            used |= set(j.get("extensionsUsed", []))
            needed |= set(j.get("extensionsRequired", []))
    told = set(re.findall(r"`((?:KHR|EXT)_\w+)`", text))
    bad += [f"doesn't mention the extension {x}" for x in sorted(used - told)] + [f"mentions the extension {x}, which no model uses" for x in sorted(told - used)]
    bad += [f"doesn't say that models require {x}" for x in sorted(needed - {"KHR_lights_punctual", "KHR_texture_transform", "KHR_mesh_quantization"})]
    if outside:
        bad.append(f"says everything is inside the .glb, but {outside} models point to other files")
    table = text.split("## Names that mean something", 1)[1].split("\n## ", 1)[0]
    for w in sorted({w for row in re.findall(r"^\| (`.*?) \|", table, re.M) for w in re.findall(r"`([A-Z]\w+?)_?(?:nn|…)?`", row)}):
        like = re.compile(w.replace("_nn", r"_\d\d") + r"(_|$)")
        if not any(like.match(n) for n in names):
            bad.append(f"explains the node name {w}, which no model has")
    for w in re.findall(r"`…(_\w+)`", text):
        if not any(w in c for c in clips):
            bad.append(f"explains clips named …{w}, which no model has")
    return bad


def main():
    text = read(GUIDE)
    bad = problems(text)
    for b in bad:
        print(GUIDE, b)
    now = {f: hashlib.sha256(read(f).encode()).hexdigest()[:16] for f in RESTS_ON}
    seen = json.load(open(SEEN, encoding="utf-8")) if os.path.exists(SEEN) else {}
    if "--reviewed" in sys.argv and not bad:
        with open(SEEN, "w", encoding="utf-8", newline="\n") as f:
            json.dump(now, f, indent=1)
            f.write("\n")
        seen = now
    stale = [f for f in now if seen.get(f) != now[f]]
    if stale:
        print(GUIDE + " hasn't been read against the newest", ", ".join(stale) + ". Correct it if needed, then: python tools/game_guide.py --reviewed")
    if not bad and not stale:
        print(GUIDE, "OK")
    sys.exit(1 if bad or (stale and "--release" in sys.argv) else 0)


if __name__ == "__main__":
    main()
