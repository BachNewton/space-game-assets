"""Makes a realistic person in sewn clothes, from a description to a finished model:

    python tools/make_person.py <person.json> <work folder> <out.glb> [from=<step>]        from= goes on from a step: fit's files are kept

The description says how the body, face, hair and clothes look ("shape" adds MakeHuman targets for the body, as "face" does for the face) and how the person moves. common-resolve/crew/captain.json is the example;
hair.py explains "style", tailor.py "cut", garments.py "wears" and movement.py "movement". The steps:
skin.py paints skin and hair, person.py fits the body, tailor.py cuts the clothes from a pattern, drape.py hangs them on the body as cloth in several poses,
sew.py gives them collar, cuffs, hems and the folds of bent joints, cloth.py weaves the cloth (once for everybody in the same uniform), person.py puts everything
on one skeleton, movement.py gives it its first clips, retarget.py every clip that a person has, in the way its species moves, and folds.py lets the folds follow
the joints in those clips, clear.py keeps the legs under the cloth, and sway.py lets what hangs loose swing. Whenever retarget.py runs again, those three have to follow.
Afterwards run finish.py on the model, and look at it with look_person.py.
"""
import json
import os
import subprocess
import sys

if len(sys.argv) < 4:
    sys.exit(__doc__)
WHO, WORK, OUT = [os.path.abspath(a) for a in sys.argv[1:4]]
EXTRA = sys.argv[4:]
HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(WORK, "skin"), exist_ok=True)


def run(name, *a, blender=True):
    log = os.path.join(WORK, "log.txt")
    wait = [] if blender is None else [os.path.join(HERE, "run_blender.py"), *(["--shape"] if blender else ["--python"])]      # nothing here renders, so Blender runs in its shape line. None: plain Python, which takes no place at all
    cmd = [sys.executable, *wait, os.path.join(HERE, name), *a]
    with open(log, "w", encoding="utf-8") as f:
        code = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0), env={**os.environ, "PYTHONUTF8": "1"}).returncode
    if code:
        sys.exit(f"{name} {' '.join(a[-2:])} failed:\n" + open(log, encoding="utf-8", errors="replace").read()[-3000:])
    print("done:", name, *[x for x in a if os.sep not in x and "/" not in x], flush=True)


with open(WHO, encoding="utf-8") as f:
    PERSON = json.load(f)
CUT = PERSON["uniform"].get("cut", {})
KIND = CUT.get("kind", "uniform")
FABRIC = dict(tunic=CUT.get("fabric", "knit" if KIND in ("sweater", "cardigan", "vest") else "canvas" if KIND == "jacket" else "wool"), trousers=CUT.get("trouser_fabric", "twill"))
WARDROBE = os.path.join(os.path.dirname(WORK), "wardrobe", "-".join([KIND if KIND == "uniform" else "plain", *FABRIC.values(), PERSON.get("shoes", "shoes03")]))
START = next((a[5:] for a in EXTRA if a.startswith("from=")), "")
waiting = bool(START)


def step(name, *a, blender=True):
    """Runs a step, unless it comes before the one to start from."""
    global waiting
    waiting = waiting and START != name.split(".")[0]
    if not waiting:
        run(name, *a, blender=blender)


step("skin.py", WHO, os.path.join(WORK, "skin"), blender=False)
step("person.py", WHO, WORK, "fit")
for piece in ("trousers", "tunic"):              # the tunic is cut over the hung trousers
    step("tailor.py", WORK, piece, blender=None)
    step("drape.py", WORK, piece)
waiting = waiting and START != "sew"
for piece in ("trousers", "tunic"):
    if not waiting:
        run("sew.py", WORK, piece, blender=None)
    if not os.path.exists(os.path.join(WARDROBE, piece + "_orm.jpg")):       # painted once for everybody who wears the same
        run("cloth.py", WARDROBE, piece, "cut=" + os.path.join(WORK, piece + "_cut.npz"), "fabric=" + FABRIC[piece], *(["plain=1"] if KIND != "uniform" else []), blender=False)
if KIND == "vest" and not os.path.exists(os.path.join(WARDROBE, "shirt_orm.jpg")):          # the sleeves under it, painted like a whole shirt
    run("cloth.py", WARDROBE, "shirt", "cut=" + os.path.join(WORK, "tunic_cut.npz"), "fabric=" + CUT.get("shirt_fabric", "canvas"), "plain=1", blender=False)
if not os.path.exists(os.path.join(WARDROBE, "leather_orm.jpg")):
    run("cloth.py", WARDROBE, "leather", "shoes=" + PERSON.get("shoes", "shoes03"), blender=False)
waiting = waiting and START != "build"
moves = os.path.join(WORK, "movement.json")
with open(moves, "w", encoding="utf-8") as g:
    json.dump({"hem_fix": 0, **PERSON.get("movement", {})}, g)       # these clothes bring their own weights
body = os.path.join(WORK, "body.glb")
if not waiting:
    run("person.py", WHO, WORK, "build", body, "wardrobe=" + WARDROBE)
step("movement.py", body, OUT, moves)
step("retarget.py", OUT, "species=" + PERSON.get("species", "human"), blender=None)
step("folds.py", OUT, blender=None)
step("clear.py", OUT, blender=None)
step("sway.py", OUT, *([f"loose={CUT['loose']}"] if CUT.get("loose") else []), blender=None)
import folds  # noqa: E402
from movement import Glb  # noqa: E402

g = Glb(OUT)                                     # last of all, or a step before would bring the larger data back
folds.slim(g)
g.save(OUT)
