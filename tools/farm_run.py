"""Works through one part of a batch on a runner: python farm_run.py <folder of the bundle> <zip for the results>. farm.py makes the bundle and says what is in it.

Runs as many jobs at once as there are processors. On a computer where several batches meet (FARM_TURNS names a folder for that), each job waits for its turn: for its share of CORES
processors, and with card=True for one of CARDS places at the graphics card. Jobs of long batches leave half of the processors to the others. What they say goes into the zip; the log only counts them.
"""
import contextlib
import hashlib
import json
import os
import signal
import subprocess
import sys
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed

AT = os.path.abspath(sys.argv[1])
JOBS = json.load(open(os.path.join(AT, "batch.json")))
HUNG = 124                                                             # the exit code of a job that was stopped for taking too long
TURNS = os.environ.get("FARM_TURNS")
CORES, CARDS = 14, 3                                                   # of 16 processors, and renders at once
MEMORY, CARD_MB = 44e9, 7500                                           # a job starts only while all together use less than this, and with this much free on the card
WORKERS = CORES if TURNS else os.cpu_count() or 1                      # a container names more processors than it may use
EACH = min(4, max(1, WORKERS // len(JOBS)))                            # threads for each job, at most


def threads(job):
    return min(EACH, job.get("threads") or EACH)


def memory():
    """Bytes that all runs here use together."""
    return int(next(x.split()[1] for x in open("/sys/fs/cgroup/memory.stat") if x.startswith("anon ")))


def card():
    """(free MB, percent busy) of the graphics card."""
    return tuple(map(int, subprocess.run(["nvidia-smi", "--query-gpu=memory.free,utilization.gpu", "--format=csv,noheader,nounits"], capture_output=True, text=True, check=True).stdout.split("\n")[0].split(",")))


@contextlib.contextmanager
def turn(job):
    """Holds what a job needs for as long as it runs. Locks on files, so that a run that dies gives its turn back."""
    if not TURNS:
        yield
        return
    import fcntl

    def lock(name, wait=False):
        f = open(os.path.join(TURNS, name), "a")
        try:
            fcntl.flock(f, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
            return f
        except OSError:
            f.close()

    def take(names, n, ready):
        while True:
            got = []
            if ready():
                for name in names:
                    if len(got) < n and (f := lock(name)):
                        got.append(f)
            if len(got) == n:
                return got
            for f in got:
                f.close()
            time.sleep(1)
    held = []
    try:
        if job.get("card"):
            with lock("line_card", True):
                held += take([f"card_{i}" for i in range(CARDS)], 1, lambda: card()[0] > CARD_MB)
                time.sleep(8)                                          # until the run before it has claimed its memory
        with lock("line_long" if job.get("long") else "line_cpu", True):
            held += take([f"cpu_{i}" for i in range(CORES // 2 if job.get("long") else 0, CORES)], threads(job), lambda: memory() < MEMORY)
        yield
    finally:
        for f in held:
            f.close()


def watch(job, over, most):
    """Notes how busy the graphics card was while a job ran."""
    while job.get("card") and not over.wait(1):
        free, busy = card()
        most.append((busy, free))


def do(job):
    with turn(job):
        over, most = threading.Event(), []
        eye = threading.Thread(target=watch, args=(job, over, most))
        eye.start()
        code = one(job)
        over.set()
        eye.join()
        if job.get("card"):
            with open(os.path.join(AT, "said", f"{job['number']}.txt"), "a") as said:
                said.write(f"\nCARD busy up to {max((b for b, _ in most), default=0)}%, in {sum(b > 0 for b, _ in most)} of {len(most)} looks\n")
        return code


def one(job):
    """The exit code. What it said goes into a file."""
    os.makedirs(os.path.join(AT, "said"), exist_ok=True)
    for f in job["out"]:
        os.makedirs(os.path.dirname(os.path.join(AT, f)), exist_ok=True)
    how = ["--shape"] if job["blender"] else ["--python"]
    env = dict(os.environ, PWD=AT, **dict.fromkeys(("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "FARM_THREADS"), str(threads(job))), **job.get("env", {}))
    if job.get("card"):
        env["FARM_CARD"] = "1"
    with open(os.path.join(AT, "said", f"{job['number']}.txt"), "wb") as said:
        p = subprocess.Popen([sys.executable, os.path.join(AT, "tools", "run_blender.py"), *how, job["script"], *job["args"]], cwd=AT, env=env, stdin=subprocess.DEVNULL, stdout=said, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            return p.wait(job["minutes"] * 60)
        except subprocess.TimeoutExpired:                              # it hangs: end it with everything it started, so that the others' results still come back
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
            said.write(f"\nFARM: stopped after {job['minutes']} minutes, the limit for a job of this kind\n".encode())
            return HUNG


def inside(folders):
    """{file: (time, size)} of everything in these folders, and of files beside them whose names begin like the folder: some scripts get only the beginning of a picture's name."""
    out = {}
    for d in folders:
        above, name = os.path.split(os.path.join(AT, d))
        for n in os.listdir(above) if os.path.isdir(above) else ():
            p = os.path.join(above, n)
            if n.startswith(name) and os.path.isfile(p):
                out[os.path.relpath(p, AT).replace(os.sep, "/")] = os.stat(p).st_mtime_ns, os.stat(p).st_size
        for where, _, names in os.walk(os.path.join(AT, d)):
            for n in names:
                p = os.path.join(where, n)
                if "__pycache__" not in p:
                    s = os.stat(p)
                    out[os.path.relpath(p, AT).replace(os.sep, "/")] = s.st_mtime_ns, s.st_size
    return out


def main():
    jobs = JOBS
    for j in jobs:
        for d in j["below"]:
            os.makedirs(os.path.join(AT, d), exist_ok=True)
        j["was"] = inside(j["below"])
    code, lacks = {}, lambda j: [f for f in j["out"] if not os.path.exists(os.path.join(AT, f))]
    with ThreadPoolExecutor(WORKERS) as ex:
        runs = {ex.submit(do, j): j for j in jobs}
        for n, r in enumerate(as_completed(runs), 1):
            code[runs[r]["number"]] = r.result()
            print(f"DONE {n} of {len(jobs)}", flush=True)
    for j in jobs:
        if code[j["number"]] < 0 or code[j["number"]] > 128:   # killed, most likely for want of memory: once more, alone
            code[j["number"]] = do(j)
    results = []
    with zipfile.ZipFile(sys.argv[2], "w", zipfile.ZIP_DEFLATED) as z:
        for j in jobs:
            files = {}
            for f in dict.fromkeys([*j["out"], *(f for f, x in inside(j["below"]).items() if j["was"].get(f) != x)]):
                if f not in lacks(j):
                    data = open(os.path.join(AT, f), "rb").read()
                    files[f] = hashlib.sha256(data).hexdigest()
                    z.writestr("files/" + f, data)
            results.append(dict(number=j["number"], code=code[j["number"]], files=files))
            z.write(os.path.join(AT, "said", f"{j['number']}.txt"), f"said/{j['number']}.txt")
        z.writestr("results.json", json.dumps(results))
    good = sum(not r["code"] and len(r["files"]) >= len(j["out"]) for r, j in zip(results, jobs))
    print(f"GOOD {good} of {len(jobs)}")


if __name__ == "__main__":
    main()
