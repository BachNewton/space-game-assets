"""Makes the three bridge officers three different people: build, face and haircut.

    python ..\\..\\tools\\run_blender.py build_crew.py [slate,moss,plum] [--from <folder with the plain officers>]

Starts from the plain officers (..\\..\\early-designs\\crescent-ship unless told otherwise), reshapes the body a little, then new_head.py puts
on the head and movement.py adds the clips. Coat, trousers, emblem, rank bars, skeleton and names stay as they were.
"""
import json
import os
import runpy
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.normpath(os.path.join(HERE, "..", "..", "tools"))
sys.dont_write_bytecode = True
sys.path.insert(0, TOOLS)
import face
import face_species
import movement

args = sys.argv[sys.argv.index("--") + 1:]
SOURCE = args[args.index("--from") + 1] if "--from" in args else os.path.join(HERE, "..", "..", "early-designs", "crescent-ship")
# height scale; body width as (height in metres, factor) before scaling; skin tone; hair color or None for the tone's own; head
PEOPLE = {
    "slate": (.965, [(.80, 1.0), (.92, 1.02), (1.08, .92), (1.22, .97), (1.36, 1.0)], "brown", None,          # a woman with her hair in a bun
              dict(width=.074, height=.110, jaw=.63, neck=.047, nose=dict(size=.0145, wide=9.5), mouth=dict(wide=12, lips=.0030, smile=2.0), eyes=dict(w=.0134, h=.0185), brows=dict(thick=1.5, arch=3.4),
                   hair=dict(front=46, temple=34, thick=.011, bun=.040, bun_el=52))),
    "moss": (1.02, [(.80, .98), (1.08, .97), (1.25, .97), (1.36, 1.0)], "fair", None,                         # a tall young man with curls
             dict(width=.074, height=.119, jaw=.74, nose=dict(size=.0185, wide=9.5, up=20), mouth=dict(wide=14, lips=.0014, smile=1.8), eyes=dict(w=.0120, h=.0160), brows=dict(thick=2.3, arch=1.6, wide=16),
                  hair=dict(front=48, temple=34, side=8, nape=-34, thick=.019, waves=.0030))),
    "plum": (.995, [(.80, 1.03), (.95, 1.06), (1.10, 1.10), (1.24, 1.05), (1.36, 1.0)], "deep", (.36, .35, .34),  # an older man, gray and broad
             dict(width=.083, height=.111, jaw=.90, square=2.6, neck=.046, neck_back=-.001, nose=dict(size=.0185, wide=14, up=15), mouth=dict(wide=15, lips=.0022, smile=1.4), eyes=dict(w=.0118, h=.0145, open_up=32), brows=dict(thick=2.8, arch=1.2, el=21),
                  hair=dict(front=55, temple=47, side=8, thick=.0065))),
}
plain_hair = face.Head.hair_part


def wavy_hair(self, drop=0):
    """Hair with "waves" (their height in meters) gets broad, soft locks swept back from the forehead, calmer behind."""
    v, f = plain_hair(self, drop)
    high = self.hair.get("waves", 0)
    if not high:
        return v, f
    v = np.array(v, float)
    d = v / np.linalg.norm(v, axis=1, keepdims=True)
    x, y, z = d.T                                                             # y is negative at the forehead
    swirl = np.sin(12 * x + 2.2 * np.sin(2.6 * y + .6) + 1.3 * z) + .25 * np.sin(4.0 * y - 5.0 * z + 3.0 * x + 1.0)
    front = np.clip((.55 - y) / 1.2, 0, 1)
    rim = np.arange(len(v)) >= 72 * 2                                         # the two rows at the hairline stay put
    return v + d * (high * swirl * (.30 + .70 * front ** 1.5) * rim)[:, None], f


face.Head.hair_part = wavy_hair
ARMS = [f"{b}_{t}" for b in ("shoulder", "upper_arm", "forearm", "hand", "fingers") for t in "LR"]


def reshape(source, target, scale, width):
    """Widens or narrows the trunk, then scales mesh, skeleton and clips together."""
    g = movement.Glb(source)
    j, done = g.j, set()
    names = [j["nodes"][i]["name"] for i in j["skins"][0]["joints"]]
    arm = np.array([n in ARMS for n in names])
    for n in j["nodes"]:
        if "translation" in n:
            n["translation"] = [v * scale for v in n["translation"]]
        if "mesh" not in n or n["mesh"] in done:
            continue
        done.add(n["mesh"])
        for p in j["meshes"][n["mesh"]]["primitives"]:
            a = p["attributes"]
            v = g.array(a["POSITION"])                                        # glTF axes: x across, y up, z ahead
            f = np.interp(v[:, 1], *zip(*width))
            f = np.where(v[:, 1] < width[0][0], 1 + (f - 1) * np.clip((v[:, 1] - .70) / (width[0][0] - .70), 0, 1), f)
            if "JOINTS_0" in a:
                on_arm = (g.floats(a["WEIGHTS_0"]) * arm[g.array(a["JOINTS_0"]).astype(int)]).sum(1)
                f = 1 + (f - 1) * np.clip(1 - 2 * on_arm, 0, 1)
            v[:, 0] *= f
            v[:, 2] *= f
            v *= scale
            j["accessors"][a["POSITION"]].update(min=v.min(0).tolist(), max=v.max(0).tolist())
    for s in j["skins"]:
        g.array(s["inverseBindMatrices"])[:, 12:15] *= scale
    done = set()
    for a in j["animations"]:
        for c in a["channels"]:
            out = a["samplers"][c["sampler"]]["output"]
            if c["target"]["path"] == "translation" and out not in done:
                done.add(out)
                g.array(out)[:] *= scale
    g.save(target)


tones = dict(face_species.TONES["human"])
for color in args[0].split(",") if args and not args[0].startswith("--") else PEOPLE:
    scale, width, tone, hair, head = PEOPLE[color]
    out = os.path.join(HERE, f"officer_{color}.glb")
    face_species.TONES["human"] = {t: (s, hair or h) for t, (s, h) in tones.items()}
    with tempfile.TemporaryDirectory() as tmp:
        body, face = os.path.join(tmp, "body.glb"), os.path.join(tmp, "face.json")
        reshape(os.path.join(SOURCE, f"officer_{color}.glb"), body, scale, width)
        with open(face, "w", encoding="utf-8") as f:
            json.dump(head, f)
        sys.argv = ["blender", "--", body, out, "human", f"tone={tone}", "drop=Hair,Eyes", f"head={face}"]
        runpy.run_path(os.path.join(TOOLS, "new_head.py"))
    movement.build(out, out, os.path.join(HERE, "officer_settings.json"))
print("CREW OK")
