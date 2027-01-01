"""Runs on the other computer of ours: keeps files by their checksum, and works through batches that farm.py sends. farm.py copies it there and calls it over ssh.

    look                 how busy it is, as JSON
    need                 a list of checksums comes in, those that are missing go out
    put                  missing files come in, as a tar whose names are their checksums
    start <batch>        {path in the bundle: checksum} comes in; the work begins and goes on when the connection ends
    state <batch>        waiting, running, done, lost (the computer was restarted) or unknown
    get <batch>          the zip with the results goes out
    drop <batch>         removes a batch whose results have arrived

Everything lies in ~/farm: store/ and jobs/ are emptied of what nobody used for DAYS days, and nothing else is ever removed. farm_run.py does the work and shares the computer out in turns.
"""
import glob
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import time

FARM = os.path.expanduser("~/farm")
STORE, JOBS, TURNS = (os.path.join(FARM, x) for x in ("store", "jobs", "turns"))
DAYS = 7


def at(batch):
    if not re.fullmatch(r"[\w-]+", batch):
        sys.exit("no such batch")
    return os.path.join(JOBS, batch)


def kept(sha):
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        sys.exit("not a checksum")
    return os.path.join(STORE, sha[:2], sha)


def locked(name):
    import fcntl
    path = os.path.join(TURNS, name)
    if not os.path.exists(path):
        return False
    with open(path) as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return False
        except OSError:
            return True


def tidy():
    old = time.time() - DAYS * 86400
    for d in glob.glob(os.path.join(JOBS, "*")):
        if os.path.getmtime(d) < old and state(os.path.basename(d)) != "running":
            shutil.rmtree(d, ignore_errors=True)
    for f in glob.glob(os.path.join(STORE, "*", "*")):
        if os.path.getmtime(f) < old:
            os.remove(f)


def state(batch):
    d = at(batch)
    if os.path.exists(os.path.join(d, "out.zip")):
        return "done"
    if not os.path.isdir(d):
        return "unknown"
    try:
        pid = open(os.path.join(d, "pid")).read()
        alive = batch in open(f"/proc/{pid}/cmdline").read()
    except OSError:
        alive = not os.path.exists(os.path.join(d, "pid")) and time.time() - os.path.getmtime(d) < 60
    return "running" if alive else "lost"


def work(batch):
    """In the background: lays out the files and lets farm_run.py do the jobs."""
    d = at(batch)
    for name, sha in json.load(open(os.path.join(d, "files.json"))).items():
        to = os.path.join(d, "work", name)
        if not os.path.abspath(to).startswith(d + "/work/"):
            sys.exit("a path leads out of the folder")
        os.makedirs(os.path.dirname(to), exist_ok=True)
        shutil.copyfile(kept(sha), to)                                 # a copy, because scripts may change their files
    os.makedirs(os.path.join(d, "tmp"), exist_ok=True)
    env = dict(os.environ, BLENDER_EXE=os.path.join(FARM, "blender", "blender"), FARM_TURNS=TURNS, TMPDIR=os.path.join(d, "tmp"), PYTHONUTF8="1")
    subprocess.run([os.path.join(FARM, "python", "bin", "python"), "work/tools/farm_run.py", "work", "out.part"], cwd=d, env=env)
    if os.path.exists(os.path.join(d, "out.part")):
        os.rename(os.path.join(d, "out.part"), os.path.join(d, "out.zip"))
    for x in ("work", "tmp"):
        shutil.rmtree(os.path.join(d, x), ignore_errors=True)


def main(what, batch=""):
    for d in (STORE, JOBS, TURNS):
        os.makedirs(d, exist_ok=True)
    if what == "look":
        names = [os.path.basename(x) for x in glob.glob(os.path.join(JOBS, "*"))]
        slots = [n for n in os.listdir(TURNS)]
        print(json.dumps(dict(processors=sum(n.startswith("cpu_") and locked(n) for n in slots), cards=sum(n.startswith("card_") and locked(n) for n in slots), line=locked("line_cpu"), card_line=locked("line_card"),
                              running=[n for n in names if state(n) == "running"], done=[n for n in names if state(n) == "done"])))
    elif what == "need":
        missing = []
        for sha in json.load(sys.stdin):
            if os.path.exists(kept(sha)):
                os.utime(kept(sha))                                    # still in use
            else:
                missing.append(sha)
        print(json.dumps(missing))
    elif what == "put":
        with tarfile.open(fileobj=sys.stdin.buffer, mode="r|*") as t:
            for x in t:
                to, h = kept(x.name), hashlib.sha256()
                os.makedirs(os.path.dirname(to), exist_ok=True)
                part = f"{to}.{os.getpid()}"
                with t.extractfile(x) as a, open(part, "wb") as b:
                    while data := a.read(1 << 20):
                        h.update(data)
                        b.write(data)
                if h.hexdigest() != x.name:
                    os.remove(part)
                    sys.exit("a file arrived damaged")
                os.rename(part, to)
    elif what == "start":
        files = json.load(sys.stdin)
        tidy()
        os.makedirs(at(batch))
        json.dump(files, open(os.path.join(at(batch), "files.json"), "w"))
        with open(os.path.join(at(batch), "log.txt"), "wb") as log:
            p = subprocess.Popen([sys.executable, os.path.abspath(__file__), "work", batch], stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
        open(os.path.join(at(batch), "pid"), "w").write(str(p.pid))
        print("started")
    elif what == "work":
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
        work(batch)
    elif what == "state":
        log = os.path.join(at(batch), "log.txt")
        print(json.dumps(dict(state=state(batch), done=open(log).read().count("DONE ") if os.path.exists(log) else 0)))
    elif what == "get":
        with open(os.path.join(at(batch), "out.zip"), "rb") as f:
            shutil.copyfileobj(f, sys.stdout.buffer)
    elif what == "drop":
        if state(batch) != "running":
            shutil.rmtree(at(batch), ignore_errors=True)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(*sys.argv[1:])
