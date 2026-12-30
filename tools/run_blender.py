"""Takes a turn, then runs Blender. Use this for every Blender run on this machine.

    python run_blender.py my_script.py [arguments for the script]

SLOTS copies always may run at once. Up to EXTRA more start only while the processor and memory have room, because
rendering waits on the graphics chip and leaves the processor partly idle. Each is held to THREADS threads and
below-normal priority, so the computer stays usable. While a file named slots/pause exists, nothing new starts.
While slots/gentle exists, for when someone is working at the computer, only GENTLE copies run, on GENTLE threads each and at
the lowest priority. A slot frees itself when its run ends, even after a crash. Prints how long it waited and ran.
"""
import ctypes
import os
import subprocess
import sys
import time
import msvcrt

SLOTS, EXTRA, THREADS = 4, 3, 4
GENTLE = 2
BUSY, FREE_GB = 82, 8          # an extra copy needs the processor below this percentage and this much free memory
BLENDER = r"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "slots")
os.makedirs(HERE, exist_ok=True)


def gentle():
    return os.path.exists(os.path.join(HERE, "gentle"))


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


def take_slot():
    """Oldest request goes first: each waiter holds a locked ticket, and dead waiters' tickets are skipped."""
    ticket = os.path.join(HERE, f"wait_{time.time_ns()}_{os.getpid()}")
    held = open(ticket, "w")
    msvcrt.locking(held.fileno(), msvcrt.LK_NBLCK, 1)
    start = said = time.time()
    try:
        while True:
            ahead = 0
            for name in sorted(n for n in os.listdir(HERE) if n.startswith("wait_")):
                if name == os.path.basename(ticket):
                    break
                try:
                    os.remove(os.path.join(HERE, name))      # only works once its owner is gone
                except OSError:
                    ahead += 1
            paused = os.path.exists(os.path.join(HERE, "pause"))
            most, extra = (GENTLE, 0) if gentle() else (SLOTS, EXTRA)
            if ahead < most and not paused:
                for i in range(most + extra):
                    if i == most and (ahead or not has_room()):     # only the first in line may take an extra slot
                        break
                    f = open(os.path.join(HERE, f"slot_{i}"), "a+")
                    try:
                        f.seek(0)
                        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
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


slot, waited = take_slot()
begun = time.time()
code = subprocess.call([BLENDER, "--background", "--factory-startup", "-t", str(GENTLE if gentle() else THREADS), "--python-exit-code", "1",
                        "--python", os.path.join(os.path.dirname(HERE), "soft_glow.py"), "--python", sys.argv[1], "--", *sys.argv[2:]], creationflags=subprocess.IDLE_PRIORITY_CLASS if gentle() else subprocess.BELOW_NORMAL_PRIORITY_CLASS)
print(f"[queue] waited {waited:.0f} s, ran {time.time() - begun:.0f} s, exit {code}", flush=True)
slot.close()
sys.exit(code)
