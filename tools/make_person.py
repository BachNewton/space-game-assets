"""Makes a realistic person in sewn clothes, from a description to a finished model. About six minutes:

    python tools/make_person.py <person.json> <work folder> <out.glb>

The description says how the body, face, hair and clothes look and how the person moves. common-resolve/crew/captain.json is the example;
hair.py explains "style", cloth.py "cut", garments.py "wears" and movement.py "movement". The steps:
skin.py paints skin and hair, person.py fits the body, uniform.py cuts and drapes the cloth, uniform_seams.py and uniform_bake.py lay it
flat and keep its folds, cloth.py weaves and stitches it, person.py puts everything on one skeleton, movement.py gives it its
first clips and retarget.py every clip that a person has, in the way its species moves.
Afterwards run finish.py on the model, and look at it with look_person.py.
"""
import json
import os
import subprocess
import sys

if len(sys.argv) != 4:
    sys.exit(__doc__)
WHO, WORK, OUT = [os.path.abspath(a) for a in sys.argv[1:]]
HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(WORK, "skin"), exist_ok=True)


def run(name, *a, blender=True):
    log = os.path.join(WORK, "log.txt")
    cmd = [sys.executable, os.path.join(HERE, "run_blender.py"), *([] if blender else ["--python"]), os.path.join(HERE, name), *a]
    with open(log, "w", encoding="utf-8") as f:
        code = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, env={**os.environ, "PYTHONUTF8": "1"}).returncode
    if code:
        sys.exit(f"{name} {' '.join(a[-2:])} failed:\n" + open(log, encoding="utf-8", errors="replace").read()[-3000:])
    print("done:", name, *[x for x in a if os.sep not in x and "/" not in x], flush=True)


run("skin.py", WHO, os.path.join(WORK, "skin"), blender=False)
run("person.py", WHO, WORK, "fit")
for piece, frames, size in (("trousers", 45, 2048), ("tunic", 45, 4096)):          # the tunic falls over the trousers
    run("uniform.py", WORK, piece, f"frames={frames}")
    run("uniform_seams.py", WORK, piece)
    run("uniform_bake.py", WORK, piece, f"size={size}")
    run("cloth.py", WHO, WORK, piece, blender=False)
run("cloth.py", WHO, WORK, "leather", blender=False)
moves = os.path.join(WORK, "movement.json")
with open(WHO, encoding="utf-8") as f, open(moves, "w", encoding="utf-8") as g:
    json.dump(json.load(f).get("movement", {}), g)
body = os.path.join(WORK, "body.glb")
run("person.py", WHO, WORK, "build", body)
run("movement.py", body, OUT, moves)
with open(WHO, encoding="utf-8") as f:
    run("retarget.py", OUT, "species=" + json.load(f).get("species", "human"), blender=False)
