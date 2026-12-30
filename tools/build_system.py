"""python build_system.py <system.json> [Name ...] : paints every body on the graphics card, then builds the models and pictures in one Blender run."""
import os, sys, subprocess, tempfile, shutil
here = os.path.dirname(os.path.abspath(__file__))
spec, names = os.path.abspath(sys.argv[1]), sys.argv[2:]
os.makedirs(os.path.join(os.path.dirname(spec), "bodies"), exist_ok=True)
t = tempfile.mkdtemp(prefix="worlds_")
try:
    star = os.path.join(here, "star_system.py")
    code = subprocess.call([sys.executable, star, spec, "paint=" + t, *names]) or \
        subprocess.call([sys.executable, os.path.join(here, "run_blender.py"), star, spec, "painted=" + t, *names])
finally:
    shutil.rmtree(t, ignore_errors=True)
sys.exit(code)
