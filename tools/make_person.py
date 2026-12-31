"""Makes a realistic person in a sewn uniform, from a description to a finished model. About six minutes:

    python tools/make_person.py <person.json> <movement settings.json> <work folder> <out.glb>

The description says how the body, face, hair and uniform look: common-resolve/crew/captain.json is the example. The steps:
skin.py paints skin and hair, person.py fits the body, uniform.py cuts and drapes the cloth, uniform_seams.py and uniform_bake.py lay it
flat and keep its folds, cloth.py weaves and stitches it, person.py puts everything on one skeleton, movement.py moves it.
Afterwards run finish.py on the model, and look at it with look_person.py.
"""
import os
import subprocess
import sys

if len(sys.argv) != 5:
    sys.exit(__doc__)
WHO, MOVES, WORK, OUT = [os.path.abspath(a) for a in sys.argv[1:]]
HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(WORK, "skin"), exist_ok=True)


def run(name, *a, blender=True):
    log = os.path.join(WORK, "log.txt")
    cmd = [sys.executable, *([os.path.join(HERE, "run_blender.py")] if blender else []), os.path.join(HERE, name), *a]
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
body = os.path.join(WORK, "body.glb")
run("person.py", WHO, WORK, "build", body)
run("movement.py", body, OUT, MOVES)
