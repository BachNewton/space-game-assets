"""Writes the three spec files of the Joined people kits.   python make_specs.py      (plain Python)

One kit per body: human, explorer, selvane. What they share (how far the joining has gone, the leftovers of an old life, the
outfits and the gear) is written once here. The human faces come from the Common Resolve people kit, made calmer.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
HUMAN = json.load(open(os.path.join(HERE, "../../common-resolve/people-kit/spec.json"), encoding="utf-8"))


def band(mat, path, size, flat=.6, lift=.35, **k):
    return dict(kind="band", mat=mat, path=path, size=size, flat=flat, mirror=False, **{"raise": lift}, **k)


def lit(path, size=.0024):
    return band("joined", path, size)


def plate(area, high=.0028, **k):
    return dict(kind="patch", mat="shell", area=area, high=high, n=5, mirror=False, **k)


# ---- how far the joining has gone. The line runs down the left temple, in front of the ear, to the collar.
LINE = [[66, 19], [68, 8], [66, -8], [59, -26], [51, -44], [47, -60]]
STAGE = dict(
    joining_1=[lit([[66, 19], [68, 10], [67.5, 1]], .0021)],
    joining_2=[lit(LINE)],
    joining_3=[lit(LINE), lit([[66, 19], [57, 27], [44, 31]], .0017), plate([71, 82, 12, 27])],
    joining_4=[lit(LINE), lit([[66, 19], [57, 27], [44, 31]], .0017), plate([71, 82, 12, 27]),
               lit([[-66, 19], [-68, 8], [-66, -8], [-59, -26], [-51, -44], [-47, -60]]), lit([[-66, 19], [-57, 27], [-44, 31]], .0017), plate([-82, -71, 12, 27])])
# the first that comes up is taken, so nobody is without one: about 15, 25, 20 and 40 in a hundred
CHANCE = dict(joining_4=.15, joining_3=.30, joining_1=.32, joining_2=1)
STAGES = {k: dict(chance=c, slot="joining", signs=STAGE[k]) for k, c in CHANCE.items()}

SCAR = band("scar", [[-37, -9], [-45, -20], [-49, -32]], .0017, .5, .25)
left = lambda chance, *signs, **k: dict(chance=chance, slot="leftover", signs=list(signs), **k)


def pair(m, s):
    return [m, s]


def build(slim, broad, curvy, belly):
    return dict(Slim=pair(*slim), Broad=pair(*broad), Curvy=pair(*curvy), Belly=pair(*belly))


def calm(head):
    h = json.loads(json.dumps(head))
    if "mouth" in h and "smile" in h["mouth"]:
        h["mouth"]["smile"] = round((h["mouth"]["smile"] + 1.2) / 2, 2)
    if "brows" in h:
        h["brows"]["arch"] = round((h["brows"].get("arch", 1.6) + 1.6) / 2, 2)
        h["brows"]["tilt"] = 1.5
    return h


def spec(kit, crew, head, faces, hair, colors, old, tone_hair, extras, height, usual):
    away = {"listener": .75, "case": .6, "lamp": .6}
    s = dict(species=kit, name="joined_" + kit, base=f"../../joined_{crew}_crew.glb", skin=["Skin"], sink=.055, head=head, build=usual, height=height,
             outfits=dict(garment=dict(file=f"../../joined_{crew}_crew.glb"), mantle=dict(file=f"../field/{kit}_mantle.glb")),
             faces=faces, hair=hair, hair_colors=colors, old_hair_colors=old, tone_hair=tone_hair, face_extras=STAGES | extras,
             gear={k: dict(file=f"../field/{k}.glb", bone=b, slot=t) for k, b, t in (("listener", "chest", "back"), ("case", "hips", "waist"), ("lamp", "chest", "shoulder"))},
             groups=dict(crew=dict(outfits=dict(garment=1)), away_team=dict(outfits=dict(mantle=1), gear=away)))
    if kit == "human":
        s["skip_tones"] = ["silver_elder"]
    json.dump(s, open(os.path.join(HERE, kit, "spec.json"), "w", encoding="utf-8"), indent=1)
    print("SPEC", kit, len(faces), "faces")


# ---- human
faces = {}
for k, f in HUMAN["faces"].items():
    faces[k] = {a: b for a, b in f.items() if a not in ("hair", "head")} | dict(head=calm(f["head"]))
spec("human", "human", dict(mouth=dict(smile=1.4), brows=dict(arch=1.6, tilt=1.5)), faces, dict(joined=dict(hair=dict(front=42, thick=.011))), HUMAN["hair_colors"], HUMAN["old_hair_colors"], HUMAN["tone_hair"],
     dict(earring=left(.10, band("gold", [[-99, -20], [-99, -29]], .0032, 1, 2.4, round=.45)),
          scar=left(.09, SCAR),
          tattoo=left(.10, *[band("ink", [[-58 - d, 15 - d * .9], [-66 - d, 9 - d * .9], [-58 - d, 3 - d * .9]], .0016, .3, .15) for d in (0, 6, 12)])),
     HUMAN["height"], HUMAN["build"])

# ---- explorer: broad, open faces under three rows of beads that grow there
E = lambda w, h, jaw, nose, mouth, eyes, brows, **k: dict(width=w, height=h, jaw=jaw, nose=nose, mouth=mouth, eyes=dict(az=30, el=1) | eyes, brows=brows) | k
F = {
    "ravi": (E(.079, .108, .72, dict(size=.013, wide=11), dict(wide=13, smile=1.4), dict(), dict(thick=2.0)), build((.2, .3), (.3, .3), (.2, .3), (.1, .2)), (.92, 1.0), None),
    "suri": (E(.074, .110, .60, dict(size=.0115, wide=9), dict(wide=11, lips=.0032, smile=1.5), dict(w=.0136, h=.019), dict(thick=1.4, arch=2.4)), build((.4, .3), (.05, .1), (.6, .25), (.05, .1)), (.89, .97), None),
    "tamo": (E(.086, .107, .92, dict(size=.017, wide=15), dict(wide=16, lips=.0022, smile=1.1), dict(w=.0116, h=.0142, open_up=32), dict(thick=2.9, el=21), square=2.7), build((0, .1), (.75, .25), (0, .05), (.3, .3)), (.95, 1.03), None),
    "inej": (E(.080, .103, .74, dict(size=.015, wide=13, up=10), dict(wide=15, lips=.0034, smile=1.8), dict(w=.0132, h=.0165), dict(thick=1.8, arch=2.0)), build((.05, .15), (.35, .3), (.6, .25), (.3, .3)), (.88, .96), None),
    "kael": (E(.075, .1135, .78, dict(size=.018, wide=10, up=18), dict(wide=13, lips=.0014, smile=1.0), dict(w=.012, h=.015), dict(thick=2.4, el=22), square=2.6), build((.6, .3), (.1, .15), (0, .05), (.05, .1)), (.97, 1.05), None),
    "odis": (E(.083, .1105, .86, dict(size=.0195, wide=14, up=15, el=-15), dict(wide=14, lips=.0012, smile=1.1), dict(w=.0112, h=.0126, open_up=28), dict(thick=3.0, el=20)), build((.1, .2), (.35, .3), (0, .05), (.5, .3)), (.91, .99), "old"),
    "mirel": (E(.076, .108, .68, dict(size=.016, wide=11, up=14, el=-15), dict(wide=12, lips=.0014, smile=1.5), dict(w=.012, h=.0134, open_up=29), dict(thick=1.4, el=21)), build((.3, .3), (.1, .2), (.4, .3), (.2, .25)), (.87, .95), "old"),
}
pack = lambda F: {k: dict(head=h, build=b, height=list(t)) | (dict(age=a) if a else {}) for k, (h, b, t, a) in F.items()}
spec("explorer", "marowen", dict(brows=dict(arch=1.6, tilt=1.5)), pack(F), dict(none=dict(hair=None)),
     dict(rust=(.10, .035, .018), bark=(.05, .02, .012), pitch=(.022, .012, .009), honey=(.19, .085, .032), pewter=(.27, .25, .24), chalk=(.60, .57, .53)), ["pewter", "chalk"],
     dict(amber=["rust", "bark", "honey", "pewter", "chalk"], clay=["bark", "rust", "pewter", "chalk"], umber=["pitch", "bark", "pewter", "chalk"], sand=["honey", "rust", "chalk"]),
     dict(earring=left(.10, band("gold", [[-99, -18], [-99, -27]], .0032, 1, 2.2, round=.45)),
          scar=left(.09, SCAR),
          tattoo=left(.12, dict(kind="dots", mat="ink", path=[[-34, -10], [-40, -13], [-46, -17], [-51, -22], [-54, -28]], size=.0032, tall=.12, mirror=False))),
     (.88, 1.04), build((.2, .3), (.3, .3), (.2, .3), (.15, .2)))

# ---- selvane: long and narrow, with swept ears and a shaded mark round one eye
S = lambda w, h, jaw, nose, mouth, eyes, brows, **k: dict(width=w, height=h, jaw=jaw, nose=nose, mouth=mouth, eyes=dict(az=26) | eyes, brows=brows) | k
F = {
    "ilia": (S(.070, .118, .48, dict(size=.013, wide=7.5), dict(wide=10.5, lips=.0026, smile=.9), dict(w=.013, h=.0145), dict(arch=1.4, thick=1.2)), build((.5, .3), (0, .1), (.5, .3), (0, .05)), (.93, 1.01), None),
    "sorrel": (S(.077, .117, .66, dict(size=.0165, wide=10.5), dict(wide=13, lips=.0018, smile=.7), dict(w=.0118, h=.012, open_up=30), dict(arch=.6, thick=2.2, el=19), square=2.5), build((.1, .2), (.55, .3), (0, .05), (.15, .2)), (.97, 1.05), None),
    "nereth": (S(.068, .1215, .55, dict(size=.0175, wide=7, up=20), dict(wide=11, lips=.0012, smile=.6), dict(w=.0118, h=.0125), dict(arch=.8, thick=1.6)), build((.7, .25), (0, .1), (0, .05), (0, .05)), (.99, 1.06), None),
    "vael": (S(.074, .111, .56, dict(size=.0125, wide=9.5, up=11), dict(wide=12.5, lips=.0034, smile=1.2), dict(w=.0136, h=.0155), dict(arch=1.6, thick=1.4)), build((.2, .3), (.15, .2), (.6, .25), (.15, .2)), (.90, .98), None),
    "thessa": (S(.071, .118, .52, dict(size=.0165, wide=8.5, up=16, el=-15), dict(wide=11, lips=.0012, smile=.9), dict(w=.0118, h=.0112, open_up=28), dict(arch=.9, thick=1.1)), build((.4, .3), (.05, .1), (.3, .3), (.15, .2)), (.90, .98), "old"),
    "oren": (S(.076, .1195, .64, dict(size=.0195, wide=10, up=19, el=-15), dict(wide=12.5, lips=.001, smile=.7), dict(w=.0112, h=.011, open_up=27), dict(arch=.5, thick=2.4, el=19)), build((.25, .3), (.2, .3), (0, .05), (.35, .3)), (.93, 1.02), "old"),
}
spec("selvane", "selvane", dict(brows=dict(tilt=1.5)), pack(F), dict(joined=dict(hair=dict(front=46, thick=.009, nape=-44))),
     dict(silver=(.80, .79, .82), lilac=(.52, .50, .62), ice=(.68, .76, .78), ink=(.05, .046, .075), frost=(.88, .88, .87), smoke=(.27, .27, .30)), ["frost", "smoke"],
     dict(violet=["silver", "lilac", "ink", "frost", "smoke"], dusk=["lilac", "silver", "frost", "smoke"], teal=["ice", "silver", "ink", "frost", "smoke"], ash=["ink", "silver", "frost", "smoke"]),
     dict(earring=left(.10, dict(kind="dots", mat="gold", path=[[-13, -15]], size=.0026, tall=.7, mirror=False)),
          scar=left(.09, SCAR),
          tattoo=left(.12, band("ink", [[-30, 34], [-38, 26], [-33, 19]], .0017, .3, .15), band("ink", [[-37, 36], [-46, 27], [-41, 18]], .0017, .3, .15))),
     (.90, 1.06), build((.35, .3), (.2, .3), (.25, .3), (.1, .2)))
