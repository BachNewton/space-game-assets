"""python orbit_retake.py [sets] : takes every picture in renders/orbit again, one set at a time."""
import glob, json, os, subprocess, sys
F = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for h in [os.path.join(F, s, "home-system") for s in sys.argv[1:]]:
    d = json.load(open(h + "/system_data.json", encoding="utf-8")); names = [d["star"]["name"]]
    def walk(l):
        for b in l: names.append(b["name"]); walk(b.get("moons") or [])
    walk(d["planets"])
    want = [n for n in names if os.path.exists(f"{h}/renders/orbit/orbit_{n.lower().replace(' ', '_')}.png")]
    r = subprocess.run([sys.executable, F + "/tools/run_blender.py", F + "/tools/orbit_view.py", h, h + "/renders/orbit", *want], capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(os.path.basename(os.path.dirname(h)), r.stdout.count("ORBIT "), "of", len(want), flush=True)
