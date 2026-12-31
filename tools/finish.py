"""The last step for every new, rebuilt or changed model:  python tools/finish.py <file or folder> ...

Gives it the clips that its kind of asset must have (clips.py), parts surfaces that would flicker (zfight.py), then checks both,
and checks that everything an engineer may have wired up is still there (interface.py) and
that docking ports face out (ports.py).
Nothing can be published or released until every model passes. Safe to run again.
"""
import glob
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
files = [f for a in sys.argv[1:] for f in (glob.glob(os.path.join(a, "**", "*.glb"), recursive=True) if os.path.isdir(a) else [a])]
if not files:
    sys.exit(__doc__)
run = lambda name, *a: subprocess.run([sys.executable, os.path.join(HERE, name), *a]).returncode
bad = run("clips.py", "--fix", *files) + run("zfight.py", "--fix", *files) + run("interface.py", *files) + run("ports.py", *files)
sys.exit(f"NOT FINISHED: {bad} of 4 checks failed" if bad else 0)
