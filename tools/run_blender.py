"""Takes a turn, then runs Blender. Use this for every Blender run on this machine.

    python run_blender.py my_script.py [arguments for the script]
    python run_blender.py --python my_script.py [arguments]     the same turn-taking for a Python script that uses the graphics card
    python run_blender.py --shape my_script.py [arguments]      for a run that renders and bakes nothing: building, converting, measuring
    python run_blender.py --shape --python my_script.py [args]  the same for a plain Python script that computes for more than a moment: cutting cloth, growing plants, parting models

Work also goes to other computers (farm.py), and this picks by itself: the checks in AWAY always; shapes when the processor here is busy, pictures when the graphics card here is,
as long as the other computer of ours has room and the script names nothing that only Windows has. --here among the arguments keeps a run here, --there sends it to the other computer and --farm to GitHub, which has no graphics card.

Runs that only build shapes have a line of their own, with up to SHAPES at once, so they never wait for the graphics card.
SLOTS copies always may run at once. Up to EXTRA more start only while the processor and memory have room, because
rendering waits on the graphics chip and leaves the processor partly idle. Next to other runs, one starts only while the graphics
card has GPU_MB free: once its memory overflows, every run crawls. Each is held to THREADS threads and
below-normal priority, so the computer stays usable. While a file named slots/pause exists, nothing new starts.
While slots/gentle exists, for when someone is working at the computer, only GENTLE copies run, on GENTLE threads each and at
the lowest priority. Long batches (LATER) stand behind everything else in the line. A slot frees itself when its run ends, even after a crash. Prints how long it waited and ran.
"""
import ctypes
import os
import subprocess
import sys
import tempfile
import time

BROKE = 70                                                   # the exit code when a script can't be opened or throws, so that nobody takes it for the 1 of a check that found something


def ran(command, script):
    """Runs a script with Blender or plain Python. Its own exit code, or BROKE when it never came to its end."""
    if not os.path.exists(script):
        print(f"BROKE: there is no script {os.path.basename(script)}", flush=True)
        return BROKE
    with tempfile.TemporaryDirectory(prefix="run_") as tmp:
        note = os.path.join(tmp, "threw")
        code = subprocess.call(command, env=dict(os.environ, SCRIPT_THREW=note))
        if os.path.exists(note) or code == BROKE:
            print(f"BROKE: {os.path.basename(script)} threw an error before its end", flush=True)
            return BROKE
    return code


def watched(args):
    """Plain Python for a script, which leaves a note when it throws: Python itself ends with 1 then, like a check that found something."""
    watch = ("import os, runpy, sys\nsys.argv = sys.argv[1:]\nsys.path[0] = os.path.dirname(os.path.abspath(sys.argv[0]))\n"
             "def threw(*a):\n    sys.__excepthook__(*a)\n    open(os.environ['SCRIPT_THREW'], 'w').close()\nsys.excepthook = threw\n")
    return [sys.executable, "-c", watch + "runpy.run_path(sys.argv[0], run_name='__main__')", *args]


if os.environ.get("BLENDER_EXE"):                            # on a runner of GitHub (farm_run.py), which has no one to take turns with
    how = sys.argv.pop(1) if sys.argv[1:2] in (["--shape"], ["--python"]) else ""
    sys.exit(ran(watched(sys.argv[1:]) if how == "--python" else [os.environ["BLENDER_EXE"], "--background", "--factory-startup", "-t", os.environ.get("FARM_THREADS", "4"), "--python-exit-code", str(BROKE),
                             "--python", os.path.join(os.path.dirname(os.path.abspath(__file__)), "soft_glow.py"), "--python", os.path.abspath(sys.argv[1]), "--", *sys.argv[2:]], sys.argv[1]))

AWAY = "inside_out.py", "walk_test.py", "drape.py"           # goes to another computer by itself: much processor work, and nothing that needs a graphics card
OWN = "lod.py", "zfight.py", "docking.py", "finish.py", "sew.py"       # these read --here, --there and --farm themselves
SCRIPT = os.path.basename(next((a for a in sys.argv[1:] if a.endswith(".py")), ""))


shape = "--shape" in sys.argv[1:3]
plain = "--python" in sys.argv[1:3]


def elsewhere():
    """Runs this script on another computer. Returns its exit code."""
    import farm
    how = [a for a in sys.argv[1:] if a not in ("--farm", "--there", "--shape", "--python")]
    card = not shape and not plain and SCRIPT not in AWAY and "--farm" not in sys.argv
    return farm.command(os.path.abspath(how[0]), how[1:], not plain, each=SCRIPT == "inside_out.py", card=card, tree=SCRIPT not in AWAY and "--farm" not in sys.argv)


STAY = SCRIPT in OWN
if SCRIPT not in OWN:
    if "--here" in sys.argv:
        sys.argv.remove("--here")
        STAY = True
    elif "--farm" in sys.argv or "--there" in sys.argv or SCRIPT in AWAY:
        sys.exit(elsewhere())

import msvcrt  # noqa: E402

SLOTS, EXTRA, THREADS = 4, 5, 5
SHAPES = 9                     # runs at once that don't use the graphics card, about one thread each; all but the first two need the processor below BUSY.
                               # A number in the file slots/shapes replaces it at once, for waiting runs too
GENTLE = 2
LATER = "lod_make.py", "lod_compare.py"      # long batches that nobody waits for: every other run goes first
AT_HOME = 60                   # shapes stay here only while the processor is below this percentage; above it, they go to the other computer
BUSY, FREE_GB = 92, 6          # an extra copy needs the processor below this percentage and this much free memory
GPU_MB, SETTLE = 3600, 8       # what a large run takes on the graphics card, and the seconds a new run gets to claim it
BLENDER = r"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "slots")
os.makedirs(HERE, exist_ok=True)


def gentle():
    return os.path.exists(os.path.join(HERE, "gentle"))


def shapes():
    try:
        with open(os.path.join(HERE, "shapes")) as f:
            return max(1, int(f.read()))
    except (OSError, ValueError):
        return SHAPES


def has_room(seconds=8, busy=None):
    """True if the whole computer was below BUSY percent for a few seconds and has enough free memory."""
    def times():
        t = [ctypes.c_ulonglong() for _ in range(3)]
        ctypes.windll.kernel32.GetSystemTimes(*map(ctypes.byref, t))
        return [x.value for x in t]                          # idle, kernel (includes idle), user

    class Memory(ctypes.Structure):
        _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in "abcdefg"]
    m = Memory(size=ctypes.sizeof(Memory))
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    if m.b < FREE_GB * 2 ** 30:
        return False
    a = times()
    time.sleep(seconds)
    idle, kernel, user = (y - x for x, y in zip(a, times()))
    return 100 * (1 - idle / (kernel + user)) < (busy or BUSY)


def gpu_has_room():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout
        return int(out.split()[0]) >= GPU_MB
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return True                                          # no such card: nothing to watch


def alone():
    """True if no other run holds a slot."""
    for name in os.listdir(HERE):
        if name.startswith("slot_"):
            with open(os.path.join(HERE, name), "a+") as f:
                try:
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
                except OSError:
                    return False
    return True


def card_busy():
    """True when a picture would have to wait for its turn."""
    if any(n.startswith("wait_") for n in os.listdir(HERE)):
        return True
    return not alone() and not gpu_has_room()


def settled():
    """True once the last run that started has had time to claim its graphics memory."""
    try:
        return time.time() - os.path.getmtime(os.path.join(HERE, "last_start")) > SETTLE
    except OSError:
        return True


def take_slot():
    """Oldest request goes first: each waiter holds a locked ticket, and dead waiters' tickets are skipped."""
    line, slots = ("shape_", "build_") if shape else ("wait_", "slot_")
    later = "z" if any(os.path.basename(a) in LATER for a in sys.argv[1:3]) else ""          # sorts behind every number
    ticket = os.path.join(HERE, f"{line}{later}{time.time_ns()}_{os.getpid()}")
    held = open(ticket, "w")
    msvcrt.locking(held.fileno(), msvcrt.LK_NBLCK, 1)
    start = said = time.time()
    try:
        while True:
            ahead = 0
            for name in sorted(n for n in os.listdir(HERE) if n.startswith(line)):
                if name == os.path.basename(ticket):
                    break
                try:
                    os.remove(os.path.join(HERE, name))      # only works once its owner is gone
                except OSError:
                    ahead += 1
            paused = os.path.exists(os.path.join(HERE, "pause"))
            most, extra = (GENTLE, 0) if gentle() else (min(2, shapes()), max(0, shapes() - 2)) if shape else (SLOTS, EXTRA)
            if ahead == 0 and not paused and (shape or alone() or settled() and gpu_has_room()):
                for i in range(most + extra):
                    if i == most and not has_room():     # only the first in line may take an extra slot
                        break
                    f = open(os.path.join(HERE, f"{slots}{i}"), "a+")
                    try:
                        f.seek(0)
                        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                        if not shape:
                            open(os.path.join(HERE, "last_start"), "w").close()
                        return f, time.time() - start
                    except OSError:
                        f.close()
            if time.time() - said > 60:
                said = time.time()
                print(f"[queue] waiting, {ahead} ahead", flush=True)
            time.sleep(1)
    finally:
        held.close()
        try:
            os.remove(ticket)
        except OSError:
            pass


if shape:
    sys.argv.remove("--shape")
if not os.path.exists(sys.argv[2] if sys.argv[1] == "--python" else sys.argv[1]):
    sys.exit(ran([], sys.argv[2] if sys.argv[1] == "--python" else sys.argv[1]))
if not shape and sys.argv[1] != "--python" and not STAY and not os.environ.get("BLENDER_TURN") and card_busy():
    import farm
    if farm.renders() and farm.needs(sys.argv[1])[2] and farm.look():
        print("[queue] the graphics card here is busy, so this goes to the other computer", flush=True)
        code = elsewhere()
        if code != BROKE:
            sys.exit(code)
        print("[queue] it can't run there, so it runs here", flush=True)
if shape and not STAY and not os.environ.get("BLENDER_TURN") and not has_room(3, AT_HOME):
    import farm
    if farm.needs(sys.argv[2] if plain else sys.argv[1])[2] and farm.look() and not farm.look()["line"]:
        print("[queue] the processor here is busy, so this goes to the other computer", flush=True)
        try:
            code = elsewhere()
        except SystemExit as why:
            print(why, flush=True)
            code = BROKE
        if code != BROKE:
            sys.exit(code)
        print("[queue] it can't run there, so it runs here", flush=True)
turn = "shape" if shape else "card"
inside = os.environ.get("BLENDER_TURN")                     # the turn that this run was started in, if any
slot, waited = (None, 0) if inside in ("card", turn) else take_slot()       # never waits for a second turn while holding one: that could block the line for good
env = dict(os.environ, BLENDER_TURN=inside if slot is None else turn)
begun = time.time()
code = subprocess.call([sys.executable, *sys.argv[2:]] if plain else [BLENDER, "--background", "--factory-startup", "-t", str(GENTLE if gentle() else THREADS), "--python-exit-code", str(BROKE),
                        "--python", os.path.join(os.path.dirname(HERE), "soft_glow.py"), "--python", os.path.abspath(sys.argv[1]), "--", *sys.argv[2:]], env=env, creationflags=subprocess.IDLE_PRIORITY_CLASS if gentle() else subprocess.BELOW_NORMAL_PRIORITY_CLASS)
print(f"[queue] waited {waited:.0f} s, ran {time.time() - begun:.0f} s, exit {code}", flush=True)
if slot:
    slot.close()
sys.exit(code)
