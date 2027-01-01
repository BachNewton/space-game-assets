"""The last step for every new, rebuilt or changed model:  python tools/finish.py <file or folder> ...

Gives it the clips that its kind of asset must have (clips.py), parts surfaces that would flicker (zfight.py), then checks both,
and checks that everything an engineer may have wired up is still there (interface.py) and
that docking ports face out (ports.py) and that hands close on weapons, scanners and tools the right way round (grips.py). Last, it says which of the models still need their lighter versions (lod.py), a warning only.
Nothing can be published or released until every model passes. Safe to run again.
Large models are parted on GitHub's runners (farm.py) by itself: --farm does that for any, --here for none.
"""
import glob
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lod  # noqa: E402

files = [f for a in sys.argv[1:] if not a.startswith("--") for f in (glob.glob(os.path.join(a, "**", "*.glb"), recursive=True) if os.path.isdir(a) else [a])]
files = [f for f in files if not lod.IS_LOD.search(f)]
if not files:
    sys.exit(__doc__)
run = lambda name, *a: subprocess.run([sys.executable, os.path.join(HERE, name), *a]).returncode
bad = run("clips.py", "--fix", *files) + run("zfight.py", "--fix", *[a for a in sys.argv[1:] if a in ("--farm", "--there", "--here")], *files) + run("interface.py", *files) + run("ports.py", *files) + run("grips.py", *files)
lod.warn([os.path.abspath(f) for f in files])
sys.exit(f"NOT FINISHED: {bad} of 5 checks failed" if bad else 0)
