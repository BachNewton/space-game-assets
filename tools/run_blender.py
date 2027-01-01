"""Takes a turn, then runs Blender. Use this for every Blender run on this machine.

    python run_blender.py my_script.py [arguments for the script]
    python run_blender.py --python my_script.py [arguments]     the same turn-taking for a Python script that uses the graphics card
    python run_blender.py --shape my_script.py [arguments]      for a run that renders and bakes nothing: building, converting, measuring

Any run goes to GitHub's runners instead with --farm among the arguments; AWAY names those that do by themselves, and --here keeps them here.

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
import time

if os.environ.get("BLENDER_EXE"):                            # on a runner of GitHub (farm_run.py), which has no one to take turns with
    how = sys.argv.pop(1) if sys.argv[1:2] in (["--shape"], ["--python"]) else ""
    sys.exit(subprocess.call([sys.executable, *sys.argv[1:]] if how == "--python" else [os.environ["BLENDER_EXE"], "--background", "--factory-startup", "-t", os.environ.get("FARM_THREADS", "4"), "--python-exit-code", "1",
                             "--python", os.path.join(os.path.dirname(os.path.abspath(__file__)), "soft_glow.py"), "--python", os.path.abspath(sys.argv[1]), "--", *sys.argv[2:]]))

AWAY = "inside_out.py", "walk_test.py", "drape.py"           # goes to GitHub's runners by itself (farm.py): much processor work, and nothing that needs a graphics card
if "--farm" in sys.argv or "--here" not in sys.argv and os.path.basename(next((a for a in sys.argv[1:] if a.endswith(".py")), "")) in AWAY:
    import farm
    how = [a for a in sys.argv[1:] if a not in ("--farm", "--shape", "--python")]
    sys.exit(farm.command(os.path.relpath(how[0], farm.ROOT), how[1:], "--python" not in sys.argv[1:3], each=how[0].endswith("inside_out.py")))
if "--here" in sys.argv[2:] and os.path.basename(next((a for a in sys.argv[1:] if a.endswith(".py")), "")) in AWAY:
    sys.argv.remove("--here")

import msvcrt  # noqa: E402

SLOTS, EXTRA, THREADS = 4, 5, 5
SHAPES = 9                     # runs at once that don't use the graphics card, about one thread each; all but the first two need the processor below BUSY.
                               # A number in the file slots/shapes replaces it at once, for waiting runs too
GENTLE = 2
LATER = "lod_make.py", "lod_compare.py"      # long batches that nobody waits for: every other run goes first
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


def has_room(seconds=8):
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
    return 100 * (1 - idle / (kernel + user)) < BUSY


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


shape = "--shape" in sys.argv[1:2]
if shape:
    del sys.argv[1]
turn = "shape" if shape else "card"
inside = os.environ.get("BLENDER_TURN")                     # the turn that this run was started in, if any
slot, waited = (None, 0) if inside in ("card", turn) else take_slot()       # never waits for a second turn while holding one: that could block the line for good
env = dict(os.environ, BLENDER_TURN=inside if slot is None else turn)
begun = time.time()
plain = sys.argv[1] == "--python"
code = subprocess.call([sys.executable, *sys.argv[2:]] if plain else [BLENDER, "--background", "--factory-startup", "-t", str(GENTLE if gentle() else THREADS), "--python-exit-code", "1",
                        "--python", os.path.join(os.path.dirname(HERE), "soft_glow.py"), "--python", os.path.abspath(sys.argv[1]), "--", *sys.argv[2:]], env=env, creationflags=subprocess.IDLE_PRIORITY_CLASS if gentle() else subprocess.BELOW_NORMAL_PRIORITY_CLASS)
print(f"[queue] waited {waited:.0f} s, ran {time.time() - begun:.0f} s, exit {code}", flush=True)
if slot:
    slot.close()
sys.exit(code)
