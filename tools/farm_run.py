"""Works through one part of a batch on a runner: python farm_run.py <folder of the bundle> <zip for the results>. farm.py makes the bundle and says what is in it.

Runs as many jobs at once as there are processors. What they say goes into the zip; the log only counts them.
"""
import hashlib
import json
import os
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed

AT = os.path.abspath(sys.argv[1])


def do(job):
    """(exit code, what it said). One thread each: the jobs themselves fill the processors."""
    os.makedirs(os.path.join(AT, "said"), exist_ok=True)
    for f in job["out"]:
        os.makedirs(os.path.dirname(os.path.join(AT, f)), exist_ok=True)
    how = ["--shape"] if job["blender"] else ["--python"]
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    with open(os.path.join(AT, "said", f"{job['number']}.txt"), "wb") as said:
        return subprocess.run([sys.executable, os.path.join(AT, "tools", "run_blender.py"), *how, job["script"], *job["args"]], cwd=AT, env=env, stdin=subprocess.DEVNULL, stdout=said, stderr=subprocess.STDOUT).returncode


def main():
    jobs = json.load(open(os.path.join(AT, "batch.json")))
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
            for f in j["out"]:
                if f not in lacks(j):
                    data = open(os.path.join(AT, f), "rb").read()
                    files[f] = hashlib.sha256(data).hexdigest()
                    z.writestr("files/" + f, data)
            results.append(dict(number=j["number"], code=code[j["number"]], files=files))
            z.write(os.path.join(AT, "said", f"{j['number']}.txt"), f"said/{j['number']}.txt")
        z.writestr("results.json", json.dumps(results))
    good = sum(not r["code"] and len(r["files"]) == len(j["out"]) for r, j in zip(results, jobs))
    print(f"GOOD {good} of {len(jobs)}")


if __name__ == "__main__":
    main()
