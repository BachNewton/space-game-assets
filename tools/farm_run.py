"""Works through one part of a batch on a runner: python farm_run.py <folder of the bundle> <zip for the results>. farm.py makes the bundle and says what is in it.

Runs as many jobs at once as there are processors. What they say goes into the zip; the log only counts them.
"""
import hashlib
import json
import os
import signal
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed

AT = os.path.abspath(sys.argv[1])
JOBS = json.load(open(os.path.join(AT, "batch.json")))
HUNG = 124                                                             # the exit code of a job that was stopped for taking too long
EACH = str(max(1, (os.cpu_count() or 1) // len(JOBS)))                 # threads for each job


def do(job):
    """The exit code. What it said goes into a file."""
    os.makedirs(os.path.join(AT, "said"), exist_ok=True)
    for f in job["out"]:
        os.makedirs(os.path.dirname(os.path.join(AT, f)), exist_ok=True)
    how = ["--shape"] if job["blender"] else ["--python"]
    env = dict(os.environ, OMP_NUM_THREADS=EACH, OPENBLAS_NUM_THREADS=EACH, FARM_THREADS=EACH)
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
    """{file: (time, size)} of everything in these folders."""
    out = {}
    for d in folders:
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
    with ThreadPoolExecutor(os.cpu_count()) as ex:
        runs = {ex.submit(do, j): j for j in jobs}
        for n, r in enumerate(as_completed(runs), 1):
            code[runs[r]["number"]] = r.result()
            print(f"DONE {n} of {len(jobs)}", flush=True)
    for j in jobs:
        if code[j["number"]] < 0 or code[j["number"]] in (137, 139):   # killed, most likely for want of memory: once more, alone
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
